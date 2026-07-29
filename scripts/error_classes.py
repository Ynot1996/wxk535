"""RQ1 mechanism table: repair rate stratified by first-failure error class.

    PYTHONPATH=src python scripts/error_classes.py

Reads analysis/summary.json (from scripts/analyse.py) and writes
analysis/error_classes.md: for each model, a condition x error-class table of
repair rates with episode counts, plus per-class marginals across conditions.
Answers the RQ1 sub-question "on which error classes are gains concentrated?"
"""
import json
import pathlib
from collections import defaultdict

OUT = pathlib.Path("analysis")
LADDER = ["c0", "c1", "c2", "c3", "c4"]
MIN_EPISODES = 5          # classes with fewer episodes are pooled into "other"


def main():
    summary = json.loads((OUT / "summary.json").read_text())
    lines = ["# RQ1 — repair rate by first-failure error class", "",
             "Cell format: repaired/episodes (rate). Episodes are tasks whose",
             "FIRST attempt failed, pooled over repetitions. Classes with fewer",
             f"than {MIN_EPISODES} episodes in a model are pooled as `other`.", ""]

    for model, blk in summary["models"].items():
        desc = blk["descriptives"]
        # total episodes per class in this model, to decide pooling
        totals = defaultdict(int)
        for cond in LADDER:
            for cls, v in desc.get(cond, {}).get(
                    "repair_rate_by_error_class", {}).items():
                totals[cls] += v["n"]
        keep = [c for c in sorted(totals, key=lambda x: -totals[x])
                if totals[c] >= MIN_EPISODES]
        pooled = [c for c in totals if c not in keep]
        cols = keep + (["other"] if pooled else [])

        lines += [f"## {model}", "",
                  "| condition | " + " | ".join(cols) + " | all |",
                  "|---" * (len(cols) + 2) + "|"]
        for cond in LADDER:
            d = desc.get(cond)
            if not d:
                continue
            by = d["repair_rate_by_error_class"]
            cells, tot_n, tot_r = [], 0, 0
            for col in cols:
                if col == "other":
                    n = sum(by[c]["n"] for c in pooled if c in by)
                    r = sum(by[c]["repaired"] for c in pooled if c in by)
                else:
                    n = by.get(col, {}).get("n", 0)
                    r = by.get(col, {}).get("repaired", 0)
                tot_n += n
                tot_r += r
                cells.append(f"{r}/{n} ({r/n:.2f})" if n else "—")
            allcell = f"{tot_r}/{tot_n} ({tot_r/tot_n:.2f})" if tot_n else "—"
            lines.append(f"| {cond} | " + " | ".join(cells) + f" | {allcell} |")

        # marginals: pooled across conditions, per class
        lines += ["", "Per-class marginals (all conditions pooled):", "",
                  "| error class | episodes | repaired | rate |", "|---|---|---|---|"]
        marg = defaultdict(lambda: [0, 0])
        for cond in LADDER:
            for cls, v in desc.get(cond, {}).get(
                    "repair_rate_by_error_class", {}).items():
                key = cls if cls in keep else "other"
                marg[key][0] += v["n"]
                marg[key][1] += v["repaired"]
        for cls in sorted(marg, key=lambda x: -marg[x][0]):
            n, r = marg[cls]
            lines.append(f"| {cls} | {n} | {r} | {r/n:.3f} |")
        lines.append("")

    (OUT / "error_classes.md").write_text("\n".join(lines))
    print("\n".join(lines))
    print(f"written: {OUT}/error_classes.md")


if __name__ == "__main__":
    main()
