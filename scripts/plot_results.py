"""Main results figures for the 2x2 (model x benchmark) design.

    PYTHONPATH=src python3 scripts/plot_results.py

Reads ONLY the tidy exports in analysis/raw/ (written by export_raw.py), never
the JSONL directly. Every number printed in the report should trace to the
same source as every number plotted here; two code paths reading the raw files
independently is how a figure and a table come to disagree.

Writes to analysis/:
  fig_solve_rate.png        solve rate by condition, one panel per cell,
                            error bars = SD across the 3 repetitions
  fig_cost_per_solve.png    tokens spent per problem actually solved
  fig_pareto.png            solve rate against cost — the cost-benefit view
                            RQ2 asks for, where a condition that is better but
                            dearer is visibly not free
  fig_observability.png     what feedback the model received, by the error it
                            was scored on — the mechanism evidence
  results_summary.csv       every plotted number, machine-readable

Outcome measure: `passed_plus` (HumanEval+) where a rescore exists, otherwise
`passed`. HumanEval+ is the pre-registered primary outcome; using the base
suite for some cells and plus for others would make the panels incomparable.
"""
from __future__ import annotations

import collections
import csv
import pathlib
import statistics as st

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "analysis" / "raw"
OUT = ROOT / "analysis"

LADDER = ["c0", "c1", "c2", "c3", "c4"]
LABELS = {"c0": "C0\nbest-of-k", "c1": "C1\nraw feedback",
          "c2": "C2\nfree-form", "c3": "C3\nschema self",
          "c4": "C4\nschema indep."}
COLOR = {"c0": "#4d4d4d", "c1": "#1f77b4", "c2": "#2ca02c",
         "c3": "#d62728", "c4": "#9467bd"}

# run-name prefix -> (cell key, panel title). Order fixes the panel layout.
CELLS = [
    ("main_s",       "he_70b",  "HumanEval+  ·  70B"),
    ("main8b_s",     "he_8b",   "HumanEval+  ·  8B"),
    ("lcb_v2_s",     "lcb_70b", "LiveCodeBench  ·  70B"),
    ("lcb_v2_8b_s",  "lcb_8b",  "LiveCodeBench  ·  8B"),
]


def cell_of(run_name: str):
    """Longest-prefix match, so `lcb_v2_8b_s1_c0` is not captured by
    `lcb_v2_s`. Pilots and smoke runs match nothing and are excluded."""
    hits = [(p, k) for p, k, _ in CELLS if run_name.startswith(p)]
    return max(hits, key=lambda x: len(x[0]))[1] if hits else None


# --------------------------------------------------------------- load

def load():
    """-> per-cell, per-condition: solve rate by repetition, and cost."""
    by_rep = collections.defaultdict(list)      # (cell, cond, rep) -> outcomes
    tokens = collections.defaultdict(list)      # (cell, cond) -> tokens/task
    calls = collections.defaultdict(list)
    with open(RAW / "task_runs.csv") as f:
        for r in csv.DictReader(f):
            cell = cell_of(r["run_name"])
            # Same pre-specified exclusions as scripts/analyse.py, via the
            # shared definition in repairlab.exclusions. Figures and tables
            # must be computed over the same denominator or the report
            # disagrees with itself in a way no reader can diagnose.
            if cell is None or not r["rep"] or int(r["excluded"]):
                continue
            outcome = int(r["passed_plus"]) if r["passed_plus"] else int(r["passed"])
            by_rep[(cell, r["condition"], r["rep"])].append(outcome)
            tokens[(cell, r["condition"])].append(int(r["total_tokens"] or 0))

    ncalls = collections.Counter()
    ntasks = collections.Counter()
    diag_tok = collections.Counter()
    all_tok = collections.Counter()
    with open(RAW / "llm_calls.csv") as f:
        for r in csv.DictReader(f):
            cell = cell_of(r["run_name"])
            if cell is None:
                continue
            key = (cell, r["condition"])
            t = int(r["prompt_tokens"] or 0) + int(r["completion_tokens"] or 0)
            all_tok[key] += t
            if r["role"] == "diagnoser":
                diag_tok[key] += t
            ncalls[key] += 1
    for (cell, cond), v in tokens.items():
        ntasks[(cell, cond)] = len(v)

    rows = []
    for _, cell, title in CELLS:
        for cond in LADDER:
            reps = sorted(k[2] for k in by_rep if k[0] == cell and k[1] == cond)
            if not reps:
                continue
            rates = [st.mean(by_rep[(cell, cond, r)]) for r in reps]
            tok = st.mean(tokens[(cell, cond)])
            mean_rate = st.mean(rates)
            key = (cell, cond)
            rows.append({
                "cell": cell, "panel": title, "condition": cond,
                "n_reps": len(rates),
                "solve_rate_mean": mean_rate,
                "solve_rate_sd": st.stdev(rates) if len(rates) > 1 else 0.0,
                "per_rep": ";".join(f"{x:.4f}" for x in rates),
                "tokens_per_task": tok,
                "tokens_per_solve": tok / mean_rate if mean_rate else float("nan"),
                "calls_per_task": (ncalls[key] / ntasks[key]) if ncalls[key] else None,
                "diagnoser_token_share": (diag_tok[key] / all_tok[key])
                                         if all_tok[key] else None,
            })
    return rows


