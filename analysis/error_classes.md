# RQ1 — repair rate by first-failure error class

Cell format: repaired/episodes (rate). Episodes are tasks whose
FIRST attempt failed, pooled over repetitions. Classes with fewer
than 5 episodes in a model are pooled as `other`.

## main

| condition | assertion_failure | exception:IndexError | exception:ValueError | exception:ZeroDivisionError | other | all |
|---|---|---|---|---|---|---|
| c0 | 26/65 (0.40) | 3/5 (0.60) | 2/2 (1.00) | 0/1 (0.00) | 1/2 (0.50) | 32/75 (0.43) |
| c1 | 40/61 (0.66) | 3/3 (1.00) | — | 3/3 (1.00) | — | 46/67 (0.69) |
| c2 | 36/59 (0.61) | 3/3 (1.00) | 4/4 (1.00) | 1/1 (1.00) | 2/2 (1.00) | 46/69 (0.67) |
| c3 | 44/61 (0.72) | 3/5 (0.60) | 1/2 (0.50) | 2/2 (1.00) | 1/1 (1.00) | 51/71 (0.72) |
| c4 | 45/69 (0.65) | 1/1 (1.00) | 1/1 (1.00) | 1/2 (0.50) | 1/1 (1.00) | 49/74 (0.66) |

Per-class marginals (all conditions pooled):

| error class | episodes | repaired | rate |
|---|---|---|---|
| assertion_failure | 315 | 191 | 0.606 |
| exception:IndexError | 17 | 13 | 0.765 |
| exception:ValueError | 9 | 8 | 0.889 |
| exception:ZeroDivisionError | 9 | 7 | 0.778 |
| other | 6 | 5 | 0.833 |

## main8b

| condition | assertion_failure | name_error | exception:TypeError | exception:IndexError | timeout | exception:AttributeError | exception:ValueError | exception:RecursionError | other | all |
|---|---|---|---|---|---|---|---|---|---|---|
| c0 | 56/139 (0.40) | 3/6 (0.50) | 2/3 (0.67) | 3/4 (0.75) | 3/3 (1.00) | 0/1 (0.00) | 1/1 (1.00) | 1/1 (1.00) | 2/3 (0.67) | 71/161 (0.44) |
| c1 | 50/137 (0.36) | 1/3 (0.33) | 2/2 (1.00) | 1/4 (0.25) | 0/2 (0.00) | 0/2 (0.00) | 0/1 (0.00) | 0/3 (0.00) | 0/3 (0.00) | 54/157 (0.34) |
| c2 | 58/143 (0.41) | 3/4 (0.75) | 0/2 (0.00) | 2/3 (0.67) | 1/1 (1.00) | 2/5 (0.40) | 2/2 (1.00) | 1/1 (1.00) | 0/1 (0.00) | 69/162 (0.43) |
| c3 | 38/137 (0.28) | 3/9 (0.33) | 1/4 (0.25) | 0/3 (0.00) | 2/2 (1.00) | — | 2/2 (1.00) | — | 0/2 (0.00) | 46/159 (0.29) |
| c4 | 45/140 (0.32) | 2/5 (0.40) | 2/6 (0.33) | 0/2 (0.00) | 0/2 (0.00) | 0/1 (0.00) | — | 1/1 (1.00) | 0/1 (0.00) | 50/158 (0.32) |

Per-class marginals (all conditions pooled):

| error class | episodes | repaired | rate |
|---|---|---|---|
| assertion_failure | 696 | 247 | 0.355 |
| name_error | 27 | 12 | 0.444 |
| exception:TypeError | 17 | 7 | 0.412 |
| exception:IndexError | 16 | 6 | 0.375 |
| timeout | 10 | 6 | 0.600 |
| other | 10 | 2 | 0.200 |
| exception:AttributeError | 9 | 2 | 0.222 |
| exception:ValueError | 6 | 5 | 0.833 |
| exception:RecursionError | 6 | 3 | 0.500 |
