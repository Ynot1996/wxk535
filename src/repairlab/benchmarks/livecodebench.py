"""LiveCodeBench loader — same task-dict interface as data.load_problems.

RQ3 (task-realism): LCB ships an explicit public/private test split that maps
directly onto the existing visible/hidden feedback channel (executor.py),
so — unlike the docstring in data.py originally speculated — NO changes to
executor.py are required. This loader does the work instead: it embeds the
public tests as doctest-style ">>> " examples inside `prompt` (so the
existing run_visible() extraction picks them up unmodified) and compiles the
private tests into a `check(candidate)` function inside `test` (so the
existing HIDDEN_HARNESS / run_tests() call path is unmodified).

Scope: CALL-BASED problems only (LCB rows with non-empty `starter_code`,
i.e. `class Solution: def method(self, ...)` submissions). STDIN-style
problems are dropped — mixing I/O protocols inside one condition ladder
would violate the fairness-checklist requirement that conditions differ
only in the feedback step, not in what "passing" means per task.

Source data: livecodebench/code_generation_lite on HuggingFace Hub. That
dataset repo ships a loading *script* that modern `datasets` refuses to
execute, so this pulls the underlying JSONL/parquet files directly with
huggingface_hub (same approach validated manually in lcb_probe.py at the
repo root).

STATUS (2026-08-16): VALIDATED. The schema above was confirmed against the
real download, the loader was exercised end-to-end, and the LiveCodeBench main
experiment is complete: 63 call-based tasks x 5 conditions x 3 repetitions x
2 models = 1,890 task-runs.

One defect was found and fixed after the first collection. The generated
scoring program embedded each expected value in the TEXT of an assertion
message, so any payload containing a brace or a quotation mark produced a
program that would not compile - and that task scored `syntax_error` for every
candidate, in every condition, whatever the model produced. Because the
instrument decided those outcomes rather than sampling them, they were
identical across repetitions, which also faked low run-to-run variance. The
anomaly that exposed it: 27 of 63 tasks (42.9%) returned an identical error in
all 15 cells, 16 of them `syntax_error`.

Two fixes followed, both below. The payload now sits in ONE string literal
iterated by a fixed loop (`_encode_cases` / `_CHECK_TMPL`), so the emitted
source has the same shape for every task and its compilability does not depend
on the test data. And `_to_task` admits a task only if its scoring program is
known to compile (the HARNESS INVARIANT). After the rebuild all 63 compile and
the instrument-level exclusion set is empty.

The 945 affected task-runs were quarantined under the old `lcb_main_*`
run-name namespace and re-collected under `lcb_v2_*`; the old files are
retained as the record the audit is computed from and are never mixed into
analysis. See docs/planning/experiment_log.md and scripts/lcb_harness_audit.py
(part C validates the oracle probe against a deliberately corrupted harness).

Re-validating after any change here: `pytest tests/test_livecodebench.py`
(offline, synthetic fixture, includes the brace/quotation-mark regression
tests), then `python lcb_probe.py` to confirm the upstream schema has not
drifted, then `load_problems(n=3)` for a real end-to-end check.
"""
from __future__ import annotations

import ast
import base64
import json
import pickle
import re
import zlib
from typing import Dict, List, Optional, Tuple

REPO = "livecodebench/code_generation_lite"


# --------------------------------------------------------------------------
# raw download (mirrors lcb_probe.py)
# --------------------------------------------------------------------------

def _download_rows(release: Optional[str] = None) -> List[Dict]:
    from huggingface_hub import hf_hub_download, list_repo_files

    files = [f for f in list_repo_files(REPO, repo_type="dataset")
             if f.endswith((".jsonl", ".jsonl.gz", ".parquet"))]
    if not files:
        raise RuntimeError(
            "no data files found in livecodebench/code_generation_lite; "
            "the repo layout may have changed — inspect manually with "
            "lcb_probe.py before editing this loader.")
    target = release or sorted(files)[-1]
    path = hf_hub_download(REPO, target, repo_type="dataset")

    if target.endswith(".parquet"):
        import pyarrow.parquet as pq
        return pq.read_table(path).to_pylist()
    opener = __import__("gzip").open if target.endswith(".gz") else open
    with opener(path, "rt") as fh:
        return [json.loads(l) for l in fh]


# --------------------------------------------------------------------------
# test-case decoding
# --------------------------------------------------------------------------

def _decode_tests(raw) -> List[Dict]:
    """public_test_cases is plain JSON; private_test_cases is usually
    base64+zlib+pickle. Try plain JSON first, then the encoded form, so the
    same helper works for either field regardless of which convention the
    current dataset release uses."""
    if isinstance(raw, list):
        return raw
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        pass
    return json.loads(pickle.loads(zlib.decompress(
        base64.b64decode(raw.encode("utf-8")))))


