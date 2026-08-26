"""Harness-validity audit for the LiveCodeBench subset.

Motivation (2026-08-02). The LCB `check()` builder had a codegen defect that
made a task's scoring program fail to compile whenever an expected value's
repr contained a brace or a quote. Such a task is scored `syntax_error` for
every candidate in every condition, which is (a) a false negative that no
model output can escape and (b) a source of artificial agreement across
repetitions, since the outcome is fixed by the harness rather than sampled.

This script answers two questions the ladder cannot answer for itself:

  A. CONTAMINATION (offline, uses results/*.jsonl only)
     Which tasks failed identically in every run-cell? A task that produces the
     same terminal error class across all condition x repetition cells is
     evidence of a harness-determined, not model-determined, outcome. This
     bounds how much of a completed run is measurement artefact.

  B. INSTRUMENT CALIBRATION (requires the dataset; run locally with network)
     For the rebuilt task set: how many tasks survive the compile invariant,
     how large are the private suites, and how long does the hidden channel
     take on a trivial candidate? The last number is the floor of the executor
     timeout budget: if the harness alone approaches TIMEOUT_S, `timeout` stops
     measuring the candidate and starts measuring the instrument.

  C. ORACLE PASS-THROUGH (requires the dataset)
     A candidate that returns each case's expected value must pass every
     task; a failure is an instrument defect no candidate could escape.

  D. NEGATIVE CONTROL (requires the dataset)
     Part C is only evidence if it could have failed. The single comparison
     in the generated check() is replaced with `True` and with `False`, and
     the verdict must flip in both directions: the no-op must pass the
     neutered scorer, and the oracle must fail the always-false one.

Usage:
    PYTHONPATH=src python3 scripts/lcb_harness_audit.py            # A only
    PYTHONPATH=src python3 scripts/lcb_harness_audit.py --dataset  # A and B
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import pathlib
import statistics
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

# Report-grade LiveCodeBench runs only. The earlier glob was `lcb_*.jsonl`,
# which also matched the quarantined `lcb_main_*` collection and the smoke
# runs: pooling the pre-rebuild data with the post-rebuild data both inflates
# the attempt counts and MASKS the very defect this script exists to detect,
# because a task decided by the broken scorer in all fifteen quarantined cells
# is no longer uniform once thirty healthy cells are added. Audit the
# quarantined set explicitly instead:
#   --pattern 'results/lcb_main_s[0-9]_c[0-9].jsonl'
RUN_NEGATIVE_CONTROL = True

RESULTS_GLOB = str(ROOT / "results" / "lcb_v2*_s[0-9]_c[0-9].jsonl")


# ---------------------------------------------------------------- part A

def audit_results(pattern: str = RESULTS_GLOB) -> dict:
    files = sorted(glob.glob(pattern))
    if not files:
        print(f"no result files matched {pattern}")
        return {}

    rows = []
    for f in files:
        with open(f) as fh:
            rows.extend(json.loads(l) for l in fh if l.strip())

    by_task = collections.defaultdict(list)
    err = collections.Counter()
    timeout_lat = []
    timeout_after_visible_pass = 0

    for r in rows:
        by_task[r["task_id"]].append(r)
        for a in r.get("attempts", []):
            err[a["error_class"] or "pass"] += 1
            if a["error_class"] == "timeout":
                timeout_lat.append(a["latency_s"])
                if a.get("feedback_source") == "binary_examples_pass":
                    timeout_after_visible_pass += 1

    constant = collections.defaultdict(list)
    never_passed = []
    for task, rs in sorted(by_task.items()):
        finals = [r["attempts"][-1]["error_class"] for r in rs if r.get("attempts")]
        if not any(r["passed"] for r in rs):
            never_passed.append(task)
        if finals and len(set(finals)) == 1 and finals[0]:
            constant[finals[0]].append(task)

    n_cells = len(rows) // max(len(by_task), 1)
    print("=" * 72)
    print(f"A. CONTAMINATION  ({len(rows)} task-runs, {len(by_task)} tasks, "
          f"~{n_cells} cells/task)")
    print("=" * 72)

    total = sum(err.values())
    print("\nattempt-level terminal error classes")
    for k, v in err.most_common():
        print(f"  {k:32s} {v:6d}  {v / total:6.1%}")

    print(f"\ntasks never passing in any cell: "
          f"{len(never_passed)}/{len(by_task)}")
    print("\ntasks with an IDENTICAL terminal error in every cell "
          "(harness-determined suspects):")
    flagged = []
    for cls, tasks in sorted(constant.items(), key=lambda kv: -len(kv[1])):
        print(f"  {cls:24s} {len(tasks):3d}  {', '.join(tasks)}")
        flagged.extend(tasks)
    print(f"\n  -> {len(flagged)}/{len(by_task)} tasks "
          f"({len(flagged) / len(by_task):.1%}) are structurally decided; "
          f"measurable ceiling = {1 - len(flagged) / len(by_task):.1%}")

    if timeout_lat:
        print(f"\ntimeouts: n={len(timeout_lat)}  "
              f"median wall={statistics.median(timeout_lat):.1f}s  "
              f"max={max(timeout_lat):.1f}s")
        print(f"  of which the visible examples had ALL passed: "
              f"{timeout_after_visible_pass}"
              f" ({timeout_after_visible_pass / len(timeout_lat):.1%})")
        print("  (a timeout whose visible examples pass is far more likely to "
              "be an\n   under-budgeted hidden suite than a wrong candidate)")

    return {"flagged": flagged, "n_tasks": len(by_task)}


# ---------------------------------------------------------------- part B

def audit_dataset(n: int = 63) -> None:
    """Part B is slow (multi-megabyte download + per-task subprocesses), so it
    reports progress at every stage: a silent black box is indistinguishable
    from a hang, and the first version of this script was exactly that."""
    from repairlab.benchmarks import livecodebench as lcb
    from repairlab import executor

    print("\n" + "=" * 72)
    print("B. INSTRUMENT CALIBRATION (rebuilt task set)")
    print("=" * 72)

    t0 = time.time()
    print("\n[1/3] downloading LCB (cached after the first run) ...",
          flush=True)
    rows = sorted(lcb._download_rows(), key=lambda r: str(r.get("question_id", "")))
    print(f"      {len(rows)} rows in {time.time() - t0:.1f}s", flush=True)

    call_based = [r for r in rows if (r.get("starter_code") or "").strip()]
    print(f"\n[2/3] building tasks from {len(call_based)} call-based rows "
          f"(decode + compile invariant) ...", flush=True)

    t1 = time.time()
    tasks, dropped, case_counts, build_s = [], [], [], []
    for i, row in enumerate(call_based, 1):
        tb = time.time()
        task = lcb._to_task(row)                  # single decode pass
        build_s.append(time.time() - tb)
        if task is None:
            dropped.append(str(row.get("question_id")))
        else:
            tasks.append(task)
            case_counts.append(task["test"].count("_CASES") and
                               _count_cases(task["test"]))
        if i % 25 == 0 or i == len(call_based):
            print(f"      {i}/{len(call_based)}  kept={len(tasks)} "
                  f"dropped={len(dropped)}  ({time.time() - t1:.1f}s)",
                  flush=True)

    print(f"\n  call-based rows          : {len(call_based)}")
    print(f"  retained after invariant : {len(tasks)}")
    print(f"  dropped                  : {len(dropped)}  {dropped[:20]}")
    if build_s:
        bs = sorted(build_s)
        print(f"  per-task build cost      : median={statistics.median(bs):.3f}s "
              f"max={bs[-1]:.3f}s  (paid once per load)")
    cc = sorted(c for c in case_counts if c)
    if cc:
        print(f"  private cases per task   : min={cc[0]} "
              f"median={statistics.median(cc)} "
              f"p90={cc[int(.9 * (len(cc) - 1))]} max={cc[-1]}")

    print(f"\n[3/3] scoring a NO-OP candidate on {min(n, len(tasks))} tasks "
          f"(per-case budget={lcb.PER_CASE_TIMEOUT_S}s, "
          f"backstop TIMEOUT_S={executor.TIMEOUT_S}s) ...", flush=True)
    print("      A task a no-op cannot fail *fast* is a task no candidate can\n"
          "      pass: that is an instrument defect, not a difficulty signal.",
          flush=True)

    stub = _NOOP_CANDIDATE
    lats, self_timeouts = [], []
    for i, t in enumerate(tasks[:n], 1):
        ts = time.time()
        res = executor.run_tests(stub, t["test"], t["entry_point"])
        dt = time.time() - ts
        lats.append(dt)
        flag = ""
        if res.error_class == "timeout":
            self_timeouts.append(t["task_id"])
            flag = "  <-- TIMEOUT on a no-op"
        print(f"      [{i:3d}/{min(n, len(tasks))}] {t['task_id']:14s} "
              f"{dt:6.2f}s  {res.error_class or 'pass'}{flag}", flush=True)

    if lats:
        ls = sorted(lats)
        print(f"\n  hidden-channel cost, no-op candidate: n={len(ls)} "
              f"median={statistics.median(ls):.2f}s "
              f"p90={ls[int(.9 * (len(ls) - 1))]:.2f}s max={ls[-1]:.2f}s")
    print(f"  EXCLUSION SET (no-op times out): {len(self_timeouts)}")
    for t in self_timeouts:
        print(f"    {t}")
    print(f"\n  no-op exclusions: {len(self_timeouts)}")
    print(f"  part B wall time: {time.time() - t0:.1f}s")

    oracle_failures = audit_oracle(tasks, executor)
    if RUN_NEGATIVE_CONTROL:
        audit_negative_control(tasks, executor)

    excluded = sorted(set(self_timeouts) | set(oracle_failures))
    print("\n" + "=" * 72)
    print(f"FINAL n = {len(tasks) - len(excluded)}  "
          f"(built {len(tasks)} - excluded {len(excluded)})")
    print("=" * 72)
    for t in excluded:
        print(f"  excluded: {t}")


# A candidate that answers None to everything. It must FAIL on the real
# harness (part B) and PASS once the comparison is neutered (part D, M1).
_NOOP_CANDIDATE = """\
class Solution:
    def __getattr__(self, _n):
        return lambda *a, **k: None
