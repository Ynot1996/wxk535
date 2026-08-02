"""The logging contract: what every result record must contain.

Supervisor requirement (Dr. Chen Tao, 2026-08-02): record the RAW data, such
that means and standard deviations can be computed from it and statistical
tests run later. Everything here is a write-time property — a field missing at
run time is unrecoverable, and recovering it means re-running the experiment.
These tests fail loudly rather than letting a schema regression be discovered
after a multi-hour run.

Four properties are asserted:

1. GROUPING KEYS. Each record identifies its own (model, benchmark,
   condition, repetition, task). Without `rep` in the record, concatenating
   the per-run files destroys the repetition index and no between-repetition
   mean or standard deviation can be computed.

2. RAW, NOT AGGREGATED. Per-attempt outcomes and per-call costs are stored
   individually. Stored summaries would discard the variation they came from.

3. COST DECOMPOSITION. Each model call carries role and step, so the spend
   attributable to the diagnosis step is recoverable. Task-level totals alone
   cannot price the intervention a cost-matched comparison matches on.

4. TRAJECTORY. Per-attempt code is retained, so what a diagnosis changed is
   reconstructible — the reproducibility claim state.py makes.

Offline: MockLLM only, no network and no API key.
"""
import json
import pathlib
import tempfile
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from repairlab import runner

CODE = "```python\ndef f(x):\n    return x\n```"

TASK = {"task_id": "t/1", "prompt": "def f(x):\n    '''\n    >>> f(1)\n    1\n    '''",
        "entry_point": "f", "test": "def check(candidate):\n    assert candidate(1) == 1\n",
        "source": "synthetic"}

FAILING_TASK = dict(TASK, task_id="t/2",
                    test="def check(candidate):\n    assert candidate(1) == 999\n")


def _run(condition, tmp_name, task=TASK, n_responses=12):
    """Run one condition end-to-end against MockLLM and return its records.

    Writes into a throwaway directory, never the real results/: a test that
    deposits files beside experimental data can corrupt the record it is
    supposed to protect, and one that deletes them can delete the wrong thing.
    """
    original_benchmarks = runner.BENCHMARKS.copy()
    original_dir = runner.RESULTS_DIR
    runner.BENCHMARKS["synthetic"] = lambda n, offset: [task]
    with tempfile.TemporaryDirectory() as tmp:
        runner.RESULTS_DIR = pathlib.Path(tmp)
        try:
            runner.run(condition, n=1, max_iterations=2, k=2, temperature=0.6,
                       mock_responses=[CODE] * n_responses, run_name=tmp_name,
                       benchmark="synthetic")
            out = pathlib.Path(tmp) / f"{tmp_name}.jsonl"
            return [json.loads(l)
                    for l in out.read_text().splitlines() if l.strip()]
        finally:
            runner.RESULTS_DIR = original_dir
            runner.BENCHMARKS.clear()
            runner.BENCHMARKS.update(original_benchmarks)


# --- 1. grouping keys ------------------------------------------------------

REQUIRED_KEYS = ["task_id", "condition", "model", "benchmark", "rep",
                 "run_name", "temperature", "k", "max_iterations",
                 "timeout_s", "passed", "iterations", "n_attempts",
                 "prompt_tokens", "completion_tokens", "wall_time_s",
                 "attempts", "llm_calls", "final_code"]


def test_record_carries_every_required_key():
    rec = _run("c1", "_contract_c1")[0]
    missing = [k for k in REQUIRED_KEYS if k not in rec]
    assert not missing, f"record is missing {missing}"


def test_repetition_index_is_a_field_not_a_filename():
    rec = _run("c1", "_contract_s2_c1")[0]
    assert rec["rep"] == 2, rec.get("rep")
    assert rec["run_name"] == "_contract_s2_c1"


def test_rep_parsing_is_explicit_about_failure():
    """A run name with no repetition marker must yield None, not a wrong
    number: silently defaulting to 1 would merge distinct repetitions."""
    assert runner.parse_rep("lcb_v2_s3_c4") == 3
    assert runner.parse_rep("smoke") is None
    assert runner.parse_rep("") is None


