"""Shared nodes, prompts, and the uniform history policy (ladder v3).

Design invariants (the study's internal-validity guarantees):

1. Everything in this file is IDENTICAL across conditions — generation prompt,
   executor, budget check, token accounting, and the Coder-side history
   policy. Each condition module contributes ONLY its diagnosis construction.

2. UNIFORM HISTORY POLICY: in every repair condition (C1-C4), the Coder's
   repair call sees the FULL attempt history — every prior implementation and
   its execution result — reconstructed as a multi-turn conversation via
   `coder_history`. Conditions therefore differ only in (a) whether a
   diagnosis step exists, (b) its structure, and (c) the diagnoser's
   information set. History length is NOT a confound (Kamoi et al., 2024).

3. The Executor is a deterministic measuring instrument (fixed test suite,
   fixed timeout, fixed error taxonomy). It is never an agent: outcome
   measurement must be invariant across conditions.
"""
from __future__ import annotations

from typing import Dict, List

from ..executor import run_tests, run_visible
from ..llm import BaseLLM, extract_code
from ..state import TaskState

CODER_SYSTEM = ("You are an expert Python programmer. Implement or repair the "
                "requested function. When asked for code, respond with a "
                "single fenced Python code block containing the complete "
                "function and any helpers.")


def coder_history(state: TaskState) -> List[Dict[str, str]]:
    """Full-history conversation shared by all repair conditions.

    user: task -> assistant: attempt 1 -> user: execution result 1 -> ...
    Diagnosis exchanges are appended by the condition modules on top of this
    uniform base (they are the treatment; the base is held constant).
    """
    msgs: List[Dict[str, str]] = [{"role": "user", "content": state["prompt"]}]
    for a in state["attempts"]:
        msgs.append({"role": "assistant",
                     "content": f"```python\n{a['code']}\n```"})
        result = ("All tests passed." if a["passed"] else
                  f"Execution failed.\n```\n{a['feedback']}\n```")
        msgs.append({"role": "user", "content": f"Execution result:\n{result}"})
    return msgs


class _Replayed:
    """Stands in for an LLMResponse when an initial candidate is replayed.

    Carries the token counts and latency of the generation that actually
    happened, so a replayed condition is charged exactly what it would have
    been charged had it generated the candidate itself. Cost comparisons are
    therefore unaffected by the sharing.
    """

    def __init__(self, rec: Dict) -> None:
        self.text = rec["text"]
        self.prompt_tokens = rec["prompt_tokens"]
        self.completion_tokens = rec["completion_tokens"]
        self.latency_s = rec["latency_s"]


def make_generate(llm: BaseLLM, shared: Dict[str, Dict] | None = None):
    """Initial generation node — identical for every condition.

    With `shared`, the first candidate for a task is replayed from a
    pre-generated record instead of being sampled. This is off by default and
    does not touch the frozen ladder: it exists so that repair rate
    P(final pass | initial attempt failed) can be a controlled contrast, which
    requires the population entering a repair episode to be common to every
    condition. See the supplementary analysis in the report.
    """
    def generate(state: TaskState) -> dict:
        rec = (shared or {}).get(state["task_id"])
        if rec is not None:
            resp = _Replayed(rec)
            return {"current_code": extract_code(resp.text),
                    **account(state, resp, "coder", "generate")}
        resp = llm.chat_messages(CODER_SYSTEM,
                                 [{"role": "user", "content": state["prompt"]}],
                                 temperature=state["temperature"])
        return {"current_code": extract_code(resp.text),
                **account(state, resp, "coder", "generate")}
    return generate


def make_execute(diagnosis_getter=None):
    """Execution/monitor node — identical for every condition.

    Oracle-leakage control (fairness rule 5): the HIDDEN suite scores the
    attempt (passed, error_class) but its output never enters `feedback`;
    the feedback shown to models is derived from the VISIBLE channel only
    (docstring examples / the candidate's own crash / a binary message).
    """
    def execute(state: TaskState) -> dict:
        r = run_tests(state["current_code"], state["test"], state["entry_point"])
        if r.passed:
            feedback, source = "", ""
        else:
            feedback, source = run_visible(state["current_code"], state["prompt"], state["entry_point"])
        attempt = {
            "code": state["current_code"], "passed": r.passed,
            "error_class": r.error_class,          # measurement (hidden run)
            "feedback": feedback,                  # prompt-safe (visible only)
            "feedback_source": source,
            "diagnosis": diagnosis_getter(state) if diagnosis_getter else "",
            "latency_s": r.latency_s,
        }
        return {"passed": r.passed, "attempts": state["attempts"] + [attempt]}
    return execute


def budget_router(state: TaskState) -> str:
    if state["passed"] or state["iteration"] >= state["max_iterations"]:
        return "done"
    return "repair"


def account(state: TaskState, resp, role: str, step: str) -> dict:
    """Token/latency accounting — identical for every condition (invariant 1).

    Records the call individually as well as adding it to the running totals.
    The totals alone cannot price the diagnosis step: C3 and C4 buy a
    diagnosis that C1 does not, and a cost-matched comparison must be able to
    say how much of the extra spend that step is. `role` separates the Coder
    from the diagnoser; `step` separates initial generation from repair. Both
    are labels on an existing call — no prompt, call count or control flow
    changes, so the frozen ladder is untouched.

    Exactly one account() call per graph node: nodes see their own input
    state, so appending to `state["llm_calls"]` cannot drop a concurrent call.
    """
    call = {
        "iteration": state["iteration"],
        "role": role,
        "step": step,
        "prompt_tokens": resp.prompt_tokens,
        "completion_tokens": resp.completion_tokens,
        "latency_s": round(resp.latency_s, 4),
    }
    return {
        "total_prompt_tokens": state["total_prompt_tokens"] + resp.prompt_tokens,
        "total_completion_tokens": state["total_completion_tokens"] + resp.completion_tokens,
        "llm_calls": state["llm_calls"] + [call],
    }
