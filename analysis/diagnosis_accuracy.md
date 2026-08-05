# F4 mechanism — diagnosis accuracy (H1, H2)

Asserted ERROR_CLASS (C3/C4 schema) vs the executor's
deterministic classification of the failure being diagnosed.
Mapping: syntax->syntax_error, logic->assertion_failure,
runtime-exception->{exception:*, name_error}, timeout->timeout.

## H1 — diagnosis accuracy by model and condition

| model | condition | diagnoses | agreement | unparsed |
|---|---|---|---|---|
| main | c3 | 129 | 0.938 | 0 |
| main | c4 | 140 | 0.921 | 0 |
| main8b | c3 | 404 | 0.859 | 10 |
| main8b | c4 | 410 | 0.898 | 0 |

**main pooled agreement: 0.929** (n=269)

**main8b pooled agreement: 0.878** (n=814)

## H2 — repair rate by whether the first diagnosis agreed

| model | condition | agreed: repaired/n (rate) | disagreed: repaired/n (rate) | difference |
|---|---|---|---|---|
| main | c3 | 46/64 (0.719) | 5/7 (0.714) | +0.004 |
| main | c4 | 45/68 (0.662) | 4/6 (0.667) | -0.005 |
| main8b | c3 | 36/135 (0.267) | 9/23 (0.391) | -0.125 |
| main8b | c4 | 46/142 (0.324) | 4/16 (0.250) | +0.074 |

*The H2 groups are not paired: agreement is a property of the episode rather than a treatment assigned to it. No test statistic is computed; the rates and their difference are reported directly.*

## Confusion matrices (asserted -> actual)

### main8b

| asserted \ actual | assertion_failure | other | runtime_exception | syntax_error | timeout |
|---|---|---|---|---|---|
| assertion_failure | 693 | 0 | 59 | 1 | 3 |
| other | 5 | 0 | 2 | 0 | 0 |
| runtime_exception | 12 | 0 | 20 | 0 | 0 |
| syntax_error | 10 | 0 | 7 | 1 | 0 |
| timeout | 0 | 0 | 0 | 0 | 1 |

### main

| asserted \ actual | assertion_failure | runtime_exception | syntax_error |
|---|---|---|---|
| assertion_failure | 245 | 13 | 0 |
| runtime_exception | 0 | 4 | 0 |
| syntax_error | 4 | 2 | 1 |