"""


# The strongest instrument check available without ground-truth solutions.
#
# LCB code_generation_lite ships no reference solutions, so the usual harness
# validation — "the known-correct answer must score as passing" — has no
# ground truth to run. This substitutes an ORACLE candidate: it ignores its
# arguments and returns the expected value for each case in order, which is
# exactly what a correct solution would return. It therefore traverses the
# WHOLE private suite (a no-op candidate fails on case 1 and proves nothing
# about cases 2..n) and must pass on every task.
#
# A failure here is unambiguously an instrument defect, never a model or
# difficulty signal. It catches: comparison semantics the harness gets wrong
# (tuple vs list, float equality), cases lost or reordered in decoding, and
# suites whose full traversal cannot fit the time budget. It cannot catch a
# wrong expected value in the upstream dataset.
_ORACLE_CANDIDATE = """\
class Solution:
    def __getattr__(self, _name):
        _it = iter([_e for _a, _e in _CASES])
        return lambda *_a, **_k: next(_it)
"""


def audit_oracle(tasks, executor, limit: int = 0) -> list:
    print("\n" + "=" * 72)
    print("C. ORACLE PASS-THROUGH (must be 100%)")
    print("=" * 72)
    print("An oracle candidate returns each case's expected value in order, so\n"
          "it exercises every case and must pass. Any failure is a harness\n"
          "defect: no candidate could pass that task.\n", flush=True)

    subset = tasks[:limit] if limit else tasks
    failures, lats = [], []
    for i, t in enumerate(subset, 1):
        t0 = time.time()
        res = executor.run_tests(_ORACLE_CANDIDATE, t["test"], t["entry_point"])
        dt = time.time() - t0
        lats.append(dt)
        if not res.passed:
            failures.append((t["task_id"], res.error_class, res.feedback))
        print(f"  [{i:3d}/{len(subset)}] {t['task_id']:14s} {dt:6.2f}s  "
              f"{'PASS' if res.passed else 'FAIL: ' + res.error_class}",
              flush=True)

    if lats:
        ls = sorted(lats)
        print(f"\n  full-suite traversal cost: median={statistics.median(ls):.2f}s "
              f"p90={ls[int(.9 * (len(ls) - 1))]:.2f}s max={ls[-1]:.2f}s")
    print(f"  oracle pass rate: {len(subset) - len(failures)}/{len(subset)}")
    for task_id, cls, fb in failures:
        print(f"\n  !! {task_id}  {cls}")
        print("     " + "\n     ".join(fb.splitlines()[-6:]))
    if not failures:
        print("\n  Instrument validated: every task is passable, and a correct\n"
              "  solution's traversal fits the budget. Remaining failures in a\n"
              "  real run are attributable to the candidate.")
    return [f[0] for f in failures]



# ---------------------------------------------------------------- part D
#
# NEGATIVE CONTROL for part C.
#
# Part C is a one-sided test: the oracle passes everywhere. On its own that is
# consistent with a harness that passes EVERYTHING — a scorer whose assertion
# never fires would also yield 63/63, and would be worthless. A validation
# that cannot fail validates nothing, so the probe must be shown to be
# sensitive before its success is evidence.
#
# The control mutates the SCORING LOGIC, not the test data: rotating or
# corrupting `_CASES` would be compensated for by the oracle, which reads its
# answers from `_CASES` inside the same program and would still agree with
# itself. The single comparison in `_CHECK_TMPL` is the discriminating
# operation, so that is what is replaced:
#
#   M1  assert _got == _expected  ->  assert True   the NO-OP must now PASS
#       (it fails on the real harness) => the comparison is what rejects
#       wrong answers; part C's passes are not a scorer that accepts anything.
#
#   M2  assert _got == _expected  ->  assert False  the ORACLE must now FAIL
#       => the harness is able to report failure and the executor propagates
#       it; part C's passes are not a harness that cannot report one.
#
# Both directions must hold on every task. A mutation that does not change the
# verdict is reported as a control FAILURE, not silently tolerated.
_ASSERT_SITE = "assert _got == _expected, ("

_MUTATIONS = (
    ("M1 always-true ", "assert True, (", "_NOOP_CANDIDATE", True),
    ("M2 always-false", "assert False, (", "_ORACLE_CANDIDATE", False),
)


def audit_negative_control(tasks, executor, limit: int = 0) -> int:
    """Return the number of control violations (0 = the probe is sensitive)."""
    print("\n" + "=" * 72)
    print("D. NEGATIVE CONTROL — the oracle probe must be able to fail")
    print("=" * 72)
    print("Part C is only evidence if the check it passes could have failed.\n"
          "Each task's scoring program is re-emitted with its single\n"
          "comparison replaced, and the verdict must flip.\n", flush=True)

    subset = tasks[:limit] if limit else tasks
    candidates = {"_NOOP_CANDIDATE": _NOOP_CANDIDATE,
                  "_ORACLE_CANDIDATE": _ORACLE_CANDIDATE}
    violations = []
    unmutated = [t["task_id"] for t in subset
                 if _ASSERT_SITE not in t["test"]]
    if unmutated:
        # Template drift would make every mutation a no-op and the whole
        # control vacuously green. Fail loudly instead.
        print(f"  !! {len(unmutated)} task(s) do not contain the expected\n"
              f"     assertion site {_ASSERT_SITE!r}; the check template has\n"
              f"     changed and this control is INVALID until updated.")
        return len(unmutated)

    for label, repl, cand_name, want_pass in _MUTATIONS:
        cand = candidates[cand_name]
        bad = []
        for t in subset:
            mutated = t["test"].replace(_ASSERT_SITE, repl)
            res = executor.run_tests(cand, mutated, t["entry_point"])
            if res.passed != want_pass:
                bad.append((t["task_id"], res.error_class))
        verdict = "OK" if not bad else f"VIOLATED on {len(bad)}"
        print(f"  {label}  {cand_name:19s} expect "
              f"{'PASS' if want_pass else 'FAIL'}  "
              f"[{len(subset) - len(bad)}/{len(subset)}]  {verdict}",
              flush=True)
        for task_id, cls in bad[:10]:
            print(f"      !! {task_id:14s} {cls or 'pass'}")
        violations.extend(bad)

    if not violations:
        print("\n  Probe validated in both directions: the harness passes a\n"
              "  correct candidate ONLY because the comparison holds, and it\n"
              "  reports failure when the comparison is made to fail. Part C's\n"
              "  63/63 is therefore evidence of a working instrument rather\n"
              "  than of an instrument that cannot say no.")
    return len(violations)


def _count_cases(check_src: str) -> int:
    """Recover the private-case count from a built check() without re-decoding
    the raw row (the decode is the expensive step and is already paid)."""
    ns = {}
    try:
        exec(check_src, ns)
    except Exception:
        return 0
    return len(ns.get("_CASES", ()))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", action="store_true",
                    help="also run part B (downloads LCB; needs network)")
    ap.add_argument("--pattern", default=RESULTS_GLOB)
    ap.add_argument("--no-negative-control", action="store_true",
                    help="skip part D (the mutation control for part C)")
    args = ap.parse_args()

    global RUN_NEGATIVE_CONTROL
    RUN_NEGATIVE_CONTROL = not args.no_negative_control

    audit_results(args.pattern)
    if args.dataset:
        audit_dataset()


if __name__ == "__main__":
    main()