# --------------------------------------------------------------- figures

def _panels(figsize=(11, 8)):
    fig, axes = plt.subplots(2, 2, figsize=figsize)
    return fig, axes.ravel()


def fig_solve_rate(rows):
    fig, axes = _panels()
    for ax, (_, cell, title) in zip(axes, CELLS):
        rs = [r for r in rows if r["cell"] == cell]
        x = range(len(rs))
        ax.bar(x, [r["solve_rate_mean"] for r in rs],
               yerr=[r["solve_rate_sd"] for r in rs], capsize=4,
               color=[COLOR[r["condition"]] for r in rs])
        best = max(rs, key=lambda r: r["solve_rate_mean"])
        ax.axhline(rs[0]["solve_rate_mean"], color="#4d4d4d", ls="--", lw=1,
                   zorder=0)                      # C0 reference line
        for i, r in enumerate(rs):
            ax.text(i, r["solve_rate_mean"] + r["solve_rate_sd"] + .008,
                    f"{r['solve_rate_mean']:.3f}", ha="center", fontsize=8,
                    fontweight="bold" if r is best else "normal")
        ax.set_xticks(list(x))
        ax.set_xticklabels([LABELS[r["condition"]] for r in rs], fontsize=7.5)
        ax.set_title(title, fontsize=10)
        ax.set_ylabel("solve rate")
        lo = min(r["solve_rate_mean"] for r in rs)
        hi = max(r["solve_rate_mean"] + r["solve_rate_sd"] for r in rs)
        ax.set_ylim(max(0, lo - (hi - lo) * 1.4), hi + (hi - lo) * .55)
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle("Solve rate by feedback strategy (dashed line = C0 best-of-k; "
                 "error bars = SD over 3 repetitions)", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, .96))
    fig.savefig(OUT / "fig_solve_rate.png", dpi=200)
    plt.close(fig)


def fig_cost_per_solve(rows):
    fig, axes = _panels()
    for ax, (_, cell, title) in zip(axes, CELLS):
        rs = [r for r in rows if r["cell"] == cell]
        x = range(len(rs))
        vals = [r["tokens_per_solve"] / 1000 for r in rs]
        ax.bar(x, vals, color=[COLOR[r["condition"]] for r in rs])
        ax.axhline(vals[0], color="#4d4d4d", ls="--", lw=1, zorder=0)
        for i, v in enumerate(vals):
            ax.text(i, v + max(vals) * .02, f"{v:.1f}k", ha="center", fontsize=8,
                    fontweight="bold" if v == min(vals) else "normal")
        ax.set_xticks(list(x))
        ax.set_xticklabels([LABELS[r["condition"]] for r in rs], fontsize=7.5)
        ax.set_title(title, fontsize=10)
        ax.set_ylabel("thousand tokens per problem solved")
        ax.set_ylim(0, max(vals) * 1.2)
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle("Cost of each problem actually solved — lower is better "
                 "(dashed line = C0 best-of-k)", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, .96))
    fig.savefig(OUT / "fig_cost_per_solve.png", dpi=200)
    plt.close(fig)


def fig_pareto(rows):
    """Solve rate against spend. A condition up and to the LEFT dominates.

    This is the figure the cost-matched critique (Olausson et al., 2024) asks
    for: a strategy that raises the solve rate while moving right has not been
    shown to be better, only to have been given more compute.
    """
    fig, axes = _panels()
    for ax, (_, cell, title) in zip(axes, CELLS):
        rs = [r for r in rows if r["cell"] == cell]
        for r in rs:
            ax.scatter(r["tokens_per_task"] / 1000, r["solve_rate_mean"],
                       s=110, color=COLOR[r["condition"]], zorder=3,
                       edgecolor="white", linewidth=1.2)
            ax.annotate(r["condition"].upper(),
                        (r["tokens_per_task"] / 1000, r["solve_rate_mean"]),
                        textcoords="offset points", xytext=(8, 4), fontsize=8.5)
        c0 = rs[0]
        ax.axhline(c0["solve_rate_mean"], color="#bbbbbb", lw=1, zorder=0)
        ax.axvline(c0["tokens_per_task"] / 1000, color="#bbbbbb", lw=1, zorder=0)
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("thousand tokens per task")
        ax.set_ylabel("solve rate")
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle("Cost-benefit view: grey lines mark C0. Only the upper-LEFT "
                 "quadrant is an unambiguous improvement.", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, .96))
    fig.savefig(OUT / "fig_pareto.png", dpi=200)
    plt.close(fig)