def _literal(text: str):
    """Parse one LCB test-case input/output line as a Python literal.
    Falls back to the raw stripped string if it isn't literal-evalable
    (e.g. a bare identifier or malformed line) rather than raising, since a
    single malformed test case shouldn't abort the whole task."""
    text = text.strip()
    try:
        return ast.literal_eval(text)
    except (ValueError, SyntaxError):
        return text


def _functional_cases(raw_tests) -> List[Tuple[tuple, object]]:
    """-> [(args_tuple, expected), ...] for testtype == 'functional' rows only."""
    cases = []
    for t in _decode_tests(raw_tests):
        if t.get("testtype", "functional") != "functional":
            continue
        args = tuple(_literal(line) for line in str(t["input"]).splitlines()
                     if line.strip())
        cases.append((args, _literal(t["output"])))
    return cases


# --------------------------------------------------------------------------
# entry point extraction
# --------------------------------------------------------------------------

_METHOD_RE = re.compile(r"def\s+(\w+)\s*\(\s*self\b")


def _entry_point(starter_code: str, metadata) -> Optional[str]:
    """-> 'Solution().methodName', or None if no method could be found.

    `metadata` is a JSON *string* in the real dataset (confirmed 2026-07-31
    against a live download: e.g. '{"func_name": "zigzagTraversal"}'), not a
    dict as originally assumed from the schema printout. Handle both so a
    future release that ships it as a real dict still works."""
    if isinstance(metadata, str):
        try:
            metadata = json.loads(metadata) if metadata.strip() else {}
        except json.JSONDecodeError:
            metadata = {}
    if isinstance(metadata, dict) and metadata.get("func_name"):
        return f"Solution().{metadata['func_name']}"
    m = _METHOD_RE.search(starter_code or "")
    return f"Solution().{m.group(1)}" if m else None


# --------------------------------------------------------------------------
# task-dict assembly
# --------------------------------------------------------------------------

def _build_prompt(question_content: str, starter_code: str,
                   public_cases: List[Tuple[tuple, object]],
                   method_name: str) -> str:
    """Embed public tests as real doctest examples so the existing
    run_visible() doctest.DocTestParser extraction needs no changes."""
    lines = [question_content.strip(), "", "```python", starter_code.strip(),
             "```", ""]
    for args, expected in public_cases[:5]:          # cap: keep prompts sane
        call = f"Solution().{method_name}({', '.join(repr(a) for a in args)})"
        lines.append(f">>> {call}")
        lines.append(repr(expected))
    return "\n".join(lines)


# Per-case wall budget for the hidden suite (seconds).
#
# LCB is competitive programming: a solution that is too slow is genuinely
# wrong, so a time-limit verdict is legitimate evidence and must be preserved.
# What is NOT legitimate is charging one budget to the WHOLE private suite, as
# a HumanEval-calibrated whole-program timeout does: under that scheme a task
# with many private cases exhausts the budget through case count rather than
# through any property of the candidate, so `timeout` stops being a statement
# about the code and becomes a statement about the instrument. In the
# contaminated lcb_main run, 73% of timeout attempts had passed every visible
# example, which is the signature of exactly that confound.
#
# Budgeting per case restores the intended meaning (this candidate is too slow
# on this input) and matches LCB's own per-test convention. The loop fails fast
# on the first breach: the verdict is already decided, and stopping there caps
# the cost of a slow candidate at one budget instead of TIMEOUT_S.
PER_CASE_TIMEOUT_S = 6.0

# Above this repr() size the readable-literal encoding is skipped for the
# pickle one. Purely an encoding/performance boundary: both branches are
# value-exact and validated at build time, so this cannot affect any score.
LITERAL_MAX_BYTES = 64 * 1024

_CHECK_TMPL = '''\
import ast as _ast, base64 as _b64, pickle as _pickle
import signal as _signal, zlib as _zlib
{cases_binding}

_PER_CASE_S = {per_case!r}


class RepairLabCaseTimeoutError(Exception):
    """Per-case wall-clock budget exceeded (executor maps this to `timeout`)."""


def _rl_on_alarm(_sig, _frm):
    raise RepairLabCaseTimeoutError(
        "candidate exceeded " + repr(_PER_CASE_S) + "s on a single test case")


try:
    _signal.signal(_signal.SIGALRM, _rl_on_alarm)
    _RL_TIMER = True
except (AttributeError, ValueError):
    _RL_TIMER = False           # no SIGALRM (non-Unix): fall back to no budget


def check(candidate):
    for _args, _expected in _CASES:
        if _RL_TIMER:
            _signal.setitimer(_signal.ITIMER_REAL, _PER_CASE_S)
        try:
            _got = candidate(*_args)
        finally:
            if _RL_TIMER:
                _signal.setitimer(_signal.ITIMER_REAL, 0)
        assert _got == _expected, (
            "input=" + repr(_args)
            + " expected=" + repr(_expected)
            + " got=" + repr(_got)
        )
'''

_EMPTY_CHECK = "def check(candidate):\n    pass  # no private tests parsed\n"

