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
**fixed** multi-agent code-generation pipeline (Coder → Executor → Feedback →
loop) affects repair success, iteration count, and token cost. Only the
Feedback node varies between conditions (C0 best-of-k / C1 raw traceback /
C2 free-form self-diagnosis / C3 structured RCA), isolating feedback strategy
as the single independent variable. Orchestrated with LangGraph; generated code
executed in a sandboxed subprocess (Docker sandbox planned as a drop-in
replacement).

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
- [x] Minimal LangGraph substrate: all four conditions (C0–C3) implemented
      with shared generation/execution nodes; offline end-to-end tests
      passing (7/7, MockLLM, no API required) — see `docs/architecture.md`
- [ ] RQs confirmed by supervisor (email, target: mid-Jul) — proposal v2 and
      `docs/research_questions.md` to follow confirmation
- [ ] Pilot: C0/C1/C3 on HumanEval+ (10–20 tasks, real model, sanity check)
- [ ] Main experiments: LiveCodeBench + SWE-bench subset
- [ ] RQ4 adaptive controller (stretch)
- [ ] Slide deck (14 Aug) · Demo (17–28 Aug) · Report, max 40 pp (1 Sep)

## Repository structure

```
docs/
  architecture.md         — condition graphs (auto-generated Mermaid) + design invariants
  meetings/               — supervisor meeting minutes (one file per meeting)
  planning/
    experiment_matrix.md  — condition × RQ × benchmark mapping
    gantt.md              — timeline against the 1 Sep deadline
  proposal/
    archive/              — superseded proposal v1, kept for provenance
literature/
  reading_notes.md        — annotated bibliography (PDFs not tracked)
  references.bib          — exported from Zotero
data/
  HumanEval.jsonl.gz      — base HumanEval fallback (HumanEval+ fetched via EvalPlus)
src/repairlab/
  state.py                — shared TaskState (per-attempt logging)
  llm.py                  — provider-agnostic LLM client + MockLLM
  data.py                 — benchmark loader (EvalPlus preferred, fallback recorded)
  executor.py             — sandboxed execution + deterministic error taxonomy
  conditions/             — one LangGraph per condition; common.py holds shared nodes
  runner.py               — CLI; per-task JSONL + per-run config logging
tests/
  test_conditions.py      — offline end-to-end tests, all conditions (MockLLM)
results/                  — run outputs (gitignored; curated runs promoted to experiments/)
experiments/              — configs and result logs for report-grade runs
```

## Quickstart

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# offline verification (no API key)
PYTHONPATH=src python -m pytest tests/ -q          # expect: 7 passed

# real-model run (any OpenAI-compatible provider; see .env.example)
export $(grep -v '^#' .env | xargs)
PYTHONPATH=src python -m repairlab.runner --condition c3 --n 10 \
    --max-iterations 3 --temperature 0.6 --run-name pilot_c3
```

## Reproducibility commitments

Version-pinned models; fixed temperature and seeds; identical history-passing
across conditions; per-iteration logging (error class, diagnosis, diff,
outcome); cost-matched comparisons throughout. Experiment configs and raw
result logs are committed under `experiments/`.

## Key references

Olausson et al. (2024); Kamoi et al. (2024); Huang et al. (2024);
Jain et al. (2024, LiveCodeBench); Jimenez et al. (2024, SWE-bench).
Full list: `literature/reading_notes.md`.
