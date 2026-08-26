# Code walkthrough

Roughly 4,000 lines in 28 files, in three layers:

```
src/repairlab/     the experiment itself      ~1,200 lines
scripts/           analysis and validation    ~2,000 lines
tests/             offline invariants           ~800 lines
```

The one sentence that ties it together: **everything in `src/repairlab/` is
identical across the five conditions except the diagnosis step, and the tests in
`tests/` are what make that a fact rather than a claim.**

---

## Layer 1 — the substrate (`src/repairlab/`)

### `state.py` (65 lines) — the shared object every node reads and writes

Three TypedDicts: `LLMCall`, `Attempt`, `TaskState`.

`TaskState` has four parts: the immutable task (id, prompt, entry point, hidden
test), the run configuration (condition, budgets, temperature), the evolving
knowledge (attempts, current code, passed, iteration), and the cost log.

**Why it exists in this shape.** LangGraph passes one typed object between
nodes, so what a node may read is inspectable. That is half the isolation
argument for C4: you can point at the code and see what the Analyzer is handed.

**Why `llm_calls` is separate from the token totals.** A single total per task
cannot say how much of the extra spend is the diagnosis step — and that is
exactly the quantity RQ2's cost-matched comparison needs. Recording each call's
`role` and `step` turns that question into a groupby. The totals are derived
from the list, not the other way round.

> **Likely question:** why store full code per attempt rather than diffs?
> Because a diff cannot be reconstructed from a summary, and the reproducibility
> claim is that what a diagnosis actually changed is recoverable offline. Code
> is stored; diffs are derived.

### `llm.py` (97 lines) — the provider boundary

`BaseLLM` (abstract) → `OpenAICompatibleLLM` and `MockLLM`. Configured entirely
by `RL_BASE_URL` / `RL_API_KEY` / `RL_MODEL`, so Groq, OpenRouter or a local
Ollama are the same code path. `chat_messages` takes a full message list (this
is how full-history conditions are implemented); `chat` is a single-turn wrapper.
`extract_code` pulls the program out of a fenced block.

**Why `MockLLM` matters more than it looks.** It replays scripted responses, so
the entire pipeline runs offline with no key in about a second. Every invariant
test depends on it. Without it the fairness controls could only be asserted,
never checked.

> **Likely question:** how do you know the model provider is not the confound?
> Version identifiers are pinned and logged in every record; the same
> `RL_MODEL` string appears in `results/*.config.json` for every run.

### `data.py` (43 lines) — HumanEval+ loading

Loads HumanEval+ via EvalPlus with base HumanEval as fallback, and records
`source` per task. Returns the same task dict as the LiveCodeBench loader:
`task_id / prompt / entry_point / test / source`.

**Why `source` is recorded.** Base HumanEval's suites are weak enough that
incorrect programs pass (Liu et al. 2023). If a run were scored against the
wrong suite, every condition's score would inflate together and nothing in the
output would look wrong. Recording the source makes the substitution visible.

### `exclusions.py` (47 lines) — one definition of what is excluded

`EXCLUDED_TASKS`: HumanEval/32 (accepts any valid polynomial root, so
output-equality rescoring is invalid) and HumanEval/38 (unseeded randomness in
its reference check).

**Why it is its own module.** It used to live privately inside `analyse.py`, so
the figures covered 164 tasks and the tables 162. The gap was 0.4–0.7 points and
in the same direction for every condition — invisible in the output. It is now
imported by `analyse.py`, `export_raw.py` and `plot_results.py`.

**The rule:** a task is excluded only when the *measuring instrument* cannot
return a trustworthy verdict, never because of how any condition performed on it.

### `executor.py` (248 lines) — the two channels

**This is the file most likely to be opened.** It is the fairness control that
costs you the most and buys you the most.

Two functions, deliberately separate:

- `run_tests(code, test, entry_point)` — the **hidden** suite. Returns
  `passed` and `error_class`. Its output never enters a prompt.
- `run_visible(code, prompt, entry_point)` — re-runs the candidate against the
  `>>> ` examples in the task's own docstring. This produces the feedback.

`classify_error` is the taxonomy: `syntax_error`, `name_error`,
`assertion_failure`, `exception:<Type>`, `timeout`, `unknown_failure`.

The feedback policy is deterministic and condition-independent, with four
outcomes recorded as `feedback_source`:

