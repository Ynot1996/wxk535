"""Offline end-to-end tests, ladder v3 (MockLLM, no API key).

Verifies per condition: pass/fail flow, budget respect, diagnosis logging,
and the v3 invariants — uniform full-history policy on the Coder side, and
C4's artifact-only isolated Analyzer context.

    PYTHONPATH=src python -m pytest tests/ -q
"""
import sys, pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

import json

from repairlab.data import load_problems
from repairlab.executor import classify_error
from repairlab.llm import MockLLM
from repairlab.runner import CONDITIONS, RESULTS_DIR, initial_state, run

CORRECT = """```python
from typing import List

def has_close_elements(numbers: List[float], threshold: float) -> bool:
    for i, a in enumerate(numbers):
        for j, b in enumerate(numbers):
            if i != j and abs(a - b) < threshold:
                return True
    return False
```"""

BROKEN = """```python
from typing import List

def has_close_elements(numbers: List[float], threshold: float) -> bool:
    return False  # deliberately wrong
```"""

RCA = ("ERROR_CLASS: logic\nLOCATION: return False\n"
       "ROOT_CAUSE: never compares elements.\n"
       "FIX_PLAN: compare all pairs against threshold.")


def _run_graph(condition, responses, max_iterations=3):
    llm = MockLLM(responses=responses)
    graph = CONDITIONS[condition](llm)
    problem = load_problems(n=1)[0]
    args = {"condition": condition, "max_iterations": max_iterations,
            "k": 4, "temperature": 0.0}
    final = graph.invoke(initial_state(problem, args),
                         config={"recursion_limit": 20})
    return final, llm


def test_c0_stops_at_first_pass():
    s = run("c0", n=1, k=4, mock_responses=[BROKEN, CORRECT], run_name="t_c0")
    rec = json.loads((RESULTS_DIR / "t_c0.jsonl").read_text().splitlines()[0])
    assert s["pass_rate"] == 1.0 and rec["n_attempts"] == 2


def test_c1_repairs_and_sees_full_history():
    final, llm = _run_graph("c1", [BROKEN, CORRECT])
    assert final["passed"]
    repair_call = llm.calls[-1]
    joined = " ".join(m["content"] for m in repair_call["messages"])
    assert "return False" in joined          # prior attempt visible
    assert "Execution result" in joined      # prior outcome visible


def test_c2_self_reflection_in_same_thread():
    final, llm = _run_graph("c2", [BROKEN, "I never compared elements.", CORRECT])
    assert final["passed"]
    diag_call = llm.calls[1]                  # generate, diagnose, repair
    assert diag_call["system"].startswith("You are an expert Python programmer")
    joined = " ".join(m["content"] for m in diag_call["messages"])
    assert "your implementation" in joined    # second-person self framing
    assert final["attempts"][1]["diagnosis"] == "I never compared elements."


def test_c3_self_rca_schema_and_history():
    final, llm = _run_graph("c3", [BROKEN, RCA, CORRECT])
    assert final["passed"]
    assert "ROOT_CAUSE:" in final["attempts"][1]["diagnosis"]
    rca_call = llm.calls[1]
    assert rca_call["system"].startswith("You are an expert Python programmer")
    assert any("Execution result" in m["content"]
               for m in rca_call["messages"])  # self diagnoser has history


def test_c4_analyzer_is_isolated_artifact_only():
    final, llm = _run_graph("c4", [BROKEN, RCA, CORRECT])
    assert final["passed"]
    analyze_call = llm.calls[1]
    assert "independent" in analyze_call["system"]        # distinct persona
    assert len(analyze_call["messages"]) == 1             # fresh context
    assert "not yours" in analyze_call["messages"][0]["content"]
    repair_call = llm.calls[2]
    assert any("independent reviewer" in m["content"]
               for m in repair_call["messages"])
    assert any("Execution result" in m["content"]
               for m in repair_call["messages"])          # coder keeps history