FB_ORDER = ["visible", "binary_examples_pass", "binary_no_examples",
            "self_error"]
FB_LABEL = {"visible": "concrete failing example",
            "binary_examples_pass": "binary: 'examples pass, other tests fail'",
            "binary_no_examples": "binary: no examples available",
            "self_error": "candidate's own traceback"}
# Colour alone must not carry the distinction: the four sources differ in
# luminance as well as hue, so the panel survives greyscale printing, and each
# also carries a hatch. Ordered dark -> light, which is also informative -> not.
FB_COLOR = {"visible": "#1b4332", "self_error": "#4b7196",
            "binary_examples_pass": "#c1666b", "binary_no_examples": "#e6d3a3"}
FB_HATCH = {"visible": "", "self_error": "\\\\",
            "binary_examples_pass": "//", "binary_no_examples": ".."}
# Label text sits on top of the bar, so it follows the bar's luminance.
FB_TEXT = {"visible": "white", "self_error": "white",
           "binary_examples_pass": "white", "binary_no_examples": "black"}


def fig_observability():
    """What information the model actually received, by the error it was
    scored on. The mechanism behind the LCB/70B null: the dominant failure
    mode there is excessive running time, and the feedback channel cannot
    express it."""
    counts = collections.defaultdict(collections.Counter)
    with open(RAW / "attempts.csv") as f:
        for r in csv.DictReader(f):
            cell = cell_of(r["run_name"])
            if cell is None or r["condition"] == "c0" or int(r["passed"]):
                continue
            ecl = r["error_class"]
            ecl = ecl if ecl in ("timeout", "assertion_failure") else "other"
            counts[(cell, ecl)][r["feedback_source"]] += 1

    fig, axes = _panels(figsize=(11, 7))
    for ax, (_, cell, title) in zip(axes, CELLS):
        cats = ["timeout", "assertion_failure", "other"]
        bottoms = [0.0] * len(cats)
        totals = [sum(counts[(cell, c)].values()) or 1 for c in cats]
        for src in FB_ORDER:
            vals = [counts[(cell, c)][src] / t for c, t in zip(cats, totals)]
            ax.barh(range(len(cats)), vals, left=bottoms,
                    color=FB_COLOR[src], label=FB_LABEL[src], height=.6,
                    hatch=FB_HATCH[src], edgecolor="white", linewidth=.6)
            for i, v in enumerate(vals):
                if v > .07:
                    ax.text(bottoms[i] + v / 2, i, f"{v:.0%}", ha="center",
                            va="center", fontsize=8.5,
                            color=FB_TEXT[src], fontweight="bold")
            bottoms_snapshot = list(bottoms)
            bottoms = [b + v for b, v in zip(bottoms, vals)]
        ax.set_yticks(range(len(cats)))
        pretty = {"timeout": "timeout", "assertion_failure": "wrong answer",
                  "other": "other"}
        ax.set_yticklabels([f"{pretty[c]}\n(n={t})" for c, t in zip(cats, totals)],
                           fontsize=8.5)
        ax.set_xlim(0, 1)
        ax.set_title(title, fontsize=10)
        ax.spines[["top", "right"]].set_visible(False)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=2, fontsize=9, frameon=False)
    fig.suptitle("Feedback the model received, by the error it was scored on "
                 "(C1–C4, failing attempts)", fontsize=11)
    fig.tight_layout(rect=(0, .09, 1, .95))
    fig.savefig(OUT / "fig_observability.png", dpi=200)
    plt.close(fig)


def main():
    rows = load()
    cols = ["cell", "panel", "condition", "n_reps", "solve_rate_mean",
            "solve_rate_sd", "per_rep", "tokens_per_task", "tokens_per_solve",
            "calls_per_task", "diagnoser_token_share"]
    with open(OUT / "results_summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    fig_solve_rate(rows)
    fig_cost_per_solve(rows)
    fig_pareto(rows)
    fig_observability()

    print(f"{'cell':9s} {'cond':5s} {'solve':>7s} {'sd':>6s} {'tok/task':>9s} "
          f"{'tok/solve':>10s} {'calls':>6s} {'diag%':>6s}")
    for r in rows:
        d = r["diagnoser_token_share"]
        c = r["calls_per_task"]
        print(f"{r['cell']:9s} {r['condition']:5s} {r['solve_rate_mean']:7.4f} "
              f"{r['solve_rate_sd']:6.4f} {r['tokens_per_task']:9.0f} "
              f"{r['tokens_per_solve']:10.0f} "
              f"{(f'{c:.2f}' if c else '-'):>6s} "
              f"{(f'{d:.1%}' if d else '-'):>6s}")
    print("\nwrote analysis/results_summary.csv and 4 figures")


if __name__ == "__main__":
    main()
