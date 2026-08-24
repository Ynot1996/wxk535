"""F4 mechanism: diagnosis accuracy and its effect on repair (H1, H2).

    PYTHONPATH=src python scripts/diagnosis_accuracy.py                # HumanEval+
    PYTHONPATH=src python scripts/diagnosis_accuracy.py --prefixes lcb_v2_8b,lcb_v2

Pre-registered metric (research_questions.md, RQ1 mechanism): agreement
between the model-asserted ERROR_CLASS in a structured diagnosis (C3/C4) and
the executor's deterministic taxonomy for the same attempt.

Hypotheses tested:
  H1  diagnosis accuracy is much lower for the weaker model (8B << 70B)
  H2  within a model, repair succeeds more often when the diagnosis agrees
      with the executor's classification than when it disagrees

Writes analysis/diagnosis_accuracy[_<suffix>].md, including a confusion matrix
of asserted vs actual classes and the repair rate split by agreement.

`--prefixes` selects which run namespaces to analyse. It defaults to the
HumanEval+ pair so the committed default output is unchanged. It exists because
the report's headline mechanism figure -- what the diagnoser asserted when the
hidden verdict was a timeout -- is a LiveCodeBench number, and HumanEval+ has
almost no timeouts (0.6% of attempts) to compute it from. Without this flag that
figure could not be reproduced from the committed scripts.
"""
import argparse
import json
import math
import pathlib
import re
from collections import defaultdict

RESULTS = pathlib.Path("results")
OUT = pathlib.Path("analysis")
DEFAULT_PREFIXES = ["main8b", "main"]


def build_run_re(prefixes):
    """Longest-first alternation so `lcb_v2_8b` is not eaten by `lcb_v2`."""
    alt = "|".join(sorted((re.escape(p) for p in prefixes), key=len, reverse=True))
    return re.compile(rf"^(?P<prefix>{alt})_s(?P<rep>\d+)_(?P<cond>c\d)$")
EXCLUDED = {"HumanEval/32", "HumanEval/38"}
STRUCTURED = {"c3", "c4"}          # only these emit a schema with ERROR_CLASS

# model vocabulary -> executor taxonomy
ASSERTED = {
    "syntax": "syntax_error",
    "logic": "assertion_failure",
    "runtime-exception": "runtime_exception",
    "timeout": "timeout",
    "other": "other",
}


def canon_actual(ec: str) -> str:
    if not ec:
        return "none"
    if ec == "syntax_error":
        return "syntax_error"
    if ec == "assertion_failure":
        return "assertion_failure"
    if ec == "timeout":
        return "timeout"
    if ec.startswith("exception:") or ec == "name_error":
        return "runtime_exception"
    return "other"


def asserted_class(diag: str):
    m = re.search(r"ERROR_CLASS:\s*([A-Za-z\-]+)", diag)
    if not m:
        return None
    return ASSERTED.get(m.group(1).strip().lower())


def binom_two_sided(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n))