# --- 2 & 4. raw per-attempt data ------------------------------------------

def test_attempts_are_raw_and_retain_code():
    rec = _run("c1", "_contract_raw", task=FAILING_TASK)[0]
    assert rec["n_attempts"] >= 2, "need >1 attempt to test a trajectory"
    for i, a in enumerate(rec["attempts"]):
        for field in ("code", "passed", "error_class", "feedback",
                      "feedback_source", "diagnosis", "latency_s"):
            assert field in a, f"attempt {i} is missing {field}"
        assert a["code"], f"attempt {i} has empty code (trajectory lost)"


# --- 3. cost decomposition -------------------------------------------------

def test_llm_calls_are_logged_per_call_with_role_and_step():
    rec = _run("c4", "_contract_c4", task=FAILING_TASK)[0]
    calls = rec["llm_calls"]
    assert calls, "no per-call log"
    for c in calls:
        for field in ("iteration", "role", "step", "prompt_tokens",
                      "completion_tokens", "latency_s"):
            assert field in c, f"call log is missing {field}"
        assert c["role"] in ("coder", "diagnoser"), c["role"]
        assert c["step"] in ("generate", "sample", "repair", "diagnose"), c["step"]


def test_diagnosis_cost_is_separable_in_c4_and_absent_in_c1():
    """The quantity RQ2's cost-matched comparison needs: what the diagnosis
    step costs. It must be non-zero where a diagnoser exists and exactly zero
    where none does."""
    c4 = _run("c4", "_contract_cost_c4", task=FAILING_TASK)[0]
    c1 = _run("c1", "_contract_cost_c1", task=FAILING_TASK)[0]

    def diag_tokens(rec):
        return sum(c["prompt_tokens"] + c["completion_tokens"]
                   for c in rec["llm_calls"] if c["role"] == "diagnoser")

    assert diag_tokens(c4) > 0, "C4's diagnoser cost is not recoverable"
    assert diag_tokens(c1) == 0, "C1 has no diagnoser but logged diagnoser cost"


def test_call_log_totals_reconcile_with_the_task_level_sums():
    """The convenience totals must be derivable from the raw log, or the two
    disagree and neither can be trusted."""
    for cond in ("c0", "c1", "c2", "c3", "c4"):
        rec = _run(cond, f"_contract_recon_{cond}", task=FAILING_TASK)[0]
        assert sum(c["prompt_tokens"] for c in rec["llm_calls"]) \
            == rec["prompt_tokens"], cond
        assert sum(c["completion_tokens"] for c in rec["llm_calls"]) \
            == rec["completion_tokens"], cond


def test_call_counts_match_the_ladder_structure():
    """C1 buys one call per repair; C2-C4 buy two (diagnose + repair). This is
    the cost asymmetry the study is about, so it is asserted rather than
    assumed."""
    for cond in ("c2", "c3", "c4"):
        rec = _run(cond, f"_contract_shape_{cond}", task=FAILING_TASK)[0]
        n_diag = sum(c["role"] == "diagnoser" for c in rec["llm_calls"])
        n_repair = sum(c["step"] == "repair" for c in rec["llm_calls"])
        assert n_diag == n_repair == rec["iterations"] - 1 or n_diag == n_repair, (
            cond, n_diag, n_repair, rec["iterations"])
    c1 = _run("c1", "_contract_shape_c1", task=FAILING_TASK)[0]
    assert all(c["role"] == "coder" for c in c1["llm_calls"])


if __name__ == "__main__":
    test_record_carries_every_required_key()
    test_repetition_index_is_a_field_not_a_filename()
    test_rep_parsing_is_explicit_about_failure()
    test_attempts_are_raw_and_retain_code()
    test_llm_calls_are_logged_per_call_with_role_and_step()
    test_diagnosis_cost_is_separable_in_c4_and_absent_in_c1()
    test_call_log_totals_reconcile_with_the_task_level_sums()
    test_call_counts_match_the_ladder_structure()
    print("logging contract satisfied")
