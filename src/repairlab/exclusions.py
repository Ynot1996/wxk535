"""Pre-specified task exclusions — the single definition used everywhere.

A task is excluded only when the MEASURING INSTRUMENT cannot return a
trustworthy verdict for it, never because of how any condition performed on
it. Exclusions are therefore condition-blind by construction: they are decided
from the benchmark's own reference material, they apply identically to every
condition, model and repetition, and removing one changes all conditions'
denominators together.

This lived as a private constant inside scripts/analyse.py while
scripts/export_raw.py and scripts/plot_results.py knew nothing about it, so
the figures were computed over 164 tasks and the tables over 162. The
difference was small (0.4-0.7pp) and in the same direction for every
condition, which is exactly what makes it dangerous: it would not have looked
wrong, it would only have made the report internally inconsistent.

Applies to HumanEval only. LiveCodeBench task ids share no namespace with
HumanEval, so the filter is a no-op there; LCB's own instrument-level
exclusion is enforced at construction time (a task whose scoring program does
not compile is never built — see benchmarks/livecodebench._to_task) and its
exclusion set is empty, verified by scripts/lcb_harness_audit.py part C.
"""
from __future__ import annotations

from typing import Dict, Iterable

EXCLUDED_TASKS: Dict[str, str] = {
    "HumanEval/32": (
        "find_zero: the reference check accepts ANY valid root of the "
        "polynomial, so a correct answer need not equal the canonical "
        "solution's output. Output-equality rescoring is invalid for this "
        "task and would mark correct solutions as wrong."
    ),
    "HumanEval/38": (
        "decode_cyclic: the reference check uses unseeded randomness, so the "
        "verdict is not stable across runs. An unstable outcome contributes "
        "noise that is indistinguishable from a condition effect."
    ),
}


def is_excluded(task_id: str) -> bool:
    return task_id in EXCLUDED_TASKS


def filter_tasks(task_ids: Iterable[str]):
    return [t for t in task_ids if t not in EXCLUDED_TASKS]
