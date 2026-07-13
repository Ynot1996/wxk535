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