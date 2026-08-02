"""Sandboxed execution + error classification + oracle-leakage control.

Two separate test channels (fairness rule 5, experiment_matrix.md):

1. HIDDEN suite (`run_tests`): the benchmark's full test set. Used ONLY for
   scoring (passed / error_class). Its output NEVER reaches any prompt.
2. VISIBLE examples (`run_visible`): the `>>> ` doctest examples printed in
   the task's own docstring — information the model legitimately has. Their
   failures generate the repair feedback.

Feedback policy (deterministic, condition-independent):
- candidate code itself crashes (syntax/import/runtime before any test):
  its own traceback tail is shown (that is the candidate's output, not test
  content — safe);
- >=1 visible example fails: a report of up to 3 failing examples
  (expression / expected / got);
- all visible examples pass but the hidden suite fails (or no examples could
  be extracted): a binary message with no test content.
Each attempt records `feedback_source`:
    self_error           - candidate code crashed on its own
    visible              - >=1 docstring example fails (report shown)
    binary_no_examples   - task has no extractable examples
    binary_examples_pass - examples all pass; hidden suite still fails

Error taxonomy (from the HIDDEN run; measurement only):
    syntax_error / assertion_failure / exception:<Type> / timeout / name_error
"""
from __future__ import annotations

import doctest
import os
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from typing import List, Tuple

# Hard backstop for the whole scoring program (infinite loops, runaway memory).
#
# This is NOT the time limit a candidate is judged against. For HumanEval+ the
# two coincide: its suites are small, so the whole-program budget is effectively
# per-case and 15s has been used for every completed main-experiment run — do
# not change the default, it would invalidate cross-run comparability.
#
# LiveCodeBench suites are one to two orders of magnitude larger, so a
# whole-program budget there measures case count rather than candidate speed.
# The per-case budget lives inside the LCB check() itself
# (benchmarks/livecodebench.PER_CASE_TIMEOUT_S); this value only has to be
# loose enough not to pre-empt it, and is raised for LCB runs via the env var
# below (set in scripts/lcb_main_run.sh) so the HumanEval path is untouched.
TIMEOUT_S = int(os.environ.get("REPAIRLAB_TIMEOUT_S", "15"))

# Raised inside the LCB hidden harness when one test case exceeds its budget.
# Reported as `timeout` rather than `exception:...` so the error taxonomy means
# the same thing on both benchmarks.
_PER_CASE_TIMEOUT_MARKER = "RepairLabCaseTimeoutError"

HIDDEN_HARNESS = """\
{code}

{test}

check({entry_point})
print("__RL_PASS__")
"""

_EXC_RE = re.compile(r"^(\w+(?:Error|Exception|Warning|Interrupt))\b", re.M)


def classify_error(stderr: str, timed_out: bool) -> str:
    if timed_out:
        return "timeout"
    if _PER_CASE_TIMEOUT_MARKER in stderr:
        return "timeout"
    if "SyntaxError" in stderr or "IndentationError" in stderr:
        return "syntax_error"
    if "NameError" in stderr:
        return "name_error"
    if "AssertionError" in stderr:
        return "assertion_failure"
    matches = _EXC_RE.findall(stderr)
    if matches:
        return f"exception:{matches[-1]}"
    return "unknown_failure"


@dataclass
class ExecResult:
    passed: bool
    error_class: str
    feedback: str
    latency_s: float


def _run_program(program: str) -> Tuple[str, str, bool]:
    """Run a program in a sandboxed subprocess. -> (stdout, stderr, timed_out)"""
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
        f.write(program)
        path = f.name
    try:
        proc = subprocess.run([sys.executable, path], capture_output=True,
                              text=True, timeout=TIMEOUT_S)
        return proc.stdout, proc.stderr, False
    except subprocess.TimeoutExpired:
        return "", "", True


def run_tests(code: str, test: str, entry_point: str) -> ExecResult:
    """HIDDEN suite: scoring only. Feedback from here must never be shown."""
    t0 = time.time()
    out, err, timed_out = _run_program(
        HIDDEN_HARNESS.format(code=code, test=test, entry_point=entry_point))
    latency = time.time() - t0
    if timed_out:
        return ExecResult(False, "timeout",
                          f"Execution timed out after {TIMEOUT_S}s "
                          "(possible infinite loop).", latency)
    if "__RL_PASS__" in out:
        return ExecResult(True, "", "", latency)
    raw = (err or out).strip()
    tail = "\n".join(raw.splitlines()[-15:])
    return ExecResult(False, classify_error(raw, False),
                      tail or "Tests failed with no output.", latency)


# --------------------------- visible channel ---------------------------

