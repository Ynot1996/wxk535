# Self-Correction in Multi-Agent Code Generation

MSc Dissertation — Wen-Teng (Tony) Kang — University of Birmingham, 2025/26

**Working title:** When Does Root-Cause Analysis Pay Off?
A Controlled Study of Feedback Strategies in Multi-Agent Code Repair

## Overview
A controlled empirical study of how the feedback/repair step in a fixed
multi-agent code-generation pipeline affects repair success, iterations,
and cost. Orchestrated with LangGraph; generated code executed in a
Docker sandbox.# When Does Root-Cause Analysis Pay Off?
### A Controlled Study of Feedback Strategies in Multi-Agent Code Repair

MSc Computer Science (Conversion) Dissertation — Wen-Teng (Tony) Kang
University of Birmingham, 2025/26 — Supervisor: Dr. Chen Tao

> **Scope note.** The project began as *"Self-Adaptive Multi-Agent Systems for
> Automated Software Engineering"* (see `docs/archive/`). Following supervisor
> Meetings 1–2, the scope was sharpened to a **cost-matched, fairness-controlled
> empirical study** of the feedback/repair step; the self-adaptive framing is
> retained as a stretch goal (RQ4). This narrowing is deliberate and
> supervisor-endorsed, not scope loss.

## Overview

A controlled empirical study of how the design of the feedback/repair step in a
**fixed** multi-agent code-generation pipeline (Coder → Executor → Feedback →
loop) affects repair success, iteration count, and token cost. Only the
Feedback node varies between conditions (C0 best-of-k / C1 raw traceback /
C3 structured RCA / optional C2, C4, C3-ablation), isolating feedback strategy
as the single independent variable. Orchestrated with LangGraph; generated code
executed in a Docker sandbox.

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

Full statements and rationale: `docs/research_questions.md`.

## Status

- [x] Initial proposal submitted (15 Jun) — archived
- [x] Scope refined; one-page summary delivered (Meeting 2) — archived
- [x] Scope endorsed by supervisor (Meeting 2, 2026-07-03)
- [ ] RQs confirmed by supervisor (email, target: mid-Jul)
- [ ] Minimal LangGraph substrate (Coder → Executor → Feedback)
- [ ] Pilot: C0/C1/C3 on HumanEval+ (10–20 tasks, sanity check)
- [ ] Main experiments: LiveCodeBench + SWE-bench subset
- [ ] RQ4 adaptive controller (stretch)
- [ ] Slide deck (14 Aug) · Demo (17–28 Aug) · Report, max 40 pp (1 Sep)

## Repository structure

```
docs/
  proposal_v2.md          — current proposal (added once RQs are confirmed)
  research_questions.md   — RQ statements + observation→insight rationale
  meetings/               — supervisor meeting minutes (one file per meeting)
  archive/                — superseded documents, kept for provenance
literature/
  reading_notes.md        — annotated bibliography (PDFs not tracked)
  references.bib          — exported from Zotero
src/                      — pipeline source (added with the substrate)
experiments/              — configs, logs, results (added with the pilot)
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


## Status
- [ ] Literature review (ongoing)
- [x] Scope refined; one-page summary drafted
- [ ] Scope confirmed with supervisor
- [ ] Minimal LangGraph substrate built
- [ ] Pilot experiments (C0/C1/C3)

## Repository structure
- `docs/`        — proposal, meeting notes, planning, experiment matrix
- `literature/`  — reading notes and references (PDFs are not tracked)
- `src/`         — source code (added later)
- `experiments/` — experiment configs and results (added later)

## References
See `literature/reading_notes.md`.
