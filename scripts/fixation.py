"""F4 mechanism evidence: quantifying diagnosis fixation.

    PYTHONPATH=src python scripts/fixation.py

Hypothesis (from pilot observations): when a diagnosis is wrong, the model
anchors on it and repeats it across iterations, whereas resampling discards
the failed hypothesis. If so, fixation should be (a) more common in the weaker
model, and (b) more common for SELF-diagnosis (C3) than for the isolated
analyser (C4), whose fresh context cannot see its own earlier diagnoses.

Measure: for every task with >=2 diagnoses in one run, the mean pairwise
similarity of consecutive ROOT_CAUSE fields (difflib ratio on normalised
text). A run-level "fixation rate" is the fraction of such episodes whose
mean similarity exceeds a threshold (default 0.80).

Writes analysis/fixation.md with the rates, the distribution, and the most
extreme verbatim examples for qualitative citation in the Discussion.
"""
import difflib
import json
import pathlib
import re
from collections import defaultdict

RESULTS = pathlib.Path("results")
OUT = pathlib.Path("analysis")
THRESHOLD = 0.80
RUN_RE = re.compile(r"^(?P<prefix>main8b|main)_s(?P<rep>\d+)_(?P<cond>c\d)$")
EXCLUDED = {"HumanEval/32", "HumanEval/38"}


def root_cause(diag: str) -> str:
    m = re.search(r"ROOT_CAUSE:\s*(.+?)(?:\n[A-Z_]+:|$)", diag, re.S)
    txt = (m.group(1) if m else diag)
    return re.sub(r"\s+", " ", txt).strip().lower()


def sim(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, a, b).ratio()


def main():
    stats = defaultdict(lambda: {"episodes": 0, "fixated": 0, "sims": [],
                                 "examples": []})
    for path in sorted(RESULTS.glob("main*_s*_c*.jsonl")):
        m = RUN_RE.match(path.stem)
        if not m:
            continue
        key = (m["prefix"], m["cond"])
        for line in path.read_text().splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if r["task_id"] in EXCLUDED:
                continue
            diags = [a["diagnosis"] for a in r.get("attempts", [])
                     if a.get("diagnosis")]
            if len(diags) < 2:
                continue
            rcs = [root_cause(d) for d in diags]
            pairs = [sim(rcs[i], rcs[i + 1]) for i in range(len(rcs) - 1)]
            mean = sum(pairs) / len(pairs)
            s = stats[key]
            s["episodes"] += 1
            s["sims"].append(mean)
            if mean >= THRESHOLD:
                s["fixated"] += 1
                if len(s["examples"]) < 3:
                    s["examples"].append({
                        "run": path.stem, "task": r["task_id"],
                        "passed": r["passed"], "mean_similarity": round(mean, 3),
                        "diagnoses": diags})

    lines = ["# F4 mechanism — diagnosis fixation", "",
             "Episode = one task in one run with >=2 diagnoses. Similarity =",
             "difflib ratio between consecutive normalised ROOT_CAUSE fields;",
             f"an episode counts as fixated when the mean exceeds {THRESHOLD}.", "",
             "| model | condition | episodes | fixated | fixation rate | mean similarity |",
             "|---|---|---|---|---|---|"]
    for (model, cond) in sorted(stats):
        s = stats[(model, cond)]
        if not s["episodes"]:
            continue
        lines.append(
            f"| {model} | {cond} | {s['episodes']} | {s['fixated']} | "
            f"{s['fixated']/s['episodes']:.3f} | "
            f"{sum(s['sims'])/len(s['sims']):.3f} |")

    lines += ["", "## Predictions and outcome", "",
              "P1 fixation higher in the weaker model (main8b > main)",
              "P2 fixation higher for self-diagnosis (c3) than isolated (c4)", ""]
    for model in ("main", "main8b"):
        for cond in ("c2", "c3", "c4"):
            s = stats.get((model, cond))
            if s and s["episodes"]:
                lines.append(f"- {model}/{cond}: "
                             f"{s['fixated']/s['episodes']:.3f} "
                             f"(n={s['episodes']})")

    lines += ["", "## Verbatim examples (most fixated episodes)", ""]
    for (model, cond) in sorted(stats):
        for ex in stats[(model, cond)]["examples"][:2]:
            lines += [f"### {model} / {cond} / {ex['task']} "
                      f"(similarity {ex['mean_similarity']}, "
                      f"final passed={ex['passed']})", ""]
            for i, d in enumerate(ex["diagnoses"], 1):
                snippet = re.sub(r"\s+", " ", d)[:260]
                lines.append(f"{i}. {snippet}")
            lines.append("")

    OUT.mkdir(exist_ok=True)
    (OUT / "fixation.md").write_text("\n".join(lines))
    print("\n".join(lines[:40]))
    print(f"\nwritten: {OUT}/fixation.md")


if __name__ == "__main__":
    main()
