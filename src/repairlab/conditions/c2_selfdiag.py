"""C2 — free-form SELF-diagnosis before repair (Self-Refine lineage;
Madaan et al., 2023; Reflexion, Shinn et al., 2023).

Diagnoser information set: SELF. The diagnosis call happens inside the
Coder's own conversation thread (same persona, full attempt history,
second-person framing: "reflect on what went wrong in YOUR implementation").
The repair call then continues the same thread with the reflection appended.

C2 - C1 isolates the value of a separate diagnosis turn at all.
"""
from __future__ import annotations

from langgraph.graph import END, StateGraph

from ..llm import BaseLLM, extract_code
from ..state import TaskState
from .common import (CODER_SYSTEM, account, budget_router, coder_history,
                     make_execute, make_generate)

REFLECT_TURN = ("Before writing any code: reflect, in free-form plain text, "
                "on what went wrong in your implementation above and why. "
                "Do NOT write code in this reply.")

FIX_TURN = ("Now, using your reflection, provide the fully corrected "
            "implementation in a fenced Python code block.")


def build(llm: BaseLLM, shared=None):
    pending = {"diagnosis": ""}

    def diagnose(state: TaskState) -> dict:
        msgs = coder_history(state) + [{"role": "user", "content": REFLECT_TURN}]
        resp = llm.chat_messages(CODER_SYSTEM, msgs,
                                 temperature=state["temperature"])
        pending["diagnosis"] = resp.text.strip()
        return account(state, resp, "diagnoser", "diagnose")

    def repair(state: TaskState) -> dict:
        msgs = (coder_history(state)
                + [{"role": "user", "content": REFLECT_TURN},
                   {"role": "assistant", "content": pending["diagnosis"]},
                   {"role": "user", "content": FIX_TURN}])
        resp = llm.chat_messages(CODER_SYSTEM, msgs,
                                 temperature=state["temperature"])
        return {"current_code": extract_code(resp.text),
                "iteration": state["iteration"] + 1,
                **account(state, resp, "coder", "repair")}

    def take_diagnosis(state: TaskState) -> str:
        d, pending["diagnosis"] = pending["diagnosis"], ""
        return d

    g = StateGraph(TaskState)
    g.add_node("generate", make_generate(llm, shared))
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
