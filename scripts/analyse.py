"""Analysis for the feedback-strategy study.

    PYTHONPATH=src python scripts/analyse.py                 # all runs
    PYTHONPATH=src python scripts/analyse.py --prefix main   # 70B only
    PYTHONPATH=src python scripts/analyse.py --prefix main8b # 8B only

Computes, per model and condition (pooled over repetitions):
  RQ1  solve rate; repair rate conditional on initial failure; per-error-class
       repair rate; schema-compliance (manipulation check)
  RQ2  token cost per task and pass@budget curves
  Statistics: paired McNemar exact tests on adjacent contrasts, bootstrap 95%
       CIs on solve-rate differences (tasks resampled, repetitions averaged)

Outputs analysis/summary.json, analysis/tables.md and analysis/passatbudget.csv.
Plus-scored outcomes are merged from rescore/*.rescore.json when present.

KNOWN DIVERGENCE FROM THE SUBMITTED REPORT (2026-09-01)
-------------------------------------------------------
Two appendix tables were corrected in the report after this script was last
run, and this script has NOT been changed to match. Re-running it reproduces
the superseded figures.

  * Appendix A.12 (repair rate by initial error class) is built from
    `repair_rate_by_error_class` below, which counts a success with the BASE
    verdict r["passed"] while Chapter 4 is plus-scored throughout. Report:
    32/61 and 38/61 (70B), 44/137 and 31/137 (8B). This script: 40/61, 44/61,
    50/137, 38/137. See the note at that block.
  * Appendix A.7 (iterations to success) has no generator in this repository.
    The submitted figures were recomputed on the plus suite WITH
    repairlab.exclusions.EXCLUDED_TASKS applied; the superseded ones had
    neither, which is how the missing exclusion filter was found. Anything
    that rebuilds that table must apply both.
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import pathlib
import random
import re
from collections import defaultdict

RESULTS = pathlib.Path("results")
RESCORE = pathlib.Path("rescore")
OUT = pathlib.Path("analysis")

import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from repairlab.exclusions import EXCLUDED_TASKS   # noqa: E402

# Report-grade run-name namespaces. Alternation is longest-first so
# `lcb_v2_8b_s1_c0` is not captured by the `lcb_v2` branch. Exploratory runs
# (pilots, smoke tests, and the quarantined `lcb_main_*` set) match nothing and
# are therefore never mixed into analysis by accident.
RUN_RE = re.compile(
    r"^(?P<prefix>lcb_v2_8b|lcb_v2|main8b|main)_s(?P<rep>\d+)_(?P<cond>c\d)$")

# Which benchmark each namespace belongs to, and whether a plus rescoring
# exists for it. LiveCodeBench has a single hidden suite, so `passed` IS the
# final outcome there and no plus-scored variant is defined.
NAMESPACE = {
    "main":       {"benchmark": "humaneval",      "model": "70b", "plus": True},
    "main8b":     {"benchmark": "humaneval",      "model": "8b",  "plus": True},
    "lcb_v2":     {"benchmark": "livecodebench",  "model": "70b", "plus": False},
    "lcb_v2_8b":  {"benchmark": "livecodebench",  "model": "8b",  "plus": False},
}
LADDER = ["c0", "c1", "c2", "c3", "c4"]
CONTRASTS = [("c0", "c1"), ("c1", "c2"), ("c2", "c3"), ("c3", "c4"),
             ("c0", "c3"), ("c0", "c4")]


# ----------------------------------------------------------------- loading
def load_runs(prefix_filter=None):
    runs = {}
    for path in sorted(RESULTS.glob("*_s*_c*.jsonl")):
        m = RUN_RE.match(path.stem)
        if not m:
            continue
        if prefix_filter and m["prefix"] != prefix_filter:
            continue
        recs = {}
        for line in path.read_text().splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if r["task_id"] in EXCLUDED_TASKS:
                continue
            recs[r["task_id"]] = r
        plus = {}
        rp = RESCORE / f"{path.stem}.rescore.json"
        if rp.exists():
            for row in json.loads(rp.read_text())["per_task"]:
                if row["task_id"] not in EXCLUDED_TASKS:
                    plus[row["task_id"]] = row["plus"]
        runs[(m["prefix"], int(m["rep"]), m["cond"])] = (recs, plus)
    return runs


# ------------------------------------------------------------- descriptives
def describe(runs, model):
    out = {}
    for cond in LADDER:
        reps = [(rep, d, p) for (mo, rep, c), (d, p) in runs.items()
                if mo == model and c == cond]
        if not reps:
            continue
        solve, plus_solve, rep_rate, tokens, iters = [], [], [], [], []
        err_num, err_den = defaultdict(int), defaultdict(int)
        schema_ok = schema_tot = 0
        fb_src = defaultdict(int)
        for rep, recs, plus in sorted(reps):
            vals = list(recs.values())
            solve.append(sum(r["passed"] for r in vals) / len(vals))
            if plus:
                plus_solve.append(sum(plus.get(t, False) for t in recs) / len(recs))
            # repair episodes: initial attempt failed
            eps = [r for r in vals if r["attempts"]
                   and not r["attempts"][0]["passed"]]
            if eps:
                rep_rate.append(sum(r["passed"] for r in eps) / len(eps))
            for r in eps:
                # BASE verdict, not plus. Appendix A.12 of the submitted
                # report is plus-scored, so these counts no longer match it;
                # see KNOWN DIVERGENCE in the module docstring. To align,
                # substitute the rescored outcome for r["passed"] here.
                ec = r["attempts"][0]["error_class"] or "unknown"
                err_den[ec] += 1
                err_num[ec] += bool(r["passed"])
            tokens.append(sum(r["prompt_tokens"] + r["completion_tokens"]
                              for r in vals) / len(vals))
            iters.append(sum(r["iterations"] for r in vals) / len(vals))
            for r in vals:
                for a in r["attempts"]:
                    if a.get("feedback_source"):
                        fb_src[a["feedback_source"]] += 1
                    d = a.get("diagnosis") or ""
                    if d:
                        schema_tot += 1
                        schema_ok += "ROOT_CAUSE:" in d
        out[cond] = {
            "n_repetitions": len(reps),
            "solve_rate_mean": round(sum(solve) / len(solve), 4),
            "solve_rate_per_rep": [round(x, 4) for x in solve],
            "plus_solve_rate_mean": (round(sum(plus_solve) / len(plus_solve), 4)
                                     if plus_solve else None),
            "repair_episodes_per_rep": [
                len([r for r in d.values()
                     if r["attempts"] and not r["attempts"][0]["passed"]])
                for _, d, _ in sorted(reps)],
            "repair_rate_mean": (round(sum(rep_rate) / len(rep_rate), 4)
                                 if rep_rate else None),
            "repair_rate_by_error_class": {
                k: {"n": err_den[k], "repaired": err_num[k],
                    "rate": round(err_num[k] / err_den[k], 4)}
                for k in sorted(err_den, key=lambda x: -err_den[x])},
            "schema_compliance": (f"{schema_ok}/{schema_tot}"
                                  if schema_tot else "n/a"),
            "feedback_source_counts": dict(fb_src),
            "mean_tokens_per_task": round(sum(tokens) / len(tokens)),
            "mean_iterations_per_task": round(sum(iters) / len(iters), 3),
        }
    return out


# --------------------------------------------------------------- statistics
def binom_two_sided(b: int, c: int) -> float:
    """Exact McNemar (binomial, p=0.5) two-sided p-value on discordant pairs."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    return min(1.0, 2 * tail)


