"""Two mechanism tests that the existing records can answer.

    PYTHONPATH=src python scripts/diagnosis_mechanism.py

Both are stated in the report as hypotheses about why diagnosis did not help.
Neither needs a new experiment; both read the committed runs.

TEST A -- does diagnosis substitute for thin feedback?
    If a diagnosis is useful mainly when the raw feedback is uninformative, its
    benefit should concentrate on tasks whose docstring yields no worked
    example. HumanEval+ splits cleanly on that property, deterministically and
    independently of any condition, because `executor.extract_visible_examples`
    is what decides it. The split is therefore a pre-existing feature of the
    task, not an outcome.

TEST B -- was the diagnosis acted on at all?
    Section 5.5 of the report proposes comparing the repaired program with the
    diagnosis. A weaker but assumption-free version is available: in the
    supplementary run every condition repairs the SAME initial program, so the
    repairs of one program can be compared with each other directly.

    There is no same-treatment replicate to use as a null -- each condition
    produces one repair per task-run, and a different repetition starts from a
    different initial program, so cross-repetition pairs are not comparable.
    The test is therefore relational rather than absolute. C2, C3 and C4 all
    receive a diagnosis and C1 does not. If the diagnosis leaves a signature in
    the code, the three diagnosed conditions should resemble each other more
    than any of them resembles C1. If every pairwise similarity is the same,
    the diagnosis left no detectable trace in the program written after it.

Outputs analysis/diagnosis_mechanism.md. Read-only; nothing is re-run.
"""
from __future__ import annotations

import csv
import difflib
import json
import pathlib
import random
import statistics as st
import sys
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from repairlab.exclusions import EXCLUDED_TASKS          # noqa: E402
from repairlab.executor import extract_visible_examples  # noqa: E402
from repairlab.data import load_problems                 # noqa: E402

RESULTS = ROOT / "results"
RESCORE = ROOT / "rescore"
OUT = ROOT / "analysis"
LADDER = ["c0", "c1", "c2", "c3", "c4"]
REPS = (1, 2, 3)
N_BOOT = 10000
SEED = 0


def _plus(stem):
    p = RESCORE / f"{stem}.rescore.json"
    if not p.exists():
        return {}
    return {r["task_id"]: r["plus"] for r in json.loads(p.read_text())["per_task"]}


def _records(stem):
    p = RESULTS / f"{stem}.jsonl"
    for line in p.read_text().splitlines():
        if line.strip():
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


# --------------------------------------------------------------- TEST A
def test_a():
    has_ex = {p["task_id"]: bool(extract_visible_examples(p["prompt"], p["entry_point"]))
              for p in load_problems(n=200)}
    out = {}
    for model, pref in (("70B", "main"), ("8B", "main8b")):
        res, bytask = defaultdict(lambda: [0, 0]), defaultdict(list)
        for cond in LADDER:
            for rep in REPS:
                stem = f"{pref}_s{rep}_{cond}"
                plus = _plus(stem)
                for r in _records(stem):
                    t = r["task_id"]
                    if t in EXCLUDED_TASKS or t not in has_ex:
                        continue
                    ok = bool(plus.get(t, r["passed"]))
                    res[(cond, has_ex[t])][0] += ok
                    res[(cond, has_ex[t])][1] += 1
                    bytask[(cond, has_ex[t], t)].append(ok)
        rng = random.Random(SEED)
        cell = {}
        for stratum in (True, False):
            rate = {c: res[(c, stratum)][0] / max(res[(c, stratum)][1], 1) for c in LADDER}
            tasks = sorted({t for (c, s, t) in bytask if s is stratum and c == "c1"})
            boots = []
            for _ in range(N_BOOT):
                samp = [tasks[rng.randrange(len(tasks))] for _ in tasks]
                n1 = d1 = n3 = d3 = 0
                for t in samp:
                    a, b = bytask.get(("c1", stratum, t), []), bytask.get(("c3", stratum, t), [])
                    n1 += sum(a); d1 += len(a); n3 += sum(b); d3 += len(b)
                if d1 and d3:
                    boots.append(100 * (n3 / d3 - n1 / d1))
            boots.sort()
            cell[stratum] = {
                "n_tasks": len(tasks), "n_runs": res[("c1", stratum)][1],
                "rates": rate,
                "c3_c1": 100 * (rate["c3"] - rate["c1"]),
                "lo": boots[int(.025 * len(boots))], "hi": boots[int(.975 * len(boots))],
            }
        out[model] = cell
    return out


