"""Export the result files as tidy, long-format CSVs.

Supervisor requirement (Dr. Chen Tao, 2026-08-02): the recorded data must be
raw enough that any mean or standard deviation can be computed from it and
statistical tests run later. The JSONL records already satisfy that, but they
are nested and one file per run, which invites analysis scripts to re-derive
the grouping keys each time — and a summary that is recomputed differently in
two places is a summary that will eventually disagree with itself.

This writes three tables in long format, one row per observation, no
aggregation. Every mean, standard deviation, confidence interval and test
statistic in the dissertation is computed downstream from these files.

  task_runs.csv   one row per (model, benchmark, rep, condition, task_id)
                  -> the unit of the paired analyses (McNemar, bootstrap)
  attempts.csv    one row per repair iteration within a task run
                  -> error-class trajectories, feedback-source distributions
  llm_calls.csv   one row per model call, with role and step
                  -> cost decomposition; present for runs logged after
                     2026-08-02 (see the note on coverage below)

COVERAGE, stated explicitly rather than left for a reader to discover.
The HumanEval+ main experiment was recorded before per-call logging existed.
For those runs `llm_calls.csv` is empty and `attempts.code` is null; the
task-level token totals and all grouping keys are complete, so every primary
analysis is unaffected. What cannot be done on HumanEval+ is the cost
DECOMPOSITION (how much of a condition's spend is the diagnosis step) and the
repair-trajectory diff. Both are reported on LiveCodeBench only. Re-running
4,920 task-runs to recover a secondary analysis was judged a poor trade; the
limitation is disclosed instead.

`rep` is read from the record when present and otherwise parsed from the file
name (`..._s2_c3` -> 2), which is lossless for every run recorded to date.

Usage:
    PYTHONPATH=src python3 scripts/export_raw.py [--out analysis/raw]
"""
from __future__ import annotations

import argparse
import csv
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from repairlab.exclusions import EXCLUDED_TASKS   # noqa: E402

RESULTS = ROOT / "results"
RESCORE = ROOT / "rescore"
_REP_RE = re.compile(r"_s(\d+)(?:_|$)")

# Report-grade run-name namespaces. Everything else is exploratory or
# quarantined and must never enter a reported statistic.
REPORT_PREFIXES = ("main_s", "main8b_s", "lcb_v2_s", "lcb_v2_8b_s")

# Runs withdrawn from analysis, with the reason. They are exported and
# labelled rather than deleted: the harness audit is computed from them, and
# a quarantine that leaves no trace is indistinguishable from data that never
# existed.
QUARANTINED = {
    "lcb_main": "2026-08-02: scored by the defective LCB check() builder; "
                "16/63 tasks failed for every candidate regardless of output",
}


def run_class(run_name: str) -> str:
    """-> report | quarantined | exploratory.

    Exported on every row so that an ad-hoc `groupby` over the raw CSV cannot
    silently mix quarantined or pilot runs into a reported number. Filtering
    on `run_class == 'report'` is the intended default for every analysis.
    """
    for prefix, _ in QUARANTINED.items():
        if run_name.startswith(prefix):
            return "quarantined"
    return "report" if run_name.startswith(REPORT_PREFIXES) else "exploratory"


TASK_RUN_COLS = [
    "run_name", "run_class", "model", "benchmark", "benchmark_source",
    "rep", "condition",
    "task_id", "excluded", "passed", "passed_plus", "iterations", "n_attempts",
    "final_error_class",
    "prompt_tokens", "completion_tokens", "total_tokens", "wall_time_s",
    "temperature", "k", "max_iterations", "timeout_s", "timestamp",
]
ATTEMPT_COLS = [
    "run_name", "run_class", "model", "benchmark", "rep", "condition", "task_id",
    "attempt_index", "passed", "error_class", "feedback_source",
    "has_diagnosis", "diagnosis_chars", "exec_latency_s", "code_chars",
]
CALL_COLS = [
    "run_name", "run_class", "model", "benchmark", "rep", "condition", "task_id",
    "call_index", "iteration", "role", "step",
    "prompt_tokens", "completion_tokens", "latency_s",
]


def _rep(rec: dict, stem: str):
    if rec.get("rep") is not None:
        return rec["rep"]
    m = _REP_RE.search(stem)
    return int(m.group(1)) if m else None


def _benchmark(rec: dict):
    """Normalised benchmark key.

    The `--benchmark` flag postdates the HumanEval+ main experiment, so its
    4,920 records carry no `benchmark` field at all. Left unnormalised, that
    key is null for the entire main experiment and any groupby on it silently
    drops the primary results — the most dangerous class of analysis bug,
    because it produces a plausible-looking table rather than an error. The
    value is recoverable from `benchmark_source`, which was always written.
    """
    if rec.get("benchmark"):
        return rec["benchmark"]
    src = (rec.get("benchmark_source") or "").lower()
    if src.startswith("humaneval"):
        return "humaneval"
    return src or None


def _keys(rec: dict, stem: str) -> dict:
    return {
        "run_name": rec.get("run_name") or stem,
        "run_class": run_class(rec.get("run_name") or stem),
        "model": rec.get("model"),
        "benchmark": _benchmark(rec),
        "rep": _rep(rec, stem),
        "condition": rec.get("condition"),
        "task_id": rec.get("task_id"),
    }


