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
   task realism (LiveCodeBench vs SWE-bench subset)?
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
- [ ] RQs confirmed by supervisor (email sent; proposal v2 and
      `docs/research_questions.md` to follow confirmation)
- [ ] Pilot: real-model run on HumanEval+ (10–20 tasks, sanity check)
- [ ] Oracle-leakage fix (visible-test feedback / hidden-test scoring) before
      report-grade runs
- [ ] Main experiments: LiveCodeBench + SWE-bench subset
- [ ] RQ4 adaptive controller (stretch)
- [ ] Slide deck (14 Aug) · Demo (17–28 Aug) · Report, max 40 pp (1 Sep)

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
  state.py                — shared TaskState (per-attempt logging)
  llm.py                  — provider-agnostic client; multi-turn interface; MockLLM
  data.py                 — benchmark loader (fallback recorded)
  executor.py             — sandboxed execution + deterministic error taxonomy
  conditions/             — one LangGraph per condition; common.py holds shared
                            nodes and the uniform history policy
  runner.py               — CLI; per-task JSONL + per-run config logging
tests/
  test_conditions.py      — offline tests incl. history & isolation invariants
results/                  — run outputs (gitignored; curated runs → experiments/)
experiments/              — configs and result logs for report-grade runs
```

## Quickstart

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# offline verification (no API key)
PYTHONPATH=src python -m pytest tests/ -q          # expect: 8 passed

# real-model run (any OpenAI-compatible provider; see .env.example)
export $(grep -v '^#' .env | xargs)
PYTHONPATH=src python -m repairlab.runner --condition c3 --n 10 \
    --max-iterations 3 --temperature 0.6 --run-name pilot_c3
```

## Reproducibility commitments

Version-pinned models; a single shared temperature across conditions; uniform
full-history passing (`conditions/common.coder_history`); per-iteration
logging (error class, diagnosis, outcome; diffs derivable from stored code);
cost-matched comparisons at analysis time. Experiment configs and raw result
logs for report-grade runs are committed under `experiments/`.

## Key references

Olausson et al. (2024); Kamoi et al. (2024); Huang et al. (2024);
Madaan et al. (2023); Shinn et al. (2023); Chen et al. (2023);
Jain et al. (2024, LiveCodeBench); Jimenez et al. (2024, SWE-bench).
Full list: `literature/reading_notes.md`.
