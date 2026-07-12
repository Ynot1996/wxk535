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
Each attempt records `feedback_source` in {self_error, visible, binary}.

Error taxonomy (from the HIDDEN run; measurement only):
    syntax_error / assertion_failure / exception:<Type> / timeout / name_error
"""
from __future__ import annotations

import doctest
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from typing import List, Tuple

TIMEOUT_S = 15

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

def extract_visible_examples(prompt: str) -> List[Tuple[str, str]]:
    """Doctest examples from the task docstring -> [(expression, expected)].

    Only single-expression examples are kept (evaluable with eval); anything
    else is skipped. Deterministic, identical for every condition.
    """
    examples = []
    for ex in doctest.DocTestParser().get_examples(prompt):
        src = ex.source.strip()
        # doctest can swallow the closing docstring quotes into `want`;
        # the expected value is always the first line only
        want_lines = ex.want.strip().splitlines()
        want = want_lines[0].strip() if want_lines else ""
        if not want or want.startswith('"' * 3) or want.startswith("'" * 3):
            continue
        if "\n" in src:
            continue                      # single-line expressions only
        try:
            compile(src, "<visible>", "eval")
        except SyntaxError:
            continue
        examples.append((src, want))
    return examples


VISIBLE_CHECK = """\
try:
    _r = {expr}
    if repr(_r) != {want!r} and str(_r) != {want!r}:
        _failures.append("Example: {expr_esc}\\nExpected: {want_esc}\\nGot: " + repr(_r))
except Exception as _e:
    _failures.append("Example: {expr_esc}\\nRaised: " + type(_e).__name__ + ": " + str(_e))
"""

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


def run_visible(code: str, prompt: str) -> Tuple[str, str]:
    """Generate repair feedback from the visible channel only.

    -> (feedback_text, feedback_source in {self_error, visible, binary})
    """
    examples = extract_visible_examples(prompt)
    if not examples:
        return ("The implementation failed the test suite. No further "
                "details are available; re-examine the specification.",
                "binary")
    checks = "".join(
        VISIBLE_CHECK.format(expr=src, want=want,
                             expr_esc=src.replace("\\", "\\\\").replace('"', '\\"'),
                             want_esc=want.replace("\\", "\\\\").replace('"', '\\"'))
        for src, want in examples)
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
                "specification for unstated edge cases.", "binary")
    # candidate code crashed before any check ran: its own traceback is safe
    raw = (err or out).strip()
    tail = "\n".join(raw.splitlines()[-15:])
    return (tail or "The implementation failed to execute.", "self_error")
