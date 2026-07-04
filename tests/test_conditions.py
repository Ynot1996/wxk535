"""Offline end-to-end tests for all four conditions (MockLLM, no API key).

    PYTHONPATH=src python -m pytest tests/ -q
"""
import sys, pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

import json

from repairlab.data import load_problems
from repairlab.executor import classify_error
from repairlab.runner import RESULTS_DIR, run

# HumanEval/0: has_close_elements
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

DIAG = "ERROR_CLASS: logic\nLOCATION: return False\nROOT_CAUSE: never compares elements.\nFIX_PLAN: compare all pairs against threshold."


def test_c0_best_of_k_stops_at_first_pass():
    s = run("c0", n=1, k=4, mock_responses=[BROKEN, CORRECT],
            run_name="t_c0")
    assert s["pass_rate"] == 1.0
    rec = json.loads((RESULTS_DIR / "t_c0.jsonl").read_text().splitlines()[0])
    assert rec["n_attempts"] == 2          # early exit: no 3rd/4th sample


def test_c0_exhausts_k():
    s = run("c0", n=1, k=3, mock_responses=[BROKEN] * 5, run_name="t_c0k")
    rec = json.loads((RESULTS_DIR / "t_c0k.jsonl").read_text().splitlines()[0])
    assert s["pass_rate"] == 0.0 and rec["n_attempts"] == 3


def test_c1_traceback_repair():
    s = run("c1", n=1, max_iterations=3, mock_responses=[BROKEN, CORRECT],
            run_name="t_c1")
    assert s["pass_rate"] == 1.0


def test_c2_diagnose_then_repair_logs_diagnosis():
    s = run("c2", n=1, max_iterations=3,
            mock_responses=[BROKEN, "It never compares any elements.", CORRECT],
            run_name="t_c2")
    assert s["pass_rate"] == 1.0
    rec = json.loads((RESULTS_DIR / "t_c2.jsonl").read_text().splitlines()[0])
    assert rec["attempts"][1]["diagnosis"] == "It never compares any elements."


def test_c3_rca_schema_logged():
    s = run("c3", n=1, max_iterations=3,
            mock_responses=[BROKEN, DIAG, CORRECT], run_name="t_c3")
    assert s["pass_rate"] == 1.0
    rec = json.loads((RESULTS_DIR / "t_c3.jsonl").read_text().splitlines()[0])
    assert "ROOT_CAUSE:" in rec["attempts"][1]["diagnosis"]


def test_error_classification():
    assert classify_error("AssertionError: ...", False) == "assertion_failure"
    assert classify_error("SyntaxError: invalid syntax", False) == "syntax_error"
    assert classify_error("TypeError: unsupported operand", False) == "exception:TypeError"
    assert classify_error("", True) == "timeout"


def test_loader_returns_n():
    assert len(load_problems(n=10)) == 10
