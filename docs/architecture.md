# Pipeline Architecture

This document records the structure of the experimental substrate. It will
evolve into the *System Design* subsection of the Methodology chapter.
Design rationale and fairness rules live in `planning/experiment_matrix.md`.

## Design invariants (internal validity)

1. All conditions share the same generation node, execution node, budget
   check, token accounting, and Coder-side history policy, defined once in
   `src/repairlab/conditions/common.py`. Each condition module contributes
   only its diagnosis construction.
2. **Uniform history policy:** every repair call (C1–C4) sees the full
   attempt history via `common.coder_history` — identical reconstruction
   across conditions.
3. **Executor = deterministic measuring instrument** (fixed tests, timeout,
   error taxonomy); never an agent.

## Condition graphs

Structure verified against the compiled LangGraph objects; redrawn in
GitLab-compatible Mermaid, left-to-right, with the same three role domains
in every figure so the conditions are visually comparable:
**Coder agent** (LLM) / **Analyzer agent** (LLM, C4 only) / **Executor**
(deterministic sandbox, no LLM). Where the diagnosis node sits — inside the
Coder's own thread (C2/C3) or in a separate isolated agent (C4) — *is* the
independent variable.

### C0 — best-of-k resampling (cost-matched control)

Independent draws at temperature T; no information flows between samples
(the Coder keeps no history in this condition by definition).

```mermaid
graph LR
    START((start)) --> sample
    subgraph CoderAgent [Coder agent - independent samples, no history]
        sample
    end
    subgraph ExecutorTool [Executor - deterministic sandbox, no LLM]
        execute
    end
    sample --> execute
    execute -->|resample| sample
    execute -->|done: pass or k exhausted| FINISH((end))
```

### C1 — raw-feedback repair (no diagnosis)

```mermaid
graph LR
    START((start)) --> generate
    subgraph CoderAgent [Coder agent - full history]
        generate
        repair
    end
    subgraph ExecutorTool [Executor - deterministic sandbox, no LLM]
        execute
    end
    generate --> execute
    execute -->|fail| repair
    repair --> execute
    execute -->|done: pass or budget| FINISH((end))
```

### C2 — free-form self-diagnosis (diagnosis inside the Coder's thread)

```mermaid
graph LR
    START((start)) --> generate
    subgraph CoderAgent [Coder agent, full history - self-diagnosis]
        generate
        diagnose[diagnose - free text]
        repair
    end
    subgraph ExecutorTool [Executor - deterministic sandbox, no LLM]
        execute
    end
    generate --> execute
    execute -->|fail| diagnose
    diagnose --> repair
    repair --> execute
    execute -->|done: pass or budget| FINISH((end))
```

### C3 — structured self-RCA (schema-constrained, still inside the Coder)

```mermaid
graph LR
    START((start)) --> generate
    subgraph CoderAgent [Coder agent, full history - self-RCA]
        generate
        rca[rca - fixed schema]
        repair
    end
    subgraph ExecutorTool [Executor - deterministic sandbox, no LLM]
        execute
    end
    generate --> execute
    execute -->|fail| rca
    rca --> repair
    repair --> execute
    execute -->|done: pass or budget| FINISH((end))
```

### C4 — independent structured RCA (diagnosis leaves the Coder: multi-agent)

```mermaid
graph LR
    START((start)) --> generate
    subgraph CoderAgent [Coder agent - full history]
        generate
        repair
    end
    subgraph AnalyzerAgent [Analyzer agent - fresh context, artifact-only]
        analyze[analyze - fixed schema]
    end
    subgraph ExecutorTool [Executor - deterministic sandbox, no LLM]
        execute
    end
    generate --> execute
    execute -->|fail| analyze
    analyze --> repair
    repair --> execute
    execute -->|done: pass or budget| FINISH((end))
```

Reading the five figures as a sequence: the diagnosis box first does not
exist (C0/C1), then appears inside the Coder domain (C2), gains structure
(C3), and finally moves out into its own isolated agent (C4). The ladder is
the migration of that one box.

## Contrast structure

| Contrast | Isolates | Held constant |
|---|---|---|
| C1 − C0 | execution feedback vs equal-budget resampling | model, prompts, accounting |
| C2 − C1 | a separate diagnosis turn | information access, history |
| C3 − C2 | diagnostic structure (schema vs free text) | information set (self), call count |
| C4 − C3 | diagnoser independence (multi-agent step) | schema, model, call count |
| C3/C4 − C0 | headline cost-matched RQ2 comparisons | token budget (analysis-time matching) |

## Module responsibilities

