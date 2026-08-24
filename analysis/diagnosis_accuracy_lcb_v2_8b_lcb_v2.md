# F4 mechanism — diagnosis accuracy (H1, H2)

Asserted ERROR_CLASS (C3/C4 schema) vs the executor's
deterministic classification of the failure being diagnosed.
Mapping: syntax->syntax_error, logic->assertion_failure,
runtime-exception->{exception:*, name_error}, timeout->timeout.

## H1 — diagnosis accuracy by model and condition

| model | condition | diagnoses | agreement | unparsed |
|---|---|---|---|---|
| lcb_v2 | c3 | 435 | 0.506 | 0 |
| lcb_v2 | c4 | 426 | 0.467 | 0 |
| lcb_v2_8b | c3 | 490 | 0.751 | 21 |
| lcb_v2_8b | c4 | 514 | 0.768 | 0 |

## H2 — repair rate by whether the first diagnosis agreed

| model | condition | agreed: repaired/n (rate) | disagreed: repaired/n (rate) | difference |
|---|---|---|---|---|
| lcb_v2 | c3 | 13/84 (0.155) | 6/71 (0.085) | +0.070 |
| lcb_v2 | c4 | 11/77 (0.143) | 0/70 (0.000) | +0.143 |
| lcb_v2_8b | c3 | 7/130 (0.054) | 0/41 (0.000) | +0.054 |
| lcb_v2_8b | c4 | 3/131 (0.023) | 0/42 (0.000) | +0.023 |

*The H2 groups are not paired: agreement is a property of the episode rather than a treatment assigned to it. No test statistic is computed; the rates and their difference are reported directly.*

## Confusion matrices (asserted -> actual)

### lcb_v2_8b

| asserted \ actual | assertion_failure | other | runtime_exception | syntax_error | timeout |
|---|---|---|---|---|---|
| assertion_failure | 662 | 0 | 63 | 0 | 126 |
| other | 1 | 0 | 0 | 0 | 0 |
| runtime_exception | 28 | 0 | 87 | 0 | 10 |
| syntax_error | 1 | 0 | 12 | 7 | 0 |
| timeout | 0 | 0 | 0 | 0 | 7 |

### lcb_v2

| asserted \ actual | assertion_failure | other | runtime_exception | syntax_error | timeout |
|---|---|---|---|---|---|
| assertion_failure | 394 | 15 | 88 | 0 | 318 |
| other | 0 | 0 | 0 | 0 | 0 |
| runtime_exception | 1 | 0 | 12 | 0 | 1 |
| syntax_error | 3 | 0 | 12 | 0 | 0 |
| timeout | 0 | 3 | 1 | 0 | 13 |
