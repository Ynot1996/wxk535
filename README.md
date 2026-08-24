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

| | Feedback shown to the Coder | Diagnoser |
|---|---|---|
| **C0** | none — best-of-k resampling (cost-matched control) | — |
| **C1** | execution feedback only (visible channel; see below) | — |
| **C2** | + free-form self-diagnosis | self (same thread, full history) |
| **C3** | + structured self-RCA (ERROR_CLASS/LOCATION/ROOT_CAUSE/FIX_PLAN) | self |
| **C4** | + the same schema from an independent reviewer (multi-agent step) | isolated Analyzer (fresh context, artifact-only) |
| C5 (stretch) | as C4, distinct base model | isolated, different model |

"Execution feedback" is never the hidden suite's output. The hidden suite
scores the attempt; the feedback shown to any model is derived only from the
visible channel — the worked examples printed in the task's own docstring, the
candidate's own crash traceback, or a content-free message when neither is
available (`executor.run_tests` / `executor.run_visible`).

The ladder prices each step of "multi-agent-ness" separately — feedback,
diagnosis turn, diagnostic structure, diagnoser independence. Full design
constitution: `docs/planning/experiment_matrix.md`. Orchestrated with
LangGraph; generated code executed in a sandboxed subprocess (Docker planned
as a drop-in replacement behind `run_tests`).

**Contribution type:** controlled empirical study with fairness controls
(Kamoi et al., 2024; Olausson et al., 2024) — not a new repair system.

## Research questions

Confirmed with the supervisor on 2026-07-08. `docs/research_questions.md` is
the authoritative wording; the statements below are summaries.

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
   fixed strategies on the cost–accuracy frontier? **Not attempted**; declared
   as future work.

The condition-to-RQ mapping is maintained in `docs/planning/experiment_matrix.md`.

## Status

- [x] Initial proposal submitted (15 Jun) — archived
- [x] Scope refined; one-page summary delivered (Meeting 2) — archived
- [x] Scope endorsed by supervisor (Meeting 2, 2026-07-03)
- [x] LangGraph substrate: condition ladder (C0–C4, frozen 2026-07-06) with uniform
      full-history policy and isolated-Analyzer C4 — see `docs/architecture.md`
- [x] RQs confirmed (2026-07-08); `docs/research_questions.md` is authoritative
- [x] Oracle-leakage control: hidden suite scores, visible channel feeds back
      (`executor.run_tests` / `run_visible`)
- [x] Pilot runs on HumanEval+
- [x] **Main experiment, HumanEval+ — 4,920 task-runs** (164 tasks × 5
      conditions × 3 repetitions × 2 models), plus-rescored. 162 tasks are
      analysed; two are excluded by `repairlab/exclusions.py`.
- [x] **Main experiment, LiveCodeBench — 1,890 task-runs** (63 call-based
      tasks × 5 × 3 × 2), collected under the `lcb_v2_*` run-name namespace
- [x] LCB harness defect found, fixed and the affected data quarantined
      (2026-08-02; 945 task-runs re-collected — see
      `docs/planning/experiment_log.md`)
- [x] **Supplementary experiment, shared initial candidate — 2,460 task-runs**
      (HumanEval+ 70B), making repair rate a controlled contrast
- [x] Raw per-call logging (role/step/tokens) and tidy CSV exports
- [x] **DATA COLLECTION IS CLOSED** (2026-08-12). No further runs are planned.
- [x] Slide deck submitted (14 Aug), 10 pages; 7 backup slides held for Q&A
- [ ] Report, max 40 pp — due 1 Sep. Body currently 32 pp of a 40-page limit.
- [ ] Demo, 17–28 Aug: 5-minute talk + 15–20 minutes of questions
- [ ] C5 (distinct base model) — **not attempted**, declared as future work

## Headline results

Final solve rate (mean over 3 repetitions; HumanEval+ figures are plus-scored
over the 162 analysed tasks):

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

Adding a diagnosis turn buys nothing. C2 − C1 is exactly 0.0pp on HumanEval+
70B (McNemar p = 1.000) and +1.0 to +2.1pp elsewhere with every interval
spanning zero. Only two contrasts survive Holm correction within their cell,
both on HumanEval+ 70B: C1 − C0 (Holm p = 0.008) and the cumulative C3 − C0
(0.004).

Cost per problem *solved* (thousands of tokens; C0 is cheapest in all four
cells):

| | C0 | C1 | C2 | C3 | C4 | dearest / C0 |
|---|---|---|---|---|---|---|
| HumanEval+ 70B | **0.6** | 0.7 | 1.1 | 1.0 | 1.0 | 1.8× |
| HumanEval+ 8B | **1.0** | 1.7 | 2.9 | 3.0 | 2.5 | 3.1× |
| LiveCodeBench 70B | **10.3** | 13.7 | 27.8 | 27.1 | 24.5 | 2.7× |
| LiveCodeBench 8B | **20.1** | 40.5 | 68.3 | 74.8 | 84.7 | 4.2× |

Diagnoser calls account for 36–42% of all tokens in C2–C4.

Mechanism — the same null has two different causes. On LiveCodeBench with the
70B, timeouts are 36.0% of all C1–C4 attempts and 71.1% of them returned only
the content-free message, so the diagnoser was analysing an artefact that did
not contain the cause; where the hidden verdict was a timeout, the structured
conditions named `logic` 94.2% of the time. On LiveCodeBench with the 8B, 94.9%
of assertion failures carried the expression, the expected value and the
observed value — the information was present and structured diagnosis still
produced the worst result in the study.