def mcnemar(runs, model, a, b, key="passed"):
    """Pooled over repetitions: outcome of task t under condition a vs b."""
    b_wins = c_wins = concordant = 0
    for (mo, rep, cond), (recs, plus) in runs.items():
        if mo != model or cond != a:
            continue
        other = runs.get((mo, rep, b))
        if not other:
            continue
        o_recs, o_plus = other
        for t in recs:
            if t not in o_recs:
                continue
            if key == "passed":
                x, y = bool(recs[t]["passed"]), bool(o_recs[t]["passed"])
            else:
                if t not in plus or t not in o_plus:
                    continue
                x, y = bool(plus[t]), bool(o_plus[t])
            if x == y:
                concordant += 1
            elif y and not x:
                b_wins += 1                    # b better than a
            else:
                c_wins += 1
    return {"pairs": concordant + b_wins + c_wins,
            f"{b}_only": b_wins, f"{a}_only": c_wins,
            "p_value": round(binom_two_sided(b_wins, c_wins), 5),
            "odds_ratio": (round(b_wins / c_wins, 3) if c_wins else None)}


def bootstrap_diff(runs, model, a, b, key="passed", n_boot=2000, seed=0):
    """95% CI on solve-rate difference (b - a); tasks resampled, reps averaged."""
    rng = random.Random(seed)
    per_task = defaultdict(list)
    for (mo, rep, cond), (recs, plus) in runs.items():
        if mo != model or cond not in (a, b):
            continue
        for t, r in recs.items():
            val = bool(r["passed"]) if key == "passed" else plus.get(t)
            if val is None:
                continue
            per_task[t].append((cond, val))
    tasks = [t for t, v in per_task.items()
             if any(c == a for c, _ in v) and any(c == b for c, _ in v)]
    if not tasks:
        return None

    def diff(sample):
        av = [v for t in sample for c, v in per_task[t] if c == a]
        bv = [v for t in sample for c, v in per_task[t] if c == b]
        return (sum(bv) / len(bv)) - (sum(av) / len(av))

    point = diff(tasks)
    boots = sorted(diff([rng.choice(tasks) for _ in tasks])
                   for _ in range(n_boot))
    lo, hi = boots[int(0.025 * n_boot)], boots[int(0.975 * n_boot) - 1]
    return {"diff": round(point, 4), "ci95": [round(lo, 4), round(hi, 4)],
            "excludes_zero": bool(lo > 0 or hi < 0), "n_tasks": len(tasks)}



