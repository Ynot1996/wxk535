"""Generate one initial candidate per task, for replay into every condition.

The metrics specification treats repair rate P(final pass | initial attempt
failed) as isolating repair ability from generation ability. That reading needs
the first attempt to be common to every condition. No provider seed guarantees
this -- Groq documents `seed` as best-effort and tied to a backend fingerprint
-- so the candidate is generated once here and replayed, which needs no
cooperation from the provider and cannot silently stop working.

    python scripts/gen_shared_init.py --n 164 --rep 1 --temperature 0.6

Writes results/shared_init_<benchmark>_s<rep>.json:
    {task_id: {text, prompt_tokens, completion_tokens, latency_s}}

The prompt, system message and temperature are exactly those of
conditions/common.make_generate, so a replayed candidate is indistinguishable
from one the condition would have produced itself.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from repairlab.conditions.common import CODER_SYSTEM          # noqa: E402
from repairlab.data import load_problems as load_humaneval    # noqa: E402
from repairlab.benchmarks.livecodebench import (              # noqa: E402
    load_problems as load_livecodebench)
from repairlab.llm import make_llm                            # noqa: E402

BENCHMARKS = {"humaneval": load_humaneval, "livecodebench": load_livecodebench}
RESULTS = pathlib.Path(__file__).resolve().parents[1] / "results"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--benchmark", choices=BENCHMARKS, default="humaneval")
    ap.add_argument("--n", type=int, default=164)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--rep", type=int, required=True)
    ap.add_argument("--temperature", type=float, default=0.6)
    a = ap.parse_args()

    out = RESULTS / f"shared_init_{a.benchmark}_s{a.rep}.json"
    RESULTS.mkdir(exist_ok=True)
    done = json.loads(out.read_text()) if out.exists() else {}
    if done:
        print(f"[resume] {len(done)} candidate(s) already generated")

    llm = make_llm()
    problems = BENCHMARKS[a.benchmark](n=a.n, offset=a.offset)
    for p in problems:
        if p["task_id"] in done:
            continue
        r = llm.chat_messages(CODER_SYSTEM,
                              [{"role": "user", "content": p["prompt"]}],
                              temperature=a.temperature)
        done[p["task_id"]] = {"text": r.text,
                              "prompt_tokens": r.prompt_tokens,
                              "completion_tokens": r.completion_tokens,
                              "latency_s": round(r.latency_s, 4)}
        out.write_text(json.dumps(done, indent=1))     # crash-safe
        print(f"[{p['task_id']}] {r.completion_tokens} completion tokens")

    print(json.dumps({"file": str(out), "candidates": len(done)}, indent=2))


if __name__ == "__main__":
    main()
