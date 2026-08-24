"""Experiment runner with checkpoint/resume (idempotent).

    python -m repairlab.runner --condition c3 --n 10 --offset 125 \
        --max-iterations 3 --temperature 0.6 --run-name pilot_c3

`--benchmark` selects the task source (default: humaneval); both loaders
share the same task-dict interface (task_id/prompt/entry_point/test/source),
so conditions never know which benchmark they are running on:

    python -m repairlab.runner --condition c1 --n 3 --benchmark livecodebench \
        --max-iterations 3 --temperature 0.6 --run-name lcb_smoke_c1

Resume semantics: if results/<run_name>.jsonl already exists, its completed
task_ids are loaded and skipped, and new records are APPENDED. The results
file is never truncated. Re-running the same command after a crash (rate
limit, network, paste error) therefore only executes the remaining tasks.
A fresh run requires a new --run-name or deleting the old file explicitly.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import time
from typing import List, Optional, Set

from .conditions import (c0_best_of_k, c1_traceback, c2_selfdiag,
                         c3_self_rca, c4_indep_rca)
from .data import load_problems as load_humaneval
from .benchmarks.livecodebench import load_problems as load_livecodebench
from .executor import TIMEOUT_S
from .llm import make_llm
from .state import TaskState

RESULTS_DIR = pathlib.Path(__file__).resolve().parents[2] / "results"

BENCHMARKS = {"humaneval": load_humaneval, "livecodebench": load_livecodebench}

CONDITIONS = {
    "c0": c0_best_of_k.build,
    "c1": c1_traceback.build,
    "c2": c2_selfdiag.build,
    "c3": c3_self_rca.build,
    "c4": c4_indep_rca.build,
}


def initial_state(problem: dict, args) -> TaskState:
    return TaskState(
        task_id=problem["task_id"], prompt=problem["prompt"],
        entry_point=problem["entry_point"], test=problem["test"],
        condition=args["condition"], max_iterations=args["max_iterations"],
        k=args["k"], temperature=args["temperature"],
        attempts=[], current_code=None, passed=False, iteration=0,
        total_prompt_tokens=0, total_completion_tokens=0, llm_calls=[],
    )


_REP_RE = re.compile(r"_s(\d+)(?:_|$)")


def parse_rep(run_name: str) -> Optional[int]:
    """Recover the repetition index from a run name (`..._s2_c3` -> 2).

    The repetition index is the unit the repeated-measures analysis groups on,
    so it must be a field in every record rather than something an analyst
    reconstructs from a filename: once files are concatenated into one frame
    the filename is gone, and a run whose repetition cannot be identified
    cannot contribute to a between-repetition mean or standard deviation.
    Parsed by default so existing run-name conventions keep working;
    overridable with --rep for run names that do not follow it.
    """
    m = _REP_RE.search(run_name or "")
    return int(m.group(1)) if m else None


def completed_task_ids(out_path: pathlib.Path) -> Set[str]:
    """Task ids already present in an existing results file.

    Tolerates a truncated final line (crash mid-write): unparseable lines
    are ignored, so the corresponding task simply reruns.
    """
    done: Set[str] = set()
    if not out_path.exists():
        return done
    for line in out_path.read_text().splitlines():
        try:
            done.add(json.loads(line)["task_id"])
        except (json.JSONDecodeError, KeyError):
            continue
    return done


def environment_fingerprint() -> dict:
    """Record WHICH Python and WHICH installed packages produced a run.

    Motivation (added 2026-08-16, after the fact). The sandbox is a subprocess
    that INHERITS this process's environment, so a candidate that imports a
    library succeeds or fails according to what happens to be installed at run
    time. That makes the installed set part of the measuring instrument, and it
    was not being recorded: a run collected weeks after another could differ in
    a way no later analysis could detect.

    The already-collected runs cannot be repaired retrospectively, but the gap
    is bounded and checkable from the data that exists: across all 17,495
    stored candidates the missing-module rate is 0.04-1.13% per cell, and the
    same module (scipy) is absent in both the July and the August runs, so no
    drift is observable over the collection window. This function closes the
    gap for anything collected from now on.

    Cheap by construction: the package list is hashed rather than stored, so a
    config file stays small, while `packages_sha256` still proves whether two
    runs saw the same environment. `packages` keeps the top-level names only
    (no versions) as a human-readable fallback; set REPAIRLAB_FULL_FREEZE=1 to
    store the fully pinned list instead.

    Never raises: a fingerprint is diagnostic metadata, and failing to collect
    it must not abort an eight-hour experiment.
    """
    import hashlib
    import platform
    import sys as _sys

    info = {"python": platform.python_version(),
            "implementation": platform.python_implementation(),
            "platform": platform.platform(),
            "executable": _sys.executable}
    try:
        from importlib import metadata as _md
        pinned = sorted(f"{d.metadata['Name']}=={d.version}"
                        for d in _md.distributions()
                        if d.metadata and d.metadata.get("Name"))
        info["packages_sha256"] = hashlib.sha256(
            "\n".join(pinned).encode()).hexdigest()
        info["n_packages"] = len(pinned)
        info["packages"] = (pinned if os.environ.get("REPAIRLAB_FULL_FREEZE")
                            else sorted({p.split("==")[0] for p in pinned}))
    except Exception as e:                      # diagnostic only - never fatal
        info["packages_error"] = f"{type(e).__name__}: {e}"
    return info


def run(condition: str, n: int, max_iterations: int = 3, k: int = 4,
        temperature: float = 0.6, offset: int = 0,
        mock_responses: Optional[List[str]] = None,
        run_name: Optional[str] = None,
        benchmark: str = "humaneval",
        rep: Optional[int] = None,
        shared_init: Optional[str] = None) -> dict:
    llm = make_llm(mock_responses)
    shared = None
    if shared_init:
        shared = json.loads(pathlib.Path(shared_init).read_text())
        print(f"[shared-init] replaying {len(shared)} initial candidates "
              f"from {shared_init}")
    graph = CONDITIONS[condition](llm, shared)
    problems = BENCHMARKS[benchmark](n=n, offset=offset)

    run_name = run_name or f"{condition}_{time.strftime('%Y%m%d_%H%M%S')}"
    RESULTS_DIR.mkdir(exist_ok=True)
    out_path = RESULTS_DIR / f"{run_name}.jsonl"

    done = completed_task_ids(out_path)
    todo = [p for p in problems if p["task_id"] not in done]
    if done:
        print(f"[resume] {run_name}: {len(done)} task(s) already complete, "
              f"{len(todo)} remaining")

    config = {"condition": condition, "n": n, "offset": offset,
              "max_iterations": max_iterations, "k": k,
              "temperature": temperature, "benchmark": benchmark,
              "model": os.environ.get("RL_MODEL", "mock"),
              "run_name": run_name,
              "rep": rep if rep is not None else parse_rep(run_name),
              "timeout_s": TIMEOUT_S,
              "shared_init": shared_init,
              # The sandbox inherits this environment, so it is part of the
              # instrument; see environment_fingerprint().
              "environment": environment_fingerprint(),
              "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S")}
    config_path = RESULTS_DIR / f"{run_name}.config.json"
    if not config_path.exists():
        config_path.write_text(json.dumps(config, indent=2))
    else:  # resume: warn if key parameters differ from the original run
        old = json.loads(config_path.read_text())
        drift = {p: (old.get(p), config[p])
                 for p in ("condition", "offset", "max_iterations", "k",
                           "temperature", "model", "benchmark")
                 if old.get(p) != config[p]}
        if drift:
            print(f"[resume][WARNING] config drift vs original run: {drift}")

    args = {"condition": condition, "max_iterations": max_iterations,
            "k": k, "temperature": temperature}
    limit = 6 + 3 * max(max_iterations, k)

    # a crash mid-write can leave a truncated line without a newline;
    # ensure we start appending on a fresh line so records never merge
    if out_path.exists() and out_path.stat().st_size > 0 \
            and not out_path.read_bytes().endswith(b"\n"):
        with open(out_path, "a") as f:
            f.write("\n")

    passed_new = 0
    with open(out_path, "a") as f:          # append: never truncate
        for p in todo:
            t0 = time.time()
            final = graph.invoke(initial_state(p, args),
                                 config={"recursion_limit": limit})
            record = {
                "task_id": p["task_id"],
                "benchmark_source": p["source"],
                **config,
                "passed": final["passed"],
                "iterations": final["iteration"],
                "n_attempts": len(final["attempts"]),
                "prompt_tokens": final["total_prompt_tokens"],
                "completion_tokens": final["total_completion_tokens"],
                "wall_time_s": round(time.time() - t0, 2),
                # Per-attempt code is retained. It was previously stripped,
                # which silently falsified state.py's reproducibility claim
                # that "diffs are derivable offline from the stored code of
                # consecutive attempts": with only final_code kept, what a
                # diagnosis actually changed cannot be recovered, and no
                # amount of later analysis can put it back.
                "attempts": final["attempts"],
                # Raw per-call log; prompt_tokens/completion_tokens above are
                # sums over it and are kept only for convenience.
                "llm_calls": final["llm_calls"],
                "final_code": final["current_code"],
            }
            f.write(json.dumps(record) + "\n")
            f.flush()                        # record survives a crash
            passed_new += final["passed"]
            ec = final["attempts"][-1]["error_class"] if final["attempts"] else "-"
            print(f"[{p['task_id']}] passed={final['passed']} "
                  f"iters={final['iteration']} last_error={ec or 'none'}")

    # summary over the FULL file (previous + new records)
    records = []
    for l in out_path.read_text().splitlines():
        try:
            records.append(json.loads(l))
        except json.JSONDecodeError:
            continue                         # truncated crash remnant
    summary = {"condition": condition, "n": len(records),
               "pass_rate": sum(r["passed"] for r in records) / max(len(records), 1),
               "newly_run": len(todo),
               "results_file": str(out_path)}
    print(json.dumps(summary, indent=2))
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--condition", choices=CONDITIONS, required=True)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--max-iterations", type=int, default=3)
    ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--temperature", type=float, default=0.6)
    ap.add_argument("--run-name", default=None)
    ap.add_argument("--benchmark", choices=BENCHMARKS, default="humaneval")
    ap.add_argument("--shared-init", default=None,
                    help="JSON file of pre-generated initial candidates, "
                         "replayed as every condition's first attempt")
    ap.add_argument("--rep", type=int, default=None,
                    help="repetition index; inferred from --run-name (_sN_) "
                         "when omitted")
    a = ap.parse_args()
    run(a.condition, a.n, a.max_iterations, a.k, a.temperature,
        offset=a.offset, run_name=a.run_name, benchmark=a.benchmark,
        rep=a.rep, shared_init=a.shared_init)


if __name__ == "__main__":
    main()
