"""Shared task state — the single Knowledge object every graph node reads/writes.

Per-iteration logging fields (error_class, diagnosis, code, outcome) implement
the reproducibility commitment in the project README: "per-iteration logging
(error class, diagnosis, diff, outcome)". Diffs are derivable offline from the
stored code of consecutive attempts, so we store full code rather than diffs.
"""
from typing import List, Optional, TypedDict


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