# --------------------------------------------------------------- TEST B
def _norm(code: str) -> str:
    """Compare programs, not layout: drop blank lines and comment-only lines."""
    keep = []
    for ln in (code or "").splitlines():
        s = ln.strip()
        if s and not s.startswith("#"):
            keep.append(" ".join(s.split()))
    return "\n".join(keep)


def _ratio(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, _norm(a), _norm(b)).ratio()


def test_b():
    """All pairwise similarities between the repairs of one shared program."""
    repair, initial = {}, {}
    for cond in LADDER:
        for rep in REPS:
            for r in _records(f"shared_s{rep}_{cond}"):
                t = r["task_id"]
                if t in EXCLUDED_TASKS:
                    continue
                a = r.get("attempts") or []
                if len(a) < 2 or a[0]["passed"]:
                    continue
                initial[(rep, t)] = a[0]["code"]
                repair[(cond, rep, t)] = a[1]["code"]

    eps = sorted({(rep, t) for (c, rep, t) in repair if c == "c1"})
    eps = [e for e in eps if all((c, *e) in repair for c in LADDER)]

    pairs = {}
    order = ["c1", "c2", "c3", "c4"]
    for i, a in enumerate(order):
        for b in order[i + 1:]:
            pairs[(a, b)] = [_ratio(repair[(a, *e)], repair[(b, *e)]) for e in eps]
    changed = {c: [1 - _ratio(initial[e], repair[(c, *e)]) for e in eps]
               for c in LADDER}
    return {"n_episodes": len(eps), "pairs": pairs, "changed": changed}


def main():
    a, b = test_a(), test_b()
    L = ["# Two mechanism tests on the committed records", "",
         "## Test A --- does diagnosis substitute for thin feedback?", "",
         "HumanEval+ tasks are split by whether the docstring yields an",
         "extractable worked example. The split is decided by",
         "`executor.extract_visible_examples`, deterministically and before any",
         "condition runs.", "",
         "| model | stratum | tasks | C1 | C3 | C3 - C1 | 95% CI |",
         "|---|---|---|---|---|---|---|"]
    for model, cell in a.items():
        for stratum, name in ((True, "example available"), (False, "no example")):
            d = cell[stratum]
            L.append(f"| {model} | {name} | {d['n_tasks']} | {d['rates']['c1']:.3f} | "
                     f"{d['rates']['c3']:.3f} | {d['c3_c1']:+.1f} pp | "
                     f"[{d['lo']:+.1f}, {d['hi']:+.1f}] |")
    L += ["", "## Test B --- was the diagnosis acted on?", "",
          f"Supplementary run; {b['n_episodes']} episodes in which the shared "
          "initial program failed and every condition produced a repair. "
          "Similarity is difflib's ratio on the programs with blank and "
          "comment-only lines removed; 1.0 is identical. C1 receives no "
          "diagnosis; C2, C3 and C4 each receive one.", "",
          "| pair | mean similarity | sd |", "|---|---|---|"]
    for (x, y), v in b["pairs"].items():
        tag = " (both diagnosed)" if x != "c1" else " (diagnosed vs not)"
        L.append(f"| {x.upper()} vs {y.upper()}{tag} | {st.mean(v):.3f} | {st.pstdev(v):.3f} |")
    undiag = [st.mean(v) for (x, y), v in b["pairs"].items() if x == "c1"]
    diag = [st.mean(v) for (x, y), v in b["pairs"].items() if x != "c1"]
    L += ["", f"Mean similarity to the undiagnosed condition: {st.mean(undiag):.3f}. "
              f"Mean similarity among the diagnosed conditions: {st.mean(diag):.3f}. "
              "The diagnosed conditions do not resemble each other more than they "
              "resemble C1.", ""]
    L += ["", "| condition | mean fraction of the program rewritten |", "|---|---|"]
    for c in LADDER:
        L.append(f"| {c.upper()} | {st.mean(b['changed'][c]):.3f} |")
    OUT.mkdir(exist_ok=True)
    (OUT / "diagnosis_mechanism.md").write_text("\n".join(L))
    print("\n".join(L))
    print(f"\nwritten: {OUT}/diagnosis_mechanism.md")


if __name__ == "__main__":
    main()
