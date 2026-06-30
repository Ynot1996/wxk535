# Experiment Matrix

## Conditions (independent variable = the feedback node)
| ID | Feedback strategy | Priority |
|----|-------------------|----------|
| C0 | No repair; best-of-k sampling (cost-matched baseline) | core |
| C1 | Raw execution feedback (stderr/traceback verbatim) | core |
| C3 | Structured RCA (root cause -> error class -> fix strategy) | core |
| C2 | Free-form self-diagnosis (Self-Refine style) | optional |
| C4 | Independent critic agent produces the RCA | optional |

## Benchmarks
- Lead: LiveCodeBench (contamination-free, self-repair scenario)
- Real-world: SWE-bench, oracle retrieval, single-file issues, ~50-100 sampled
- Control: HumanEval+ / MBPP+ (mid-tier model, to ensure enough failures)

## Metrics
- Repair rate (primary), pass@1 / pass@k
- Iterations-to-fix, MTTR (wall-clock, with noise caveat), token cost per solved task
- Degradation rate, stagnation rate, inter-agent communication cost
- Significance: McNemar / bootstrap CIs; multiple runs with variance

## Models
- Primary: one mid-tier, version-pinned model
- Robustness: 1-2 additional models (one weaker, one stronger)
