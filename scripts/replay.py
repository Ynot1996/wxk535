"""Replay one task-run: every prompt, every candidate, every verdict.

    PYTHONPATH=src python3 scripts/replay.py results/shared_s3_c4.jsonl HumanEval/17
    PYTHONPATH=src python3 scripts/replay.py results/shared_s3_c4.jsonl --list

Nothing is re-executed and no model is called. The record already holds every
attempt's code, the feedback that was shown, and any diagnosis; the exact
message lists sent to the model are reconstructed with the same function the
run used (`conditions.common.coder_history`), so what is printed is what the
model saw, not an approximation of it.

The point of the script is to make the LangGraph state visible. A condition is
a graph over one `TaskState` object, and the only thing that moves between
nodes is that object. Printing it after every node is the quickest way to see
why "conditions differ only in the diagnosis step" is a statement about code
rather than a claim about intent.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import textwrap

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from repairlab.conditions.common import CODER_SYSTEM, coder_history  # noqa: E402


def _load_prompt(rec: dict) -> str:
    """The task prompt is not in the record; fetch it from the same loader."""
    try:
        if (rec.get("benchmark") or "humaneval") == "livecodebench":
            from repairlab.benchmarks.livecodebench import load_problems
        else:
            from repairlab.data import load_problems
        for p in load_problems(n=1000, offset=0):
            if p["task_id"] == rec["task_id"]:
                return p["prompt"]
    except Exception as exc:                       # loader unavailable offline
        return f"(could not load the prompt: {exc})"
    return "(task not found in the loader)"

W = 78
RULE = "=" * W


def _box(title: str, char: str = "-") -> None:
    print(f"\n{char * W}\n{title}\n{char * W}")


def _body(text: str, indent: str = "  ", limit: int | None = None) -> None:
    text = (text or "").rstrip()
    if not text:
        print(f"{indent}(empty)")
        return
    lines = text.splitlines()
    if limit and len(lines) > limit:
        lines = lines[:limit] + [f"... ({len(text.splitlines()) - limit} more lines)"]
    for line in lines:
        print(indent + line)


def _state_line(tag: str, st: dict) -> None:
    """One line summarising the LangGraph state after a node has run."""
    print(f"\n  >> STATE after {tag:9} "
          f"iteration={st['iteration']}  passed={st['passed']}  "
          f"attempts={len(st['attempts'])}  "
          f"tokens={st['total_prompt_tokens'] + st['total_completion_tokens']}")


def replay(path: pathlib.Path, task_id: str, full_code: bool) -> None:
    rec = None
    for line in path.read_text().splitlines():
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if r["task_id"] == task_id:
            rec = r
            break
    if rec is None:
        sys.exit(f"{task_id} not found in {path}")

    cond = rec["condition"]
    attempts = rec["attempts"]
    limit = None if full_code else 22

    print(RULE)
    print(f" {task_id}   condition={cond}   model={rec.get('model')}")
    print(f" final: passed={rec['passed']}  iterations={rec['iterations']}  "
          f"attempts={len(attempts)}  tokens="
          f"{rec['prompt_tokens'] + rec['completion_tokens']}")
    if rec.get("shared_init"):
        print(f" shared initial candidate: {rec['shared_init']}")
    print(RULE)

    prompt = _load_prompt(rec)
    _box("0.  THE TASK  -- this text is the prompt AND the visible channel")
    _body(prompt, limit=limit)
    print("\n  The `>>> ` examples above are what run_visible() re-runs the")
    print("  candidate against. The hidden suite is a separate string the")
    print("  model never sees.")

    # the state as the graph starts
    st = {"iteration": 0, "passed": False, "attempts": [],
          "total_prompt_tokens": 0, "total_completion_tokens": 0}
    _state_line("(entry)", st)

    calls = rec.get("llm_calls") or []

    for i, a in enumerate(attempts):
        node = "sample" if cond == "c0" else ("generate" if i == 0 else "repair")

        # ---- what was sent to the Coder for this attempt -------------------
        if a.get("diagnosis"):
            _box(f"{i}b.  NODE: {'analyze' if cond == 'c4' else 'diagnose'}"
                 f"   <-- the ONLY node that differs between conditions", "-")
            if cond == "c4":
                print("  a FRESH context. The Analyzer is given only:")
                print("    [system] <analyser persona + the four-field schema>")
                print("    [user]   the task + the failing code above + the "
                      "execution output above")
                print("    ** no coder_history in this call - that is the "
                      "isolation, and it is one line in c4_indep_rca.py **")
            else:
                print("  the SAME thread as the Coder: coder_history + "
                      "'what went wrong?'")
            print("\n  the diagnosis produced (this is what steers the "
                  "repair below):")
            _body(a["diagnosis"], indent="    ", limit=limit)

        _box(f"{i + 1}.  NODE: {node}   (attempt {i})")
        if i == 0:
            print("  messages sent to the Coder:")
            print(f"    [system] {textwrap.shorten(CODER_SYSTEM, 120)}")
            print("    [user]   <the task prompt above>")
        elif cond == "c0":
            print("  messages sent to the Coder:")
            print(f"    [system] {textwrap.shorten(CODER_SYSTEM, 120)}")
            print("    [user]   <the task prompt above>   "
                  "<-- NOTE: no history, no feedback. C0 resamples.")
        else:
            # reconstruct exactly what coder_history() would have produced
            fake = {"prompt": "<the task prompt (section 0)>", "attempts": attempts[:i]}
            msgs = coder_history(fake)
            print("  messages sent to the Coder "
                  "(rebuilt by conditions.common.coder_history):")
            print(f"    [system] {textwrap.shorten(CODER_SYSTEM, 120)}")
            for m in msgs:
                head = textwrap.shorten(m["content"].replace("\n", " "), 96)
                print(f"    [{m['role']:9}] {head}")
            if a.get("diagnosis"):
                print("    [user     ] <the diagnosis ABOVE, plus 'apply the "
                      "FIX_PLAN'>   <-- the manipulated variable")

        print("\n  the Coder returned:")
        _body(a["code"], indent="    ", limit=limit)

        # ---- what the executor did -----------------------------------------
        print(f"\n  NODE: execute")
        print(f"    hidden suite  -> passed={a['passed']}  "
              f"error_class={a['error_class'] or 'none'}      (scoring only)")
        print(f"    visible channel -> feedback_source="
              f"{a['feedback_source'] or 'n/a (passed)'}")
        if a["feedback"]:
            print("    feedback SHOWN to the model:")
            _body(a["feedback"], indent="      ", limit=12)

        st = {"iteration": i + (0 if cond != "c0" else 1),
              "passed": a["passed"], "attempts": attempts[:i + 1],
              "total_prompt_tokens": sum(c["prompt_tokens"] for c in calls[:i + 1]),
              "total_completion_tokens": sum(c["completion_tokens"] for c in calls[:i + 1])}
        _state_line("execute", st)

        if not a["passed"] and i + 1 < len(attempts):
            print(f"\n  NODE: budget_router -> 'repair'   "
                  f"(iteration {i + 1} < max_iterations {rec['max_iterations']})")
        elif a["passed"]:
            print("\n  NODE: budget_router -> 'done'   (passed)")
        else:
            print(f"\n  NODE: budget_router -> 'done'   (budget exhausted)")

    _box("PER-CALL COST LOG  (state['llm_calls'] — this is what prices the "
         "diagnosis step)")
    if calls:
        print(f"    {'#':>2}  {'iter':>4}  {'role':10} {'step':10} "
              f"{'prompt':>7} {'completion':>11} {'latency':>8}")
        for j, c in enumerate(calls):
            print(f"    {j:>2}  {c['iteration']:>4}  {c['role']:10} "
                  f"{c['step']:10} {c['prompt_tokens']:>7} "
                  f"{c['completion_tokens']:>11} {c['latency_s']:>8.2f}")
        diag = sum(c["prompt_tokens"] + c["completion_tokens"]
                   for c in calls if c["role"] == "diagnoser")
        tot = sum(c["prompt_tokens"] + c["completion_tokens"] for c in calls)
        if tot:
            print(f"\n    diagnoser share of this episode: {diag}/{tot} "
                  f"= {diag / tot:.0%}")
    else:
        print("    (this run predates per-call logging; see Section 3.7 of "
              "the report)")
    print()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_file")
    ap.add_argument("task_id", nargs="?")
    ap.add_argument("--list", action="store_true",
                    help="list tasks that needed at least one repair")
    ap.add_argument("--full-code", action="store_true",
                    help="do not truncate long programs")
    a = ap.parse_args()
    path = pathlib.Path(a.run_file)

    if a.list or not a.task_id:
        print(f"{'task_id':18} {'passed':>7} {'attempts':>9}  final error")
        for line in path.read_text().splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if len(r.get("attempts") or []) > 1:
                print(f"{r['task_id']:18} {str(r['passed']):>7} "
                      f"{len(r['attempts']):>9}  "
                      f"{r['attempts'][-1]['error_class'] or 'none'}")
        return
    replay(path, a.task_id, a.full_code)


if __name__ == "__main__":
    main()
