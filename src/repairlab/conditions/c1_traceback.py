"""C1 — repair with raw execution feedback (Self-Debugging, Chen et al. 2023).

Graph:  generate ──> execute ──┬─(pass | budget)──> END
                               └─(fail)──> repair ──> execute ...

The repair prompt contains the task, the failing code, and the raw traceback
tail — nothing else. No diagnosis is requested. C3 − C1 therefore isolates
the marginal value of the structured RCA step over the same execution signal.
"""
from __future__ import annotations

from langgraph.graph import END, StateGraph

from ..llm import BaseLLM, extract_code
from ..state import TaskState
from .common import REPAIR_SYSTEM, account, budget_router, make_execute, make_generate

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

Provide the fully corrected implementation in a fenced Python code block."""


def build(llm: BaseLLM):
    def repair(state: TaskState) -> dict:
        last = state["attempts"][-1]
        resp = llm.chat(REPAIR_SYSTEM,
                        REPAIR_TEMPLATE.format(prompt=state["prompt"],
                                               code=last["code"],
                                               feedback=last["feedback"]),
                        temperature=state["temperature"])
        out = {"current_code": extract_code(resp.text),
               "iteration": state["iteration"] + 1}
        out.update(account(state, resp))
        return out

    g = StateGraph(TaskState)
    g.add_node("generate", make_generate(llm))
    g.add_node("execute", make_execute())
    g.add_node("repair", repair)
    g.set_entry_point("generate")
    g.add_edge("generate", "execute")
    g.add_conditional_edges("execute", budget_router,
                            {"repair": "repair", "done": END})
    g.add_edge("repair", "execute")
    return g.compile()
