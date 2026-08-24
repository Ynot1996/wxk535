# Supplementary experiment — repair rate as a controlled contrast

Scoring: **plus-rescored**. Bootstrap resamples tasks (33 of them), 10000 draws, seed 0.

## The control

- repair episodes per condition: C0 72, C1 72, C2 72, C3 72, C4 72
- the five episode sets are **identical** (72 task-runs over 33 tasks)

Every condition enters repair on the same task-runs, so the contrasts below
are paired. In the main design they are not.

## Repair rate

| condition | repaired / episodes | rate |
|---|---|---|
| C0 | 19/72 | 0.264 |
| C1 | 37/72 | 0.514 |
| C2 | 36/72 | 0.500 |
| C3 | 40/72 | 0.556 |
| C4 | 29/72 | 0.403 |

## Contrasts

| contrast | difference | 95% CI | McNemar p | Holm p | b/c |
|---|---|---|---|---|---|
| c1-c0 | +25.0 pp | [+8.8, +41.1] | 0.001 | 0.007 | 24/6 |
| c2-c1 | -1.4 pp | [-16.9, +12.7] | 1.000 | 1.000 | 8/9 |
| c3-c2 | +5.6 pp | [-4.1, +17.4] | 0.344 | 0.688 | 7/3 |
| c4-c3 | -15.3 pp | [-25.0, -4.8] | 0.013 | 0.051 | 3/14 |
| c3-c0 | +29.2 pp | [+11.9, +45.9] | 0.000 | 0.001 | 26/5 |
| c4-c0 | +13.9 pp | [-1.4, +29.2] | 0.064 | 0.192 | 17/7 |

`b/c` are the discordant counts: episodes the first condition repaired and the second did not, and the reverse.
