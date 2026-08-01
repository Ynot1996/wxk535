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