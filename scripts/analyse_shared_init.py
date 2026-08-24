"""Supplementary experiment: repair rate as a CONTROLLED contrast.

    PYTHONPATH=src python scripts/analyse_shared_init.py
    PYTHONPATH=src python scripts/analyse_shared_init.py --no-figure

Why this script exists. In the main design each condition samples its own first
attempt, so the population entering a repair episode differs between conditions
and repair rate P(final pass | first attempt failed) is only DESCRIPTIVE -- the
denominators are not the same tasks (70B HumanEval+: 75 / 67 / 69 / 71 / 74
episodes for C0..C4, and the sets themselves differ, not merely their sizes).

The supplementary run removes that confound by generating ONE candidate per task
and replaying it as every condition's first attempt (conditions/common._Replayed;
scripts/gen_shared_init.py). Every condition then enters repair on exactly the
same task-runs, so repair rate becomes a paired, controlled contrast.

This script was added on 2026-08-16, after the report already cited its numbers:
`analyse.py` matches only the four main namespaces, so nothing in the committed
scripts reproduced the supplementary figures. It reads the same committed data
and reuses `analyse.holm_bonferroni` and `analyse.CONTRASTS` so the correction
and the family of tests are provably identical to the main analysis.

Method, matching the main analysis:
  * episodes  -- (repetition, task) whose SHARED first attempt failed, excluding
                 repairlab.exclusions.EXCLUDED_TASKS
  * outcome   -- plus-rescored final verdict (rescore/<run>.rescore.json), which
                 is what the report quotes; --base uses the pipeline verdict
  * McNemar   -- exact two-sided binomial on discordant episodes
  * interval  -- bootstrap resampling TASKS, not episodes, because three
                 repetitions of one task are not independent
  * Holm      -- over this cell's six contrasts, four adjacent and two cumulative
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import random
import sys
from collections import defaultdict

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from analyse import CONTRASTS, LADDER, holm_bonferroni      # noqa: E402
from repairlab.exclusions import EXCLUDED_TASKS             # noqa: E402

RESULTS = pathlib.Path("results")
RESCORE = pathlib.Path("rescore")
OUT = pathlib.Path("analysis")
REPS = (1, 2, 3)
N_BOOT = 10000
SEED = 0


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact binomial on the discordant pairs (b vs c)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n))


def load(plus: bool):
    """-> outcome[(cond, rep, task)] = bool, and first_failed[(rep, task)] set."""
    outcome, episodes = {}, defaultdict(set)
    for cond in LADDER:
        for rep in REPS:
            stem = f"shared_s{rep}_{cond}"
            path = RESULTS / f"{stem}.jsonl"
            if not path.exists():
                raise SystemExit(f"missing {path} -- run scripts/run_shared_init_experiment.sh")
            plus_map = {}
            rp = RESCORE / f"{stem}.rescore.json"
            if plus:
                if not rp.exists():
                    raise SystemExit(f"missing {rp}; pass --base to score without it")
                plus_map = {r["task_id"]: r["plus"]
                            for r in json.loads(rp.read_text())["per_task"]}
            for line in path.read_text().splitlines():
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                tid = r["task_id"]
                if tid in EXCLUDED_TASKS:
                    continue
                atts = r.get("attempts") or []
                if not atts or atts[0]["passed"]:
                    continue                       # not a repair episode
                episodes[cond].add((rep, tid))
                outcome[(cond, rep, tid)] = bool(
                    plus_map.get(tid, r["passed"]) if plus else r["passed"])
    return outcome, episodes


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", action="store_true",
                    help="score with the pipeline verdict instead of the plus rescoring")
    ap.add_argument("--no-figure", action="store_true")
    a = ap.parse_args()

    outcome, episodes = load(plus=not a.base)
    common = set.intersection(*(episodes[c] for c in LADDER))
    identical = all(episodes[c] == common for c in LADDER)
    eps = sorted(common)
    tasks = sorted({t for _, t in eps})
    by_task = defaultdict(list)
    for e in eps:
        by_task[e[1]].append(e)

    rate = {c: sum(outcome[(c, r, t)] for r, t in eps) / len(eps) for c in LADDER}
    n_rep = {c: sum(outcome[(c, r, t)] for r, t in eps) for c in LADDER}

    rng = random.Random(SEED)
    stats = {}
    for lo, hi in CONTRASTS:
        b = sum(1 for e in eps if outcome[(hi, *e)] and not outcome[(lo, *e)])
        c = sum(1 for e in eps if outcome[(lo, *e)] and not outcome[(hi, *e)])
        boots = []
        for _ in range(N_BOOT):
            samp = [x for _ in tasks for x in by_task[tasks[rng.randrange(len(tasks))]]]
            d = sum(outcome[(hi, *e)] - outcome[(lo, *e)] for e in samp) / len(samp)
            boots.append(100 * d)
        boots.sort()
        stats[f"{hi}-{lo}"] = {
            "diff": 100 * (rate[hi] - rate[lo]),
            "lo": boots[int(0.025 * N_BOOT)], "hi": boots[int(0.975 * N_BOOT)],
            "p": mcnemar_exact(b, c), "b": b, "c": c,
        }
    holm = holm_bonferroni({k: v["p"] for k, v in stats.items()})

    L = ["# Supplementary experiment — repair rate as a controlled contrast", "",
         f"Scoring: **{'pipeline verdict (base)' if a.base else 'plus-rescored'}**. "
         f"Bootstrap resamples tasks ({len(tasks)} of them), {N_BOOT} draws, seed {SEED}.", "",
         "## The control",
         "",
         f"- repair episodes per condition: " +
         ", ".join(f"{c.upper()} {len(episodes[c])}" for c in LADDER),
         f"- the five episode sets are **{'identical' if identical else 'NOT identical'}** "
         f"({len(eps)} task-runs over {len(tasks)} tasks)",
         "",
         "Every condition enters repair on the same task-runs, so the contrasts below",
         "are paired. In the main design they are not.", "",
         "## Repair rate", "",
         "| condition | repaired / episodes | rate |", "|---|---|---|"]
    for c in LADDER:
        L.append(f"| {c.upper()} | {n_rep[c]}/{len(eps)} | {rate[c]:.3f} |")
    L += ["", "## Contrasts", "",
          "| contrast | difference | 95% CI | McNemar p | Holm p | b/c |",
          "|---|---|---|---|---|---|"]
    for k, v in stats.items():
        L.append(f"| {k} | {v['diff']:+.1f} pp | [{v['lo']:+.1f}, {v['hi']:+.1f}] "
                 f"| {v['p']:.3f} | {holm[k]:.3f} | {v['b']}/{v['c']} |")
    L += ["", "`b/c` are the discordant counts: episodes the first condition "
          "repaired and the second did not, and the reverse.", ""]

    OUT.mkdir(exist_ok=True)
    name = "shared_init_base.md" if a.base else "shared_init.md"
    (OUT / name).write_text("\n".join(L))
    print("\n".join(L))

    if not a.no_figure:
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            fig, ax = plt.subplots(figsize=(6.2, 3.4))
            xs = list(range(len(LADDER)))
            ax.bar(xs, [rate[c] for c in LADDER],
                   color=["#8c8c8c"] + ["#3b5b92"] * 4)
            for x, c in zip(xs, LADDER):
                ax.text(x, rate[c] + .012, f"{rate[c]:.3f}", ha="center", fontsize=9)
            ax.set_xticks(xs)
            ax.set_xticklabels(["C0\nresample", "C1\nraw", "C2\nfree",
                                "C3\nschema", "C4\nindep."])
            ax.set_ylabel("repair rate")
            ax.set_ylim(0, max(rate.values()) * 1.25)
            ax.set_title(f"Repair rate on a common {len(eps)} task-runs "
                         f"(HumanEval+ 70B, shared initial candidate)", fontsize=10)
            ax.spines[["top", "right"]].set_visible(False)
            fig.tight_layout()
            fig.savefig(OUT / "fig_repair_rate_shared.png", dpi=180)
            print(f"written: {OUT}/fig_repair_rate_shared.png")
        except Exception as e:                    # a figure is never load-bearing
            print(f"[figure skipped] {type(e).__name__}: {e}")
    print(f"written: {OUT}/{name}")


if __name__ == "__main__":
    main()
