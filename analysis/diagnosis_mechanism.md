# Two mechanism tests on the committed records

## Test A --- does diagnosis substitute for thin feedback?

HumanEval+ tasks are split by whether the docstring yields an
extractable worked example. The split is decided by
`executor.extract_visible_examples`, deterministically and before any
condition runs.

| model | stratum | tasks | C1 | C3 | C3 - C1 | 95% CI |
|---|---|---|---|---|---|---|
| 70B | example available | 122 | 0.858 | 0.869 | +1.1 pp | [-1.6, +3.8] |
| 70B | no example | 40 | 0.908 | 0.900 | -0.8 pp | [-4.2, +2.5] |
| 8B | example available | 122 | 0.732 | 0.708 | -2.5 pp | [-6.0, +1.1] |
| 8B | no example | 40 | 0.600 | 0.567 | -3.3 pp | [-10.0, +3.3] |

## Test B --- was the diagnosis acted on?

Supplementary run; 72 episodes in which the shared initial program failed and every condition produced a repair. Similarity is difflib's ratio on the programs with blank and comment-only lines removed; 1.0 is identical. C1 receives no diagnosis; C2, C3 and C4 each receive one.

| pair | mean similarity | sd |
|---|---|---|
| C1 vs C2 (diagnosed vs not) | 0.814 | 0.161 |
| C1 vs C3 (diagnosed vs not) | 0.842 | 0.164 |
| C1 vs C4 (diagnosed vs not) | 0.822 | 0.160 |
| C2 vs C3 (both diagnosed) | 0.829 | 0.163 |
| C2 vs C4 (both diagnosed) | 0.790 | 0.169 |
| C3 vs C4 (both diagnosed) | 0.847 | 0.136 |

Mean similarity to the undiagnosed condition: 0.826. Mean similarity among the diagnosed conditions: 0.822. The diagnosed conditions do not resemble each other more than they resemble C1.


| condition | mean fraction of the program rewritten |
|---|---|
| C0 | 0.373 |
| C1 | 0.124 |
| C2 | 0.176 |
| C3 | 0.147 |
| C4 | 0.123 |