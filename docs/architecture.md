# Pipeline Architecture

This document records the structure of the experimental substrate. It will
evolve into the *System Design* subsection of the Methodology chapter.

## Design invariant (internal validity)

All four conditions share the **same** generation node, execution node, budget
check, and token accounting, defined once in `src/repairlab/conditions/common.py`.
Each condition module contributes **only** its feedback/repair construction.
The feedback strategy is therefore the single independent variable; any change
to `common.py` invalidates cross-condition comparability and requires re-running
all conditions.

## Condition graphs

Generated from the compiled LangGraph objects
(`graph.get_graph().draw_mermaid()`), i.e. these reflect the executable code,
not a hand-drawn idealisation.

### C0 — best-of-k resampling (cost-matched control)

No information flows between samples; each is an independent draw at
temperature T. Stops at first pass or when k samples are exhausted.

```mermaid
graph TD;
    __start__([__start__]):::first
    sample(sample)
    execute(execute)
    __end__([__end__]):::last
    __start__ --> sample;
    execute -. done .-> __end__;
    execute -. resample .-> sample;
    sample --> execute;
```

### C1 — raw traceback repair (Self-Debugging; Chen et al., 2023)

The repair prompt receives task + failing code + raw traceback tail. No
diagnosis step.

```mermaid
graph TD;
    __start__([__start__]):::first
    generate(generate)
    execute(execute)
    repair(repair)
    __end__([__end__]):::last
    __start__ --> generate;
    execute -. done .-> __end__;
    execute -. repair .-> repair;
    generate --> execute;
    repair --> execute;
```

### C2 — free-form self-diagnosis (Self-Refine; Madaan et al., 2023)

Identical information access to C1, but an unconstrained diagnosis call
precedes each repair call.

```mermaid
graph TD;
    __start__([__start__]):::first
    generate(generate)
    execute(execute)
    diagnose(diagnose)
    repair(repair)
    __end__([__end__]):::last
    __start__ --> generate;
    diagnose --> repair;
    execute -. done .-> __end__;
    execute -. repair .-> diagnose;
    generate --> execute;
    repair --> execute;
```

### C3 — structured RCA (core treatment)

Identical call structure to C2; the diagnosis is constrained to a fixed
schema (ERROR_CLASS / LOCATION / ROOT_CAUSE / FIX_PLAN).

```mermaid
graph TD;
    __start__([__start__]):::first
    generate(generate)
    execute(execute)
    rca(rca)
    repair(repair)
    __end__([__end__]):::last
    __start__ --> generate;
    execute -. done .-> __end__;
    execute -. repair .-> rca;
    generate --> execute;
    rca --> repair;
    repair --> execute;
```

## Contrast structure

| Contrast | Isolates | Held constant |
|---|---|---|
| C1 − C0 | value of *any* execution feedback vs equal-budget resampling | model, prompts, budget accounting |
| C2 − C1 | value of a *separate diagnosis turn* | information shown (task, code, traceback) |
| C3 − C2 | value of diagnostic *structure* (schema vs free text) | call count per iteration, information shown |
| C3 − C0 | headline cost-matched RQ2 comparison | token budget (matched at analysis time) |

## Module responsibilities

| File | Responsibility (one line) |
|---|---|
| `state.py` | `TaskState`: the single shared state every node reads/writes; carries per-attempt logs |
| `llm.py` | Provider-agnostic LLM client (env-configured OpenAI-compatible endpoint) + `MockLLM` for offline tests |
| `data.py` | Benchmark loader: HumanEval+ via EvalPlus, base HumanEval fallback; records `source` per task |
| `executor.py` | Sandboxed subprocess execution + deterministic error taxonomy (syntax / assertion / exception:Type / timeout / name_error) |
| `conditions/common.py` | Shared generate/execute nodes, budget router, token accounting — the fairness guarantee |
| `conditions/c0–c3_*.py` | One graph per condition; each contributes only its feedback construction |
| `runner.py` | CLI; writes `results/<run>.jsonl` (per-task records incl. per-attempt error class & diagnosis) + `<run>.config.json` |
| `tests/test_conditions.py` | Offline end-to-end tests for all four conditions via MockLLM (7 tests) |

## Logging schema (reproducibility commitment)

Each JSONL record: `task_id`, `benchmark_source`, full run config (condition,
model, temperature, budgets), `passed`, `iterations`, token counts, wall time,
and an `attempts` array with per-iteration `error_class`, `feedback`,
`diagnosis`, `latency_s`, plus `final_code`. Diffs between consecutive
attempts are derivable offline from stored code.

## Known pilot-scope limitations

- Sandbox is subprocess + hard timeout; the Docker sandbox replaces the
  `subprocess.run` call behind the same `run_tests` signature.
- Base-HumanEval fallback inflates pass rates (Liu et al., 2023); final
  numbers must be re-scored with `evalplus.evaluate`.
- Temperature must be a single value shared by all conditions (C0 degenerates
  at T=0); the value is a pending methodological decision.