| source | when | what the model sees |
|---|---|---|
| `self_error` | the candidate crashed before any check ran | its own traceback tail (safe: it is the candidate's own output) |
| `visible` | ≥1 docstring example fails | up to 3 failing examples: expression, expected, got |
| `binary_examples_pass` | all examples pass, hidden suite fails | "passes all examples … but fails additional tests" |
| `binary_no_examples` | no extractable examples | "failed the test suite. No further details." |

**Why the split.** A loop that sees the failing hidden test is copying an answer,
not repairing. Kamoi et al. name oracle leakage as a recurring fault in
self-correction research. The cost is that absolute solve rates look lower than
published ones; the benefit is that the comparison means something.

**Two timeout levels.** `TIMEOUT_S` (default 15s, `REPAIRLAB_TIMEOUT_S` env var)
is a whole-program backstop against infinite loops. For HumanEval+ the two
coincide. LiveCodeBench suites are one to two orders of magnitude larger, so a
whole-program budget there would measure *case count* rather than candidate
speed — the real per-case budget lives inside the LCB `check()`.

> **Likely question:** the `binary_examples_pass` message is content-free — is
> that not crippling the repair conditions?
> It constrains every condition identically, and it is the honest deployment
> setting: in real use you do not have the failing hidden test. It is also the
> subject of a finding — 71% of the strong model's timeout failures got only
> that message, which is why diagnosis had nothing to work with.

### `benchmarks/livecodebench.py` (335 lines) — the loader and the scoring harness

Loads the LiveCodeBench dataset, keeps only **call-based** problems (those
submitting a `class Solution` method — 63 tasks), and maps LCB's own
public/private split onto the visible/hidden channels: public tests go into the
prompt as worked examples, private tests are compiled into the hidden suite.

`_build_check()` generates the scoring program. **This is where the defect was.**

The old version interpolated each expected value into an assertion message, so
any value containing a brace or a quotation mark produced a scoring program that
would not compile — and the task was then scored `syntax_error` for every
candidate, in every condition, forever.

The rewrite is *data-driven*: the whole test payload goes inside a single string
literal, and a fixed loop iterates it. The emitted source has the same shape for
every task, so compilability cannot depend on the test data:

```python
if ast.literal_eval(literal) == cases:          # round-trip check
    return f"_CASES = _ast.literal_eval({literal!r})"
# fall back for large payloads, also round-trip checked
blob = base64.b64encode(zlib.compress(pickle.dumps(cases))).decode("ascii")
```

Plus a **compile invariant** at construction: a task enters the study only if its
scoring program is known to compile. A harness compile failure cannot be told
apart afterwards from a candidate's own syntax error, so it has to be excluded
before it can contaminate a result. After the rewrite all 63 compiled.

`PER_CASE_TIMEOUT_S = 6.0` — a per-case SIGALRM budget, matching LCB's own
convention, raising a marker the executor maps to `timeout`.

> **Likely question:** how do you know the defect was real and is fixed?
> Recompute it live. In the quarantined data, 27 of 63 tasks (42.9%) returned an
> identical error in all 15 condition-by-repetition cells, 16 of them
> `syntax_error`. After the rewrite that count is 0. A result that is the same
> in all 15 cells is not model behaviour.

### `conditions/common.py` (120 lines) — the design invariant, in code

Its docstring states the three invariants. Everything here is identical across
conditions; each condition module contributes **only** its diagnosis construction.

- `coder_history(state)` — rebuilds the conversation the same way for every
  repair condition: `user: task → assistant: attempt 1 → user: execution result
  1 → ...`. The diagnosis exchange is appended on top of this identical base.
  This is why context length cannot masquerade as an effect of diagnosis.
- `make_generate(llm, shared=None)` — initial generation. `shared` is the
  supplementary-experiment hook (see below); off by default.
- `make_execute(diagnosis_getter=None)` — runs the hidden suite for scoring,
  the visible channel for feedback, and appends the `Attempt`.
- `budget_router(state)` — `"done"` if passed or the budget is exhausted, else
  `"repair"`.
- `account(state, resp, role, step)` — appends one `LLMCall` and updates the
  totals. Exactly one call per graph node.

**`_Replayed` and `shared`** (added 2026-08-10) let a pre-generated candidate be
replayed as every condition's first attempt, so repair rate can be a controlled
contrast. It is off by default, charges the condition the same tokens the real
generation cost, and is covered by four tests.

> **Likely question:** the feedback text differs between conditions — is history
> really identical?
> The *text* cannot be identical, because each condition writes its own code and
> hits its own failures. What is held constant is the **policy**: the same
> function, the same channel, the same reconstruction. C4 differs from C1 by
> having a diagnosis, not by remembering more of its own past.

### `conditions/c0_best_of_k.py` (47 lines)

`sample → execute → (resample | END)`. Draws up to `k=4` independent candidates
at temperature T, with **no feedback of any kind** between them. Stops at first
pass.

**Why it exists.** It is the control the literature usually omits. Without it,
"a system doing four calls beats a system doing one" is the only claim available,
and that is not a claim about diagnosis. Samples are drawn sequentially rather
than all upfront so token spend is directly comparable to the repair conditions'
early-exit behaviour.

### `conditions/c1_traceback.py` (41 lines)

`generate → execute → (repair | END)`, repair sees `coder_history` plus the
execution feedback. **No diagnosis step at all.** This is the self-debugging
lineage, and C1 − C0 prices execution feedback itself.

### `conditions/c2_selfdiag.py` (64 lines)

Adds a `diagnose` node **in the Coder's own thread**: the model is asked what
went wrong, in its own words, before repairing. C2 − C1 prices the separate
reasoning turn — and it came out at exactly zero.

### `conditions/c3_self_rca.py` (69 lines)

Same graph as C2; the only change is that the diagnosis must fill a four-field
schema: `ERROR_CLASS / LOCATION / ROOT_CAUSE / FIX_PLAN`. C3 − C2 prices the
structure. `ERROR_CLASS` is the one field checkable against the executor, which
is what makes the diagnosis-accuracy analysis possible.

### `conditions/c4_indep_rca.py` (91 lines) — the multi-agent step

Two things change relative to C3, and both are in this file:

1. A distinct `ANALYZER_SYSTEM` persona.
2. **A fresh context.** `analyze()` calls `llm.chat_messages(ANALYZER_SYSTEM,
   [artifact])` — note there is no `coder_history` in that call. The Analyzer
   sees only the task, the failing code and the execution output.

The diagnosis is passed to the Coder through `pending`, and the Coder's repair
call still uses `coder_history` (uniform policy).

> **Likely question:** is that really independence, or just a different persona?
> Information-set isolation is real and tested — no element of the Coder's
> conversation reaches the Analyzer's prompt. But it is the same model. C5
> (a different base model) was specified to separate framing from genuine
> independence and was not run; that is stated as a threat to validity.

### `runner.py` (217 lines) — the driver

Builds the graph for a condition, loads the benchmark, and invokes the graph per
task, writing one JSON object per line.

Three properties worth knowing:

- **Resume is idempotent.** Completed `task_id`s are read from the existing file
  and skipped; records are appended and the file is never truncated. A crash
  mid-write leaves a truncated line, which is tolerated (the task simply reruns).
- **Config drift warning.** On resume it compares the stored config against the
  current one and warns if the condition, temperature, model or benchmark differ.
- **`parse_rep`** recovers the repetition index from the run name (`..._s2_c3`
  → 2), because once files are concatenated the filename is gone and a run whose
  repetition cannot be identified cannot contribute to a between-repetition
  standard deviation.

---

## Layer 2 — analysis (`scripts/`)

Nothing here touches the raw runs; every script reads `results/` and writes
`analysis/`.

| Script | What it does |
|---|---|
| `analyse.py` (480) | The main analysis: adjacent and cumulative contrasts, McNemar with odds ratios, bootstrap CIs resampling **tasks**, Wilcoxon signed-rank, Holm–Bonferroni, difference-in-differences, pass@budget. Writes `analysis/summary.json`. |
| `export_raw.py` (276) | Three tidy long-format CSVs — the supervisor's raw-data requirement. Carries `passed` and `passed_plus` as separate columns and flags excluded tasks. |
| `plot_results.py` (302) | The four report figures. Reads **only** the tidy exports, never the raw JSONL, so a figure and a table cannot silently disagree. |
| `rescore.py` (171) | Rescores HumanEval outcomes against the hardened suite by differential testing. The official `evalplus.evaluate` could not be used: its sandbox calls `resource.setrlimit(RLIMIT_AS)`, unsupported on macOS, and it requires all 164 tasks present. |
| `diagnosis_accuracy.py` (180) | Agreement between the model-asserted `ERROR_CLASS` and the executor's classification, against the majority-class base rate. This is where "information gain ≈ 0" comes from. |
| `fixation.py` (119) | Tests the hypothesis that a wrong diagnosis anchors the repair. Rejected — one of the three eliminations behind the mechanism argument. |
| `error_classes.py` (82) | Repair rate stratified by first-failure error class (RQ1's mechanism metric). |
| `plot_budget.py` (90) | The pass@budget curves (RQ2). |
| `lcb_harness_audit.py` (418) | Parts A/B/C/D: cross-cell identical-outcome detection, instrument calibration on the rebuilt task set, the oracle pass-through probe, and the two-sided mutation control that proves the probe could have failed. |
| `gen_shared_init.py` (new) | Generates one initial candidate per task for replay into every condition. |
| `lcb_task_dates.py` (new) | Re-derives the studied LiveCodeBench task set with the loader's own filter chain and reports the contest-date span: 175 rows in the release, 63 survive, all 63 run, dates 2025-01-11 to 2025-04-05. The one script here that needs network; its output is committed to `analysis/lcb_task_dates.json` so it need not be re-run. |
| `replay.py` (250) | Reconstructs any task-run from the stored record — prompt, every candidate, the feedback shown, each diagnosis, per-call cost — using the same history function the run used. `--list` shows tasks that needed a repair. |

**The oracle probe is worth being able to explain.** LiveCodeBench ships no
reference solutions, so the usual check — "the known-correct answer passes" — is
unavailable. Instead an *oracle candidate* ignores its arguments and returns each
case's expected value in order. Unlike a trivial candidate, which fails at the
first case and proves nothing about the rest, the oracle traverses the whole
suite. It passed 63/63 at a median 0.04 s.

A check that cannot fail is not evidence, so part D corrupts the scorer itself
— not the test data, which the oracle reads from inside the same program and
would compensate for. The one comparison in the generated `check()` is replaced
twice: with `True`, after which the null candidate (which fails on the real
harness) must now pass; and with `False`, after which the oracle must now fail.
Both directions must flip on every task, and a mutation that no longer applies
because the template changed is reported as a control failure rather than
silently passing. The same control runs offline against synthetic suites in
`tests/test_livecodebench.py`, so the claim is verifiable without downloading
LiveCodeBench.

---

## Layer 3 — the tests (`tests/`)

These are what let you say the fairness controls are properties of the system
rather than claims in a report. All run offline against `MockLLM` in seconds, and
were run before every report-grade batch.

| File | Asserts |
|---|---|
| `test_conditions.py` (184) | End-to-end flow per condition; budget respected; diagnosis logged; **the message sequences of C1–C4 agree on every element except the diagnosis exchange**; **no element of the Coder's conversation appears in the Analyzer's prompt**; resume skips completed tasks and tolerates a truncated final line. |
| `test_livecodebench.py` (310) | The loader against a synthetic row shaped like the real schema; and the regression tests for the codegen defect — payloads containing braces and quotation marks must produce a program that compiles. |
| `test_logging_contract.py` (177) | Every record carries the fields the analysis needs; C4's diagnoser cost is non-zero and C1's is exactly zero; per-call token sums reconcile with the task-level totals. |
| `test_shared_init.py` (new, 4 tests) | All five conditions start from the same candidate; without the flag each generates its own; the replayed generation is still charged; C0 shares only its first draw. |

A schema that nothing checks is a schema that drifts, and drift discovered after
a multi-hour run costs the run.

---

## Five things to be able to say without looking

1. **Where the design invariant lives.** `conditions/common.py`. Everything
   shared is defined once; a condition module can only contribute its diagnosis
   construction. A condition cannot accidentally differ in a component it does
   not define.

2. **How oracle leakage is prevented.** `executor.py`, two functions:
   `run_tests` scores, `run_visible` produces feedback. A test asserts no
   hidden-suite output reaches any prompt.

3. **What makes C4 independent.** `c4_indep_rca.analyze()` — the call has no
   `coder_history` in its message list. Isolation is a property of that line.

4. **Why the cost log is per call.** Task totals cannot price the diagnosis
   step, which is the quantity the cost-matched comparison needs.

5. **How the harness defect was caught and proved.** By an anomaly in the pass
   rates, not by a test — 27 of 63 tasks identical in all 15 cells, 16 of them
   `syntax_error`, and 0 after the rewrite.
