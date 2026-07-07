# Research Proposal (v2)

**When Does Root-Cause Analysis Pay Off? A Controlled Study of Feedback
Strategies in Multi-Agent Code Repair**

Wen-Teng (Tony) Kang — MSc Computer Science (Conversion), University of
Birmingham, 2025/26. Supervisor: Dr. Chen Tao.
Status: v2, post RQ confirmation (2026-07-07). Supersedes proposal v1
(15 Jun, `archive/`); the change of framing is documented in the README
scope note and was endorsed in Meeting 2 (2026-07-03).

## 1. Motivation and gap

LLM-based repair loops are now standard in code-generation systems, and
multi-agent architectures (AgentCoder; CodeCoR; TraceCoder) routinely include
a dedicated diagnosis or root-cause-analysis (RCA) step, asserting its value
by end-to-end results. Two strands of critique undermine such assertions:
intrinsic self-correction without reliable external feedback does not work
(Huang et al., 2024); and reported self-repair gains often disappear under
cost-matched comparison and suffer from unfair experimental setups (Olausson
et al., 2024; Kamoi et al., 2024). Existing system papers ablate whole
modules; none prices the *components* of the diagnosis step separately.

**Gap**: we do not know which ingredient of the RCA step — having execution
feedback at all, spending a separate diagnosis turn, imposing diagnostic
structure, or separating the diagnoser into an independent agent — actually
buys repair success, at what token cost, and on which error classes.

## 2. Research questions (confirmed)

- **RQ1 — Effect & mechanism.** How does feedback structure affect repair
  success, and on which error classes are gains concentrated?
- **RQ2 — Cost-matched value.** Does structured RCA survive cost-matched
  comparison against best-of-k resampling and raw feedback?
- **RQ3 — Boundary conditions.** How do gains vary with model capability and
  task realism?
- **RQ4 — Stretch.** Can a MAPE-K-style adaptive controller Pareto-dominate
  fixed strategies on the cost–accuracy frontier?

Pre-specified metrics for each RQ: `../research_questions.md`.

## 3. Study design

**Contribution type**: controlled empirical study with fairness controls —
not a new repair system.

**Independent variable**: feedback strategy, manipulated on a six-level
ladder in which each adjacent contrast adds exactly one factor
(design constitution: `../planning/experiment_matrix.md`, frozen 2026-07-06):

| | Feedback | Diagnoser information set | Adjacent contrast isolates |
|---|---|---|---|
| C0 | none (best-of-k resampling) | — | cost-matched baseline |
| C1 | raw traceback | — | execution feedback itself |
| C2 | + free-form self-diagnosis | self (same thread, full history) | a separate diagnosis turn |
| C3 | + schema-constrained self-RCA | self | diagnostic structure |
| C4 | + schema-constrained independent RCA | isolated (fresh context, artifact-only) | diagnoser independence (the multi-agent step) |
| C5* | as C4, distinct base model | isolated + distinct model | framing vs true independence (*stretch*) |

**Operational definitions.** *Self vs independent* is operationalised by the
diagnoser's **information set**, not persona wording: self-diagnosis occurs
inside the Coder's own conversation (full attempt history); the independent
Analyzer runs in a fresh context and sees only the artifact (task, failing
code, execution output). Under the field's standard definition of agent
(distinct role + input view; cf. AgentCoder, MetaGPT), C0–C3 are
single-agent and C4/C5 multi-agent; the ladder therefore prices each step of
multi-agent-ness separately.

**Fairness controls** (responding to Kamoi et al.'s checklist): identical
generation and execution nodes across conditions, implemented once
(`conditions/common.py`) and guarded by automated invariant tests; a uniform
full-history policy on the Coder side for C1–C4, so history length is never
a confound; a single shared temperature across conditions (T = 0.6, since
C0 degenerates at T = 0; reported as a design constant); cost matching
performed at analysis time on logged per-call tokens (Olausson et al.).
The Executor is a deterministic measuring instrument (fixed test suite,
timeout, error taxonomy), never an agent.

## 4. Materials

**Benchmarks**: HumanEval+ (EvalPlus-hardened tests) for the pilot and main
function-level runs; LiveCodeBench (contamination-controlled window) for
task realism; a SWE-bench Lite subset as feasibility allows (RQ3).
**Models**: free-tier OpenAI-compatible providers, version-pinned; a
small-vs-stronger pair for the RQ3 capability factor.
**Implementation**: LangGraph state machines; per-task JSONL logging of
pass/fail, per-attempt error class, diagnosis text, tokens, latency;
per-run config files. Substrate complete: 8/8 offline invariant tests.

## 5. Analysis plan

Paired per-task design across conditions. Adjacent contrasts via McNemar's
test with odds-ratio effect sizes and bootstrap 95% CIs; pass@budget curves
for cost-matched comparisons with a pre-specified decision rule; per-error-
class stratification for mechanism; difference-in-differences across
model/benchmark strata for boundary conditions; 3 seeds throughout. Details
and pre-specified exclusions: `../research_questions.md`.

## 6. Threats to validity and mitigations

- **Oracle leakage** (feedback currently derived from hidden evaluation
  tests): scheduled fix before report-grade runs — visible tests generate
  feedback; hidden suite scores outcomes.
- **Benchmark contamination**: LiveCodeBench date-windowed subset;
  HumanEval+ results triangulated, never sole evidence for claims.
- **Single-model generality**: RQ3's capability factor; claims scoped to
  models tested.
- **Prompt-operationalisation validity**: self/independent manipulated as an
  information-set bundle (isolation + role framing); decomposition (and C5's
  model-identity separation) acknowledged as future work.
- **Base-HumanEval inflation** if EvalPlus unavailable: benchmark source
  logged per task; report-grade numbers re-scored with `evalplus.evaluate`.

## 7. Timeline (to 1 Sep)

- **w/c 7 Jul**: real-model smoke test (C1, n=3); pilot C0–C4 on 10–20
  HumanEval+ tasks; prompt/parsing fixes from pilot.
- **w/c 14 Jul**: oracle-leakage fix; Docker sandbox swap; pilot re-run;
  freeze prompts.
- **w/c 21 Jul – 8 Aug**: main runs (HumanEval+ full, LiveCodeBench window;
  capability pair); analysis notebooks; SWE-bench subset if on schedule.
- **w/c 11 Aug**: results chapter draft; slide deck (due 14 Aug).
- **17–28 Aug**: demo window; RQ4 stretch only if main analysis complete.
- **by 1 Sep**: report (max 40 pp) submitted; curated runs and configs in
  `experiments/`.

## 8. References (indicative)

Chen et al. 2023 (Self-Debugging); Madaan et al. 2023 (Self-Refine); Shinn
et al. 2023 (Reflexion); Huang et al. 2024 (LLMs Cannot Self-Correct);
Kamoi et al. 2024 (When Can LLMs Correct Their Own Mistakes); Olausson et
al. 2024 (Is Self-Repair a Silver Bullet); Liu et al. 2023 (EvalPlus); Jain
et al. 2024 (LiveCodeBench); Jimenez et al. 2024 (SWE-bench); Huang et al.
2024 (AgentCoder); Pan et al. 2025 (CodeCoR); Huang et al. 2026
(TraceCoder); Kephart & Chess 2003 (MAPE-K, RQ4). Full annotated list:
`../../literature/reading_notes.md`.
