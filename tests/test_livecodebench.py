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
import time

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


# ---------------------------------------------------------------------------
# regression: check() codegen must not depend on test-data content
#
# The pre-2026-08-02 _build_check() interpolated repr(args)/repr(expected) into
# a nested f-string used as the assert message. Any expected value whose repr
# contained '{' or a quote character produced a check() that failed to compile,
# so the task scored syntax_error for EVERY candidate — a deterministic false
# negative that also manufactured artificial agreement across repetitions.
# 16/63 call-based LCB tasks were affected in the contaminated lcb_main run.
# ---------------------------------------------------------------------------

# Each entry is an `expected` value that broke the old builder, plus a probe
# whose repr must survive the round trip exactly.
HOSTILE_EXPECTED = [
    {1: 2},                                   # dict -> '{1: 2}' -> brace
    {"a": {"b": [1, 2]}},                     # nested dict
    "has {braces} inside",                    # brace in a string
    "has 'single' quotes",                    # quote terminates the literal
    'has "double" quotes',
    "has \\ backslash and \n newline",
    [{"k": "v{"}, ("t", 1)],                  # mixed container + tuple
    ("tuple", "expected"),
    "",                                       # empty string
    [[]],
]


def _row_with_expected(value):
    """Synthetic row whose single private case expects `value`."""
    row = _synthetic_row()
    row["private_test_cases"] = json.dumps([
        {"input": "1", "output": repr(value), "testtype": "functional"},
    ])
    return row


def test_check_source_compiles_for_hostile_expected_values():
    for value in HOSTILE_EXPECTED:
        cases = [((1,), value)]
        src = lcb._build_check(cases)
        compile(lcb._CHECK_PROBE.format(test=src), "<t>", "exec")


def test_check_semantics_survive_hostile_expected_values():
    """Compiling is not enough: the decoded cases must be value-identical to
    the input, and check() must accept the right answer and reject a wrong one.
    """
    for value in HOSTILE_EXPECTED:
        cases = [((1,), value)]
        ns = {}
        exec(lcb._build_check(cases), ns)
        assert ns["_CASES"] == cases, f"round-trip lost data for {value!r}"
        ns["check"](lambda *_a: value)                     # correct -> no raise
        try:
            ns["check"](lambda *_a: "__definitely_wrong__")
        except AssertionError:
            pass
        else:
            raise AssertionError(f"check() failed to reject a wrong answer "
                                 f"for expected={value!r}")


def test_pickle_fallback_for_non_literal_values():
    """float('inf')/nan are not ast.literal_eval-able; the encoder must fall
    back to the pickle branch rather than emit a check() that crashes."""
    cases = [((1,), float("inf")), ((2,), [float("-inf")])]
    src = lcb._build_check(cases)
    assert "_pickle.loads" in src
    ns = {}
    exec(src, ns)
    assert ns["_CASES"] == cases
    ns["check"](lambda n: float("inf") if n == 1 else [float("-inf")])


def test_end_to_end_hostile_task_is_scored_not_dropped():
    """The full path (row -> task -> executor.run_tests) must score a correct
    candidate as passed when the expected value contains braces/quotes."""
    row = _row_with_expected({"a": "b{c}'d"})
    task = lcb._to_task(row)
    assert task is not None, "hostile task was dropped instead of scored"
    code = ("class Solution:\n"
            "    def twoSum(self, *a):\n"
            "        return {'a': \"b{c}'d\"}\n")
    res = executor.run_tests(code, task["test"], task["entry_point"])
    assert res.passed, res.feedback
    bad = executor.run_tests(
        "class Solution:\n    def twoSum(self, *a):\n        return None\n",
        task["test"], task["entry_point"])
    assert not bad.passed
    assert bad.error_class == "assertion_failure", bad.error_class


def test_uncompilable_check_causes_task_to_be_dropped():
    """Harness invariant: if a scoring program cannot be compiled, the task is
    excluded (recorded, reportable n loss) rather than silently scored as a
    candidate syntax_error in every condition."""
    original = lcb._build_check
    lcb._build_check = lambda cases: "def check(candidate):\n    (\n"
    try:
        assert lcb._to_task(_synthetic_row()) is None
    finally:
        lcb._build_check = original


def test_no_task_in_the_real_call_based_subset_is_a_harness_syntax_error():
    """Guards the specific failure observed in the contaminated run: no task
    dict may carry a check() that fails to compile."""
    for value in HOSTILE_EXPECTED:
        task = lcb._to_task(_row_with_expected(value))
        assert task is not None, f"dropped hostile-but-valid task {value!r}"
        compile(lcb._CHECK_PROBE.format(test=task["test"]), "<t>", "exec")


# ---------------------------------------------------------------------------
# per-case time budget (2026-08-02)
#
# Before this change the whole private suite shared executor.TIMEOUT_S, so a
# task could time out through case count rather than candidate speed. 73% of
# timeout attempts in the contaminated run had passed every visible example,
# which is the signature of that confound. The budget is now charged per case.
# ---------------------------------------------------------------------------

SLOW_SOLUTION = """\
import time


class Solution:
    def twoSum(self, *args):
        time.sleep(30)
        return [0, 1]
"""


def test_slow_candidate_is_classified_timeout_not_exception():
    task = lcb._to_task(_synthetic_row())
    res = executor.run_tests(SLOW_SOLUTION, task["test"], task["entry_point"])
    assert not res.passed
    assert res.error_class == "timeout", res.error_class


