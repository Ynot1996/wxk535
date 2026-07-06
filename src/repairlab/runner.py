"""Experiment runner.

    python -m repairlab.runner --condition c3 --n 10 --max-iterations 3 \
        --temperature 0.0 --run-name pilot_c3

Writes results/<run_name>.jsonl (one record per task) and
results/<run_name>.config.json (full run configuration) — together these are
the artefacts committed under experiments/ for runs that enter the report.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import time
from typing import List, Optional

from .conditions import (c0_best_of_k, c1_traceback, c2_selfdiag,
                         c3_self_rca, c4_indep_rca)
from .data import load_problems
from .llm import make_llm
from .state import TaskState

RESULTS_DIR = pathlib.Path(__file__).resolve().parents[2] / "results"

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


def run(condition: str, n: int, max_iterations: int = 3, k: int = 4,
        temperature: float = 0.0, offset: int = 0,
        mock_responses: Optional[List[str]] = None,
        run_name: Optional[str] = None) -> dict:
    llm = make_llm(mock_responses)
    graph = CONDITIONS[condition](llm)
    problems = load_problems(n=n, offset=offset)

    run_name = run_name or f"{condition}_{time.strftime('%Y%m%d_%H%M%S')}"
    RESULTS_DIR.mkdir(exist_ok=True)
    out_path = RESULTS_DIR / f"{run_name}.jsonl"

    config = {"condition": condition, "n": n, "offset": offset,
              "max_iterations": max_iterations, "k": k,
              "temperature": temperature,
              "model": os.environ.get("RL_MODEL", "mock"),
              "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S")}
    (RESULTS_DIR / f"{run_name}.config.json").write_text(
        json.dumps(config, indent=2))

    args = {"condition": condition, "max_iterations": max_iterations,
            "k": k, "temperature": temperature}
    # each iteration costs at most 3 graph steps (diagnose+repair+execute)
    limit = 6 + 3 * max(max_iterations, k)

    passed = 0
    with open(out_path, "w") as f:
        for p in problems:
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
            passed += final["passed"]
            ec = final["attempts"][-1]["error_class"] if final["attempts"] else "-"
            print(f"[{p['task_id']}] passed={final['passed']} "
                  f"iters={final['iteration']} last_error={ec or 'none'}")

    summary = {"condition": condition, "n": len(problems),
               "pass_rate": passed / max(len(problems), 1),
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
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--run-name", default=None)
    a = ap.parse_args()
    run(a.condition, a.n, a.max_iterations, a.k, a.temperature,
        offset=a.offset, run_name=a.run_name)


if __name__ == "__main__":
    main()
