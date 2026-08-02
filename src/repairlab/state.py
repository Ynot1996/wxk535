"""Shared task state — the single Knowledge object every graph node reads/writes.

Per-iteration logging fields (error_class, diagnosis, code, outcome) implement
the reproducibility commitment in the project README: "per-iteration logging
(error class, diagnosis, diff, outcome)". Diffs are derivable offline from the
stored code of consecutive attempts, so we store full code rather than diffs.

Logging granularity (2026-08-02). Every quantity a later analysis might need
must be written at run time: none of it can be reconstructed afterwards, and
re-running to recover a field costs the whole experiment. The record is
therefore raw and per-event rather than pre-aggregated — means, standard
deviations and test statistics are computed downstream from these rows, never
stored as summaries that would discard the variation they came from.

`llm_calls` exists because task-level token totals cannot answer the cost
question RQ2 actually asks. C3 and C4 spend tokens on a diagnosis step that
C1 does not have; a single total per task cannot say how much of the extra
cost that step accounts for, so a cost-matched comparison (Olausson et al.,
2024) has no way to price the intervention it is matching on. Recording each
call's role, step, tokens and latency separately makes that a groupby.
"""
from typing import List, Optional, TypedDict


class LLMCall(TypedDict):
    """One model call. Raw, never aggregated in the log."""
    iteration: int
    role: str              # coder | diagnoser
    step: str              # generate | sample | repair | diagnose
    prompt_tokens: int
    completion_tokens: int
    latency_s: float


class Attempt(TypedDict):
    code: str
    passed: bool
    error_class: str       # taxonomy from executor.classify_error; "" if passed
    feedback: str          # prompt-safe feedback (VISIBLE channel only)
    feedback_source: str   # self_error | visible | binary | "" (passed)
    diagnosis: str         # C2/C3 only: the model's own diagnosis text
    latency_s: float


class TaskState(TypedDict):
    # --- immutable task definition ---
    task_id: str
    prompt: str
    entry_point: str
    test: str              # hidden test suite (never shown to the LLM)

    # --- run configuration (fixed per run; logged for reproducibility) ---
    condition: str         # c0 | c1 | c2 | c3
    max_iterations: int    # repair budget (C1–C3)
    k: int                 # sample budget (C0 best-of-k)
    temperature: float

    # --- evolving knowledge ---
    attempts: List[Attempt]
    current_code: Optional[str]
    passed: bool
    iteration: int
    total_prompt_tokens: int
    total_completion_tokens: int
    llm_calls: List[LLMCall]   # per-call raw log; totals above are derived
