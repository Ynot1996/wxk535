> **Status:** Archived (v1, 15 June 2026). Superseded by the refined direction in
> `docs/proposal/one_page_summary.md` and, once agreed with the supervisor, by
> `research_proposal_v2.md`. Kept for the record of how the scope evolved.
>
> **What changed since v1:** dropped the "self-adaptive" framing; reframed as a
> controlled, cost-matched comparison of feedback strategies (RCA is one compared
> condition, not the thesis); replaced HumanEval/MBPP as the headline with
> LiveCodeBench + an oracle-retrieval SWE-bench sample (HumanEval+/MBPP+ kept as a
> controlled baseline).

---

# Research Proposal (v1)

**Topic:** Self-Adaptive Multi-Agent Systems for Automated Software Engineering
**Name:** Tony (Wen-Teng) Kang
**Target:** MSc Computer Science (Conversion) Dissertation
**Date:** 15 June 2026

## 1. Introduction & Motivation
While Large Language Models (LLMs) have demonstrated significant potential in code generation, they frequently encounter challenges such as hallucinations and logical inconsistencies when tasked with complex, multi-file software requirements. Current single-agent approaches often fail because they lack a robust, iterative feedback mechanism to identify and rectify runtime errors autonomously.

This research proposes a Multi-Agent System (MAS) framework designed to simulate a professional development lifecycle. By integrating a Self-Correction Loop within a secure execution environment, the system aims to reduce human intervention and enhance the reliability of AI-generated code.

## 2. Research Questions
- **RQ1:** How does a structured, agent-based feedback loop (Architect-Coder-QA) impact the success rate of solving programming tasks compared to zero-shot LLM generation?
- **RQ2:** To what extent can an explicit Root Cause Analysis (RCA) step within the feedback loop reduce the number of iterations required to reach a valid solution?
- **RQ3:** What is the optimal balance between code correctness (accuracy) and computational cost (token usage) in iterative multi-agent workflows?

## 3. Proposed Methodology & Architecture
I will utilise LangGraph to implement a cyclic state machine that coordinates the following specialised agents:

### A. Agent Roles
- **Architect Agent:** Analyses user requirements to generate modular technical specifications and defines the project's file schema.
- **Coder Agent:** Implements Python logic based on the Architect's specs. It is also responsible for refactoring code based on structured feedback.
- **QA Tester Agent:** Operates within a Docker-based sandbox. It executes the code, runs unit tests, and captures stdout/stderr, stack traces, and assertion failures.

### B. The Self-Correction Mechanism (RCA)
Unlike traditional "retry" loops, this framework introduces a Root Cause Analysis (RCA) phase. When a test fails, the Coder Agent must first generate a natural-language explanation of the error before attempting to modify the code. This mimics human debugging behaviour and prevents repetitive logic errors.

## 4. Evaluation & Benchmarking
To evaluate the effectiveness of the framework, I will perform comparative testing using:
- **Benchmarks:** HumanEval (OpenAI) and MBPP (Google) to ensure the tasks are standardised and reproducible.
- **Key Metrics:**
  - **Pass@k:** The probability that at least one of the top k generated code samples passes all unit tests.
  - **Iteration Count:** The average number of cycles required to fix a bug.
  - **Token Efficiency:** Total cost (tokens) per successful task completion.

## 5. Technical Stack
- **Orchestration & Observability:**
  - Primary: LangGraph (for state-based, cyclic multi-agent orchestration).
  - Monitoring: LangSmith (for tracing agent reasoning paths, latency analysis, and token cost evaluation).
  - Alternatives considered: Google Vertex AI Agent SDK (for enterprise scalability).
- **LLMs:** GPT-4o, Claude 3.5 Sonnet, or their most recent successors (for advanced reasoning).
- **Environment:** Docker (to ensure secure and isolated code execution).
- **Development:** Python, Git, and VS Code.