| File | Responsibility |
|---|---|
| `state.py` | shared `TaskState`; per-attempt logs (code, error class, diagnosis, latency) |
| `llm.py` | provider-agnostic client; `chat_messages` multi-turn interface; `MockLLM` (records calls for invariant tests) |
| `data.py` | benchmark loader (EvalPlus preferred; fallback recorded per task) |
| `executor.py` | sandboxed execution + deterministic error taxonomy |
| `conditions/common.py` | shared nodes, budget router, `coder_history` (uniform history policy) |
| `conditions/c0–c4_*.py` | one graph per condition; contributes only its diagnosis construction |
| `runner.py` | CLI; per-task JSONL + per-run config |
| `tests/test_conditions.py` | offline tests incl. history-policy and C4-isolation invariants (8 tests) |

## Benchmark layer

`data.py` (HumanEval+) and `benchmarks/livecodebench.py` return the same task
dict — `task_id`, `prompt`, `entry_point`, `test`, `source` — so no condition
can tell which benchmark it is running on. `runner.py --benchmark` selects the
loader.

LiveCodeBench maps onto the existing two-channel executor without changing it:
public tests are embedded in `prompt` as doctest examples (picked up unmodified
by `run_visible`), private tests are compiled into a `check(candidate)`
function (consumed unmodified by `run_tests`). Only call-based problems are
included; stdin-style problems would require a different I/O protocol, which
would mean the conditions differed in what "passing" means per task.

**Harness invariant.** A task enters the study only if its emitted scoring
program is known to compile (`_to_task` compiles it and drops the task
otherwise). A harness-side compile failure is indistinguishable, after the
fact, from a candidate syntax error; excluding at construction time turns an
invisible false negative into a recorded, reportable loss of n. The emitted
`check()` is data-driven — cases are a runtime value iterated by a fixed loop,
carried inside a single `repr()`-produced string literal — so its
compilability cannot depend on test-case content.

## Time budgets

Two different things, deliberately separated (2026-08-02):

| | what it measures | value |
|---|---|---|
| `livecodebench.PER_CASE_TIMEOUT_S` | is this candidate too slow on this input | 6 s, LCB's own convention |
| `executor.TIMEOUT_S` | backstop against infinite loops / runaway memory | 15 s HumanEval+, 120 s LCB via `REPAIRLAB_TIMEOUT_S` |

Charging one whole-program budget to a suite of ~40 LiveCodeBench cases makes
`timeout` a function of case count rather than of the candidate. Budgeting per
case restores the intended meaning and, because the loop fails fast on the
first breach, also costs less wall time than the previous scheme.

## Logging schema (reproducibility commitment)

Each JSONL record carries the grouping keys — `task_id`, `benchmark_source`,
`benchmark`, `condition`, `model`, `rep`, `run_name`, `timeout_s` and the rest
of the run config — then `passed`, `iterations`, token totals, wall time, and
two raw per-event lists:

- `attempts[]`: per iteration, the full `code`, `error_class`, `feedback`,
  `feedback_source`, `diagnosis`, `latency_s`.
- `llm_calls[]`: per model call, `iteration`, `role` (coder | diagnoser),
  `step` (generate | sample | repair | diagnose), tokens, latency.

Nothing is pre-aggregated: all means, SDs and test statistics are computed
downstream. `llm_calls` exists because task-level totals cannot price the
diagnosis step, which is the quantity RQ2's cost-matched comparison needs.
`tests/test_logging_contract.py` asserts these properties, including that C4's
diagnoser cost is non-zero and C1's is exactly zero, and that the per-call
sums reconcile with the task-level totals.

## Analysis layer

`export_raw.py` flattens `results/*.jsonl` into three long-format tables in
`analysis/raw/`; `analyse.py`, `plot_results.py` and any ad-hoc analysis read
those, so one definition of the grouping keys and exclusions serves every
number in the report. Task exclusions live once in `repairlab/exclusions.py`
and are imported by both the tables and the figures.

## Known limitations (report-grade, as run)

- Sandbox is subprocess + timeout, not a container; generated code inherits
  the process environment. Docker would drop in behind `run_tests`.
- Sampling has no provider seed, so runs are not bit-reproducible; the
  committed raw runs are the evidence for the reported numbers.
- HumanEval+ records predate per-call logging, so the cost *decomposition*
  and repair-trajectory diff are reported on LiveCodeBench only.
- LiveCodeBench's discriminating sample is small (9 of 63 tasks vary at all
  for 70B, 13 for 8B); its condition contrasts are descriptive.
- C2–C4 spend an extra call per repair iteration and therefore run at ~1.6x
  the call budget of C0/C1 (see experiment_matrix.md, fairness rule 4).
