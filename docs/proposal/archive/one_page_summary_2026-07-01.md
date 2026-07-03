> **Status:** Archived 2026-07-03. Served its purpose at Meeting 2 (scope endorsed). Superseded by docs/proposal_v2.md and docs/research_questions.md.

# MSc Dissertation — One-Page Summary

**Student:** Wen-Teng (Tony) Kang
**Supervisor:** Dr. Chen Tao
**Working title:** *When Does Root-Cause Analysis Pay Off? A Controlled Study of Feedback Strategies in Multi-Agent Code Repair*

---

### 1. Motivation and gap
Multi-agent self-correction for code generation is well-explored (AgentCoder, MapCoder, CodeCoR, TraceCoder). Yet *when* and *why* it helps is unsettled: Huang et al. (2024) find LLMs cannot intrinsically self-correct reasoning; Olausson et al. (2024) find self-repair gains are often modest once cost is counted, with feedback quality as the bottleneck; Kamoi et al. (2024) show many positive results rest on unfair evaluation, and that self-correction works mainly when *reliable external feedback* is available. Code generation is exactly such a case — unit-test execution is a ground-truth oracle.

### 2. Research question
**Holding one multi-agent pipeline fixed, how does the design of the feedback/repair step affect repair success, number of iterations, and cost?**
*Optional extension:* an adaptive controller that selects the repair strategy per problem (MAPE-K framed), tested for whether it Pareto-dominates fixed strategies on the cost–accuracy frontier — preserving the original "self-adaptive" framing as a stretch goal.

### 3. System (fixed substrate)
A minimal cyclic pipeline in LangGraph: **Coder → Executor (Docker sandbox) → Feedback → loop.** Only the Feedback node changes between conditions, isolating it as the single independent variable.

### 4. Conditions (independent variable)
| ID | Feedback strategy | Priority |
|----|-------------------|----------|
| C0 | No repair; best-of-k sampling (cost-matched baseline) | core |
| C1 | Raw execution feedback (stderr/traceback verbatim) | core |
| C3 | Structured RCA (root cause → error class → fix strategy) | core |
| C2 | Free-form self-diagnosis (Self-Refine style) | optional |
| C4 | Independent critic agent produces the RCA | optional |

### 5. Benchmarks (responds to steer that HumanEval/MBPP are dated)
- **Lead:** LiveCodeBench (contamination-free; includes a self-repair scenario).
- **Real-world:** SWE-bench, oracle-retrieval, single-file issues, ~50–100 sampled tasks (isolates *repair* from *retrieval*). Fallback: BugsInPy / Defects4J.
- **Controlled baseline:** HumanEval+ / MBPP+ (mid-tier model, to ensure enough failures).

### 6. Metrics
Primary: **repair rate** (fraction of first-attempt failures eventually fixed). Plus pass@1 / pass@k, iterations-to-fix, token cost per solved task, MTTR (wall-clock, with a noise caveat), degradation and stagnation rate, inter-agent communication cost. Significance via McNemar / bootstrap CIs; multiple runs with variance.

### 7. Models
API-based only (no training). One mid-tier primary model (version-pinned; single-shot ~60–80% so repair has room to act), plus 1–2 others (one weaker, one stronger) for cross-model robustness.

### 8. Rigour controls
Cost-matched comparisons; Kamoi et al.'s fairness checklist applied explicitly; fixed model/temperature/seed; consistent history-passing across conditions; degradation/stagnation tracked deliberately.

### 9. Resources
API models + CPU Docker sandbox → no GPU anticipated. Main need is a funded **API token budget** (prompt caching + batch API reduce cost). *Open question for supervisor:* available budget and permitted providers/models.

### 10. Key dates
Project start 8 Jun · Slide deck 14 Aug · Demo 17–28 Aug · Report (max 40 pp) 1 Sep.