# Mirrors executor.HIDDEN_HARNESS's tail so the build-time compile check also
# catches a check() source that could swallow the trailing call line.
_CHECK_PROBE = "{test}\n\ncheck(lambda *a, **k: None)\n"


def _encode_cases(cases: List[Tuple[tuple, object]]) -> str:
    """-> a source line binding `_CASES` to `cases`.

    INVARIANT (regression guard, 2026-08-02): every byte derived from the test
    data is carried inside a SINGLE string literal produced by repr(). repr()
    of a str is always a valid Python string literal regardless of content, so
    braces, quotes, backslashes and newlines in a test value can no longer
    reach the parser as bare source text.

    The previous implementation interpolated repr(args)/repr(expected) into a
    *nested* f-string used as the assert message. Any expected value whose repr
    contained '{' or a quote character produced a check() that failed to
    compile, so the task was scored syntax_error for every candidate — a
    harness artefact indistinguishable from a model failure, and constant
    across repetitions (it manufactured false run-to-run agreement). 16 of the
    63 call-based LCB tasks were affected; see docs/planning/experiment_log.md.

    The ast.literal_eval path is preferred because the payload stays readable
    for debugging; the base64+pickle branch covers the residual cases
    literal_eval cannot round-trip (e.g. float('inf'), float('nan')). Both are
    validated at build time, so an unrepresentable payload is caught here
    rather than at scoring time.

    Payloads above LITERAL_MAX_BYTES skip the literal path entirely. LCB
    private suites reach multiple megabytes, and ast.literal_eval on a literal
    that size costs seconds per task — paid on every load, in every condition,
    in every repetition, for no scientific benefit (the readability argument
    only applies to payloads a human would actually read). pickle is exact and
    linear, so the large-payload branch is both faster and stricter.
    """
    if len(cases) * 64 <= LITERAL_MAX_BYTES:      # cheap pre-filter
        literal = repr(cases)
        if len(literal) <= LITERAL_MAX_BYTES:
            try:
                if ast.literal_eval(literal) == cases:
                    return f"_CASES = _ast.literal_eval({literal!r})"
            except (ValueError, SyntaxError, MemoryError, RecursionError):
                pass
    blob = base64.b64encode(zlib.compress(pickle.dumps(cases))).decode("ascii")
    decoded = pickle.loads(zlib.decompress(base64.b64decode(blob)))
    if decoded != cases:                          # build-time exactness check
        raise ValueError("test-case payload did not round-trip")
    return f"_CASES = _pickle.loads(_zlib.decompress(_b64.b64decode({blob!r})))"


def _build_check(private_cases: List[Tuple[tuple, object]]) -> str:
    """A `check(candidate)` function, source-compatible with executor.py's
    HIDDEN_HARNESS (`check({entry_point})` where entry_point is a bound
    method expression, e.g. 'Solution().twoSum').

    Data-driven rather than code-generated: the cases are a runtime value
    iterated by a fixed loop, so the emitted source is the same shape for
    every task and its compilability does not depend on the test data.
    """
    if not private_cases:
        return _EMPTY_CHECK
    return _CHECK_TMPL.format(cases_binding=_encode_cases(private_cases),
                              per_case=PER_CASE_TIMEOUT_S)


def _to_task(row: Dict) -> Optional[Dict]:
    starter = row.get("starter_code") or ""
    if not starter.strip():
        return None                                   # stdin-style: drop
    entry_point = _entry_point(starter, row.get("metadata"))
    if entry_point is None:
        return None
    method_name = entry_point.split(".", 1)[1]
    try:
        public = _functional_cases(row["public_test_cases"])
        private = _functional_cases(row["private_test_cases"])
    except Exception:
        return None                                   # unparseable test cases
    if not private:
        return None                                   # nothing to score against

    check_src = _build_check(private)
    # HARNESS INVARIANT: a task enters the study only if its scoring program is
    # known to compile. Without this, a harness-side compile failure is scored
    # as the candidate's syntax_error, which is a measurement artefact that
    # cannot be distinguished from a model failure post hoc. Dropping the task
    # is the conservative choice: it shrinks n (recorded, reportable) instead
    # of silently injecting deterministic false negatives into every condition.
    try:
        compile(_CHECK_PROBE.format(test=check_src), "<lcb-check>", "exec")
    except SyntaxError:
        return None

    return {
        "task_id": f"lcb/{row.get('question_id', row.get('question_title'))}",
        "prompt": _build_prompt(row.get("question_content", ""), starter,
                                public, method_name),
        "entry_point": entry_point,
        "test": check_src,
        "source": "livecodebench",
    }


def load_problems(n: int = 10, offset: int = 0,
                  release: Optional[str] = None) -> List[Dict]:
    rows = _download_rows(release)
    rows = sorted(rows, key=lambda r: str(r.get("question_id", "")))
    tasks = []
    for row in rows:
        t = _to_task(row)
        if t is not None:
            tasks.append(t)
    return tasks[offset:offset + n]
