"""C2 — free-form self-diagnosis before repair (Self-Refine, Madaan et al. 2023).

Graph:  generate ──> execute ──┬─(pass | budget)──> END
                               └─(fail)──> diagnose ──> repair ──> execute ...

The diagnose step sees the SAME information as C1's repair prompt (task, code,
raw traceback) but is asked for an unconstrained natural-language critique
before a separate repair call consumes it. C3 − C2 then isolates the value of
*structure* in the diagnosis (fixed schema vs free text) at matched call count;
C2 − C1 isolates the value of a separate diagnosis turn at all.

The diagnosis text is logged per-attempt (reproducibility commitment) and is
the raw material for the RQ1 qualitative error-class analysis.
"""
from __future__ import annotations

from langgraph.graph import END, StateGraph

from ..llm import BaseLLM, extract_code
from ..state import TaskState
from .common import REPAIR_SYSTEM, account, budget_router, make_execute, make_generate

DIAG_SYSTEM = ("You are an expert Python debugger. Analyse why the given "
               "implementation fails. Respond with a concise free-form "
               "analysis in plain text. Do NOT write any code.")

DIAG_TEMPLATE = """## Task
{prompt}

## Current (incorrect) implementation
```python
{code}
```

## Execution output
```
{feedback}
```

Explain what is wrong with this implementation."""

REPAIR_TEMPLATE = """The following function is incorrect.

## Task
{prompt}

## Current (incorrect) implementation
```python
{code}
```

## Execution output
```
{feedback}
```

## Diagnosis
{diagnosis}

Using the diagnosis above, provide the fully corrected implementation in a \
fenced Python code block."""


def build(llm: BaseLLM):
    pending = {"diagnosis": ""}  # carried into the next attempt record

    def diagnose(state: TaskState) -> dict:
        last = state["attempts"][-1]
        resp = llm.chat(DIAG_SYSTEM,
                        DIAG_TEMPLATE.format(prompt=state["prompt"],
                                             code=last["code"],
                                             feedback=last["feedback"]),
                        temperature=state["temperature"])
        pending["diagnosis"] = resp.text.strip()
        return account(state, resp)

    def repair(state: TaskState) -> dict:
        last = state["attempts"][-1]
        resp = llm.chat(REPAIR_SYSTEM,
                        REPAIR_TEMPLATE.format(prompt=state["prompt"],
                                               code=last["code"],
                                               feedback=last["feedback"],
                                               diagnosis=pending["diagnosis"]),
                        temperature=state["temperature"])
        out = {"current_code": extract_code(resp.text),
               "iteration": state["iteration"] + 1}
        out.update(account(state, resp))
        return out

    def take_diagnosis(state: TaskState) -> str:
        d, pending["diagnosis"] = pending["diagnosis"], ""
        return d

    g = StateGraph(TaskState)
    g.add_node("generate", make_generate(llm))
    g.add_node("execute", make_execute(diagnosis_getter=take_diagnosis))
    g.add_node("diagnose", diagnose)
    g.add_node("repair", repair)
    g.set_entry_point("generate")
    g.add_edge("generate", "execute")
    g.add_conditional_edges("execute", budget_router,
                            {"repair": "diagnose", "done": END})
    g.add_edge("diagnose", "repair")
    g.add_edge("repair", "execute")
    return g.compile()