# --------------------------------------------------- difference-in-differences
def diff_in_diff(runs, ns_a, ns_b, cond_a, cond_b, key="passed",
                 n_boot=5000, seed=3):
    """RQ3's pre-specified boundary-condition analysis.

    Returns the difference between two paired contrasts -- (cond_b - cond_a)
    measured under namespace ns_a, minus the same contrast under ns_b. With
    ns_a/ns_b as the two models this is the capability interaction; with the two
    benchmark namespaces it is the benchmark interaction.

    Reporting the two contrasts separately and observing that their signs differ
    is not a test that they differ. The interval below is, and it is bootstrapped
    over TASKS independently within each stratum, because the two strata do not
    share a task set.
    """
    def per_task(ns, cond):
        out = defaultdict(list)
        for (mo, rep, c), (recs, plus) in runs.items():
            if mo != ns or c != cond:
                continue
            for t, r in recs.items():
                v = bool(r["passed"]) if key == "passed" else plus.get(t)
                if v is not None:
                    out[t].append(v)
        return {t: sum(v) / len(v) for t, v in out.items()}

    A1, B1 = per_task(ns_a, cond_a), per_task(ns_a, cond_b)
    A2, B2 = per_task(ns_b, cond_a), per_task(ns_b, cond_b)
    t1 = sorted(set(A1) & set(B1))
    t2 = sorted(set(A2) & set(B2))
    if not t1 or not t2:
        return None

    def contrast(A, B, tasks):
        return sum(B[t] - A[t] for t in tasks) / len(tasks)

    d1, d2 = contrast(A1, B1, t1), contrast(A2, B2, t2)
    rng = random.Random(seed)
    boots = []
    for _ in range(n_boot):
        s1 = [t1[rng.randrange(len(t1))] for _ in t1]
        s2 = [t2[rng.randrange(len(t2))] for _ in t2]
        boots.append(contrast(A1, B1, s1) - contrast(A2, B2, s2))
    boots.sort()
    lo, hi = boots[int(0.025 * n_boot)], boots[int(0.975 * n_boot) - 1]
    return {"contrast": f"{cond_b}-{cond_a}",
            f"diff_{ns_a}": round(d1, 4), f"diff_{ns_b}": round(d2, 4),
            "did": round(d1 - d2, 4), "ci95": [round(lo, 4), round(hi, 4)],
            "excludes_zero": bool(lo > 0 or hi < 0),
            "n_tasks": [len(t1), len(t2)]}



