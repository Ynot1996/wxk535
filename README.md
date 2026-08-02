# When Does Root-Cause Analysis Pay Off?
### A Controlled Study of Feedback Strategies in Multi-Agent Code Repair

MSc Computer Science (Conversion) Dissertation — Wen-Teng (Tony) Kang
University of Birmingham, 2025/26 — Supervisor: Dr. Chen Tao

> **Scope note.** The project began as *"Self-Adaptive Multi-Agent Systems for
> Automated Software Engineering"* (see `docs/proposal/archive/`). Following
> supervisor Meetings 1–2, the scope was sharpened to a **cost-matched,
> fairness-controlled empirical study** of the feedback/repair step; the
> self-adaptive framing is retained as a stretch goal (RQ4). This narrowing is
> deliberate and supervisor-endorsed, not scope loss.

## Overview

A controlled empirical study of how the design of the feedback/repair step in a
**fixed** code-repair pipeline (Coder → Executor → Feedback → loop) affects
repair success, iteration count, and token cost. Only the feedback strategy
varies between conditions:

| | Feedback | Diagnoser |
|---|---|---|
| **C0** | none — best-of-k resampling (cost-matched control) | — |
| **C1** | raw traceback | — |
| **C2** | free-form self-diagnosis | self (same thread, full history) |
| **C3** | structured self-RCA (ERROR_CLASS/LOCATION/ROOT_CAUSE/FIX_PLAN) | self |
| **C4** | structured independent RCA (multi-agent step) | isolated Analyzer (fresh context, artifact-only) |
| C5 (stretch) | as C4, distinct base model | isolated, different model |

The ladder prices each step of "multi-agent-ness" separately — feedback,
diagnosis turn, diagnostic structure, diagnoser independence. Full design
constitution: `docs/planning/experiment_matrix.md`. Orchestrated with
LangGraph; generated code executed in a sandboxed subprocess (Docker planned
as a drop-in replacement).

**Contribution type:** controlled empirical study with fairness controls
(Kamoi et al., 2024; Olausson et al., 2024) — not a new repair system.

## Research questions (v2, pending supervisor confirmation by email)

1. **RQ1 — Effect & mechanism.** How does feedback structure affect repair
   success, and on which error classes are gains concentrated?
2. **RQ2 — Cost-matched value.** Does structured RCA survive cost-matched
   comparison against best-of-k resampling and raw feedback?
3. **RQ3 — Boundary conditions.** How do gains vary with model capability and
   task realism (HumanEval+ vs LiveCodeBench)?
   *SWE-bench was dropped 2026-07: its repository-level setup requires a
   different execution protocol, which would have meant the conditions differed
   in more than the feedback step. LiveCodeBench provides the realism contrast
   within the existing single-file protocol.*
4. **RQ4 — Stretch.** Can a MAPE-K-style adaptive controller Pareto-dominate
   fixed strategies on the cost–accuracy frontier?

The condition-to-RQ mapping is maintained in `docs/planning/experiment_matrix.md`.
Full RQ statements (`docs/research_questions.md`) and proposal v2 will be added
once the RQs are confirmed by the supervisor.

## Status

- [x] Initial proposal submitted (15 Jun) — archived
- [x] Scope refined; one-page summary delivered (Meeting 2) — archived
- [x] Scope endorsed by supervisor (Meeting 2, 2026-07-03)
- [x] LangGraph substrate: condition ladder (C0–C4, frozen 2026-07-06) with uniform
      full-history policy and isolated-Analyzer C4; offline end-to-end tests
      passing (8/8, MockLLM, no API required) — see `docs/architecture.md`
- [x] RQs confirmed; `docs/research_questions.md` is the authoritative version
- [x] Oracle-leakage control: hidden suite scores, visible channel feeds back
      (`executor.run_tests` / `run_visible`)
- [x] Pilot runs on HumanEval+
- [x] **Main experiment, HumanEval+ — 4,920 task-runs** (164 tasks × 5
      conditions × 3 repetitions × 2 models), plus-rescored
- [x] **Main experiment, LiveCodeBench — 1,890 task-runs** (63 call-based
      tasks × 5 × 3 × 2)
- [x] LCB harness defect found, fixed and the affected data quarantined
      (2026-08-02; see `docs/planning/experiment_log.md`)
- [x] Raw per-call logging (role/step/tokens) and tidy CSV exports
- [ ] **DATA COLLECTION IS CLOSED.** No further runs are planned; remaining
      work is analysis and writing.
- [ ] Report, max 40 pp (1 Sep) · Slide deck (14 Aug) · Demo (17–28 Aug)
- [ ] RQ4 adaptive controller — **not attempted**, out of scope for the
      time remaining; declared as future work
- [ ] C5 (distinct base model) — **not attempted**, declared as future work

## Headline results

Final solve rate (mean over 3 repetitions; HumanEval+ figures are plus-scored):

