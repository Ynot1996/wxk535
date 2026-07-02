# Reading Notes

Notes on the key literature, organised to match the Zotero library.
PDFs are kept locally (not committed). A `references.bib` exported from
Zotero lives alongside this file.

The ordering reflects the argument of the dissertation: the study's
contribution is a **cost-matched, fairness-controlled comparison of
feedback strategies** (section 08 is the core lens), not a new RCA/debugging
system (section 04 is one compared condition, not the thesis).

## 01 — Foundations & Surveys
- Pan et al. (2023), *Automatically Correcting LLMs: Surveying Self-Correction Strategies* —
- Dong et al. (2025), *A Survey on Code Generation with LLM-based Agents* —
- Liu et al. (2025), *LLM-Based Agents for Software Engineering: A Survey* —
- Sapkota et al. (2025), *Vibe Coding vs. Agentic Coding* —

## 02 — MAPE-K / Self-Adaptive Theory
- Kephart & Chess (2003), *The Vision of Autonomic Computing* —
- De Lemos et al. (2013), *Software Engineering for Self-Adaptive Systems: A Second Roadmap* —
- Arcaini et al. (2015), *Modeling and Analyzing MAPE-K Feedback Loops for Self-Adaptation* —
- Nascimento et al. (2023), *Self-Adaptive LLM-Based Multi-agent Systems* —

## 03 — Multi-Agent Architectures
- Du et al. (2023), *Improving Factuality via Multi-agent Debate* —
- Wu et al. (2023), *AutoGen* —
- Hong et al. (2024), *MetaGPT* —
- Huang et al. (2024), *AgentCoder* —
- Islam et al. (2024), *MapCoder* —
- Qian et al. (2024), *ChatDev* —
- Pan et al. (2025), *CodeCoR* —

## 04 — RCA & Automated Debugging
*(A compared condition (C3/C4), not the thesis — TraceCoder already builds the strong RCA system; my angle is whether the RCA step pays off under matched cost.)*
- Ashrafi et al. (2025), *Multi-Agent Collaboration and Runtime Debugging* — closest methodological sibling
- Huang et al. (2026), *TraceCoder* — closest to the RCA idea; strong related work
- [Placeholder] — add papers on log analysis, stack-trace interpretation, and error localization.

## 05 — Self-Correction Loops (Ancestors of the Conditions)
- Chen et al. (2023), *Teaching LLMs to Self-Debug* —
- Madaan et al. (2023), *Self-Refine* — C2 (free-form self-diagnosis)
- Shinn et al. (2023), *Reflexion* —
- Zhang et al. (2023), *Self-Edit* —
- Ridnik et al. (2024), *AlphaCodium* —

## 06 — Execution Environments & Tool Use (Sandbox Strategy)
- [Placeholder] — add papers on code interpreters, sandbox isolation (Docker), and safe execution-feedback loops. *(Priority: needed before building the Executor node.)*

## 07 — Benchmarks & Evaluation Tools
**Function-Level & Class-Level:**
- Austin et al. (2021), *Program Synthesis with LLMs* — MBPP
- Chen et al. (2021), *Evaluating LLMs Trained on Code* — HumanEval
- Du et al. (2023), *Class-Level Code Generation* — ClassEval
- Liu et al. (2023), *Is Your Code Really Correct?* — EvalPlus (HumanEval+/MBPP+)

**Project-Level & Dynamic/Execution:**
- Jain et al. (2024), *LiveCodeBench* — contamination-free; self-repair scenario
- Jimenez et al. (2024), *SWE-bench* —
- Zhuo et al. (2025), *BigCodeBench* —

## 08 — Critical Evaluation & Cost-Benefit (Core Lens)
- Huang et al. (2024), *LLMs Cannot Self-Correct Reasoning Yet* — intrinsic self-correction fails without reliable external feedback
- Kamoi et al. (2024), *When Can LLMs Actually Correct Their Own Mistakes?* — fairness checklist
- Olausson et al. (2024), *Is Self-Repair a Silver Bullet?* — cost-matched critique