# ------------------------------------------- nonparametric test + correction
def wilcoxon_signed_rank(runs, model, a, b, key="passed"):
    """Paired nonparametric test on per-task solve rate.

    Supervisor request (Dr. Chen Tao, 2026-08-05) was for "the U test (for
    pairwise comparison) + correction". The Mann-Whitney U test assumes two
    INDEPENDENT samples. This design is paired: every condition is run on the
    same task set, and the paired structure is what removes between-task
    difficulty variance. Its correct nonparametric counterpart is therefore the
    Wilcoxon signed-rank test, which is what is computed here. McNemar's exact
    test is retained alongside it because the underlying outcome is binary, and
    McNemar is the standard paired test for binary data.

    The unit is the task, with the three repetitions averaged, so each task
    contributes one value in {0, 1/3, 2/3, 1} per condition. Averaging rather
    than pooling avoids treating repetitions as independent observations.
    """
    from scipy.stats import wilcoxon

    def per_task(cond):
        out = defaultdict(list)
        for (mo, rep, c), (recs, plus) in runs.items():
            if mo != model or c != cond:
                continue
            for t, r in recs.items():
                v = bool(r["passed"]) if key == "passed" else plus.get(t)
                if v is not None:
                    out[t].append(float(v))
        return {t: sum(v) / len(v) for t, v in out.items()}

    A, B = per_task(a), per_task(b)
    tasks = sorted(set(A) & set(B))
    x = [A[t] for t in tasks]
    y = [B[t] for t in tasks]
    if not tasks or all(xi == yi for xi, yi in zip(x, y)):
        return {"n_tasks": len(tasks), "n_discordant": 0, "p_value": 1.0}
    res = wilcoxon(y, x, zero_method="wilcox", alternative="two-sided")
    return {"n_tasks": len(tasks),
            "n_discordant": sum(1 for xi, yi in zip(x, y) if xi != yi),
            "statistic": float(res.statistic),
            "p_value": round(float(res.pvalue), 5)}


def holm_bonferroni(pvals: dict) -> dict:
    """Holm-Bonferroni step-down correction over a family of tests.

    Holm rather than plain Bonferroni: it controls the same family-wise error
    rate but is uniformly more powerful, so it does not discard real effects
    merely to be conservative. The family is defined per cell (one model on one
    benchmark) over the adjacent and cumulative contrasts reported for it;
    corrections across cells are not applied because the cells answer different
    questions.
    """
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m = len(items)
    adjusted, running = {}, 0.0
    for i, (name, p) in enumerate(items):
        val = min(1.0, (m - i) * p)
        running = max(running, val)      # enforce monotonicity
        adjusted[name] = round(running, 5)
    return adjusted


# ------------------------------------------------------------ pass@budget
def pass_at_budget(runs, model, n_points=40):
    curves = {}
    maxb = 0
    per_cond = {}
    for cond in LADDER:
        pts = []
        for (mo, rep, c), (recs, plus) in runs.items():
            if mo != model or c != cond:
                continue
            for t, r in recs.items():
                pts.append((r["prompt_tokens"] + r["completion_tokens"],
                            bool(r["passed"])))
        if pts:
            per_cond[cond] = pts
            maxb = max(maxb, max(p[0] for p in pts))
    if not per_cond:
        return curves
    grid = [round(maxb * (i + 1) / n_points) for i in range(n_points)]
    for cond, pts in per_cond.items():
        curves[cond] = [
            {"budget": g,
             "solved_fraction": round(
                 sum(1 for tok, ok in pts if ok and tok <= g) / len(pts), 4)}
            for g in grid]
    return curves


