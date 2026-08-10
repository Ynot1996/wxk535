#!/usr/bin/env bash
# Supplementary experiment: HumanEval+ 70B with a shared initial candidate.
#
# Purpose: make repair rate P(final pass | initial attempt failed) a controlled
# contrast. The main experiment lets each condition sample its own first
# attempt, so the population entering a repair episode differs between them and
# repair rate is only descriptive. Here one candidate per task is generated
# once and replayed as every condition's first attempt.
#
# Cost: 492 generations + 2,460 task-runs, roughly 45 minutes.
# Both stages resume: re-run this script after any interruption.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH=src

# same provider configuration as scripts/main_run.sh, so the supplementary
# runs are comparable to the main HumanEval+ 70B cell
set -a; source .env; set +a
export RL_MODEL=llama-3.3-70b-versatile

: "${RL_API_KEY:?RL_API_KEY missing from .env}"
echo ">>> model: $RL_MODEL"

for s in 1 2 3; do
  echo "=== shared initial candidates, repetition $s ==="
  python3 scripts/gen_shared_init.py --benchmark humaneval --n 164 --rep "$s" --temperature 0.6
done

for s in 1 2 3; do
  for c in c0 c1 c2 c3 c4; do
    echo "=== $c, repetition $s ==="
    python3 -m repairlab.runner \
      --condition "$c" --n 164 --benchmark humaneval \
      --max-iterations 3 --k 4 --temperature 0.6 \
      --run-name "shared_s${s}_${c}" \
      --shared-init "results/shared_init_humaneval_s${s}.json"
  done
done
echo "done. 15 result files: results/shared_s{1,2,3}_c{0..4}.jsonl"
