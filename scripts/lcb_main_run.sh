#!/bin/bash
# LiveCodeBench main run (RQ3): 5 conditions x 63 call-based tasks x
# 3 repetitions, mirroring main_run.sh's structure exactly so the same
# McNemar/bootstrap analysis machinery applies without caveats.
# Additive: does not modify main_run.sh or touch the completed HumanEval+
# results in any way.
#
# Usage:
#   ./scripts/lcb_main_run.sh                 -> default model (70b), prefix lcb_main
#   ./scripts/lcb_main_run.sh 8b              -> llama-3.1-8b-instant, prefix lcb_main8b
#   ./scripts/lcb_main_run.sh 70b             -> llama-3.3-70b-versatile, prefix lcb_main
# Idempotent: re-running resumes from where it stopped.
set -e
set -a; source .env; set +a

# Whole-program backstop, NOT the time limit candidates are judged against.
# LCB candidates are judged per test case inside the hidden harness
# (benchmarks/livecodebench.PER_CASE_TIMEOUT_S = 6s, LCB's own convention);
# this value only needs to be loose enough not to pre-empt that budget.
# HumanEval+ keeps the 15s default used by every completed main-experiment run,
# because it is unset outside this script.
export REPAIRLAB_TIMEOUT_S=120

# Run-name generation is versioned. The runner resumes by run-name, so reusing
# the lcb_main_* prefix would silently skip all 63 tasks and re-report the
# contaminated 2026-07-31 results as if they were a fresh run. lcb_v2_* is a
# distinct namespace: the old files stay on disk as the quarantined record the
# harness audit is computed from, and are never mixed into analysis.
case "${1:-70b}" in
  70b) export RL_MODEL=llama-3.3-70b-versatile; PREFIX=lcb_v2 ;;
  8b)  export RL_MODEL=llama-3.1-8b-instant;    PREFIX=lcb_v2_8b ;;
  *)   export RL_MODEL="$1";                    PREFIX="lcb_v2_$(echo "$1" | tr -c 'a-zA-Z0-9' '_')" ;;
esac

echo ">>> LCB main | model: $RL_MODEL | run prefix: $PREFIX"
for seed in 1 2 3; do
  for c in c0 c1 c2 c3 c4; do
    echo "=== $PREFIX | rep $seed | $c ==="
    PYTHONPATH=src python -m repairlab.runner \
      --condition $c --n 63 --offset 0 --benchmark livecodebench \
      --k 4 --max-iterations 3 --temperature 0.6 \
      --run-name ${PREFIX}_s${seed}_${c}
  done
done
wc -l results/${PREFIX}_s*_*.jsonl
