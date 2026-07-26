#!/bin/bash
# Main experiment: 5 conditions x 164 tasks x 3 seeds, HumanEval+, T=0.6.
# Idempotent: re-running resumes from where it stopped.
set -e
export $(grep -v '^#' .env | xargs)
for seed in 1 2 3; do
  for c in c0 c1 c2 c3 c4; do
    echo "=== seed $seed | $c ==="
    PYTHONPATH=src python -m repairlab.runner \
      --condition $c --n 164 --offset 0 \
      --k 4 --max-iterations 3 --temperature 0.6 \
      --run-name main_s${seed}_${c}
  done
done
wc -l results/main_s*_*.jsonl