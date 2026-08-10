"""C1 — repair with raw execution feedback, no diagnosis step.

(Self-Debugging lineage; Chen et al., 2023.)

The Coder sees the full attempt history (uniform policy, common.coder_history)
and is asked to fix directly. C1 - C0 isolates the value of execution feedback
itself; C2 - C1 isolates the value of adding a diagnosis turn.
"""
from __future__ import annotations

from langgraph.graph import END, StateGraph

from ..llm import BaseLLM, extract_code
from ..state import TaskState
from .common import (CODER_SYSTEM, account, budget_router, coder_history,
                     make_execute, make_generate)

FIX_TURN = ("Your last implementation failed with the execution output above. "
            "Provide the fully corrected implementation in a fenced Python "
            "code block.")


def build(llm: BaseLLM, shared=None):
    def repair(state: TaskState) -> dict:
        msgs = coder_history(state) + [{"role": "user", "content": FIX_TURN}]
        resp = llm.chat_messages(CODER_SYSTEM, msgs,
                                 temperature=state["temperature"])
        return {"current_code": extract_code(resp.text),
                "iteration": state["iteration"] + 1,
                **account(state, resp, "coder", "repair")}

    g = StateGraph(TaskState)
    g.add_node("generate", make_generate(llm, shared))
    g.add_node("execute", make_execute())
    g.add_node("repair", repair)
    g.set_entry_point("generate")
    g.add_edge("generate", "execute")
    g.add_conditional_edges("execute", budget_router,
                            {"repair": "repair", "done": END})
    g.add_edge("repair", "execute")
    return g.compile()
