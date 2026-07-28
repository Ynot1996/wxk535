#!/bin/bash
# Main experiment: 5 conditions x 164 tasks x 3 repetitions, T=0.6.
# Usage:
#   ./scripts/main_run.sh                 -> default model (70b), prefix main
#   ./scripts/main_run.sh 8b              -> llama-3.1-8b-instant, prefix main8b
#   ./scripts/main_run.sh 70b             -> llama-3.3-70b-versatile, prefix main
# Idempotent: re-running resumes from where it stopped.
set -e
set -a; source .env; set +a

case "${1:-70b}" in
  70b) export RL_MODEL=llama-3.3-70b-versatile; PREFIX=main ;;
  8b)  export RL_MODEL=llama-3.1-8b-instant;    PREFIX=main8b ;;
  *)   export RL_MODEL="$1";                    PREFIX="main_$(echo "$1" | tr -c 'a-zA-Z0-9' '_')" ;;
esac

echo ">>> model: $RL_MODEL | run prefix: $PREFIX"
for seed in 1 2 3; do
  for c in c0 c1 c2 c3 c4; do
    echo "=== $PREFIX | rep $seed | $c ==="
    PYTHONPATH=src python -m repairlab.runner \
      --condition $c --n 164 --offset 0 \
      --k 4 --max-iterations 3 --temperature 0.6 \
      --run-name ${PREFIX}_s${seed}_${c}
  done
done
wc -l results/${PREFIX}_s*_*.jsonl