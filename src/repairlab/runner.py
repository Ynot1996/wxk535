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
import time
from typing import List, Optional, Set

from .conditions import (c0_best_of_k, c1_traceback, c2_selfdiag,
                         c3_self_rca, c4_indep_rca)
from .data import load_problems as load_humaneval
from .benchmarks.livecodebench import load_problems as load_livecodebench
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
        total_prompt_tokens=0, total_completion_tokens=0,
    )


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


def run(condition: str, n: int, max_iterations: int = 3, k: int = 4,
        temperature: float = 0.6, offset: int = 0,
        mock_responses: Optional[List[str]] = None,
        run_name: Optional[str] = None,
        benchmark: str = "humaneval") -> dict:
    llm = make_llm(mock_responses)
    graph = CONDITIONS[condition](llm)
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
                "attempts": [{k2: v for k2, v in a.items() if k2 != "code"}
                             for a in final["attempts"]],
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
    a = ap.parse_args()
    run(a.condition, a.n, a.max_iterations, a.k, a.temperature,
        offset=a.offset, run_name=a.run_name, benchmark=a.benchmark)


if __name__ == "__main__":
    main()