def export(out_dir: pathlib.Path, pattern: str = "*.jsonl") -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in RESULTS.glob(pattern)
                   if not p.name.startswith("_"))   # skip scratch/test files

    task_rows, attempt_rows, call_rows = [], [], []
    missing_rep, no_calls, rescored = set(), set(), set()

    for path in files:
        stem = path.stem
        # HumanEval+ scores live in rescore/, not in the run's own JSONL: the
        # `passed` written at run time is the BASE suite. `passed_plus` is the
        # primary outcome, so both are carried side by side and named for what
        # they are — a single ambiguous `passed` column invites an entire
        # analysis to be run against the wrong measure without noticing.
        plus = {}
        rp = RESCORE / f"{stem}.rescore.json"
        if rp.exists():
            try:
                for row in json.loads(rp.read_text()).get("per_task", []):
                    plus[row["task_id"]] = int(bool(row["plus"]))
            except (json.JSONDecodeError, KeyError, TypeError):
                pass
        if plus:
            rescored.add(stem)

        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue                            # truncated crash remnant
            k = _keys(rec, stem)
            if k["rep"] is None:
                missing_rep.add(stem)

            attempts = rec.get("attempts") or []
            task_rows.append({
                **k,
                "benchmark_source": rec.get("benchmark_source"),
                # Flagged, not dropped: the row stays so the exclusion is
                # auditable and its effect measurable, but every downstream
                # statistic filters on it. Silently dropping rows here would
                # make the exclusion invisible in the exported data.
                "excluded": int(rec.get("task_id") in EXCLUDED_TASKS),
                "passed": int(bool(rec.get("passed"))),
                "passed_plus": plus.get(rec.get("task_id")),
                "iterations": rec.get("iterations"),
                "n_attempts": rec.get("n_attempts"),
                "final_error_class": (attempts[-1].get("error_class")
                                      if attempts else None),
                "prompt_tokens": rec.get("prompt_tokens"),
                "completion_tokens": rec.get("completion_tokens"),
                "total_tokens": (rec.get("prompt_tokens") or 0)
                                + (rec.get("completion_tokens") or 0),
                "wall_time_s": rec.get("wall_time_s"),
                "temperature": rec.get("temperature"),
                "k": rec.get("k"),
                "max_iterations": rec.get("max_iterations"),
                "timeout_s": rec.get("timeout_s"),
                "timestamp": rec.get("timestamp"),
            })

            for i, a in enumerate(attempts):
                diag = a.get("diagnosis") or ""
                code = a.get("code")
                attempt_rows.append({
                    **k,
                    "attempt_index": i,
                    "passed": int(bool(a.get("passed"))),
                    "error_class": a.get("error_class"),
                    "feedback_source": a.get("feedback_source"),
                    "has_diagnosis": int(bool(diag.strip())),
                    "diagnosis_chars": len(diag),
                    "exec_latency_s": a.get("latency_s"),
                    # null (not 0) where the trajectory was never recorded, so
                    # absent data is never mistaken for an empty program
                    "code_chars": len(code) if code is not None else None,
                })

            calls = rec.get("llm_calls")
            if not calls:
                no_calls.add(stem)
            for j, c in enumerate(calls or []):
                call_rows.append({
                    **k,
                    "call_index": j,
                    "iteration": c.get("iteration"),
                    "role": c.get("role"),
                    "step": c.get("step"),
                    "prompt_tokens": c.get("prompt_tokens"),
                    "completion_tokens": c.get("completion_tokens"),
                    "latency_s": c.get("latency_s"),
                })

    def write(name, cols, rows):
        p = out_dir / name
        with open(p, "w", newline="") as f:
            # lineterminator="\n": csv.writer defaults to CRLF, which makes every
            # regeneration look like a whole-file rewrite in git and destroys
            # the usefulness of the diff.
            w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        print(f"  {p.relative_to(ROOT)}: {len(rows)} rows")
        return p

    print(f"exporting {len(files)} result file(s) -> {out_dir.relative_to(ROOT)}")
    write("task_runs.csv", TASK_RUN_COLS, task_rows)
    write("attempts.csv", ATTEMPT_COLS, attempt_rows)
    write("llm_calls.csv", CALL_COLS, call_rows)

    if missing_rep:
        print(f"\n  WARNING: {len(missing_rep)} run(s) have no recoverable "
              f"repetition index; they cannot enter a between-repetition "
              f"mean/std: {sorted(missing_rep)[:5]}")
    print(f"\n  HumanEval+ (plus) scores merged for {len(rescored)} run(s); "
          f"`passed` is the BASE suite, `passed_plus` the primary outcome.")
    if no_calls:
        print(f"\n  note: {len(no_calls)} run(s) predate per-call logging, so "
              f"cost decomposition is unavailable for them (expected for the "
              f"HumanEval+ main experiment; see this script's docstring).")
    return {"task_runs": len(task_rows), "attempts": len(attempt_rows),
            "llm_calls": len(call_rows)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "analysis" / "raw"))
    ap.add_argument("--pattern", default="*.jsonl")
    a = ap.parse_args()
    export(pathlib.Path(a.out), a.pattern)


if __name__ == "__main__":
    main()
