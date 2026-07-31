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

STATUS (2026-07-31): parsing logic below is written against the schema
lcb_probe.py printed in an earlier manual run (question_id, question_title,
platform, difficulty, contest_date, starter_code, metadata, public_test_cases,
private_test_cases). It has NOT been exercised against the real download in
this environment (no network access here). Before trusting real numbers:
run `python lcb_probe.py` once to confirm the schema hasn't drifted, then run
`pytest tests/test_livecodebench.py -k offline` (schema-independent, uses a
synthetic fixture) and finally `load_problems(n=3)` for real end-to-end.
Treat any pass rate from this loader as not evidential until that check runs.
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


def _build_check(private_cases: List[Tuple[tuple, object]]) -> str:
    """A `check(candidate)` function, source-compatible with executor.py's
    HIDDEN_HARNESS (`check({entry_point})` where entry_point is a bound
    method expression, e.g. 'Solution().twoSum')."""
    body = ["def check(candidate):"]
    if not private_cases:
        body.append("    pass  # no private tests parsed for this task")
    for args, expected in private_cases:
        body.append(f"    _got = candidate(*{args!r})")
        body.append(
            f"    assert _got == {expected!r}, "
            f"f'input={args!r} expected={expected!r} got=' + repr(_got)"
        )
    return "\n".join(body)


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
    return {
        "task_id": f"lcb/{row.get('question_id', row.get('question_title'))}",
        "prompt": _build_prompt(row.get("question_content", ""), starter,
                                public, method_name),
        "entry_point": entry_point,
        "test": _build_check(private),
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
