# Experiment Matrix — Condition Ladder (frozen 2026-07-06)

Lineage: proposal v1 (15 Jun, archived) defined self-adaptive controllers
C0–C4; the README scope note (post-Meeting 2) redefined them as feedback
strategies; this document supersedes both and is the current definition.

This document is the design constitution for the study. Any change requires a
dated revision note here and a re-run of all affected conditions.

## Independent variable: feedback strategy

Each adjacent contrast adds exactly one factor.

| Condition | Feedback content | Diagnoser information set | Adjacent contrast isolates |
|---|---|---|---|
| **C0** | none — best-of-k resampling | — | (cost-matched baseline) |
| **C1** | raw traceback, no diagnosis | — | C1−C0: execution feedback itself |
| **C2** | + free-form self-diagnosis | **self**: same thread, Coder persona, full history | C2−C1: a separate diagnosis turn |
| **C3** | + schema-constrained self-RCA | **self**: same as C2 | C3−C2: diagnostic **structure** |
| **C4** | + schema-constrained independent RCA | **isolated**: fresh context, Analyzer persona, artifact-only | C4−C3: diagnoser **independence** (the multi-agent step) |
| C5 (stretch) | as C4, different base model | isolated + distinct model | C5−C4: framing vs true independence |

RCA schema (C3/C4/C5): `ERROR_CLASS / LOCATION / ROOT_CAUSE / FIX_PLAN`.

## Operational definitions

**Self vs independent diagnoser** is operationalised as the diagnoser's
**information set**, not merely persona wording:

- *Self* (C2/C3): the diagnosis call continues the Coder's own conversation —
  it can see every prior implementation, execution result, and its own prior
  turns; framing is second-person ("your implementation").
- *Independent* (C4): the Analyzer runs in a fresh context with a distinct
  persona and receives only the artifact (task + current failing code +
  execution output); it has no access to generation history. C4 manipulates
  independence as a bundle (information isolation + role separation);
  decomposing the bundle is future work. C5 strengthens independence to a
  distinct base model, separating role framing from model identity.

**Agent** (consistent with AgentCoder, CodeCoR, MetaGPT): an LLM caller with
a distinct role and input view. Under this definition C0–C3 are single-agent
(Coder + tool), C4/C5 are multi-agent. The ladder therefore prices each step
of "multi-agent-ness" separately — which is the study's contribution.

## Fairness rules (Kamoi et al., 2024; Olausson et al., 2024)

1. **Uniform history policy.** In every repair condition (C1–C4) the Coder's
   repair call sees the full attempt history, reconstructed identically by
   `conditions/common.coder_history`. History length is never a confound;
   only the diagnosis step varies.
2. **Executor is a measuring instrument, not an agent.** Fixed test suite,
   fixed timeout, deterministic error taxonomy — invariant across conditions.
   (Cf. AgentCoder, whose "test executor agent" is likewise a script.)
3. **Single shared temperature** across all conditions (T = 0.6 proposed;
   C0 degenerates at T = 0). Reported as a design constant.
4. **Cost matching at analysis time**: iteration/sample budgets at run time;
   token-level matching in analysis (log per-call tokens; compare conditions
   at equal cumulative token spend), per Olausson et al.
5. **Oracle-leakage control (implemented 2026-07-12):** the hidden
   evaluation suite scores outcomes only; repair feedback derives exclusively
   from the visible channel (docstring examples, the candidate's own crash
   output, or a content-free binary message). `feedback_source` is logged per
   attempt; a no-leakage invariant test guards every prompt.
6. **Prompts frozen 2026-07-26.** All condition prompts, the RCA schema, and
   the feedback policy are fixed from this date. Any subsequent change
   invalidates every run made before it and requires a dated revision note here.

## RQ mapping

| RQ | Primary contrasts | Measures |
|---|---|---|
| RQ1 effect & mechanism | C1−C0, C2−C1, C3−C2, C4−C3 × error class | pass rate, per-error-class repair rate, diagnosis accuracy vs executor taxonomy |
| RQ2 cost-matched value | C3−C0, C4−C0 at matched tokens | pass rate at equal token spend |
| RQ3 boundary conditions | full ladder × {model capability, benchmark} | interaction effects |
| RQ4 (stretch) | adaptive controller vs fixed ladder | cost–accuracy Pareto frontier |
