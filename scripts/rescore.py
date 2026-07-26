"""Two-stage rescoring against HumanEval+ (macOS-safe, subset-safe).

    PYTHONPATH=src python scripts/rescore.py results/pilot_c1.jsonl

Why not `evalplus.evaluate`: its sandbox calls resource.setrlimit(RLIMIT_AS),
unsupported on macOS, and its CLI requires all 164 tasks to be present. This
script instead uses the EvalPlus *data* (base_input / plus_input / atol /
canonical_solution) with our own subprocess sandbox — the same measuring
instrument the pipeline already uses — and scores only the tasks in the run.

Method (differential testing, as in Liu et al. 2023): expected outputs are
produced by running the canonical solution on each input; the candidate is
then run on the same inputs and compared with float tolerance. Reports
pass@1 on the base inputs and on base+plus (hardened) inputs.

The repair pipeline is untouched: this is post-hoc scoring only.
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tempfile

TIMEOUT_S = 30

RUNNER = r'''
import json, math, sys

{code}

def _cmp(a, b, atol):
    if isinstance(a, float) or isinstance(b, float):
        try:
            if math.isnan(a) and math.isnan(b):
                return True
        except TypeError:
            return False
        try:
            return abs(a - b) <= (atol if atol else 1e-6)
        except TypeError:
            return False
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_cmp(x, y, atol) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_cmp(a[k], b[k], atol) for k in a)
    return a == b

payload = json.loads(sys.stdin.read())
fn = {entry_point}
atol = payload["atol"]
out = []
for inp in payload["inputs"]:
    try:
        out.append(["ok", fn(*inp)])
    except BaseException as e:
        out.append(["err", type(e).__name__])
print("__RESCORE__" + json.dumps(out, default=str))
'''


def _exec(code: str, entry_point: str, inputs, atol) -> list | None:
    """Run `code` on every input; returns list of ['ok', value] / ['err', type]."""
    prog = RUNNER.format(code=code, entry_point=entry_point)
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
        f.write(prog)
        path = f.name
    try:
        proc = subprocess.run(
            [sys.executable, path], input=json.dumps(
                {"inputs": inputs, "atol": atol}, default=str),
            capture_output=True, text=True, timeout=TIMEOUT_S)
    except subprocess.TimeoutExpired:
        return None
    for line in proc.stdout.splitlines():
        if line.startswith("__RESCORE__"):
            return json.loads(line[len("__RESCORE__"):])
    return None


def _tolerant_eq(a, b, atol) -> bool:
    """Numeric-aware structural equality (int 2 == float 2.0; atol on floats)."""
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if a != a and b != b:                     # both NaN
            return True
        return abs(a - b) <= (atol if atol else 1e-6)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(
            _tolerant_eq(x, y, atol) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(
            _tolerant_eq(a[k], b[k], atol) for k in a)
    return a == b


def _matches(expected, got, atol) -> bool:
    if expected is None or got is None:
        return False
    if len(expected) != len(got):
        return False
    for e, g in zip(expected, got):
        if e[0] != g[0]:
            return False
        if e[0] == "err":
            continue                      # canonical also raised: acceptable
        if not _tolerant_eq(e[1], g[1], atol):
            return False
    return True


def main(run_file: str, max_plus_inputs: int = 200):
    from evalplus.data import get_human_eval_plus

    problems = get_human_eval_plus()
    run_path = pathlib.Path(run_file)
    records = [json.loads(l) for l in run_path.read_text().splitlines()]

    base_pass = plus_pass = scored = 0
    rows = []
    for r in records:
        tid, code = r["task_id"], (r["final_code"] or "")
        p = problems.get(tid)
        if p is None:
            print(f"[skip] {tid} not in HumanEval+")
            continue
        ep, atol = p["entry_point"], p.get("atol") or 0
        base_in = list(p["base_input"])
        plus_in = list(p["plus_input"])[:max_plus_inputs]

        canon = p["prompt"] + p["canonical_solution"]
        exp_base = _exec(canon, ep, base_in, atol)
        exp_plus = _exec(canon, ep, plus_in, atol) if plus_in else []
        got_base = _exec(code, ep, base_in, atol)
        got_plus = _exec(code, ep, plus_in, atol) if plus_in else []

        ok_base = _matches(exp_base, got_base, atol)
        ok_plus = ok_base and _matches(exp_plus, got_plus, atol)
        scored += 1
        base_pass += ok_base
        plus_pass += ok_plus
        disagree = bool(r["passed"]) != bool(ok_base)
        rows.append({"task_id": tid, "pipeline_passed": r["passed"],
                     "base": ok_base, "plus": ok_plus,
                     "pipeline_base_disagreement": disagree})
        flag = "  <-- DISAGREES with pipeline verdict" if disagree else ""
        print(f"{tid}: pipeline={r['passed']} base={ok_base} plus={ok_plus}{flag}")

    out_dir = pathlib.Path("rescore")
    out_dir.mkdir(exist_ok=True)
    summary = {
        "run": run_path.name,
        "condition": records[0].get("condition") if records else None,
        "n_scored": scored,
        "base_pass_at_1": round(base_pass / scored, 4) if scored else None,
        "plus_pass_at_1": round(plus_pass / scored, 4) if scored else None,
        "max_plus_inputs": max_plus_inputs,
        "n_pipeline_base_disagreements": sum(
            r["pipeline_base_disagreement"] for r in rows),
        "per_task": rows,
    }
    (out_dir / f"{run_path.stem}.rescore.json").write_text(
        json.dumps(summary, indent=2))
    print(json.dumps({k: v for k, v in summary.items() if k != "per_task"},
                     indent=2))
    return summary


if __name__ == "__main__":
    main(sys.argv[1])