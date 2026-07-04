"""Benchmark loading: HumanEval+ via EvalPlus, base HumanEval fallback.

Base tests inflate pass rates (Liu et al., 2023 — EvalPlus), so `source` is
recorded per task and final numbers must be re-scored with `evalplus.evaluate`.
LiveCodeBench / SWE-bench loaders will be added behind the same interface for
RQ3; conditions never know which benchmark they are running on.
"""
from __future__ import annotations

import gzip
import json
import pathlib
from typing import Dict, List

DATA_DIR = pathlib.Path(__file__).resolve().parents[2] / "data"


def _from_evalplus() -> List[Dict]:
    from evalplus.data import get_human_eval_plus
    return [{
        "task_id": tid, "prompt": p["prompt"], "entry_point": p["entry_point"],
        "test": p.get("test", ""), "source": "humaneval+",
    } for tid, p in get_human_eval_plus().items()]


def _from_local_jsonl() -> List[Dict]:
    rows = [json.loads(l) for l in
            gzip.open(DATA_DIR / "HumanEval.jsonl.gz", "rt")]
    return [{
        "task_id": r["task_id"], "prompt": r["prompt"],
        "entry_point": r["entry_point"], "test": r["test"],
        "source": "humaneval-base",
    } for r in rows]


def load_problems(n: int = 10, offset: int = 0) -> List[Dict]:
    try:
        problems = _from_evalplus()
    except Exception as e:
        print(f"[data] EvalPlus unavailable ({type(e).__name__}); "
              f"falling back to base HumanEval.")
        problems = _from_local_jsonl()
    return problems[offset:offset + n]