def main(prefixes=None, suffix=""):
    prefixes = prefixes or DEFAULT_PREFIXES
    RUN_RE = build_run_re(prefixes)
    # per (model, cond): counts
    agree = defaultdict(int)
    total = defaultdict(int)
    unparsed = defaultdict(int)
    confusion = defaultdict(lambda: defaultdict(int))     # model -> (a,b) -> n
    # episode-level: did the FIRST diagnosis agree, and was the task repaired?
    ep = defaultdict(lambda: {"agree_rep": 0, "agree_n": 0,
                              "dis_rep": 0, "dis_n": 0})

    for path in sorted(RESULTS.glob("*_s*_c*.jsonl")):
        m = RUN_RE.match(path.stem)
        if not m or m["cond"] not in STRUCTURED:
            continue
        model, cond = m["prefix"], m["cond"]
        for line in path.read_text().splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if r["task_id"] in EXCLUDED:
                continue
            atts = r.get("attempts", [])
            first_agree = None
            for i, a in enumerate(atts):
                d = a.get("diagnosis") or ""
                if not d:
                    continue
                # the diagnosis at index i describes the failure at index i-1
                prev = atts[i - 1] if i > 0 else None
                if prev is None or prev.get("passed"):
                    continue
                actual = canon_actual(prev.get("error_class"))
                claim = asserted_class(d)
                key = (model, cond)
                if claim is None:
                    unparsed[key] += 1
                    continue
                total[key] += 1
                ok = (claim == actual)
                agree[key] += ok
                confusion[model][(claim, actual)] += 1
                if first_agree is None:
                    first_agree = ok
            if first_agree is not None:
                e = ep[(model, cond)]
                if first_agree:
                    e["agree_n"] += 1
                    e["agree_rep"] += bool(r["passed"])
                else:
                    e["dis_n"] += 1
                    e["dis_rep"] += bool(r["passed"])

    lines = ["# F4 mechanism — diagnosis accuracy (H1, H2)", "",
             "Asserted ERROR_CLASS (C3/C4 schema) vs the executor's",
             "deterministic classification of the failure being diagnosed.",
             "Mapping: syntax->syntax_error, logic->assertion_failure,",
             "runtime-exception->{exception:*, name_error}, timeout->timeout.", "",
             "## H1 — diagnosis accuracy by model and condition", "",
             "| model | condition | diagnoses | agreement | unparsed |",
             "|---|---|---|---|---|"]
    for key in sorted(total):
        model, cond = key
        n = total[key]
        lines.append(f"| {model} | {cond} | {n} | {agree[key]/n:.3f} | "
                     f"{unparsed[key]} |")
    for model in ("main", "main8b"):
        ns = [total[k] for k in total if k[0] == model]
        ags = [agree[k] for k in total if k[0] == model]
        if ns:
            lines.append(f"\n**{model} pooled agreement: "
                         f"{sum(ags)/sum(ns):.3f}** (n={sum(ns)})")

    lines += ["", "## H2 — repair rate by whether the first diagnosis agreed", "",
              "| model | condition | agreed: repaired/n (rate) | "
              "disagreed: repaired/n (rate) | difference |",
              "|---|---|---|---|---|"]
    for key in sorted(ep):
        e = ep[key]
        if not (e["agree_n"] and e["dis_n"]):
            continue
        ar, an = e["agree_rep"], e["agree_n"]
        dr, dn = e["dis_rep"], e["dis_n"]
        # The two groups are NOT paired: whether a diagnosis agreed with the
        # executor is a property of the episode, not a treatment assigned to
        # it. A McNemar-style test is therefore invalid here and is not
        # computed. Report the rates and their difference only (log 2026-07-30).
        lines.append(f"| {key[0]} | {key[1]} | {ar}/{an} ({ar/an:.3f}) | "
                     f"{dr}/{dn} ({dr/dn:.3f}) | {ar/an - dr/dn:+.3f} |")
    lines.append("\n*The H2 groups are not paired: agreement is a property of "
                 "the episode rather than a treatment assigned to it. No test "
                 "statistic is computed; the rates and their difference are "
                 "reported directly.*")

    lines += ["", "## Confusion matrices (asserted -> actual)", ""]
    for model, cm in confusion.items():
        classes = sorted({c for pair in cm for c in pair})
        lines += [f"### {model}", "",
                  "| asserted \\ actual | " + " | ".join(classes) + " |",
                  "|---" * (len(classes) + 1) + "|"]
        for a in classes:
            row = [str(cm.get((a, b), 0)) for b in classes]
            lines.append(f"| {a} | " + " | ".join(row) + " |")
        lines.append("")

    OUT.mkdir(exist_ok=True)
    name = f"diagnosis_accuracy{suffix}.md"
    (OUT / name).write_text("\n".join(lines))
    print("\n".join(lines))
    print(f"written: {OUT}/{name}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefixes", default=",".join(DEFAULT_PREFIXES),
                    help="comma-separated run namespaces, e.g. lcb_v2_8b,lcb_v2")
    ap.add_argument("--suffix", default=None,
                    help="output becomes analysis/diagnosis_accuracy<suffix>.md")
    a = ap.parse_args()
    pref = [x.strip() for x in a.prefixes.split(",") if x.strip()]
    sfx = a.suffix if a.suffix is not None else (
        "" if pref == DEFAULT_PREFIXES else "_" + "_".join(pref))
    main(pref, sfx)
