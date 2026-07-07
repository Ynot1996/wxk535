# Research Questions and Pre-specified Metrics

Status: RQs confirmed by supervisor (email, 2026-07-07). Metrics below are
pre-specified before any report-grade run, per supervisor guidance; the
condition ladder and fairness rules are fixed in
`planning/experiment_matrix.md` (frozen 2026-07-06).

Design note common to all RQs: every condition runs on the **same task set**,
so all cross-condition comparisons are **paired** at the task level.

---

## RQ1 — Effect & mechanism

*How does feedback structure affect repair success, and on which error
classes are gains concentrated?*

**Primary metrics**
- **Final solve rate** per condition: fraction of tasks passing the hidden
  suite within budget.
- **Repair rate**: P(final pass | initial attempt failed) — isolates repair
  ability from generation ability (initial generation is identical across
  conditions, so conditioning on initial failure removes its variance;
  cf. Olausson et al.'s decomposition).

**Mechanism metrics**
- **Per-error-class repair rate**: repair rate stratified by the executor's
  deterministic taxonomy (syntax / assertion_failure / exception:Type /
  timeout / name_error) of the *first* failure.
- **Diagnosis accuracy** (C3/C4): agreement between the model-asserted
  ERROR_CLASS and the executor taxonomy (mapped: logic→assertion_failure,
  etc.).
- **Schema compliance rate** (C3/C4): fraction of diagnosis turns parseable
  against the RCA schema (operational-health metric; low compliance
  invalidates the condition's manipulation).
- **Iterations to success**: distribution over solved-after-failure tasks.

**Statistical treatment**: adjacent-contrast comparisons (C1−C0, C2−C1,
C3−C2, C4−C3) with **McNemar's test** on paired binary outcomes; effect
sizes as odds ratios; **bootstrap 95% CIs** (resampling tasks) on solve-rate
differences; 3 seeds at the shared temperature, reported as mean ± CI.

---

## RQ2 — Cost-matched value

*Does structured RCA survive cost-matched comparison against best-of-k
resampling and raw feedback?*

**Primary metric**
- **Solve rate at matched token budget** — the pass@budget curve: x =
  cumulative tokens (prompt + completion) per task, y = fraction of tasks
  solved within that budget; conditions compared point-wise and by area
  under the curve up to the maximum common budget. This is the analysis-time
  cost-matching committed in the experiment matrix (fairness rule 4).

**Secondary metrics**
- **Marginal cost per additional solve**: Δtokens / Δsolved between adjacent
  budget levels.
- **API call count** at matched solve rate (some providers price per call).
- Wall-clock latency (reported, not primary — provider-dependent).

**Decision rule (pre-specified)**: "RCA pays off" at a budget B iff the C3
(or C4) pass@budget exceeds C0's with a bootstrap 95% CI excluding zero.

---

## RQ3 — Boundary conditions

*How do gains vary with model capability and task realism?*

**Metrics**: the RQ1/RQ2 primary metrics, computed per stratum of a 2-factor
grid — model capability tier (small vs frontier-free tier) × benchmark
(HumanEval+ function-level vs LiveCodeBench contamination-controlled;
SWE-bench Lite subset as feasibility allows).

**Interaction metric**: difference-in-differences of repair-rate uplift
across strata (e.g. (C3−C1)_strong − (C3−C1)_weak), with bootstrap CIs.
Directional hypotheses logged before runs: structured feedback matters more
for weaker models and harder tasks (per Olausson's feedback-quality finding).

---

## RQ4 (stretch) — Adaptive controller

*Can a MAPE-K-style controller Pareto-dominate fixed strategies?*

**Metrics**: cost–accuracy **Pareto frontier** over (mean tokens per task,
solve rate); dominance count vs each fixed condition; hypervolume vs the
fixed-ladder frontier. Reported only if RQ1–3 complete on schedule.

---

## Logging already in place to support these metrics

Per-task JSONL records (runner.py): pass/fail on hidden suite, per-attempt
error class, diagnosis text (parseable for compliance/accuracy), prompt and
completion tokens per call, iterations, wall time, full run config. Diffs
derivable from stored per-attempt code.

## Pre-specified exclusions

Tasks whose *initial* generation passes in **all** conditions contribute to
solve rate but not to repair-rate contrasts (no repair episode exists).
Tasks failing due to harness errors (sandbox timeout of the test suite
itself, provider API failure) are logged, excluded, and counted in the
report's data-quality table.
