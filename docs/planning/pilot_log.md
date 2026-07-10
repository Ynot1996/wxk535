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