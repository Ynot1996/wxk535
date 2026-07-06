# Pipeline Architecture

This document records the structure of the experimental substrate. It will
evolve into the *System Design* subsection of the Methodology chapter.
Design rationale and fairness rules live in `planning/experiment_matrix.md`.

## Design invariants (internal validity)

1. All conditions share the same generation node, execution node, budget
   check, token accounting, and Coder-side history policy, defined once in
   `src/repairlab/conditions/common.py`. Each condition module contributes
   only its diagnosis construction.
2. **Uniform history policy:** every repair call (C1–C4) sees the full
   attempt history via `common.coder_history` — identical reconstruction
   across conditions.
3. **Executor = deterministic measuring instrument** (fixed tests, timeout,
   error taxonomy); never an agent.

## Condition graphs

Structure verified against the compiled LangGraph objects; redrawn in
GitLab-compatible Mermaid, left-to-right, with the same three role domains
in every figure so the conditions are visually comparable:
**Coder agent** (LLM) / **Analyzer agent** (LLM, C4 only) / **Executor**
(deterministic sandbox, no LLM). Where the diagnosis node sits — inside the
Coder's own thread (C2/C3) or in a separate isolated agent (C4) — *is* the
independent variable.

### C0 — best-of-k resampling (cost-matched control)

Independent draws at temperature T; no information flows between samples
(the Coder keeps no history in this condition by definition).

```mermaid
graph LR
    START([start]) --> sample
    subgraph Coder["Coder agent (independent samples, no history)"]
        sample
    end
    subgraph Executor["Executor (deterministic sandbox, no LLM)"]
        execute
    end
    sample --> execute
    execute -- "resample" --> sample
    execute -- "done: pass or k exhausted" --> FINISH([end])
```

### C1 — raw-feedback repair (no diagnosis)

```mermaid
graph LR
    START([start]) --> generate
    subgraph Coder["Coder agent (full history)"]
        generate
        repair
    end
    subgraph Executor["Executor (deterministic sandbox, no LLM)"]
        execute
    end
    generate --> execute
    execute -- "fail" --> repair
    repair --> execute
    execute -- "done: pass or budget" --> FINISH([end])
```

### C2 — free-form self-diagnosis (diagnosis inside the Coder's thread)

```mermaid
graph LR
    START([start]) --> generate
    subgraph Coder["Coder agent (full history) — self-diagnosis"]
        generate
        diagnose["diagnose (free text)"]
        repair
    end
    subgraph Executor["Executor (deterministic sandbox, no LLM)"]
        execute
    end
    generate --> execute
    execute -- "fail" --> diagnose
    diagnose --> repair
    repair --> execute
    execute -- "done: pass or budget" --> FINISH([end])
```

### C3 — structured self-RCA (schema-constrained, still inside the Coder)

```mermaid
graph LR
    START([start]) --> generate
    subgraph Coder["Coder agent (full history) — self-RCA"]
        generate
        rca["rca (fixed schema)"]
        repair
    end
    subgraph Executor["Executor (deterministic sandbox, no LLM)"]
        execute
    end
    generate --> execute
    execute -- "fail" --> rca
    rca --> repair
    repair --> execute
    execute -- "done: pass or budget" --> FINISH([end])
```

### C4 — independent structured RCA (diagnosis leaves the Coder: multi-agent)

```mermaid
graph LR
    START([start]) --> generate
    subgraph Coder["Coder agent (full history)"]
        generate
        repair
    end
    subgraph Analyzer["Analyzer agent (fresh context, artifact-only)"]
        analyze["analyze (fixed schema)"]
    end
    subgraph Executor["Executor (deterministic sandbox, no LLM)"]
        execute
    end
    generate --> execute
    execute -- "fail" --> analyze
    analyze --> repair
    repair --> execute
    execute -- "done: pass or budget" --> FINISH([end])
```

Reading the five figures as a sequence: the diagnosis box first does not
exist (C0/C1), then appears inside the Coder domain (C2), gains structure
(C3), and finally moves out into its own isolated agent (C4). The ladder is
the migration of that one box.

## Contrast structure

| Contrast | Isolates | Held constant |
|---|---|---|
| C1 − C0 | execution feedback vs equal-budget resampling | model, prompts, accounting |
| C2 − C1 | a separate diagnosis turn | information access, history |
| C3 − C2 | diagnostic structure (schema vs free text) | information set (self), call count |
| C4 − C3 | diagnoser independence (multi-agent step) | schema, model, call count |
| C3/C4 − C0 | headline cost-matched RQ2 comparisons | token budget (analysis-time matching) |

## Module responsibilities

| File | Responsibility |
|---|---|
| `state.py` | shared `TaskState`; per-attempt logs (code, error class, diagnosis, latency) |
| `llm.py` | provider-agnostic client; `chat_messages` multi-turn interface; `MockLLM` (records calls for invariant tests) |
| `data.py` | benchmark loader (EvalPlus preferred; fallback recorded per task) |
| `executor.py` | sandboxed execution + deterministic error taxonomy |
| `conditions/common.py` | shared nodes, budget router, `coder_history` (uniform history policy) |
| `conditions/c0–c4_*.py` | one graph per condition; contributes only its diagnosis construction |
| `runner.py` | CLI; per-task JSONL + per-run config |
| `tests/test_conditions.py` | offline tests incl. history-policy and C4-isolation invariants (8 tests) |

## Logging schema (reproducibility commitment)

Each JSONL record: `task_id`, `benchmark_source`, full run config, `passed`,
`iterations`, token counts, wall time, `attempts[]` (per-iteration
`error_class`, `feedback`, `diagnosis`, `latency_s`), `final_code`.

## Known pilot-scope limitations

- Sandbox is subprocess + timeout; Docker replaces it behind `run_tests`.
- Base-HumanEval fallback inflates pass rates; re-score with `evalplus.evaluate`.
- Oracle leakage (feedback from hidden tests) — fix scheduled before
  report-grade runs; see experiment_matrix.md, fairness rule 5.
- T = 0.6 proposed as the shared design constant, pending supervisor reply.