_ARROW_RE_TMPL = r"^\s*({entry}\(.*\))\s*(?:➞|==>|=>|→)\s*(.+?)\s*$"
_EQ_RE_TMPL = r"^\s*({entry}\(.*\))\s*==\s*(.+?)\s*$"


def _compiles(text):
    try:
        compile(text, "<visible>", "eval")
        return True
    except SyntaxError:
        return False


def extract_visible_examples(prompt, entry_point):
    """Examples from the task docstring -> [(expr, expected, expected_is_expr)].

    Handles the notation zoo across HumanEval docstrings, deterministically
    and identically for every condition:
      1. doctest:            >>> f(x)  newline  result
      2. doctest-equality:   >>> f(x) == result        (no want line)
      3. arrow lines:        f(x) followed by an arrow and the result
      4. equality lines:     f(x) == result
    Only single-line, eval-compilable expressions are kept; tasks with no
    extractable examples fall back to the binary message downstream.
    """
    seen = set()
    examples = []

    def add(expr, want):
        expr, want = expr.strip(), want.strip()
        if not expr or not want or chr(10) in expr or expr in seen:
            return
        if not _compiles(expr):
            return
        seen.add(expr)
        examples.append((expr, want, _compiles(want)))

    for ex in doctest.DocTestParser().get_examples(prompt):
        src = ex.source.strip()
        want_lines = ex.want.strip().splitlines()
        want = want_lines[0].strip() if want_lines else ""
        if want and not want.startswith('"' * 3) and not want.startswith("'" * 3):
            add(src, want)                                   # form 1
        elif " == " in src:
            left, right = src.split(" == ", 1)
            add(left, right)                                 # form 2

    arrow_re = re.compile(_ARROW_RE_TMPL.format(entry=re.escape(entry_point)))
    eq_re = re.compile(_EQ_RE_TMPL.format(entry=re.escape(entry_point)))
    for line in prompt.splitlines():
        m = arrow_re.match(line) or eq_re.match(line)
        if m:
            add(m.group(1), m.group(2))                      # forms 3, 4
    return examples


def _build_check(expr, want, want_is_expr):
    """One try-block per example; repr-injection makes escaping bug-proof."""
    if want_is_expr:
        compare = ("    _w = (" + want + ")" + chr(10) +
                   "    _ok = (_r == _w) or (repr(_r) == repr(_w))" + chr(10))
    else:
        compare = ("    _ok = (repr(_r) == " + repr(want) +
                   ") or (str(_r) == " + repr(want) + ")" + chr(10))
    return (
        "try:" + chr(10) +
        "    _r = " + expr + chr(10) +
        compare +
        "    if not _ok:" + chr(10) +
        "        _failures.append('Example: ' + " + repr(expr) + " + chr(10) + "
        "'Expected: ' + " + repr(want) + " + chr(10) + 'Got: ' + repr(_r))" + chr(10) +
        "except Exception as _e:" + chr(10) +
        "    _failures.append('Example: ' + " + repr(expr) + " + chr(10) + "
        "'Raised: ' + type(_e).__name__ + ': ' + str(_e))" + chr(10)
    )


VISIBLE_HARNESS = """\
{code}

_failures = []
{checks}
if _failures:
    print("__RL_VIS_FAIL__")
    for _f in _failures[:3]:
        print(_f)
        print("---")
else:
    print("__RL_VIS_PASS__")
"""


def run_visible(code, prompt, entry_point):
    """Generate repair feedback from the visible channel only.

    -> (feedback_text, feedback_source in {self_error, visible, binary})
    """
    examples = extract_visible_examples(prompt, entry_point)
    if not examples:
        return ("The implementation failed the test suite. No further "
                "details are available; re-examine the specification.",
                "binary_no_examples")
    checks = "".join(_build_check(e, w, ie) for e, w, ie in examples)
    out, err, timed_out = _run_program(
        VISIBLE_HARNESS.format(code=code, checks=checks))
    if timed_out:
        return (f"Execution timed out after {TIMEOUT_S}s "
                "(possible infinite loop).", "self_error")
    if "__RL_VIS_FAIL__" in out:
        report = out.split("__RL_VIS_FAIL__", 1)[1].strip()
        return ("The implementation fails the following example(s) from the "
                "task description:\n" + report, "visible")
    if "__RL_VIS_PASS__" in out:
        return ("The implementation passes all examples shown in the task "
                "description but fails additional tests. Re-examine the "
                "specification for unstated edge cases.", "binary_examples_pass")
    # candidate code crashed before any check ran: its own traceback is safe
    raw = (err or out).strip()
    tail = "\n".join(raw.splitlines()[-15:])
    return (tail or "The implementation failed to execute.", "self_error")
