"""Report the contest-date span of the LiveCodeBench tasks actually studied.

Answers one question an examiner is likely to ask: "which dates does your
LiveCodeBench sample cover, and is it after the models' training cutoff?"

Read-only. Downloads nothing but the dataset release the loader already uses,
touches no result file, and re-derives the task set with the SAME filter chain
as benchmarks/livecodebench._to_task, so the reported dates describe exactly
the tasks that were run.

Usage:
    PYTHONPATH=src python scripts/lcb_task_dates.py
    PYTHONPATH=src python scripts/lcb_task_dates.py --n 63
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter

sys.path.insert(0, "src")

from repairlab.benchmarks import livecodebench as L  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=63,
                    help="how many tasks the main run took (lcb_main_run.sh)")
    ap.add_argument("--json", default="analysis/lcb_task_dates.json")
    a = ap.parse_args()

    rows = L._download_rows()
    print(f"rows in release ................ {len(rows)}")

    rows = sorted(rows, key=lambda r: str(r.get("question_id", "")))
    kept = []
    for r in rows:
        if L._to_task(r) is not None:
            kept.append(r)
    print(f"survive the filter chain ....... {len(kept)}")
    print(f"taken by the main run (--n) .... {a.n}")
    if len(kept) != a.n:
        print(f"  !! {len(kept) - a.n} task(s) survived filtering but were NOT run.")
        print("     The main run takes the first --n after sorting by str(question_id),")
        print("     so the sample is a prefix of that ordering, not the whole set.")
        print("     Say so if asked how the 63 were chosen.")
    else:
        print("  OK: the run used EVERY task that survives filtering "
              "(--n is the whole set, not a truncation).")

    sel = kept[:a.n]
    recs = [{"task_id": f"lcb/{r.get('question_id')}",
             "contest_date": str(r.get("contest_date", "")),
             "platform": r.get("platform", ""),
             "difficulty": r.get("difficulty", "")} for r in sel]

    dates = sorted(x["contest_date"] for x in recs if x["contest_date"])
    print(f"\ntasks with a contest_date ...... {len(dates)}/{len(recs)}")
    if dates:
        print(f"EARLIEST ....................... {dates[0]}")
        print(f"LATEST ......................... {dates[-1]}")
        print("\nby month:")
        for k, v in sorted(Counter(d[:7] for d in dates).items()):
            print(f"  {k}  {'#' * v} ({v})")
    print("\nby platform:  ", dict(Counter(x['platform'] for x in recs)))
    print("by difficulty:", dict(Counter(x['difficulty'] for x in recs)))

    with open(a.json, "w") as fh:
        json.dump(recs, fh, indent=1)
    print(f"\nwritten -> {a.json}")
    print("\nLlama 3.1 / 3.3 pretraining cutoff is December 2023. Tasks dated after")
    print("that are outside the training window; report the span, not a guarantee.")


if __name__ == "__main__":
    main()
