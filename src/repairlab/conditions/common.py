"""Shared nodes and prompts.

Design invariant (the study's internal-validity guarantee): everything in this
file is IDENTICAL across conditions — generation prompt, executor, budget
check, token accounting. Each condition module contributes ONLY its feedback/
repair construction. Any future change here must be re-run for all conditions.
"""
from __future__ import annotations

from ..executor import run_tests
from ..llm import BaseLLM, extract_code
from ..state import TaskState

GEN_SYSTEM = ("You are an expert Python programmer. Implement the requested "
              "function. Respond with a single fenced Python code block "
              "containing the complete function and any helpers. "
              "No explanations.")

REPAIR_SYSTEM = ("You are an expert Python programmer and debugger. Respond "
                 "with a single fenced Python code block containing the "
                 "complete corrected implementation.")


def make_generate(llm: BaseLLM):
    """Initial generation node — identical for every condition."""
    def generate(state: TaskState) -> dict:
        resp = llm.chat(GEN_SYSTEM, state["prompt"],
                        temperature=state["temperature"])
        return {
            "current_code": extract_code(resp.text),
            "total_prompt_tokens": state["total_prompt_tokens"] + resp.prompt_tokens,
            "total_completion_tokens": state["total_completion_tokens"] + resp.completion_tokens,
        }
    return generate


def make_execute(diagnosis_getter=None):
    """Execution/monitor node — identical for every condition.

    diagnosis_getter: optional fn(state)->str so C2/C3 can attach the
    diagnosis that *preceded* this attempt to the attempt record.
    """
    def execute(state: TaskState) -> dict:
        r = run_tests(state["current_code"], state["test"], state["entry_point"])
        attempt = {
            "code": state["current_code"], "passed": r.passed,
            "error_class": r.error_class, "feedback": r.feedback,
            "diagnosis": diagnosis_getter(state) if diagnosis_getter else "",
            "latency_s": r.latency_s,
        }
        return {"passed": r.passed, "attempts": state["attempts"] + [attempt]}
    return execute


def budget_router(state: TaskState) -> str:
    """Analyze step shared by all repair conditions: pass/fail + budget."""
    if state["passed"] or state["iteration"] >= state["max_iterations"]:
        return "done"
    return "repair"


def account(state: TaskState, resp) -> dict:
    return {
        "total_prompt_tokens": state["total_prompt_tokens"] + resp.prompt_tokens,
        "total_completion_tokens": state["total_completion_tokens"] + resp.completion_tokens,
    }