# ------------------------------------------------------------------- main
def main(prefix_filter=None):
    runs = load_runs(prefix_filter)
    if not runs:
        print("no runs found under results/"); return
    models = sorted({k[0] for k in runs})
    OUT.mkdir(exist_ok=True)
    summary = {"excluded_tasks": EXCLUDED_TASKS, "models": {}}
    lines = ["# Analysis summary", "",
             f"Excluded tasks (data quality): {', '.join(EXCLUDED_TASKS)}", ""]

    for model in models:
        ns = NAMESPACE.get(model, {})
        # LiveCodeBench has one hidden suite, so `passed` is already the final
        # outcome. Emitting an empty "plus" test for it would print p = 1.0 from
        # zero discordant pairs — a number that looks like a result and is not.
        has_plus = ns.get("plus", True)
        desc = describe(runs, model)
        stats = {}
        for a, b in CONTRASTS:
            if a in desc and b in desc:
                s = {
                    "mcnemar_base": mcnemar(runs, model, a, b, "passed"),
                    "bootstrap_base": bootstrap_diff(runs, model, a, b, "passed"),
                }
                if has_plus:
                    s["mcnemar_plus"] = mcnemar(runs, model, a, b, "plus")
                    s["bootstrap_plus"] = bootstrap_diff(runs, model, a, b, "plus")
                s["wilcoxon"] = wilcoxon_signed_rank(
                    runs, model, a, b, "plus" if has_plus else "passed")
                stats[f"{b}_vs_{a}"] = s
        # Holm-Bonferroni over this cell's family of contrasts.
        fam_mc = {k: v["mcnemar_plus" if has_plus else "mcnemar_base"]["p_value"]
                  for k, v in stats.items()}
        fam_wx = {k: v["wilcoxon"]["p_value"] for k, v in stats.items()}
        adj_mc, adj_wx = holm_bonferroni(fam_mc), holm_bonferroni(fam_wx)
        for k in stats:
            stats[k]["p_holm_mcnemar"] = adj_mc[k]
            stats[k]["p_holm_wilcoxon"] = adj_wx[k]

        summary["models"][model] = {
            "descriptives": desc, "contrasts": stats,
            "pass_at_budget": pass_at_budget(runs, model),
        }

        title = (f"{ns['benchmark']} · {ns['model']}  (`{model}_*`)"
                 if ns else model)
        lines += [f"## {title}", "",
                  "| cond | solve (base) | solve (plus) | repair episodes | "
                  "repair rate | tokens/task | schema |",
                  "|---|---|---|---|---|---|---|"]
        for c in LADDER:
            if c not in desc:
                continue
            d = desc[c]
            lines.append(
                f"| {c} | {d['solve_rate_mean']} | {d['plus_solve_rate_mean']} "
                f"| {sum(d['repair_episodes_per_rep'])} | {d['repair_rate_mean']} "
                f"| {d['mean_tokens_per_task']} | {d['schema_compliance']} |")
        lines += ["", "### Adjacent contrasts (pooled over repetitions)", "",
                  "| contrast | McNemar p (base) | diff (base) | 95% CI | "
                  "McNemar p (plus) | diff (plus) | 95% CI |",
                  "|---|---|---|---|---|---|---|"]
        for name, s in stats.items():
            bb = s["bootstrap_base"]
            bp = s.get("bootstrap_plus")
            mp = s.get("mcnemar_plus")
            lines.append(
                f"| {name} | {s['mcnemar_base']['p_value']} | "
                f"{bb['diff'] if bb else '-'} | {bb['ci95'] if bb else '-'} | "
                f"{mp['p_value'] if mp else 'n/a'} | "
                f"{bp['diff'] if bp else 'n/a'} "
                f"| {bp['ci95'] if bp else 'n/a'} |")
        lines.append("")

    # RQ3: capability interaction within each benchmark stratum, using the
    # plus-scored outcome on HumanEval+ and the hidden-suite verdict on LCB.
    dids = []
    for big, small, key, label in [("main", "main8b", "plus", "HumanEval+"),
                                   ("lcb_v2", "lcb_v2_8b", "passed", "LiveCodeBench")]:
        if big not in {k[0] for k in runs} or small not in {k[0] for k in runs}:
            continue
        for a, b in [("c0", "c1"), ("c0", "c2"), ("c0", "c3"), ("c0", "c4")]:
            d = diff_in_diff(runs, big, small, a, b, key)
            if d:
                d["stratum"] = label
                dids.append(d)
    summary["capability_interaction"] = dids
    if dids:
        lines += ["## RQ3 --- capability interaction (difference-in-differences)", "",
                  "| stratum | contrast | 70B | 8B | DiD | 95% CI | excl. 0 |",
                  "|---|---|---|---|---|---|---|"]
        for d in dids:
            k70 = [v for k, v in d.items() if k.startswith("diff_") and "8b" not in k][0]
            k8 = [v for k, v in d.items() if k.startswith("diff_") and "8b" in k][0]
            lines.append(f"| {d['stratum']} | {d['contrast']} | {k70:+.4f} | {k8:+.4f} "
                         f"| {d['did']:+.4f} | {d['ci95']} | {'yes' if d['excludes_zero'] else 'no'} |")
        lines.append("")

    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    (OUT / "tables.md").write_text("\n".join(lines))

    with open(OUT / "passatbudget.csv", "w") as f:
        f.write("model,condition,budget_tokens,solved_fraction\n")
        for model, blk in summary["models"].items():
            for cond, curve in blk["pass_at_budget"].items():
                for p in curve:
                    f.write(f"{model},{cond},{p['budget']},{p['solved_fraction']}\n")

    print("\n".join(lines))
    print(f"\nwritten: {OUT}/summary.json, {OUT}/tables.md, {OUT}/passatbudget.csv")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", default=None, help="main | main8b")
    main(ap.parse_args().prefix)
