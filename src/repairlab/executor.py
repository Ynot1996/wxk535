"""Sandboxed execution + error classification.

Two roles:
1. Environment probe: run candidate code against the hidden tests in a
   separate OS process with a hard timeout (pilot isolation; the Docker
   sandbox replaces the `subprocess.run` call behind the same signature).
2. Error taxonomy for RQ1 ("on which error classes are gains concentrated"):
   every failure is classified into a small, deterministic taxonomy so the
   per-condition breakdown is computable directly from the JSONL logs.

Taxonomy:
    syntax_error      — code does not parse/compile
    assertion_failure — runs but produces wrong output (logic error)
    exception:<Type>  — runtime exception (TypeError, IndexError, ...)
    timeout           — exceeded wall-clock budget (likely non-termination)
    name_error        — undefined names (split out: distinct repair dynamics)
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass

TIMEOUT_S = 15

HARNESS = """\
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


def run_tests(code: str, test: str, entry_point: str) -> ExecResult:
    program = HARNESS.format(code=code, test=test, entry_point=entry_point)
    t0 = time.time()
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
        f.write(program)
        path = f.name
    try:
        proc = subprocess.run([sys.executable, path], capture_output=True,
                              text=True, timeout=TIMEOUT_S)
        latency = time.time() - t0
        if "__RL_PASS__" in proc.stdout:
            return ExecResult(True, "", "", latency)
        raw = (proc.stderr or proc.stdout).strip()
        feedback = "\n".join(raw.splitlines()[-15:])
        return ExecResult(False, classify_error(raw, False),
                          feedback or "Tests failed with no output.", latency)
    except subprocess.TimeoutExpired:
        return ExecResult(False, "timeout",
                          f"Execution timed out after {TIMEOUT_S}s "
                          "(possible infinite loop).", time.time() - t0)
