"""RQ2 figure: cost-matched pass@budget curves.

    PYTHONPATH=src python scripts/plot_budget.py

Reads analysis/passatbudget.csv (produced by scripts/analyse.py) and writes
one figure per model to analysis/. Also prints, for each repair condition,
the solve rate at the budget where the best-of-k control (C0) finishes —
the like-for-like comparison RQ2 asks for.
"""
import csv
import pathlib
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = pathlib.Path("analysis")
LABELS = {"c0": "C0 best-of-k", "c1": "C1 raw feedback",
          "c2": "C2 free-form self-diagnosis", "c3": "C3 structured self-RCA",
          "c4": "C4 independent RCA"}
STYLE = {"c0": ("black", "--"), "c1": ("#1f77b4", "-"), "c2": ("#2ca02c", "-"),
         "c3": ("#d62728", "-"), "c4": ("#9467bd", "-")}


def load():
    data = defaultdict(lambda: defaultdict(list))
    with open(OUT / "passatbudget.csv") as f:
        for row in csv.DictReader(f):
            data[row["model"]][row["condition"]].append(
                (int(row["budget_tokens"]), float(row["solved_fraction"])))
    for m in data:
        for c in data[m]:
            data[m][c].sort()
    return data


def at_budget(curve, budget):
    """Solved fraction at the largest grid point <= budget."""
    best = 0.0
    for b, v in curve:
        if b <= budget:
            best = v
    return best


def main():
    data = load()
    for model, conds in data.items():
        fig, ax = plt.subplots(figsize=(7, 4.5))
        for c in ["c0", "c1", "c2", "c3", "c4"]:
            if c not in conds:
                continue
            xs = [b for b, _ in conds[c]]
            ys = [v for _, v in conds[c]]
            col, ls = STYLE[c]
            ax.plot(xs, ys, label=LABELS[c], color=col, linestyle=ls, linewidth=1.8)
        ax.set_xlabel("cumulative tokens per task (budget)")
        ax.set_ylabel("fraction of tasks solved")
        ax.set_title(f"Cost-matched pass@budget — {model}")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8, loc="lower right")
        fig.tight_layout()
        path = OUT / f"passatbudget_{model}.png"
        fig.savefig(path, dpi=200)
        plt.close(fig)
        print(f"figure: {path}")

        # like-for-like: where does C0 plateau, and who is ahead there?
        if "c0" in conds:
            c0 = conds["c0"]
            final = c0[-1][1]
            plateau = next((b for b, v in c0 if v >= final - 1e-9), c0[-1][0])
            print(f"\n[{model}] C0 reaches its final rate ({final:.4f}) "
                  f"at ~{plateau} tokens/task. At that budget:")
            for c in ["c0", "c1", "c2", "c3", "c4"]:
                if c in conds:
                    print(f"    {LABELS[c]:32} {at_budget(conds[c], plateau):.4f}")
            # and the reverse: budget each condition needs to match C0's final
            print(f"[{model}] tokens needed to reach C0's final rate:")
            for c in ["c1", "c2", "c3", "c4"]:
                if c not in conds:
                    continue
                hit = next((b for b, v in conds[c] if v >= final), None)
                print(f"    {LABELS[c]:32} "
                      + (f"{hit} tokens" if hit else "never reached"))


if __name__ == "__main__":
    main()