Figures: `analysis/fig_pareto.png` (main), `fig_solve_rate.png`,
`fig_cost_per_solve.png`, `fig_observability.png`.

## Benchmark samples

**HumanEval+** — 164 tasks run, **162 analysed**. `HumanEval/32` (`find_zero`)
and `HumanEval/38` (`decode_cyclic`) are excluded because the measuring
instrument cannot return a trustworthy verdict on them, never because of how a
condition performed: the first accepts any valid root of a polynomial, so
output-equality rescoring would mark correct programs wrong; the second's own
reference check uses unseeded randomness, so its verdict is not stable across
runs. The exclusion is decided from the benchmark's reference material, applies
identically to every condition, model and repetition, and lives once in
`repairlab/exclusions.py` so the tables and the figures cannot disagree.

**LiveCodeBench** — 63 tasks, all of them call-based (`class Solution`
submissions) from `livecodebench/code_generation_lite`. The 63 are what survives
a condition-blind filter chain: stdin-style problems are dropped because mixing
I/O protocols would change what "passing" means per task; so are rows with an
unparseable entry point or test cases, rows with no private tests, and rows
whose scoring program does not compile. No date filter is applied — the sample
is every task that survives filtering, not a truncation.

Characterisation (`scripts/lcb_task_dates.py`, output in
`analysis/lcb_task_dates.json`):

| | |
|---|---|
| rows in the release | 175 |
| survive the filter chain | 63 (all of them run) |
| contest dates | **2025-01-11 → 2025-04-05** |
| platform | leetcode (all 63) |
| difficulty | 20 hard · 26 medium · 17 easy |

The earliest task postdates the Llama 3.x pretraining cutoff reported on the
model cards (December 2023) by more than a year, so the sample lies outside the
training window by construction. Only 9
of the 63 discriminate between conditions at all for the 70B (13 for the 8B),
so LiveCodeBench corroborates the HumanEval+ result; it cannot test it.

## Repository structure

```
docs/
  architecture.md         — condition graphs + design invariants
  code_walkthrough.md     — all 28 files: what each does and why
  research_questions.md   — authoritative RQ statements (confirmed 2026-07-08)
  meetings/               — supervisor meeting minutes
  planning/
    experiment_matrix.md  — condition ladder: definitions, fairness rules, RQ mapping
    experiment_log.md     — chronological run log, including the LCB defect
    handover.md           — current state of the project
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
  analyse.py              — descriptives, McNemar, bootstrap CIs, Holm, pass@budget
  rescore.py              — HumanEval+ differential rescoring (macOS-safe)
  export_raw.py           — tidy long-format CSVs; the source for every statistic
  plot_results.py         — the four report figures
  lcb_harness_audit.py    — instrument validation for LiveCodeBench
  lcb_task_dates.py       — contest-date span of the 63 studied LCB tasks
  analyse_shared_init.py  — the supplementary run: repair rate as a paired,
                            controlled contrast (+ fig_repair_rate_shared.png)
  replay.py               — reconstruct any task-run from the stored record
  gen_shared_init.py · run_shared_init_experiment.sh — the supplementary run
  error_classes.py · diagnosis_accuracy.py · fixation.py · plot_budget.py
tests/
  test_conditions.py      — ladder invariants (history visibility, C4 isolation)
  test_livecodebench.py   — LCB loader, harness codegen, per-case timeout
  test_logging_contract.py— what every result record must contain
  test_shared_init.py     — the shared-initial-candidate replay path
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
PYTHONPATH=src python -m pytest tests/ -q
```

41 tests, all passing. No network or API key required: the LLM is mocked and
the benchmark fixtures are synthetic. Two of the tests exercise the execution
sandbox and therefore need a writable temporary directory.

### Reproducing every number in the report, from the committed data

No API key or network is needed — the raw runs are in `results/`.

```bash
PYTHONPATH=src python scripts/export_raw.py     # results/ -> analysis/raw/*.csv
PYTHONPATH=src python scripts/analyse.py        # tables + McNemar + bootstrap + Holm
PYTHONPATH=src python scripts/plot_results.py   # the four figures
PYTHONPATH=src python scripts/replay.py --list  # task-runs that needed a repair
PYTHONPATH=src python scripts/analyse_shared_init.py            # supplementary run
PYTHONPATH=src python scripts/diagnosis_accuracy.py             # HumanEval+ mechanism
PYTHONPATH=src python scripts/diagnosis_accuracy.py \
    --prefixes lcb_v2_8b,lcb_v2                                 # LiveCodeBench mechanism
```

`scripts/lcb_task_dates.py` is the one script that needs network: it
re-downloads the LiveCodeBench release to report the contest-date span. Its
output is committed to `analysis/lcb_task_dates.json`, so it does not have to
be re-run.

### Re-running the experiment (needs an API key; ~8h)

```bash
set -a; source .env; set +a
./scripts/main_run.sh 70b        # HumanEval+
./scripts/lcb_main_run.sh 70b    # LiveCodeBench
```

Re-running produces *different* data: sampling is at T=0.6 without a provider
seed, so runs are not bit-reproducible. This is disclosed in the report; the
committed `results/` are the evidence for the reported numbers. Note that the
runner resumes by run-name — reusing a prefix whose results already exist will
silently skip those tasks rather than re-collecting them.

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
