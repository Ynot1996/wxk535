"""C0 — best-of-k independent resampling (cost-matched control).

Graph:  sample ──(k not exhausted & not passed)──> sample ... ──> END

No feedback of any kind flows between samples: each is an independent draw at
temperature T. This is Olausson et al.'s (2024) cost-matched baseline — the
question every repair condition must beat is not "does repair help vs one
shot" but "does repair help vs spending the same tokens on fresh samples".

Implementation note: samples are drawn sequentially and stop at first pass.
This yields identical pass@k statistics to drawing all k upfront while making
token expenditure directly comparable to the repair conditions' early-exit
behaviour (both stop consuming budget on first success).
"""
from __future__ import annotations

from langgraph.graph import END, StateGraph

from ..llm import BaseLLM, extract_code
from ..state import TaskState
from .common import CODER_SYSTEM, _Replayed, account, make_execute


def build(llm: BaseLLM, shared=None):
    def sample(state: TaskState) -> dict:
        rec = (shared or {}).get(state["task_id"]) if state["iteration"] == 0 else None
        if rec is not None:
            # only the FIRST draw is shared; the remaining k-1 stay independent,
            # so C0 is still best-of-k and only its starting point is common
            resp = _Replayed(rec)
        else:
            resp = llm.chat(CODER_SYSTEM, state["prompt"],
                            temperature=state["temperature"])
        out = {"current_code": extract_code(resp.text),
               "iteration": state["iteration"] + 1}
        out.update(account(state, resp, "coder", "sample"))
        return out

    execute = make_execute()

    def router(state: TaskState) -> str:
        if state["passed"] or state["iteration"] >= state["k"]:
            return "done"
        return "resample"

    g = StateGraph(TaskState)
    g.add_node("sample", sample)
    g.add_node("execute", execute)
    g.set_entry_point("sample")
    g.add_edge("sample", "execute")
    g.add_conditional_edges("execute", router,
                            {"resample": "sample", "done": END})
    return g.compile()
