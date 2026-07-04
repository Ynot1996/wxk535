"""C3 — structured root-cause analysis before repair (core treatment).

Graph:  generate ──> execute ──┬─(pass | budget)──> END
                               └─(fail)──> rca ──> repair ──> execute ...

Identical call structure to C2 (one diagnosis call + one repair call per
iteration). The ONLY difference is that the diagnosis is constrained to a
fixed schema:

    ERROR_CLASS:  one of {syntax, logic, runtime-exception, timeout, other}
    LOCATION:     the specific line(s)/expression at fault
    ROOT_CAUSE:   one-sentence causal explanation (not a symptom restatement)
    FIX_PLAN:     the minimal change that addresses the root cause

Hence C3 − C2 isolates diagnostic *structure*; C3 − C1 isolates the full RCA
step; each contrast holds information access constant (Kamoi et al.'s
fairness requirement). The parsed schema fields are logged verbatim, enabling
the RQ1 analysis of where model-asserted error class agrees with the
executor's deterministic classification.
"""
from __future__ import annotations

from langgraph.graph import END, StateGraph

from ..llm import BaseLLM, extract_code
from ..state import TaskState
from .common import REPAIR_SYSTEM, account, budget_router, make_execute, make_generate

RCA_SYSTEM = ("You are an expert Python debugger performing root-cause "
              "analysis. Respond in EXACTLY this plain-text schema and "
              "nothing else. Do NOT write any code.\n"
              "ERROR_CLASS: <syntax | logic | runtime-exception | timeout | other>\n"
              "LOCATION: <the faulty line(s) or expression>\n"
              "ROOT_CAUSE: <one sentence: the underlying cause, not the symptom>\n"
              "FIX_PLAN: <one sentence: the minimal change that fixes the cause>")

RCA_TEMPLATE = """## Task
{prompt}

## Current (incorrect) implementation
```python
{code}
```

## Execution output
```
{feedback}
```

Produce the root-cause analysis in the required schema."""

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

## Root-cause analysis
{diagnosis}

Apply the FIX_PLAN above. Provide the fully corrected implementation in a \
fenced Python code block."""


def build(llm: BaseLLM):
    pending = {"diagnosis": ""}

    def rca(state: TaskState) -> dict:
        last = state["attempts"][-1]
        resp = llm.chat(RCA_SYSTEM,
                        RCA_TEMPLATE.format(prompt=state["prompt"],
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
    g.add_node("rca", rca)
    g.add_node("repair", repair)
    g.set_entry_point("generate")
    g.add_edge("generate", "execute")
    g.add_conditional_edges("execute", budget_router,
                            {"repair": "rca", "done": END})
    g.add_edge("rca", "repair")
    g.add_edge("repair", "execute")
    return g.compile()
