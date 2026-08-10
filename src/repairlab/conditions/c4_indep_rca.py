"""C4 — structured RCA by an INDEPENDENT diagnoser (multi-agent step).

Diagnoser information set: ISOLATED. The Analyzer runs in a FRESH context
with a distinct persona and sees only the artifact — task, current failing
code, execution output. It has no access to the Coder's generation history
or prior reasoning. Its schema-constrained RCA is then handed to the Coder,
whose repair call retains the full history (uniform policy).

C4 - C3 isolates diagnoser INDEPENDENCE (information isolation + role
separation, manipulated as a bundle; decomposition left to future work).
Same model, same schema, same call count as C3.
"""
from __future__ import annotations

from langgraph.graph import END, StateGraph

from ..llm import BaseLLM, extract_code
from ..state import TaskState
from .common import (CODER_SYSTEM, account, budget_router, coder_history,
                     make_execute, make_generate)

ANALYZER_SYSTEM = ("You are an expert Python debugger performing independent "
                   "root-cause analysis of code written by someone else. "
                   "Respond in EXACTLY this plain-text schema and nothing "
                   "else. Do NOT write code.\n"
                   "ERROR_CLASS: <syntax | logic | runtime-exception | timeout | other>\n"
                   "LOCATION: <the faulty line(s) or expression>\n"
                   "ROOT_CAUSE: <one sentence: the underlying cause, not the symptom>\n"
                   "FIX_PLAN: <one sentence: the minimal change that fixes the cause>")

ARTIFACT_TEMPLATE = """## Task
{prompt}

## Implementation under review (not yours)
```python
{code}
```

## Execution output
```
{feedback}
```

Produce the root-cause analysis in the required schema."""

FIX_TURN_TEMPLATE = ("An independent reviewer analysed your last failed "
                     "implementation:\n\n{diagnosis}\n\nApply the reviewer's "
                     "FIX_PLAN. Provide the fully corrected implementation in "
                     "a fenced Python code block.")


def build(llm: BaseLLM, shared=None):
    pending = {"diagnosis": ""}

    def analyze(state: TaskState) -> dict:
        last = state["attempts"][-1]
        user = ARTIFACT_TEMPLATE.format(prompt=state["prompt"],
                                        code=last["code"],
                                        feedback=last["feedback"])
        # Fresh, artifact-only context: NO coder_history here (by design).
        resp = llm.chat_messages(ANALYZER_SYSTEM,
                                 [{"role": "user", "content": user}],
                                 temperature=state["temperature"])
        pending["diagnosis"] = resp.text.strip()
        return account(state, resp, "diagnoser", "diagnose")

    def repair(state: TaskState) -> dict:
        fix_turn = FIX_TURN_TEMPLATE.format(diagnosis=pending["diagnosis"])
        msgs = coder_history(state) + [{"role": "user", "content": fix_turn}]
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
    g.add_node("analyze", analyze)
    g.add_node("repair", repair)
    g.set_entry_point("generate")
    g.add_edge("generate", "execute")
    g.add_conditional_edges("execute", budget_router,
                            {"repair": "analyze", "done": END})
    g.add_edge("analyze", "repair")
    g.add_edge("repair", "execute")
    return g.compile()
