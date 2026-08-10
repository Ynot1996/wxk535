"""Offline invariants for the shared initial candidate.

The supplementary repair-rate analysis is only valid if every condition really
does start from the same first attempt, and only if switching the mechanism on
changes nothing else. Both are asserted here against a mock model, so they run
in under a second and cannot depend on a provider.
"""
from __future__ import annotations

import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from repairlab.conditions import (c0_best_of_k, c1_traceback, c2_selfdiag,   # noqa: E402
                                  c3_self_rca, c4_indep_rca)
from repairlab.llm import make_llm                                            # noqa: E402
from repairlab.state import TaskState                                         # noqa: E402

BUILDERS = {"c0": c0_best_of_k.build, "c1": c1_traceback.build,
            "c2": c2_selfdiag.build, "c3": c3_self_rca.build,
            "c4": c4_indep_rca.build}

SHARED_CODE = "```python\ndef f(x):\n    return x + 1\n```"
SHARED = {"t/1": {"text": SHARED_CODE, "prompt_tokens": 111,
                  "completion_tokens": 222, "latency_s": 0.5}}

# every mock reply is a DIFFERENT program, so a condition that generated its
# own first attempt could not accidentally match the shared one
MOCK = ["```python\ndef f(x):\n    return x + 99\n```"] * 40


def _state():
    return TaskState(
        task_id="t/1", prompt="write f", entry_point="f",
        test="def check(f):\n    assert f(0) == 12345\n",   # always fails
        condition="x", max_iterations=1, k=2, temperature=0.6,
        attempts=[], current_code=None, passed=False, iteration=0,
        total_prompt_tokens=0, total_completion_tokens=0, llm_calls=[])


def _run(cond, shared):
    graph = BUILDERS[cond](make_llm(list(MOCK)), shared)
    return graph.invoke(_state(), config={"recursion_limit": 40})


def test_all_conditions_start_from_the_same_candidate():
    firsts = {c: _run(c, SHARED)["attempts"][0]["code"] for c in BUILDERS}
    assert len(set(firsts.values())) == 1, firsts
    assert "return x + 1" in next(iter(firsts.values()))


def test_without_shared_init_conditions_generate_their_own():
    for c in BUILDERS:
        first = _run(c, None)["attempts"][0]["code"]
        assert "return x + 99" in first, (c, first)


def test_replayed_generation_is_still_charged_to_the_condition():
    """A shared candidate must not make a condition look cheaper than it is."""
    for c in BUILDERS:
        final = _run(c, SHARED)
        gen = [k for k in final["llm_calls"]
               if k["step"] in ("generate", "sample") and k["iteration"] == 0]
        assert gen, c
        assert gen[0]["prompt_tokens"] == 111 and gen[0]["completion_tokens"] == 222, c
        assert final["total_prompt_tokens"] >= 111, c


def test_c0_shares_only_its_first_draw():
    """C0 must remain best-of-k: draws after the first stay independent."""
    final = _run("c0", SHARED)
    codes = [a["code"] for a in final["attempts"]]
    assert "return x + 1" in codes[0]
    assert len(codes) > 1 and "return x + 99" in codes[1], codes
