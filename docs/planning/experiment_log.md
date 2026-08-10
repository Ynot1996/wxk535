# Experiment Log

Dated record of every run, failure, and decision. Began as a pilot log
(2026-07-09) and continued through the main experiments; earlier sections
retain their original pilot framing.

## 2026-07-09 — smoke + pilot round 1 (llama-3.3-70b-versatile @ Groq, T=0.6, single seed, offset 125)
Purpose: pipeline verification. Numbers are NOT evidential.

### Runs
- smoke_c1 (n=3, offset 0): 3/3 initial pass — generation path verified
- smoke_c3, smoke_c4 (n=5, offset 125): repair loop exercised;
  schema compliance 9/9 diagnoses — manipulation valid
- pilot_c0 0.7, pilot_c1 0.8, pilot_c2 0.8 (n=10, complete)
- pilot_c3 partial (7/10), pilot_c4 aborted — Groq TPD 100k exhausted (429);
  rerun scheduled next day

### Findings
1. Groq free tier: 100k tokens/day. Full pilot ≈ 150k. Main experiments
   extrapolate to ~10M tokens → free tiers insufficient; small paid budget
   (~£10–20, Groq Dev Tier) to be planned in hardening week.
2. Checkpoint/resume and explicit 429 backoff upgraded from nice-to-have
   to REQUIRED (this crash would have cost 3 tasks, not 10, with resume).
3. EvalPlus download failing locally (URLError) — resolve before
   report-grade runs.

### Qualitative observations (single instances, hypotheses only)
1. Diagnosis fixation (c3/127): self-RCA repeats the same hypothesis 3×
2. Oracle disputation (c4/127): independent Analyzer claims the test is
   wrong (with an arithmetic slip); enabled by oracle leakage — recheck
   after the leakage fix
3. Hypothesis refinement (c4/125): independent RCA changes hypothesis
   each iteration; third lands, repair succeeds

## 2026-07-10 — accidental rerun of C0–C2 (command paste error)
- Wrong loop pasted from shell history (5 conditions instead of 2);
  TPD exhausted again; C3/C4 still incomplete.
- Silver lining: C0–C2 now have two single-seed runs at identical config.
  Observed swing: c0 0.7→0.8, c2 0.8→0.7; per-task flips (c2/130, c2/132
  error class changed). Live demonstration of single-seed noise —
  motivates the 3-seed protocol in research_questions.md.
- Third incident arguing for checkpoint/resume + explicit 429 backoff.
- Runner opens results files in "w" (truncate) mode — resume implementation
  must switch to read-existing + skip-completed + append ("a"); never truncate.

## 2026-07-11 — pilot complete (C0–C4 × 10 tasks, offset 125)
- pass: c0 8/10, c1 8/10, c2 7/10, c3 7/10, c4 8/10 — pipeline checks only, NOT evidential
- repair events 4–5 per condition (~45% initial-failure rate): difficulty
  window confirmed; extrapolates to ~60–80 repair events/condition at full scale
- schema compliance: c3 11/11, c4 9/9 (c2 free-form, schema N/A by design)
  — manipulation valid; analysis code must scope this metric per condition
