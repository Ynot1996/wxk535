# Pilot Log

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