| | C0 best-of-k | C1 raw | C2 free-form | C3 schema self | C4 schema indep. |
|---|---|---|---|---|---|
| HumanEval+ 70B | 0.829 | 0.870 | 0.870 | **0.877** | 0.858 |
| HumanEval+ 8B | **0.720** | 0.700 | 0.710 | 0.673 | 0.681 |
| LiveCodeBench 70B | 0.254 | 0.286 | **0.296** | 0.280 | 0.280 |
| LiveCodeBench 8B | **0.159** | 0.127 | 0.148 | 0.127 | 0.101 |

The capability interaction replicates on both benchmarks: with the strong
model repair beats cost-matched resampling; with the weak model resampling
beats every repair strategy and independent structured RCA is the worst of
them (LCB 8B, C4 − C0 = −5.8pp, 95% CI [−10.6, −1.6]).

Per problem *solved*, C0 is the cheapest in all four cells — by 1.6× (LCB 70B)
to 4.2× (LCB 8B). Figures: `analysis/fig_pareto.png` (main),
`fig_solve_rate.png`, `fig_cost_per_solve.png`, `fig_observability.png`.

## Repository structure

```
docs/
  architecture.md         — condition graphs + design invariants
  meetings/               — supervisor meeting minutes
  planning/
    experiment_matrix.md  — condition ladder: definitions, fairness rules, RQ mapping
    gantt.md              — timeline against the 1 Sep deadline
  proposal/
    archive/              — superseded proposal v1, kept for provenance
literature/
  reading_notes.md        — annotated bibliography (PDFs not tracked)
  references.bib          — exported from Zotero
data/
  HumanEval.jsonl.gz      — base HumanEval fallback (HumanEval+ via EvalPlus)
src/repairlab/
  state.py                — shared TaskState; per-attempt and per-call logging
  llm.py                  — provider-agnostic client; multi-turn interface; MockLLM
  data.py                 — HumanEval+ loader (EvalPlus, base fallback recorded)
  benchmarks/
    livecodebench.py      — LCB call-based subset; public tests → visible
                            channel, private tests → compiled check()
  executor.py             — sandboxed execution + deterministic error taxonomy;
                            hidden (scoring) and visible (feedback) channels
  exclusions.py           — pre-specified task exclusions, single definition
  conditions/             — one LangGraph per condition; common.py holds shared
                            nodes, the uniform history policy, and accounting
  runner.py               — CLI; per-task JSONL + per-run config logging
scripts/
  analyse.py              — descriptives, McNemar, bootstrap CIs, pass@budget
  rescore.py              — HumanEval+ differential rescoring (macOS-safe)
  export_raw.py           — tidy long-format CSVs; the source for every statistic
  plot_results.py         — the four report figures
  lcb_harness_audit.py    — instrument validation for LiveCodeBench
  error_classes.py · diagnosis_accuracy.py · fixation.py · plot_budget.py
tests/
  test_conditions.py      — ladder invariants (history visibility, C4 isolation)
  test_livecodebench.py   — LCB loader, harness codegen, per-case timeout
  test_logging_contract.py— what every result record must contain
results/                  — run outputs; report-grade runs are committed,
                            exploratory ones are gitignored
analysis/                 — figures, tables, and analysis/raw/*.csv exports
experiments/              — archived configs/rescores for report-grade runs
```

## Quickstart

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# offline verification (no API key)
PYTHONPATH=src python -m pytest tests/ -q          # expect: 37 passed
```

### Reproducing every number in the report, from the committed data

No API key or network is needed — the raw runs are in `results/`.

```bash
PYTHONPATH=src python scripts/export_raw.py     # results/ -> analysis/raw/*.csv
PYTHONPATH=src python scripts/analyse.py        # tables + McNemar + bootstrap
PYTHONPATH=src python scripts/plot_results.py   # the four figures
```

### Re-running the experiment (needs an API key; ~8h)

```bash
set -a; source .env; set +a
./scripts/main_run.sh 70b        # HumanEval+
./scripts/lcb_main_run.sh 70b    # LiveCodeBench
```

Re-running produces *different* data: sampling is at T=0.6 without a provider
seed, so runs are not bit-reproducible. This is disclosed in the report; the
committed `results/` are the evidence for the reported numbers.

## Reproducibility commitments

Version-pinned models; a single shared temperature across conditions; uniform
full-history passing (`conditions/common.coder_history`); per-attempt logging
(code, error class, diagnosis, outcome) and per-call logging (role, step,
tokens, latency), enforced by `tests/test_logging_contract.py`; a single
definition of task exclusions in `repairlab/exclusions.py` shared by the
tables and the figures; cost-matched comparison at analysis time. Report-grade
raw runs are committed under `results/`, with configs and rescores archived
under `experiments/`.

## Key references

Olausson et al. (2024); Kamoi et al. (2024); Huang et al. (2024);
Madaan et al. (2023); Shinn et al. (2023); Chen et al. (2023);
Jain et al. (2024, LiveCodeBench); Jimenez et al. (2024, SWE-bench).
Full list: `literature/reading_notes.md`.
