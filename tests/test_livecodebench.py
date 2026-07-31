"""Offline validation for the LiveCodeBench loader (no network required).

Uses a synthetic row shaped like the real dataset schema (per lcb_probe.py's
manual output: question_id, question_title, starter_code, metadata,
public_test_cases, private_test_cases) to check that _to_task() produces a
task dict the EXISTING executor.py can score unchanged — i.e. run_visible()
correctly extracts the embedded doctest examples, and run_tests() correctly
scores a correct vs. a buggy candidate against the compiled check().

This does NOT validate the real HuggingFace schema hasn't drifted — that
requires `python lcb_probe.py` against a live download.
"""
import json
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from repairlab.benchmarks import livecodebench as lcb
from repairlab import executor


def _synthetic_row():
    return {
        "question_id": "test-two-sum",
        "question_title": "Two Sum",
        "question_content": "Given nums and target, return indices of the "
                             "two numbers that add up to target.",
        "starter_code": "class Solution:\n"
                         "    def twoSum(self, nums, target):\n"
                         "        pass\n",
        # real dataset ships this as a JSON *string*, not a dict
        # (confirmed 2026-07-31 against a live download) — match that here.
        "metadata": json.dumps({"func_name": "twoSum"}),
        "public_test_cases": json.dumps([
            {"input": "[2, 7, 11, 15]\n9", "output": "[0, 1]",
             "testtype": "functional"},
        ]),
        "private_test_cases": json.dumps([
            {"input": "[2, 7, 11, 15]\n9", "output": "[0, 1]",
             "testtype": "functional"},
            {"input": "[3, 2, 4]\n6", "output": "[1, 2]",
             "testtype": "functional"},
        ]),
    }


CORRECT_SOLUTION = """\
class Solution:
    def twoSum(self, nums, target):
        for i in range(len(nums)):
            for j in range(i + 1, len(nums)):
                if nums[i] + nums[j] == target:
                    return [i, j]
"""

BUGGY_SOLUTION = """\
class Solution:
    def twoSum(self, nums, target):
        return [0, 0]
"""


def test_entry_point_and_shape():
    task = lcb._to_task(_synthetic_row())
    assert task is not None
    assert task["entry_point"] == "Solution().twoSum"
    assert task["source"] == "livecodebench"
    assert ">>> Solution().twoSum([2, 7, 11, 15], 9)" in task["prompt"]


def test_hidden_channel_scores_correct_and_buggy_solutions():
    task = lcb._to_task(_synthetic_row())
    ok = executor.run_tests(CORRECT_SOLUTION, task["test"], task["entry_point"])
    bad = executor.run_tests(BUGGY_SOLUTION, task["test"], task["entry_point"])
    assert ok.passed, ok.feedback
    assert not bad.passed
    assert bad.error_class == "assertion_failure"


def test_visible_channel_extracts_public_example():
    task = lcb._to_task(_synthetic_row())
    feedback, source = executor.run_visible(
        BUGGY_SOLUTION, task["prompt"], "twoSum")
    assert source == "visible"
    assert "Solution().twoSum" in feedback


def test_stdin_only_rows_are_dropped():
    row = _synthetic_row()
    row["starter_code"] = ""
    assert lcb._to_task(row) is None


def test_entry_point_falls_back_to_regex_when_metadata_empty():
    # real data: stdin-only rows ship metadata == "{}" (empty JSON string)
    row = _synthetic_row()
    row["metadata"] = "{}"
    task = lcb._to_task(row)
    assert task is not None
    assert task["entry_point"] == "Solution().twoSum"


def test_entry_point_accepts_dict_metadata_too():
    # future-proofing: if a later release ships metadata as a real dict
    row = _synthetic_row()
    row["metadata"] = {"func_name": "twoSum"}
    task = lcb._to_task(row)
    assert task is not None
    assert task["entry_point"] == "Solution().twoSum"


if __name__ == "__main__":
    test_entry_point_and_shape()
    test_hidden_channel_scores_correct_and_buggy_solutions()
    test_visible_channel_extracts_public_example()
    test_stdin_only_rows_are_dropped()
    test_entry_point_falls_back_to_regex_when_metadata_empty()
    test_entry_point_accepts_dict_metadata_too()
    print("all offline livecodebench tests passed")