def test_per_case_budget_fails_fast():
    """A slow candidate must cost ~one budget, not TIMEOUT_S, and not one
    budget per case — otherwise the fix makes wall time worse, not better."""
    row = _synthetic_row()
    row["private_test_cases"] = json.dumps([
        {"input": "[2, 7, 11, 15]\n9", "output": "[0, 1]",
         "testtype": "functional"}] * 8)
    task = lcb._to_task(row)
    t0 = time.time()
    res = executor.run_tests(SLOW_SOLUTION, task["test"], task["entry_point"])
    elapsed = time.time() - t0
    assert res.error_class == "timeout"
    assert elapsed < lcb.PER_CASE_TIMEOUT_S * 3, (
        f"8 slow cases took {elapsed:.1f}s; expected ~one "
        f"{lcb.PER_CASE_TIMEOUT_S}s budget (fail-fast broken)")


def test_fast_candidate_unaffected_by_the_timer():
    """The budget must not leak into the pass path: many fast cases still pass
    even though their total would exceed a single case budget's worth of
    scheduling overhead."""
    row = _synthetic_row()
    row["private_test_cases"] = json.dumps([
        {"input": "[2, 7, 11, 15]\n9", "output": "[0, 1]",
         "testtype": "functional"}] * 200)
    task = lcb._to_task(row)
    res = executor.run_tests(CORRECT_SOLUTION, task["test"], task["entry_point"])
    assert res.passed, res.feedback


def test_timeout_marker_maps_onto_the_shared_taxonomy():
    """`timeout` must mean the same thing on both benchmarks, so the per-case
    breach may not surface as exception:RepairLabCaseTimeoutError."""
    trace = ("Traceback (most recent call last):\n"
             "  ...\n"
             "RepairLabCaseTimeoutError: candidate exceeded 6.0s\n")
    assert executor.classify_error(trace, False) == "timeout"



# ---------------------------------------------------------------------------
# The oracle probe and its negative control (scripts/lcb_harness_audit.py,
# parts C and D). Reproduced here offline so a reader can verify the claim
# "the oracle failed when the harness was deliberately corrupted" without
# downloading LiveCodeBench: the probe's sensitivity is a property of the
# generated check(), not of the real task set.
# ---------------------------------------------------------------------------
import importlib.util as _ilu

_AUDIT = _ilu.module_from_spec(
    _ilu.spec_from_file_location(
        "lcb_harness_audit",
        pathlib.Path(__file__).resolve().parents[1]
        / "scripts" / "lcb_harness_audit.py"))
_AUDIT.__spec__.loader.exec_module(_AUDIT)

_PROBE_SUITES = {
    "syn/plain": [((1, 2), 3), ((5, 5), 10)],
    "syn/brace": [((1,), "{'a': 1}"), ((2,), "}{")],
    "syn/quote": [((1,), 'he said "hi"'), ((2,), "it's")],
    "syn/list": [(([1, 2],), [2, 1]), (([],), [])],
}


def _probe_tasks():
    return [{"task_id": tid, "test": lcb._build_check(cases),
             "entry_point": "Solution().f"}
            for tid, cases in _PROBE_SUITES.items()]


def test_oracle_passes_and_noop_fails_on_the_real_harness():
    """Part C's premise: the probe agrees with the suite, a null candidate
    does not. Without the second half, 'the oracle passes' is compatible
    with a scorer that accepts anything."""
    for t in _probe_tasks():
        assert executor.run_tests(_AUDIT._ORACLE_CANDIDATE, t["test"],
                                  t["entry_point"]).passed, t["task_id"]
        assert not executor.run_tests(_AUDIT._NOOP_CANDIDATE, t["test"],
                                      t["entry_point"]).passed, t["task_id"]


def test_negative_control_flips_the_verdict_in_both_directions():
    """Part D: neutering the single comparison must let the no-op through,
    and forcing it to fail must reject the oracle. If either mutation left
    the verdict unchanged, the scorer would not be measuring the candidate."""
    assert _AUDIT.audit_negative_control(_probe_tasks(), executor) == 0


def test_negative_control_detects_template_drift():
    """The control must not go vacuously green if _CHECK_TMPL changes and the
    mutation stops applying — a silent no-op mutation would 'validate'
    anything."""
    drifted = [{"task_id": "syn/drift",
                "test": "def check(candidate):\n    pass\n",
                "entry_point": "Solution().f"}]
    assert _AUDIT.audit_negative_control(drifted, executor) == 1


if __name__ == "__main__":
    test_entry_point_and_shape()
    test_hidden_channel_scores_correct_and_buggy_solutions()
    test_visible_channel_extracts_public_example()
    test_stdin_only_rows_are_dropped()
    test_entry_point_falls_back_to_regex_when_metadata_empty()
    test_entry_point_accepts_dict_metadata_too()
    test_check_source_compiles_for_hostile_expected_values()
    test_check_semantics_survive_hostile_expected_values()
    test_pickle_fallback_for_non_literal_values()
    test_end_to_end_hostile_task_is_scored_not_dropped()
    test_uncompilable_check_causes_task_to_be_dropped()
    test_no_task_in_the_real_call_based_subset_is_a_harness_syntax_error()
    test_slow_candidate_is_classified_timeout_not_exception()
    test_per_case_budget_fails_fast()
    test_fast_candidate_unaffected_by_the_timer()
    test_timeout_marker_maps_onto_the_shared_taxonomy()
    test_oracle_passes_and_noop_fails_on_the_real_harness()
    test_negative_control_flips_the_verdict_in_both_directions()
    test_negative_control_detects_template_drift()
    print("all offline livecodebench tests passed")