- cost structure: c0/c1 ~1.1–1.3k, c4 ~2.2k, c2/c3 ~3.2–3.4k tokens/task
  (self-diagnosis carries full history; C4's analyzer is artifact-only) —
  first empirical input to RQ2 cost axis; main-run budget ~5.4M tokens ≈ $4–5
- single-seed noise re-confirmed (task 125 repaired in one run, not another)

## 2026-07-12 — oracle-leakage fix verified (resmoke c1/c3/c4, n=5, offset 125)
- Prediction CONFIRMED: c4 "oracle disputation" disappeared post-fix —
  all three 127 diagnoses now hypothesise code defects; none question the
  tests. Supports: disputation was an artefact of oracle leakage.
- BUG found by resmoke: feedback_source=binary on ALL failures — visible
  example extraction not firing on tasks 125–129. Diagnosis in progress;
  MUST fix before main runs (C1's manipulation depends on example-level
  feedback). Lesson: smoke checks must verify both "nothing leaks" AND
  "the intended signal is present".

## 2026-07-13 — visible-channel fix verified in production (resmoke2 c1/c3/c4, n=5, offset 125)
- Root cause of the resmoke bug: extractor only recognised doctest ">>>"
  notation; HumanEval docstrings use a notation zoo (doctest / ">>> f(x) ==
  result" / arrow forms "➞, ==>, =>"). Extractor rewritten to cover all
  four; harness generation switched to repr-injection (escaping bugs
  structurally eliminated). Regression test added for tasks 125–128.
- Benchmark-wide coverage: 123/164 tasks (75%) yield example-level
  feedback; remaining 41 fall back to the binary message. This ratio is a
  measurement-instrument property → goes into the Methodology description.
- resmoke2 confirms the channel in production: 127 failures all
  source=visible with Expected/Got reports; zero hidden-test content.
- New insight from 125: model passes all printed examples yet fails hidden
  edge cases → feedback is honestly uninformative. This is the TRUE repair
  difficulty under a leak-free setup; repair rates will be lower than
  leakage-era literature numbers — a feature, not a bug (Discussion
  material).
- c3/c4 resmoke2 pass 0.6 (vs 0.8 earlier): n=5 single-seed noise; no
  conclusions drawn.

## 2026-07-14 — hardening: feedback_source split; EvalPlus + billing next
- DONE: feedback_source "binary" split into binary_no_examples (task has no
  extractable examples) vs binary_examples_pass (examples pass, hidden
  suite fails) — the two are different information conditions and must be
  distinguishable in analysis. 13/13 tests passing.
- IN PROGRESS: Groq Developer Plan upgrade (removes TPD cap; pay-as-you-go,
  projected total spend $4–5 for main runs); EvalPlus download diagnosis —
  two-stage rescoring (feedback pipeline untouched; final_code re-scored
  against HumanEval+ suites) to be built once data access works.
- Remaining before main runs: rescore script, prompt freeze.

## 2026-07-26 — resumed after break; HumanEval+ rescoring implemented
- Official evalplus.evaluate unusable on this platform: it calls
  resource.setrlimit(RLIMIT_AS), unsupported on macOS, and its CLI requires
  all 164 tasks to be present. Replaced with an own differential-testing
  rescorer using the official EvalPlus data (base_input / plus_input / atol /
  canonical_solution) executed in the existing sandbox.
- Deviation recorded as a threat to validity. Mitigation scheduled: cross-
  validate against the official tool inside a Linux Docker container (which
  also discharges the Docker-sandbox commitment) before writing the results
  chapter.
- Bug found and fixed during verification: strict JSON comparison rejected
  numerically equal int/float outputs (HumanEval/130 returns floats from the
  canonical solution). Comparison is now numeric-tolerant; a standing
  pipeline-vs-base disagreement counter was added as a consistency check.
- Pilot rescoring, all five conditions (n=10, offset 125), disagreements = 0:
    c0 base 0.8 / plus 0.6
    c1 base 0.8 / plus 0.6
    c2 base 0.7 / plus 0.5
    c3 base 0.7 / plus 0.5
    c4 base 0.8 / plus 0.6
  Uniform 0.2 gap: ~20% of "passes" under the original HumanEval tests do not
  survive the hardened suites. Report-grade numbers must therefore be plus-scored.
- Scope decision: HumanEval+ is the primary benchmark (164 x 5 conditions x
  3 seeds); LiveCodeBench retained for RQ3 task-realism (its explicit
  public/private test split maps directly onto the visible/hidden channel);
  model-capability factor via llama-3.1-8b-instant; SWE-bench moved to Future
  Work on cost-benefit grounds. To be raised at the next supervisor meeting.
- Prompts frozen 2026-07-26.

## 2026-07-27 — main experiment complete + HumanEval+ rescoring
- 164 tasks x 5 conditions x 3 repetitions = 2460 task-runs; all files complete.
- Terminology: s1/s2/s3 are three INDEPENDENT REPETITIONS at T=0.6, not seeded
  replications (the provider API is not given a seed).
- Scoring is two-stage: the EvalPlus distribution ships the original HumanEval
  check() in its `test` field (used for the in-loop verdict and the hidden
  channel); HumanEval+ hardened scoring is applied post-hoc by scripts/rescore.py.

| condition | base mean | plus mean |
|---|---|---|
| c0 best-of-k     | 0.9065 | 0.8252 |
| c1 raw feedback  | 0.9492 | 0.8639 |
| c2 free-form     | 0.9492 | 0.8659 |
| c3 self-RCA      | 0.9553 | 0.8720 |
| c4 independent   | 0.9451 | 0.8537 |

- Within-condition spread across repetitions ~0.01. C0 is below every repair
  condition in every repetition (base gap ~0.04, plus gap ~0.03-0.05). Gaps
  AMONG c1-c4 (0.01-0.02) are within repetition noise; paired tests required.
- Base->plus drop is uniform (~0.08-0.09) across all conditions, so the
  hardened tests do not differentially penalise resampling.
- Data-quality issues identified during consistency checking (NOT pre-specified):
  * HumanEval/32 (find_zero): reference check accepts ANY valid root; the
    output-equality rescorer rejects alternative-but-correct roots. Pipeline
    verdict is authoritative; rescorer wrong by construction.
  * HumanEval/38 (decode_cyclic): reference check uses unseeded randomness,
    so its verdict is unstable across repetitions.
  Both excluded from rescored analysis; 2/164 = 1.2%, reported in the
  data-quality table.
- Next: analysis script (repair-rate contrasts, McNemar, bootstrap CIs,
  error-class stratification, pass@budget curves); weaker-model run
  (llama-3.1-8b-instant) to enlarge the repair-episode sample and serve RQ3.

## 2026-07-28 — HEADLINE FINDINGS (main experiment, both models, complete)

Scale: 164 tasks x 5 conditions x 3 repetitions x 2 models = 4920 task-runs.
Excluded: HumanEval/32, HumanEval/38 (data-quality, see 2026-07-27).

### F1 — All gain is concentrated at the first rung of the ladder (70B)
c1-c0 = +4.5pp (p=0.0003, 95% CI [0.014, 0.078]); every subsequent rung is
null: c2-c1 -0.4pp (p=0.84), c3-c2 +0.6pp (p=0.65), c4-c3 -1.0pp (p=0.38).
Execution feedback pays; adding a diagnosis turn, structuring it, or
delegating it to an independent agent does not.

### F2 — Under cost matching the diagnosis step is a regression, not a wash
C0 needs ~2696 tokens/task to reach its final rate (0.9115). C1 reaches that
rate at 1498 tokens (~55% of C0's cost). C3/C4 need 2397 and C2 needs 2696 —
i.e. adding diagnosis costs ~60% more tokens to return to where C1 already is.
Efficiency order: C1 >> C3 ~ C4 > C2 > C0.

### F3 — The relationship reverses for the weaker model (8B)
c3-c0 = -4.7pp (p=0.011), c4-c0 = -3.7pp (p=0.036), c3-c2 = -4.1pp (p=0.029).
On the cost axis the domination is total: NO repair condition reaches C0's
final rate at ANY budget. Structured RCA is actively harmful when the model
cannot produce reliable diagnoses.

### F4 — Interaction: model capability x feedback strategy
The value of a diagnosis step is conditional on the diagnoser's competence.
Mechanism candidate (from pilot observations): diagnosis fixation — an
incorrect diagnosis anchors subsequent repair attempts, whereas resampling
discards the failed hypothesis entirely. To be evidenced qualitatively from
the 8B diagnosis texts.
[SUPERSEDED 2026-07-29: fixation was tested and rejected; see that entry.]

### Answer to the title question
On function-level tasks, measured in tokens, RCA never pays off. What pays is
execution feedback itself, and only when the model is capable of exploiting it.

### Methodological note for the report
pass@budget curves are computed post-hoc from realised per-task expenditure;
they characterise anytime behaviour, NOT budget-constrained re-execution.

## 2026-07-29 — mechanism analysis: fixation NOT supported; error-class stratification

### Fixation hypothesis REJECTED as the explanation for F3
Fixation rates near zero across all conditions (max 0.051, 70B/c4). P1
(weaker model more fixated) is contradicted: 8B/c3 mean similarity 0.422 <
70B/c3 0.464. The F4 mechanism claim must be revised.
Measurement caveats: (a) c2 similarity (0.08) is NOT comparable to c3/c4
because free-form diagnoses have no ROOT_CAUSE field and the whole text is
compared; (b) the 0.80 threshold is too strict to be informative.
Weak signal consistent with design: on the continuous measure self-diagnosis
repeats itself more than isolated diagnosis (70B 0.464 vs 0.380; 8B 0.422 vs
0.394) — the isolated analyser structurally cannot see its own prior output.
Report as a directional observation, not as the mechanism.

### Error-class stratification: the effect is concentrated in logic errors
assertion_failure dominates (70B 315/356 episodes; 8B 696/787).
70B repair rate on assertion_failure: c0 0.40 -> c1 0.66 -> c3 0.72.
8B on the same class: c0 0.40 -> c1 0.36 -> c3 0.28 (reversal).
Exception classes are repaired at high rates regardless of condition
(70B 0.77-0.89), i.e. they need no semantic diagnosis.
=> The feedback-strategy effect lives in errors that require understanding
   intent, which is exactly where diagnosis quality should matter.

### New mechanism hypothesis (pre-specified metric, not yet computed)
Misdiagnosis, not fixation: RCA's value is conditional on diagnosis accuracy.
Testable with existing logs via the pre-registered "diagnosis accuracy"
metric (model-asserted ERROR_CLASS vs executor taxonomy):
  H1 8B diagnosis accuracy << 70B
  H2 within a model, repair rate is higher when the diagnosis agrees with the
     executor's classification than when it disagrees

## 2026-07-30 — mechanism located by elimination: diagnosis-execution gap

### H1 (low 8B diagnosis accuracy) — REJECTED
Diagnosis accuracy is high for BOTH models: 70B 0.929, 8B 0.878 (n=1083).
The 5pp gap cannot explain the -4.7pp reversal in F3. 8B CAN diagnose.

### H2 (repair follows diagnosis correctness) — REJECTED
Repair rate is essentially identical whether the first diagnosis agreed with
the executor or not (70B/c3 0.719 vs 0.714; 8B/c4 0.324 vs 0.250, unstable
direction). Diagnostic correctness does not drive repair success.
(Script caveat: the H2 groups are unpaired; the printed p-value is invalid and
must be ignored — report rate differences only. Fix the test in the script.)

### Surviving mechanism: the diagnosis-execution gap
Three candidate mechanisms have now been tested and two rejected (fixation
07-29, misdiagnosis 07-30). The remaining explanation, consistent with all
data: 8B can correctly IDENTIFY the fault (diagnosis is an easy classification
task) but cannot ACT on it (repair is a harder generation task). The RCA step
therefore spends tokens and context without converting "knowing the fault"
into "fixing it", so cost-matched resampling (C0) wins. Confusion matrix
supports this: 8B correctly labels 693 assertion_failures yet repairs few of
them. This is the F4 mechanism — arrived at by elimination, the strongest form
available here.

## 2026-07-31 — LiveCodeBench loader built and validated (RQ3 substrate)

Reversed a prior stop-loss decision: LCB is back in scope, not Future Work.
Built `src/repairlab/benchmarks/livecodebench.py` behind the same task-dict
interface as `data.load_problems` (task_id / prompt / entry_point / test /
source). No changes to `executor.py` were needed: LCB's public/private test
split maps directly onto the existing visible/hidden feedback channel —
public tests are embedded as real doctest `>>> ` examples inside `prompt`
(existing `run_visible()` extraction consumes them unmodified), private
tests are compiled into a `check(candidate)` function inside `test`
(existing `HIDDEN_HARNESS` / `run_tests()` consumes it unmodified). Scope:
call-based problems only (rows with non-empty `starter_code`); stdin-style
problems are dropped so pass/fail semantics stay uniform with the rest of
the ladder (fairness-checklist requirement — conditions must differ only in
the feedback step, never in what "passing" means per task).

Validation:
- `lcb_probe.py` re-run against a live download (`test6.jsonl`, 175 rows,
  63 call-based) confirmed the schema: question_content, metadata,
  public_test_cases (plain JSON), private_test_cases (base64+zlib+pickle),
  contest_date range 2025-01-04 to 2025-04-06 (post-training-cutoff for the
  candidate models — relevant to the contamination argument in Methodology).
- Bug found via that live probe and fixed: `metadata` ships as a JSON
  *string* (e.g. '{"func_name": "zigzagTraversal"}'), not a dict as the
  original probe printout implied. `_entry_point()` now `json.loads()`s it
  when it's a string, falls back to dict access, and falls back further to
  a regex over `starter_code` (`def name(self, ...)`) when metadata is
  empty or unparseable.
- `tests/test_livecodebench.py`: 6 offline tests (synthetic fixture, no
  network) — entry-point/prompt shape, hidden-channel scoring of a correct
  vs. a buggy candidate, visible-channel doctest extraction, stdin-row
  filtering, and the two metadata-shape regressions above. All pass.
- End-to-end against the live dataset: `load_problems(n=63)` returns
  exactly 63 tasks, matching the probe's call-based count — confirms the
  parser drops no valid call-based row and admits no stdin row.

Not yet done: no repair runs against LCB tasks yet (this is loader +
scoring substrate only); no manual spot-check of a task's synthesized
prompt/test by eye. Numbers from this loader are not evidential until a
smoke test (n=3, one condition) is run through `runner.py`.

## 2026-07-31 (cont.) — real-model LCB smoke test (c1, n=3): pipeline confirmed working

`runner.py` given a `--benchmark {humaneval,livecodebench}` flag (default
humaneval; both loaders share the task-dict interface, so CONDITIONS code
is untouched). Ran:
    PYTHONPATH=src python -m repairlab.runner --condition c1 --n 3 \
      --benchmark livecodebench --max-iterations 3 --temperature 0.6 \
      --run-name lcb_smoke_c1
against the real provider (llama-3.3-70b-versatile, T=0.6). Result: 0/3
passed (lcb/3674 timeout, lcb/3677 and lcb/3687 assertion_failure).

pass_rate = 0.0 is NOT evidential (n=3, single condition, hardest available
condition ladder rung with no diagnosis step) but is not evidence of a
harness bug either — spot-checked both directions:
- `check(candidate)` for lcb/3674 (countNonDecreasingSubarrays) calls
  candidate with a genuine large-scale private test case (long randomised
  int array); args/expected parsing via `_literal` looks correct.
- final_code for lcb/3674 is a real O(n^3) brute force (nested loop +
  per-step subarray slicing) — timing out against that large private case
  is the CORRECT executor verdict, not a false negative from our harness.

Conclusion: the full pipeline (HF download -> parse -> embed public tests
as doctest examples in prompt -> compile private tests into check() ->
real LLM call -> execute -> classify) works end to end with no exceptions
and produces judgments that match manual inspection. LCB is confirmed
usable substrate, not just "loads without crashing."

Not yet decided: pilot task count/offset for LCB, whether to run both
models (70B/8B) or 70B-only given time budget to 9/1, and whether all five
conditions or a reduced subset (e.g. c0/c1/c4 only) given LCB's cost per
task is higher than HumanEval+ (longer prompts, larger private tests).
To be decided before the next LCB run, not implicitly by just running one.

## 2026-07-31 (cont. 2) — LCB paused; methodology correction on initial-generation independence

Raised externally (GPT collaborator) and verified: Groq's chat completions
API DOES support an optional `seed` parameter (best-effort, not guaranteed —
confirmed against https://console.groq.com/docs/api-reference#chat-create).
The completed HumanEval+ main experiment never supplied one, so C0–C4's
first generation per task are independent draws, not a shared starting
failure. `docs/research_questions.md` previously claimed the opposite
("initial generation is identical across conditions... isolates repair
ability from generation ability") — that claim was false and has been
retracted in place (not silently edited) with the reasoning preserved.

Decision (rejected two alternatives first):
1. Rejected: retrofitting matched-seed generation into the completed main
   experiment. The 4920 task-runs are frozen and already analysed (F1-F4);
   this would mean discarding completed, already-analysed work for no
   proportionate benefit.
2. Rejected: reclassifying LiveCodeBench as the primary experiment. LCB has
   3 smoke-tested tasks under 1 condition; HumanEval+ has a complete,
   analysed 5-condition x 3-repetition x 164-task dataset. Scope was frozen
   2026-07-26 with HumanEval+ primary / LCB as RQ3 supplementary evidence;
   nothing found today changes that calculus, and reclassifying now would
   still mean discarding a complete, already-analysed study in favour of
   one that does not yet exist.
3. Adopted: reframe the methodology instead of the data. `research_questions.md`
   RQ1 now states explicitly that each condition is evaluated as a complete
   pipeline (generation + repair) under a shared generation *procedure*, not
   a shared initial candidate. Final solve rate (the primary outcome) is
   unaffected by this — it was always a task-level paired comparison across
   whole pipelines. Repair rate is reclassified from "isolates repair
   ability" to a secondary, descriptive, within-condition metric. NO
   report-grade numbers change; only their interpretation is corrected.
   A limitation statement was added recommending deterministic seeding or
   shared initial candidates as future work, explicitly scoped to a
   separate future study, never a replacement of the completed dataset.

LCB pilot execution is paused pending this write-up; to be resumed with the
open pilot-scope decisions above (task count, model(s), condition subset)
once the corrected RQ1/Methodology text is stable.

## 2026-07-31 (cont. 3) — research_questions.md fully rewritten (methodology fix finalised)

Replaced the whole file (not just RQ1) with a version co-drafted with the
GPT collaborator, reviewed and checked against `experiment_matrix.md` and
existing F1-F4 findings for contradictions — none found. Substantive
content is the same correction as the previous entry (initial-generation
independence; final solve rate primary, repair rate secondary/descriptive)
but now includes ready-to-reuse Methodology/Limitations prose: Benchmark
Scoring and Outcome Construction, Repetitions and Unit of Analysis,
Fairness and Experimental Controls, Logging Requirements, Pre-specified
Exclusions, Interpretation Boundaries, Threats to Validity, Reporting
Principles. RQ2's decision rule was clarified (not changed): C1 is the
baseline for assessing diagnosis's incremental value, C0 the baseline for
resampling-vs-repair — this makes explicit the logic F2 was already using,
no numbers affected. No conflicts found with the frozen condition ladder or
completed analysis. This is now the authoritative RQ/metrics document;
next actions are to resume the LCB pilot-scope decisions (task count,
model(s), condition subset) and/or begin Methodology chapter drafting,
which can lift prose directly from this document.

## 2026-07-31 (cont. 4) — LCB scope finalized: full experimental parity adopted

Decision: Although an initial lightweight pilot (n=20, 70B only, 4
conditions, single repetition) was considered to minimize compute and
turnaround time, we determined that a reduced scope would lack the
statistical power required for paired McNemar and bootstrap comparisons
against the main HumanEval+ dataset.

To ensure methodological rigor and support a genuine RQ3 model x benchmark
interaction analysis, we adopt a **full-parity experimental design** for
LiveCodeBench:

- **All 5 conditions (c0–c4):** Preserves the complete intervention ladder,
  ensuring direct comparability with F1–F4 findings.
- **Both models (70B & 8B):** Enables full evaluation of the
  benchmark-model interaction (llama-3.3-70b-versatile and
  llama-3.1-8b-instant).
- **All 63 call-based tasks:** Maximizes sample size across all valid
  target problems.
- **3 independent repetitions:** Matches the main experiment's
  repeated-measures structure, allowing our existing statistical pipeline
  to apply directly without reduced-power caveats.

Implementation: `scripts/lcb_main_run.sh` added (mirrors `main_run.sh`'s
seed/condition loop and model-selection argument exactly, targeting
`--benchmark livecodebench --n 63`). Total: 63 x 5 x 2 x 3 = 1,890
task-runs. Neither script touches `main_run.sh` or the completed
HumanEval+ data.
## 2026-08-02 — LCB harness defects: the 70B run is quarantined, instrument rebuilt

The completed LCB 70B run (945 task-runs, `lcb_main_*`, 2026-07-31) is
**quarantined and excluded from all analysis**. Two independent defects in
the LCB hidden channel were confirmed to determine outcomes that the
condition ladder is supposed to measure. HumanEval+ is unaffected: both
defects live in `benchmarks/livecodebench.py`, and the main experiment's
4,920 task-runs use `data.py` with the EvalPlus suites.

**Defect 1 — data-dependent codegen (false `syntax_error`).**
`_build_check()` interpolated `repr(args)` / `repr(expected)` into a nested
f-string used as the assert message. Any expected value whose repr contained
a brace or a quote produced a `check()` that failed to compile, so the task
was scored `syntax_error` for every candidate in every condition. This is
not merely a false negative: because the outcome is fixed by the harness, it
is *identical across repetitions*, and so manufactures the run-to-run
agreement that would otherwise be read as low sampling variance. 7 of 10
adversarial value shapes reproduce it offline.

**Defect 2 — whole-suite time budget (`timeout` measures the instrument).**
`executor.TIMEOUT_S = 15` was charged to the entire private suite. LCB
suites are one to two orders of magnitude larger than HumanEval's, so a task
could exhaust the budget through case count rather than through any property
of the candidate. In the quarantined data 73% of `timeout` attempts had
passed every visible example — the signature of that confound rather than of
a wrong candidate.

**Evidence (`scripts/lcb_harness_audit.py`, offline, part A).** 27 of 63
tasks (42.9%) returned an identical terminal error in all 15 condition x
repetition cells: 16 always `syntax_error`, 6 always `timeout`, 5 always
`assertion_failure`. Attempt-level error mix was 30.7% timeout / 29.1%
syntax_error. A ceiling of 57.1% of tasks was therefore free to vary, and
the between-condition differences (pass rates 0.175-0.222) were being read
off a sample where over two fifths of the units were constants.

**Decisions.**

1. *Scoring programs are data-independent.* The rebuilt `check()` is
   data-driven: cases are a runtime value iterated by a fixed loop, and the
   entire payload is carried inside a single `repr()`-produced string
   literal, which is escaping-safe for any content. Compilability no longer
   depends on the test data. `ast.literal_eval` is preferred for
   debuggability with a base64+pickle fallback for values it cannot
   round-trip; both are validated at build time.

2. *A task enters the study only if its scoring program is known to compile.*
   `_to_task()` compiles the emitted harness and drops the task otherwise.
   Rationale: a harness-side compile failure is indistinguishable post hoc
   from a candidate `syntax_error`, so it must be excluded at construction
   time rather than corrected during analysis. Dropping shrinks n, which is
   recorded and reportable; the alternative injects deterministic false
   negatives into every condition.

3. *Candidates are judged per test case, not per suite.* Budget moved into
   the LCB `check()` (`PER_CASE_TIMEOUT_S = 6.0`, matching LCB's own
   per-test convention), enforced with SIGALRM and failing fast on the first
   breach. `timeout` again means "this candidate is too slow on this input",
   which for competitive programming is a legitimate verdict that must be
   preserved rather than engineered away. `executor.TIMEOUT_S` is retained
   only as a whole-program backstop and is raised to 120s for LCB runs via
   `REPAIRLAB_TIMEOUT_S` in `scripts/lcb_main_run.sh`; the HumanEval+
   default stays at 15s so every completed run remains comparable.
   Fail-fast means a slow candidate now costs one 6s budget rather than 15s,
   so wall time should fall despite the looser backstop.

4. *Exclusions are decided on rebuilt data, not on quarantined flags.* The
   16 always-`syntax_error` tasks are expected to become scorable and are
   not pre-excluded. The exclusion set is instead defined operationally: a
   task is dropped if a no-op candidate cannot pass it (`--dataset`, part B
   of the audit), which is checkable without reference to any model output.
   Final n and the exclusion list are reported.

5. *New run-name namespace.* The runner resumes by run-name, so `lcb_v2_*`
   replaces `lcb_main_*`. The quarantined files remain on disk as the record
   the audit is computed from and are never merged into analysis.

**Consequence for RQ3.** Even after the rebuild, n=63 paired tasks at a base
rate near 0.2 cannot support a powered test of a few-point difference
between conditions. LCB is therefore pre-declared as a *descriptive external
-validity probe*: point estimates with bootstrap CIs, no hypothesis test,
and an explicit statement that the CI width does not exclude effects of the
size seen on HumanEval+. Reporting an underpowered null as evidence of
absence is precisely the inferential error this dissertation criticises in
the self-correction literature (Huang et al. 2024; Kamoi et al. 2024), and
the constraint is stated in advance rather than discovered in the viva.

**Validation.** `tests/test_livecodebench.py` extended from 6 to 16 offline
tests: adversarial expected-value shapes (dict, nested dict, braces in
strings, single and double quotes, backslash/newline, mixed containers,
tuples, empty string) for both compilability and value-exact round trip;
pickle fallback for non-literal values; end-to-end scoring of a
brace-and-quote task through `executor.run_tests`; the drop invariant;
per-case timeout classification, fail-fast cost, and non-interference with
the pass path. All pass.

**Next.** Run `PYTHONPATH=src python3 scripts/lcb_harness_audit.py --dataset`
to fix the exclusion list and final n, then a c1 n=3 smoke test, then
`./scripts/lcb_main_run.sh 70b`. Task-level parallelism in the runner is the
outstanding throughput item and is safe by construction (tasks are
independent; the executor is deterministic), but is deliberately not bundled
with this correctness fix.

### 2026-08-02 (addendum) — rebuild verified; n=63 retained, no exclusions

Audit part B against the live dataset, post-fix: **63/63 call-based tasks are
retained, 0 dropped by the compile invariant.** The 16 tasks that returned
`syntax_error` in all 15 cells of the quarantined run are scorable again, so
the defect was wholly in the emitted scoring program and cost no real tasks.
No task times out for a no-op candidate, so the exclusion set is empty and
n=63 stands. Private suites are 31-40 cases (median 40) — the earlier
"multi-megabyte suite" conjecture was wrong: per-case *inputs* are large, the
case *counts* are not.

Decision: part C (oracle pass-through) added, because part B is too weak to
license a report-grade run. A no-op candidate fails on case 1 and therefore
says nothing about cases 2..n, nor about whether a correct solution's full
traversal fits the time budget. LCB code_generation_lite ships no reference
solutions, so the standard check ("the known-correct answer must score as
passing") has no ground truth; part C substitutes an oracle candidate that
returns each case's expected value in order. It traverses the whole suite and
must pass on every task. This is falsifiable in the right direction: it is
verified against a deliberately corrupted harness (negative control) so that
a probe which cannot fail is not mistaken for evidence. It catches wrong
comparison semantics, cases lost or reordered in decoding, and suites too
slow to complete; it cannot catch an incorrect expected value upstream in
LCB itself, which remains a stated limitation.

Encoding performance: `LITERAL_MAX_BYTES` routes large payloads to pickle
rather than `ast.literal_eval`. This is an encoding boundary only — both
branches are value-exact and validated at build time — but it removes a
per-load decode cost that would otherwise be paid on every attempt of every
condition of every repetition. Observed no-op scoring cost before the guard
peaked at 5.95s, none of which was test execution.

### 2026-08-02 (addendum 2) — instrument validated; defect 2 restated precisely

Audit part C: **oracle pass-through 63/63**, full-suite traversal median
0.04s, max 0.31s. Every task is passable and a correct solution's traversal
is far inside any plausible budget. `pytest tests/ -q`: 29 passed, so the
frozen ladder invariants (history-visibility, C4 isolation) survive the
executor change. Final n = 63, no exclusions.

Correction to the defect-2 description above. Because harness overhead is
negligible (0.04s to decode and traverse a 40-case suite), `timeout` was not
caused by instrument *overhead*. The defect was budget *allocation*: one 15s
whole-program budget shared across ~40 cases is an effective per-case
allowance of ~0.375s, against LCB's own ~6s per-test convention. A candidate
was therefore judged under a limit roughly 16x tighter than the benchmark
intends, and tighter in proportion to the task's case count rather than to
anything about the candidate. The per-case budget restores the intended
comparison. The prediction this makes is testable and should be checked at
the smoke stage rather than assumed: a substantial share of the quarantined
run's `timeout` attempts — particularly the 73% that had passed every visible
example — should reappear as `pass` or as genuine `assertion_failure`. If the
timeout share does not fall materially, the diagnosis was wrong and the cause
must be re-sought before committing to a full run.

Residual (not blocking): task construction costs 42.9s per runner invocation
(median 0.030s/task, max 4.797s), paid 15 times across a full run. Caching
the built task set is an obvious optimisation but is deliberately deferred so
that this correctness fix is not entangled with a performance change.

## 2026-08-02 (cont.) — logging contract tightened to the supervisor's requirement

Supervisor instruction (Dr. Chen Tao, email 2026-08-02): record the raw data
such that any mean or standard deviation can be computed from it, and such
that statistical tests can be run later. Audit of the current schema against
that requirement found three gaps, all write-time — a field not written at run
time cannot be recovered by any later analysis, only by re-running.

1. **Repetition index was not a field.** It existed only in the file name
   (`main_s2_c3`). `analyse.py` parses it, but any other consumer that
   concatenates the JSONL files loses it, and the between-repetition
   mean/std the supervisor asked for is exactly the quantity that grouping
   key supports. `rep` and `run_name` are now written into every record;
   `--rep` overrides the inference for run names not following the
   convention, and `parse_rep` returns None rather than guessing, so an
   unidentifiable repetition fails loudly instead of merging into another.

2. **Cost was aggregated to the task, so the intervention could not be
   priced.** C3 and C4 buy a diagnosis step that C1 does not. A single token
   total per task cannot say how much of the difference that step accounts
   for, which is precisely what a cost-matched comparison (Olausson et al.,
   2024) must be able to state. `llm_calls` now logs every model call with
   `role` (coder | diagnoser), `step` (generate | sample | repair |
   diagnose), tokens and latency. The change is a label on an existing call:
   no prompt, call count, or control-flow change, so the frozen ladder and
   the "conditions differ only in the feedback step" invariant are untouched.

3. **Per-attempt code was discarded at write time,** which silently
   falsified state.py's own reproducibility claim that diffs are derivable
   from consecutive attempts. Only `final_code` survived, so what a diagnosis
   actually changed was unrecoverable. Attempts are now written in full.

`executor.TIMEOUT_S` is also recorded per run, since it is now benchmark-
dependent and a scoring parameter that varies between runs must be in the
record rather than in a script.

**Existing HumanEval+ data: no re-run.** The same three gaps apply to the
completed 4,920 task-runs, but the consequences differ. Gap 1 is fully
recoverable — the file-name to (model, rep, condition) mapping is
deterministic and lossless, and `analyse.py` already relies on it, so
between-repetition means and standard deviations are computable today. Gaps 2
and 3 are unrecoverable but affect only secondary analyses: the primary
outcome (final solve rate, McNemar, bootstrap) needs task_id, condition,
model, rep and passed, all of which are present, and condition-level cost
comparison works from task-level totals. Call *counts* are also exactly
reconstructible from the ladder structure (C1: 1 + iterations; C2-C4: 1 +
2 x iterations). Re-running 4,920 task-runs to recover a cost decomposition
and a trajectory diff was judged a poor trade with four weeks remaining.
Decision: the decomposition and diff analyses are reported on LiveCodeBench
only, and the granularity limitation is disclosed in Methodology rather than
worked around.

**Deliverables.** `scripts/export_raw.py` writes three long-format tables
(`analysis/raw/{task_runs,attempts,llm_calls}.csv`), one row per observation
and no aggregation, so every statistic in the report is computed downstream
from them. `tests/test_logging_contract.py` (8 tests, MockLLM, offline)
asserts the contract: required keys present, repetition index a field,
attempts raw and code retained, per-call log carrying role and step, C4's
diagnoser cost non-zero and C1's exactly zero, per-call sums reconciling with
the task-level totals, and call counts matching the ladder structure. A
schema nobody checks is a schema that drifts, and drift discovered after a
multi-hour run costs the run.

Two data-integrity defects surfaced while building the export and are worth
recording because both would have produced plausible-looking wrong tables
rather than errors:

- The `benchmark` field postdates the main experiment, so it is null for all
  4,920 HumanEval+ records. Any groupby on it silently drops the primary
  results. The exporter normalises it from `benchmark_source`.
- HumanEval+ (plus) scores live in `rescore/`, not in the run JSONL: the
  `passed` written at run time is the BASE suite. The export carries `passed`
  and `passed_plus` as separately named columns rather than one ambiguous
  `passed`, so an analysis cannot be run against the wrong measure without
  saying so. Verified: plus merged for 35 runs; between-repetition SDs are
  0.003-0.034 across conditions and models.

### 2026-08-02 (addendum 3) — rebuilt run confirms the diagnosis; parallelism deferred with a hazard on record

First 45 tasks of `lcb_v2_s1_c0`, against the quarantined `lcb_main_*_c0`
(189 records, 3 reps):

| | quarantined | rebuilt |
|---|---|---|
| `syntax_error` share of attempts | 29.0% | 0.7% (1 of 147) |
| c0 pass rate | 0.175 | 0.267 |
| wall time per task (mean) | 89.9s | 14.7s |

Of the 16 always-`syntax_error` tasks, 11 have been reached and 4 now pass
outright; the rest fail with substantive error classes. The prediction
recorded above — that the timeout and syntax shares should fall materially if
the diagnosis was right — holds, so the correction is confirmed rather than
assumed. Throughput improved ~6x as a side effect of fail-fast per-case
budgeting, contrary to the expectation that a looser backstop would cost time.

Decision: task-level parallelism remains deferred until the 70B run
completes. Recorded hazard for whoever implements it: `build()` in
c2/c3/c4 closes over a single `pending = {"diagnosis": ""}` dict shared by the
whole compiled graph, and `runner.run` builds ONE graph for all tasks. This is
correct under sequential execution (each `take_diagnosis` clears it) but is a
data race under concurrency — one task's diagnosis could be handed to another
task's Coder. It would not raise; it would silently contaminate C2-C4 with
cross-task information, violating the diagnoser-information-set manipulation
that the entire study rests on. Any parallel runner must therefore build a
graph per worker (or make `pending` thread-local) and ship a concurrency
isolation test before use. Introducing a new contamination mechanism
immediately after removing one is not a trade worth making under time
pressure.

## 2026-08-02 (cont. 2) — LCB 70B rebuilt run complete (945 task-runs, lcb_v2_*)

Instrument checks all pass. `syntax_error` fell from 29.0% of attempts to
below 0.5%. Repetitions now vary as sampling noise should: c0 17/16/15,
c1 18/19/17, c2 17/20/19, c3 16/20/17, c4 17/17/19 (SD 0.016-0.033); the
quarantined run's identical repetition counts are gone. `timeout` is 36.0% of
attempts, but under a 6s per-case budget it is now a substantive time-limit
verdict rather than a budget-allocation artefact.

**Results (pass rate, mean +- SD over 3 repetitions, n=63):**
c0 0.254+-0.016, c1 0.286+-0.016, c2 0.296+-0.024, c3 0.280+-0.033,
c4 0.280+-0.018.

Paired task-level bootstrap (resampling tasks, 20,000 draws):

| contrast | difference | 95% CI |
|---|---|---|
| c1 - c0 (feedback vs none) | +3.2pp | [-0.0, +7.4] |
| pooled c2-c4 - c1 (diagnosis vs raw traceback) | +0.0pp | [-2.8, +3.2] |
| pooled c3,c4 - c2 (schema vs free-form) | -1.6pp | [-4.5, +1.1] |

Every interval contains zero. The shape replicates HumanEval+ qualitatively:
feedback may buy a little, and diagnosis on top of feedback buys nothing.

**Effective sample size is 9, not 63.** 54 of 63 tasks return an identical
outcome in all 15 condition x repetition cells (41 always fail, 13 always
pass), so only 9 tasks can discriminate between conditions at all. This is a
floor/ceiling effect of task difficulty, not a harness defect — verified after
the instrument was validated. It is decisive for interpretation: a +-2pp
difference across 63 tasks is one task moving. The pre-declared treatment of
LCB as a descriptive external-validity probe rather than a powered test is
therefore not a retreat from a disappointing result but the correct reading of
the design, and the effective n is reported alongside the nominal one.

NOT reported as a result: pass rates restricted to the 9 varying tasks. That
subset is defined by having seen the outcomes, so any contrast computed on it
is post-hoc selection.

**Substantive finding — feedback-channel observability bounds diagnosis.**
Cross-tabulating the error class a candidate was scored on against the
feedback it received (c1-c4, all attempts):

| scored as | dominant feedback source |
|---|---|
| timeout (n=886) | `binary_examples_pass` 71.1% |
| assertion_failure (n=1023) | `visible` 81.5% |

The dominant failure mode on LCB is excessive running time (36% of attempts),
and in 71% of those cases the model was told only that its code "passes all
examples shown but fails additional tests". It was never informed that the
problem was speed. The diagnosers in C2-C4 are therefore analysing an
artifact that does not contain the cause of failure.

This proposes a mechanism for the null rather than merely reporting it: the
value of root-cause analysis is bounded above by the observability of the
failure mode through the feedback channel. It complements Huang et al. (2024)
— they show a model cannot locate its own errors unaided; this shows that even
with external execution feedback, the channel itself may be blind to the
operative failure mode. Crucially this analysis rests on ~3,000 attempts, not
on the 9 discriminating tasks, so it is the best-powered part of the LCB study.

The mechanism makes a testable prediction: if slowness is made observable, the
repair conditions should improve on time-limited tasks. An exploratory
observability condition is specified (public-example inputs deterministically
scaled, timed on the VISIBLE channel only, so no hidden-suite outcome enters
any prompt and fairness rule 5 holds) but is deliberately NOT scheduled ahead
of the 8B run and the report draft. Writing time is the binding constraint at
four weeks out; the extension is contingent on the draft being complete.

**Next: 8B.** Expected pass rate 10-18%, so it will have even fewer than 9
discriminating tasks and essentially no power for condition contrasts. It is
run anyway because (a) the 2x2 model x benchmark design was fixed in advance
and dropping a cell after seeing the 70B result would be post-hoc, and (b) the
observability analysis depends on the distribution of failure modes and
feedback types, not on pass rate, so a second model replicates the
best-powered claim in the study.

## 2026-08-02 (cont. 3) — LCB 8B complete: the 2x2 replicates and the result is not null

Data integrity first. 8B shows c0 = 10/10/10 and c1 = 8/8/8 passes across the
three repetitions, SD exactly 0.000 — the signature that quarantined the
previous run. Checked before interpreting: the pass SETS differ between
repetitions (6/63 tasks change status in each of c0 and c1) and the generated
programs are byte-distinct in 62-63 of 63 tasks per condition. The equal
totals are a coincidence of counts, not a fixed outcome. Recording this
because the surface pattern is indistinguishable from the defect and will look
alarming to any later reader of the raw numbers.

**Final solve rate, all four cells (mean over 3 repetitions):**

| | c0 | c1 | c2 | c3 | c4 | best |
|---|---|---|---|---|---|---|
| HumanEval+ 70B | 0.825 | 0.864 | 0.866 | 0.872 | 0.854 | c3 |
| HumanEval+ 8B | 0.717 | 0.693 | 0.701 | 0.671 | 0.677 | **c0** |
| LCB 70B | 0.254 | 0.286 | 0.296 | 0.280 | 0.280 | c2 |
| LCB 8B | 0.159 | 0.127 | 0.148 | 0.127 | 0.101 | **c0** |

The capability interaction replicates across both benchmarks: with the strong
model, repair beats cost-matched resampling; with the weak model, resampling
beats every repair strategy and structured independent RCA is the worst of
them. This is a finding, not a null.

LCB 8B, paired task-level bootstrap (20,000 draws, resampling tasks):
c4 - c0 = -5.8pp, 95% CI [-10.6, -1.6] (excludes zero); c1 - c0 = -3.2pp
[-6.9, -0.0]; c3 - c2 = -2.1pp [-4.8, -0.0]. C4 is significantly worse than
best-of-k for the weak model.

**Cost per problem solved (total tokens / pass rate):**

| | c0 | c1 | c2 | c3 | c4 |
|---|---|---|---|---|---|
| LCB 70B | **10,282** | 13,695 | 27,785 | 27,104 | 24,562 |
| LCB 8B | **20,054** | 40,527 | 68,391 | 74,806 | 84,311 |

c0 wins on cost-efficiency in every cell. For 8B, C4 costs 2.7x more per task
and solves 37% fewer problems: 4.2x the tokens per solve. Even where repair
wins on solve rate (70B), C2 costs 2.7x per solve versus C0. Answering the
title question in the terms it was posed — per unit of compute, root-cause
analysis does not pay off in any cell of this design.

**Disclosed asymmetry in the ladder.** Mean LLM calls per task: c0 3.33,
c1 3.28, c2-c4 5.4-6.4. C0 and C1 are call-matched by construction, but the
diagnosis conditions spend an extra call per repair iteration and therefore
run at ~1.6x the call budget. This must be stated prominently, and it
strengthens rather than weakens the conclusion: the diagnosis conditions fail
to win despite a 60% larger compute budget. Reporting a diagnosis advantage
without matching cost is the specific error Olausson et al. (2024) identify;
here there is no advantage to report even unmatched. Diagnoser calls account
for 36-42% of tokens in C2-C4, so diagnosis is close to half the spend, not a
cheap addition.

**Two distinct ceilings, one per model.** 8B: timeout is only 12.9% of
attempts and assertion_failure 67.8%, with 94.9% of those failures receiving
concrete `visible` feedback (expression / expected / got). The failure mode is
fully observable and diagnosis still degrades performance — the binding
constraint is the model's diagnostic competence, consistent with Huang et al.
(2024). 70B on LCB: timeout is 36.0% of attempts and 71.1% of those receive
only the binary "passes all examples, fails additional tests" message — the
failure mode is invisible to the channel, so the diagnoser is analysing an
artifact that does not contain the cause. Different mechanisms, each with its
own evidence, and neither inferred from the other.

Reminder for the write-up: LCB's effective n is 9 (70B) and 13 (8B)
discriminating tasks out of 63; the condition contrasts remain descriptive.
The cost-per-solve and error-class/feedback-source analyses rest on thousands
of attempts and are the well-powered claims.

## 2026-08-02 (cont. 4) — full-repository audit before the writing phase

Data collection is closed. Audit of the whole substrate before analysis and
writing begin; four defects found, all in the ANALYSIS path rather than the
experiment, so no run is affected and nothing needs re-running.

1. **Figures and tables were computed over different denominators.** The
   pre-specified exclusions (HumanEval/32, /38) lived as a private constant in
   `scripts/analyse.py`, and `export_raw.py` / `plot_results.py` knew nothing
   about them: 164 tasks in the figures, 162 in the tables. The gap was
   0.4-0.7pp and in the same direction for every condition, which is precisely
   what makes it dangerous — nothing would have looked wrong, the report would
   simply have contradicted itself. Fixed by moving the definition to
   `src/repairlab/exclusions.py`, imported by all three. Verified: all 20
   model x condition cells now agree between `analysis/tables.md` and
   `analysis/results_summary.csv`.

2. **`analyse.py` could not read the LiveCodeBench runs at all.** Its run-name
   regex matched only `main|main8b`, so every LCB statistic quoted so far came
   from ad-hoc one-liners rather than a versioned script — unacceptable for
   numbers that will appear in a report. Extended to the `lcb_v2` and
   `lcb_v2_8b` namespaces (longest-first alternation so `lcb_v2_8b_*` is not
   captured by the `lcb_v2` branch), with a `NAMESPACE` table recording which
   benchmark and model each namespace is and whether a plus rescoring exists.
   LCB has a single hidden suite, so its plus contrasts are suppressed rather
   than printed as p = 1.0 from zero discordant pairs — a number that looks
   like a result and is not.

3. **The tidy export silently included the quarantined data.** `export_raw.py`
   globbed every JSONL, so `analysis/raw/*.csv` contained the 945 defective
   `lcb_main_*` rows with nothing to distinguish them. The figures were safe
   (they filter by namespace) but any ad-hoc groupby over the raw CSV would
   have mixed them in. Fixed with a `run_class` column
   (report | quarantined | exploratory) written on every row of all three
   tables. Labelled rather than dropped: the harness audit is computed from
   the quarantined data, and a quarantine that leaves no trace is
   indistinguishable from data that never existed. Current counts: 6,810
   report rows (4,920 HumanEval+ and 1,890 LCB), 945 quarantined, 109
   exploratory, 60 rows flagged `excluded`.

4. **Two design facts were recorded only in this log, not in the design
   constitution.** Added to `experiment_matrix.md` as fairness rules: the
   call-budget asymmetry (C0/C1 ~3.3 calls, C2-C4 5.4-6.4, so the primary cost
   measure is tokens per problem solved rather than solve rate at a fixed call
   count), and the fact that the repair loop's early exit is driven by the
   BASE HumanEval suite while the reported outcome is plus-scored — applied
   identically in every condition, so not a confound, but it means the
   plus-scored results are conditioned on a base-scored stopping rule and must
   be disclosed.

`README.md` and `docs/architecture.md` brought up to date: status through both
main experiments, headline results, the benchmark layer, the two-level time
budget, the logging schema, the analysis layer, and the limitations as run.
SWE-bench is recorded as dropped (repository-level setup would have made the
conditions differ in more than the feedback step) and RQ4 / C5 as not
attempted, both declared future work rather than left as open checkboxes.

Full offline suite: 37 tests. Two `test_conditions.py` resume tests write into
`results/`; their artefacts are gitignored so the committed evidence cannot be
polluted, but they should be moved to a temporary directory as hygiene.

## 2026-08-04 — report drafting: two framing errors caught against the plan

Both were introduced by the drafting assistant and caught by checking the draft
against the confirmed planning documents rather than against recollection.

**1. Benchmark standing was silently altered.** The draft described HumanEval+
as ``the primary benchmark'' and LiveCodeBench as a secondary probe. The
confirmed plan has no primary benchmark: `research_questions.md` defines two
benchmark STRATA of equal standing, RQ3 asks whether the condition contrasts
change between them, and `proposal_v2.md` states that HumanEval+ results are to
be ``triangulated, never sole evidence for claims''. The draft also described a
SWE-bench Lite subset as ``considered and dropped'', whereas it was placed
outside the confirmed core scope when the RQs were fixed, and recorded as future
work at that time.

Corrected. The Methodology now states the two-strata design, and discloses the
deviation directly: LiveCodeBench ended up carrying less inferential weight
because only nine of its tasks discriminate between conditions, which is a
property of the collected data and not a design decision, and was identified and
recorded before analysis. The proposal's triangulation requirement is shown to
be honoured in substance — every reported claim holds on both strata.

**2. The confirmed research questions were paraphrased.** The draft rewrote all
three RQs. The paraphrases changed their scope: RQ1 lost ``efficiency'' and
gained a clause about error-class concentration (a sub-metric, not the question);
RQ3 lost ``cost-effectiveness''. Supervisor-confirmed research questions must
appear verbatim, since an examiner may compare the report against the confirmed
document. Corrected, with the confirmation date stated in the report.

Recorded because both errors share a cause worth naming: a drafting assistant
will normalise an unconventional design into a conventional one, and will
smooth a specific question into a general one, unless the draft is checked
against the plan rather than read for plausibility. Neither error would have
been visible from the draft alone — both read perfectly well.

## 2026-08-06 — supervisor's statistical request: Wilcoxon and Holm-Bonferroni

Dr. Tao asked for "the U test (for pairwise comparison) + correction". The
Mann-Whitney U test assumes two independent samples. This design is paired:
every condition runs on the same task set, and the pairing is what removes
between-task difficulty variance, which is large here. The paired counterpart of
U is the Wilcoxon signed-rank test, and that is what was implemented, alongside
the McNemar exact test already in use because the outcome is binary.
Holm-Bonferroni correction was applied across each cell's family of six
contrasts: the four adjacent rungs plus C3-C0 and C4-C0.

One claim changed. Two contrasts survive correction, both on HumanEval+ with the
70B model: C1-C0 (Holm p = 0.008) and C3-C0 (0.004). The 8B structured-RCA loss
does not (McNemar 0.017 -> 0.099; Wilcoxon 0.014 -> 0.084) and is now reported as
suggestive rather than established. The central conclusion is unaffected: it
rests on the cost comparison, which is a direct measurement and needs no test,
and on C2-C1 being exactly zero, where non-significance is the expected outcome
for a null claim rather than a failure to establish one. Results, Discussion,
Conclusion and Abstract were made consistent with this in the same pass.

Email sent to Dr. Tao the same day: the four-cell solve-rate table (the
first results he has been sent), the substitution and why it was made, the
correction outcome including the claim that was downgraded, and a request to
meet on Monday.

## 2026-08-07 — build fixed; report-writing policy under review

No reply from Dr. Tao. The email went out yesterday, so this is not
overdue; the Monday meeting is what is being waited on.

The report would not build on this machine: `rsfs10` was missing from the local
BasicTeX installation, which halted the run after the first pass and left every
cross-reference and citation unresolved — around 160 downstream errors from one
missing font. Installed via `tlmgr install rsfs`; the document now builds clean
at 63 pages. Nothing in the source uses `\mathscr`, so the dependency is pulled
in by a package rather than by the document, and remains unidentified.
## 2026-08-08 — first read-through of the draft; two claims corrected

Located the School's own guidance, which resolves the question left open
yesterday: generative AI is permitted for project work and for report writing,
including drafting sections with oversight and editing, subject to a declaration
naming the tools and describing what each contributed. The existing Declaration
and the GenAI episode log in Appendix A are the right shape for this; both are
to be checked against the example wording in the guidance.

Read Chapter 1 and the first half of Chapter 2. Two claims did not survive the
reading.

**1. The Abstract overstated the cost control.** It described resampling as "the
alternative use of the same computation". Cost is matched at the level of Coder
calls, not tokens: on HumanEval+ with the 70B model, C0 averages 555 tokens per
task and C1 averages 656, so C1 spends about 18% more. The Methodology already
states this and reports tokens per problem solved as the budget-agnostic
measure; the Abstract had compressed it into something stronger than the design
supports. Reworded to "the same number of model calls".

**2. McNemar and Wilcoxon disagree after correction, and the reason matters.**
The Abstract and Section 4.2 claimed C1-C0 as the only adjacent contrast to
survive Holm correction. That holds for McNemar (0.008) but not for Wilcoxon
(0.124). The two tests differ in what they treat as an independent observation:
McNemar is computed over 486 task-repetition pairs, Wilcoxon over 162 task-level
means. Treating repetitions of the same task as independent is one of the
confounds named in Kamoi et al.'s checklist, which this study cites in its own
criticism of the literature, so the more conservative unit is the defensible
one. The bootstrap interval clusters correctly, resampling tasks rather than
runs, and excludes zero: [+1.0, +7.4] pp. The effect is therefore supported by
both procedures that respect the clustering, and only the corrected-significance
claim depended on the choice of test. Section 4.2 now reports all three and
makes the weaker claim.

Also corrected: the sentence introducing HumanEval read as though Codex were a
benchmark; the root-cause intuition in Chapter 1 was stated too compactly to
follow and is now given as a worked example; the two RCA systems are named in
the Introduction rather than cited by number alone; References now appears in
the table of contents.

Both substantive corrections came from reading the draft rather than from any
check, which is the argument for reading the whole thing before trimming it.

## 2026-08-10 — shared initial candidate; a construct-validity gap I identified

Ran the supplementary HumanEval+ 70B experiment with a shared initial candidate
(2,460 task-runs, 15 files under `shared_s*_c*`). Solve rates replicate the main
experiment to within 0.4 points, and C1 and C3 are unchanged to four decimal
places, so nothing in the main results depends on how the first candidate was
drawn.

With the first attempt shared, repair rate becomes a controlled contrast: all
five conditions enter a repair episode on the same 72 task-runs. Execution
feedback is worth +25.0 points there against +4.1 on solve rate, because most
HumanEval+ tasks are solved one-shot and those runs dilute the denominator
without being touched by the feedback strategy. C4 - C3 moves the same way, from
-1.9 points to -15.3 with an interval excluding zero, though it does not clear
Holm correction (p = 0.051).

I questioned the framing of that last result rather than accepting it. The
assistant's first two explanations for the C4 deficit were tested against the
full run and both failed: no diagnosis is repeated verbatim in either condition,
and C4 revisits an earlier program no more often than the others (22.0% against
18.8% for C3 and 31.4% for C1). What does hold is a direct measurement rather
than a hypothesis: C3's diagnosis prompt grows 614 -> 876 -> 1112 tokens across
iterations while C4's is flat at about 600.

That measurement raised a design question, and I pushed on it: if the isolated
analyser never sees which repairs already failed, is C4 not bound to look worse?
The concern is legitimate as a matter of definition - a human reviewer has the
bug report, and the multi-agent systems this condition models generally maintain
shared state a reviewing agent may read, so C4 is stricter than its referents in
a way the label does not convey.

But it is not what produced the result, and the test is simple. At the FIRST
diagnosis there is no history to lose: both conditions see the task, one failing
program and its execution output, and their prompts are within 5% of the same
length. The gap is already open there. C3 repairs 33 tasks at the first
iteration against C4's 23, and 9 of the 14 task-runs C3 solves and C4 does not
are solved by C3 on that first attempt. Accumulated history cannot explain a
difference that exists before any accumulation.

So three candidate mechanisms have now been proposed and rejected against this
run: verbatim repetition, cycling through rejected programs, and lost history.
What remains is the manipulation itself. The report says so, and says that why
it should be so is not settled by this data - which is the honest position and
not a comfortable one.

Recorded in four places: the bundle in Section 3.2 now names four components
rather than three; the Definition of independence threat carries the second
asymmetry and states that it does not explain the deficit; Section 4.8 reports
the first-iteration evidence that rules it out; and future work proposes the
variant that would close the definition, worth running to make the label
accurate rather than because it is expected to reverse anything.

Method note for myself: I proposed no mechanism here. The assistant proposed
three and I asked for each to be checked before it went into the report. All
three failed. The report is better for it, and the pattern is the same one that
produced the main mechanism argument in July.