def test_budget_respected():
    final, _ = _run_graph("c1", [BROKEN, BROKEN, BROKEN, BROKEN],
                          max_iterations=2)
    assert not final["passed"] and final["iteration"] == 2


def test_error_classification():
    assert classify_error("AssertionError: ...", False) == "assertion_failure"
    assert classify_error("SyntaxError: invalid syntax", False) == "syntax_error"
    assert classify_error("TypeError: bad", False) == "exception:TypeError"
    assert classify_error("", True) == "timeout"


def test_loader_returns_n():
    assert len(load_problems(n=10)) == 10


def test_resume_skips_completed_and_appends():
    """Idempotency: rerunning the same run_name only executes missing tasks."""
    name = "t_resume"
    out = RESULTS_DIR / f"{name}.jsonl"
    out.unlink(missing_ok=True)
    (RESULTS_DIR / f"{name}.config.json").unlink(missing_ok=True)

    # first run: 2 tasks complete
    run("c0", n=2, k=1, mock_responses=[CORRECT], run_name=name)
    assert len(out.read_text().splitlines()) == 2

    # simulate post-crash rerun over a larger set: only 1 new task runs
    llm_probe = MockLLM(responses=[CORRECT])
    s = run("c0", n=3, k=1, mock_responses=[CORRECT], run_name=name)
    lines = out.read_text().splitlines()
    assert len(lines) == 3                      # appended, not truncated
    assert s["newly_run"] == 1                  # two were skipped
    ids = [json.loads(l)["task_id"] for l in lines]
    assert len(ids) == len(set(ids))            # no duplicates


def test_resume_tolerates_truncated_final_line():
    name = "t_resume_trunc"
    out = RESULTS_DIR / f"{name}.jsonl"
    out.unlink(missing_ok=True)
    (RESULTS_DIR / f"{name}.config.json").unlink(missing_ok=True)
    run("c0", n=2, k=1, mock_responses=[CORRECT], run_name=name)
    with open(out, "a") as f:
        f.write('{"task_id": "HumanEval/2", "pas')   # crash mid-write
    s = run("c0", n=3, k=1, mock_responses=[CORRECT], run_name=name)
    good = [l for l in out.read_text().splitlines()
            if l.strip().endswith("}")]
    assert s["newly_run"] == 1                  # corrupt line ignored -> rerun


def test_no_oracle_leakage_in_any_prompt():
    """Invariant: hidden-suite content never appears in any LLM prompt."""
    problem = load_problems(n=1)[0]
    hidden = problem["test"]
    # a distinctive line from the hidden suite (first assert-bearing line)
    marker = next(l.strip() for l in hidden.splitlines() if "assert" in l)
    final, llm = _run_graph("c1", [BROKEN, BROKEN, CORRECT])
    for call in llm.calls:
        joined = call["system"] + " ".join(m["content"] for m in call["messages"])
        assert marker not in joined
        assert "__RL_PASS__" not in joined


def test_feedback_comes_from_visible_examples():
    final, llm = _run_graph("c1", [BROKEN, CORRECT])
    failing_attempt = final["attempts"][0]
    assert failing_attempt["feedback_source"] in (
        "visible", "binary_no_examples", "binary_examples_pass", "self_error")
    if failing_attempt["feedback_source"] == "visible":
        assert "example" in failing_attempt["feedback"].lower()


def test_visible_extractor_handles_notation_zoo():
    """Regression: extractor must cover doctest, doctest-eq, and arrow forms."""
    from repairlab.executor import extract_visible_examples
    expectations = {125: 1, 126: 1, 127: 1, 128: 1}   # at least one example
    for offset, minimum in expectations.items():
        p = load_problems(n=1, offset=offset)[0]
        found = extract_visible_examples(p["prompt"], p["entry_point"])
        assert len(found) >= minimum, f"{p['task_id']}: no examples extracted"
