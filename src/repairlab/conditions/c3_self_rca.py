"""C3 — structured SELF root-cause analysis before repair.

Diagnoser information set: SELF (identical to C2: same thread, same persona,
full history, second-person framing). The ONLY difference from C2 is that the
reflection is constrained to a fixed RCA schema:

    ERROR_CLASS / LOCATION / ROOT_CAUSE / FIX_PLAN

C3 - C2 therefore isolates the value of diagnostic STRUCTURE at matched
information access and call count.
"""
from __future__ import annotations

from langgraph.graph import END, StateGraph

from ..llm import BaseLLM, extract_code
from ..state import TaskState
from .common import (CODER_SYSTEM, account, budget_router, coder_history,
                     make_execute, make_generate)

RCA_TURN = ("Before writing any code: perform a root-cause analysis of your "
            "failed implementation above. Respond in EXACTLY this plain-text "
            "schema and nothing else. Do NOT write code in this reply.\n"
            "ERROR_CLASS: <syntax | logic | runtime-exception | timeout | other>\n"
            "LOCATION: <the faulty line(s) or expression>\n"
            "ROOT_CAUSE: <one sentence: the underlying cause, not the symptom>\n"
            "FIX_PLAN: <one sentence: the minimal change that fixes the cause>")

FIX_TURN = ("Now apply your FIX_PLAN. Provide the fully corrected "
            "implementation in a fenced Python code block.")


def build(llm: BaseLLM, shared=None):
    pending = {"diagnosis": ""}

    def rca(state: TaskState) -> dict:
        msgs = coder_history(state) + [{"role": "user", "content": RCA_TURN}]
        resp = llm.chat_messages(CODER_SYSTEM, msgs,
                                 temperature=state["temperature"])
        pending["diagnosis"] = resp.text.strip()
        return account(state, resp, "diagnoser", "diagnose")

    def repair(state: TaskState) -> dict:
        msgs = (coder_history(state)
                + [{"role": "user", "content": RCA_TURN},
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
    g.add_node("rca", rca)
    g.add_node("repair", repair)
    g.set_entry_point("generate")
    g.add_edge("generate", "execute")
    g.add_conditional_edges("execute", budget_router,
                            {"repair": "rca", "done": END})
    g.add_edge("rca", "repair")
    g.add_edge("repair", "execute")
    return g.compile()
