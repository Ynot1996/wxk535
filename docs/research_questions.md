# Research Questions and Pre-specified Metrics

Status: The research questions were confirmed by the supervisor on 2026-07-07. The metrics below were specified before the report-grade experiments. The experimental condition ladder, comparison structure, and fairness constraints were fixed in `planning/experiment_matrix.md` before the main evaluation.

## Experimental Design

All experimental conditions are evaluated on the same benchmark tasks using the same foundation model, generation prompt, sampling temperature, execution environment, repair budget, and evaluation protocol. The experimental manipulation is the information and reasoning structure available after an unsuccessful attempt:

- **C0 — Best-of-k resampling:** generates a new candidate without execution feedback.
- **C1 — Raw execution feedback:** repairs using executor feedback.
- **C2 — Free-form diagnosis:** produces an unconstrained diagnosis before repair.
- **C3 — Structured self-RCA:** produces a schema-constrained root-cause analysis before repair.
- **C4 — Independent RCA:** delegates diagnosis to a separate analyser before repair.

Each condition independently samples its initial candidate solution. The completed HumanEval+ experiment did not provide a deterministic seed to the model provider. Consequently, the first candidate generated for a task is not shared across C0–C4.

The study therefore evaluates each condition as a **complete code-repair pipeline**, consisting of initial generation followed by the condition-specific response to failure. Cross-condition differences in final outcomes represent differences between complete pipelines operating under a common generation procedure. They do not isolate repair behaviour while holding the initial candidate fixed.

All conditions run on the same task set. Final pass/fail outcomes can therefore be aligned by benchmark task and repetition for paired comparisons of complete-pipeline performance.

Because initial candidates are independently sampled, the set of task-runs entering a repair episode differs across conditions. Conditional repair rate is therefore treated as a secondary, descriptive measure of within-condition repair behaviour rather than as a fully controlled comparison of repair capability.

The primary outcome throughout the dissertation is **final solve rate**.

---

## RQ1 — Effectiveness of Execution Feedback

**How does execution feedback affect the effectiveness and efficiency of an LLM-based code-repair pipeline?**

### Primary metric

- **Final solve rate:** the proportion of benchmark task-runs whose final submitted program passes the hidden evaluation suite within the permitted repair budget.

Final solve rate evaluates the complete pipeline, including initial generation and all subsequent attempts. It is the principal metric used to determine whether execution feedback improves end-to-end performance relative to resampling.

### Secondary metrics

- **Within-condition repair rate:**
  \(P(\text{final pass} \mid \text{initial attempt failed})\), computed separately for each condition over that condition's own initially failed task-runs.
- **Token consumption:** total prompt and completion tokens used per task-run.
- **Repair iterations:** number of post-failure attempts made before termination.
- **Iterations to success:** distribution of successful repairs by repair iteration.

Repair rate characterises what happens after a pipeline's own initial failure. Because the initial-failure populations differ across conditions, it is reported descriptively and is not interpreted as an isolated cross-condition measure of repair ability.

### Mechanism and operational metrics

- **Per-error-class repair rate:** within-condition repair rate stratified by the executor's deterministic classification of the first failure, including syntax errors, assertion failures, exceptions, timeouts, and name errors.
- **Diagnosis accuracy (C3 and C4):** agreement between the model-reported error class and the executor taxonomy after applying the predefined mapping between diagnosis labels and executor labels.
- **Schema compliance (C3 and C4):** proportion of diagnosis responses that can be parsed against the structured RCA schema.
- **Feedback-source distribution:** proportion of failures receiving example-level visible feedback, binary feedback because no examples are available, or binary feedback because visible examples pass while hidden tests fail.
- **Qualitative diagnosis-to-repair analysis:** selected examples used to examine whether a correct diagnosis is translated into an effective code change.

These measures support interpretation of the primary results. They are not substitutes for the final solve-rate comparison.

### Statistical treatment

The pre-specified adjacent-condition contrasts are:

- C1 − C0
- C2 − C1
- C3 − C2
- C4 − C3

For final solve rate:

- Outcomes are aligned by task and repetition.
- McNemar's test is used for paired binary contrasts.
- Effect sizes are reported as paired solve-rate differences and matched-pair odds ratios where estimable.
- Bootstrap 95% confidence intervals are computed by resampling benchmark tasks rather than individual task-run rows.
- Results are reported across three independent repetitions at temperature \(T=0.6\).

The repetitions are independent stochastic draws from the provider and are not deterministic seeded replications.

For repair rate:

- Within-condition rates and uncertainty intervals are reported descriptively.
- Formal paired tests are not interpreted as evidence that one condition has superior repair capability while holding the initial candidate constant.
- Error-class and diagnosis analyses are treated as explanatory or exploratory unless otherwise stated.

---

## RQ2 — Cost-matched Value

**Does structured root-cause analysis provide additional value once computational cost is taken into account?**

### Primary metric

- **Solve rate at matched token budget (pass@budget):** for each cumulative token budget, the fraction of task-runs solved without exceeding that budget.

The pass@budget curve uses:

- x-axis: cumulative prompt and completion tokens per task-run;
- y-axis: proportion of task-runs solved within the corresponding token budget.

Conditions are compared:

- point-wise at common token budgets; and
- by area under the pass@budget curve up to the maximum common budget.

The curves are reconstructed from realised per-task expenditure. They describe the observed anytime cost-effectiveness of each pipeline and do not represent separate budget-constrained re-executions.

### Secondary metrics

- **Marginal token cost per additional solve:** change in token use divided by the change in solved tasks across adjacent budget levels or conditions.
- **API call count:** number of model calls per task-run and at matched solve-rate thresholds.
- **Wall-clock latency:** total elapsed task-run time, reported as a provider- and infrastructure-dependent operational metric.
- **Mean tokens per solved task:** total token expenditure divided by the number of final solves.

### Decision rule

Structured RCA is considered cost-effective at a token budget \(B\) only when its solve-rate advantage over the relevant simpler baseline has a bootstrap 95% confidence interval excluding zero.

The primary baseline for assessing the incremental value of diagnosis is C1, because C1 already includes execution feedback without an explicit diagnosis stage. C0 remains the baseline for comparing repair pipelines against pure resampling.

---

## RQ3 — Boundary Conditions

**How do the effectiveness and cost-effectiveness of repair pipelines vary with model capability and task realism?**

RQ3 applies the primary metrics from RQ1 and RQ2 across the available model and benchmark strata.

### Model-capability strata

- Larger model: `llama-3.3-70b-versatile`
- Smaller model: `llama-3.1-8b-instant`

### Benchmark strata

- **HumanEval+:** function-level code generation with hardened post-hoc evaluation.
- **LiveCodeBench:** more recent, contamination-resistant programming tasks with an explicit public/private test split.

A SWE-bench Lite study is outside the confirmed core scope and is treated as future work unless separately completed and validated.

### Primary interaction analysis

The primary interaction outcome is the change in **final solve-rate contrast** across strata.

Examples include:

- whether the C1 − C0 solve-rate difference changes between the larger and smaller model;
- whether the C3 − C1 incremental effect changes across models;
- whether corresponding contrasts change between HumanEval+ and LiveCodeBench.

Interaction effects are estimated using differences in paired solve-rate contrasts, with bootstrap confidence intervals obtained by resampling tasks within each benchmark stratum.

### Supporting analyses

- pass@budget comparisons by model and benchmark;
- within-condition repair rates by model and benchmark;
- diagnosis accuracy and schema compliance by model;
- error-class distributions and error-class-specific repair patterns;
- qualitative analysis of cases where diagnosis quality and repair success diverge.

Repair-rate interactions are treated as supporting descriptive evidence because each condition has its own initial-failure population.

### Directional hypotheses

The following directional expectations guide interpretation but do not override the primary statistical outcomes:

- execution feedback may be more valuable on tasks where failures expose actionable behavioural evidence;
- structured diagnosis may help only when the model can translate diagnostic information into an effective code revision;
- additional reasoning steps may become harmful when they consume tokens or context without improving executable code;
- harder or more realistic tasks may alter both the value and the cost of diagnostic reasoning.

---

## RQ4 — Adaptive Controller (Stretch Goal)

**Can a MAPE-K-style adaptive controller outperform fixed repair strategies?**

RQ4 is reported only if the core RQ1–RQ3 experiments and validation work are complete.

### Metrics

- **Cost–accuracy Pareto frontier:** solve rate versus mean tokens per task.
- **Dominance count:** number of fixed conditions dominated by the adaptive controller.
- **Hypervolume:** improvement relative to the frontier formed by the fixed-condition ladder.
- **Strategy-selection distribution:** frequency with which the controller selects resampling, raw feedback, self-diagnosis, or independent diagnosis.
- **Controller overhead:** additional tokens, model calls, and latency introduced by adaptation.

A controller is considered to Pareto-dominate a fixed strategy only if it achieves no lower solve rate at no greater mean token cost, with a strict improvement on at least one dimension.

---

## Benchmark Scoring and Outcome Construction

### HumanEval+

The repair loop uses the benchmark's executable test interface to generate in-loop feedback. Final programs are subsequently re-scored against HumanEval+ hardened tests.

The primary HumanEval+ outcome is the hardened final pass/fail result, subject to the documented exclusions below.

Any deviations from the official EvalPlus evaluation implementation, including the use of the project's sandbox-based differential rescorer, must be documented and cross-validated where technically feasible.

### LiveCodeBench

The LiveCodeBench study is restricted to call-based tasks with non-empty starter code. Public tests are exposed through the visible feedback channel, while private tests determine hidden final pass/fail outcomes.

Standard-input tasks are excluded because their execution interface differs from the function-level contract used by the current condition ladder.

LiveCodeBench results are report-grade only after:

- end-to-end smoke testing;
- manual inspection of synthesised prompts and test harnesses;
- confirmation that public information does not leak private tests;
- validation that correct and deliberately incorrect candidates receive the expected verdicts.

---

## Repetitions and Unit of Analysis

Each benchmark task is evaluated under every included condition for each independent repetition.

The principal observational unit for final solve-rate analysis is the **benchmark task within a repetition and model stratum**. Repetitions of the same task are not treated as unrelated benchmark tasks.

Analyses must preserve this repeated-measures structure by:

- aligning conditions within task and repetition;
- resampling tasks rather than pooled task-run rows in bootstrap procedures;
- avoiding claims based on artificially inflated sample sizes from treating repeated observations as fully independent.

Aggregate results may be reported as:

- mean solve rate across repetitions;
- repetition-level ranges;
- task-resampled confidence intervals;
- paired task-level contrasts.

---

## Fairness and Experimental Controls

The following factors are held constant within each model–benchmark experiment:

- benchmark task set;
- model;
- generation prompt;
- temperature;
- maximum number of attempts;
- execution environment;
- timeout policy;
- visible/hidden test separation;
- final scoring rule;
- token accounting;
- provider configuration, except where explicitly documented.

Conditions may differ only in the feedback and diagnosis procedure defined by the condition ladder.

No condition receives hidden expected outputs, hidden assertions, canonical solutions, or other oracle information unavailable to the compared conditions.

When visible examples cannot be extracted, the pipeline falls back to a binary feedback message. The feedback source is logged because example-level and binary feedback represent different information conditions.

---

## Logging Requirements

Each task-run record must contain sufficient information to reconstruct the primary and secondary analyses, including:

- benchmark and task identifier;
- model and condition;
- repetition identifier;
- run configuration;
- initial and final pass/fail outcomes;
- per-attempt code;
- per-attempt executor feedback;
- first-failure and subsequent error classes;
- diagnosis text;
- diagnosis parse status;
- prompt and completion tokens per call;
- number of iterations;
- wall-clock time;
- feedback source;
- final program;
- provider or harness errors.

Code diffs may be derived from stored per-attempt programs.

---

## Pre-specified and Documented Exclusions

### Repair-rate eligibility

A task-run contributes to repair-rate analysis only when its own initial attempt fails and a repair episode therefore exists.

Initial passes remain part of final solve-rate and cost analyses.

Tasks that initially pass in every condition do not create repair episodes and therefore do not contribute observations to repair-rate summaries.

### Infrastructure and provider failures

Task-runs affected by provider API failure, incomplete responses, unrecoverable harness failure, or infrastructure failure are:

- logged separately;
- excluded from model-performance estimates where no valid program outcome exists; and
- counted in the data-quality table.

A model-generated program timeout remains a valid model outcome when the harness itself is functioning correctly.

### Benchmark-specific exclusions

Any benchmark task excluded after data collection must be:

- individually identified;
- accompanied by a technical justification;
- reported in the data-quality table; and
- excluded consistently across all relevant conditions, models, and repetitions.

For the HumanEval+ analysis, tasks whose official task semantics cannot be validly represented by the output-equality rescorer, or whose reference evaluation is intrinsically unstable, are excluded only with the documented justification recorded in the experiment log.

---

## Interpretation Boundaries

The study supports conclusions about the comparative end-to-end performance of the evaluated repair pipelines under the specified models, prompts, temperatures, benchmarks, and budgets.

It does not, by itself, establish that:

- one repair strategy is superior when applied to an identical initial program;
- deterministic generation would produce the same effect sizes;
- repair-rate differences are causal estimates of isolated repair ability;
- token costs or latency generalise unchanged across providers;
- findings from function-level benchmarks necessarily transfer to repository-level software repair.

These boundaries are reflected in the wording of the results and conclusions.

---

## Threats to Validity

### Initial-generation variability

Each condition independently samples its initial candidate. This design reflects complete-pipeline deployment, but it means that repair episodes arise from different initial-failure populations. Final solve-rate comparisons remain comparisons of complete pipelines on the same benchmark tasks, while repair rates are interpreted within condition.

A complementary repair-only study could reuse shared initial candidates or employ best-effort deterministic seeding to isolate the repair stage.

### Stochastic provider behaviour

The three repetitions estimate variability under repeated stochastic sampling. They do not guarantee reproducibility at the individual-output level, especially where provider-side deterministic controls are absent or best-effort.

### Repeated-measures dependence

The same benchmark tasks appear across conditions and repetitions. Statistical procedures must retain task-level pairing and must not treat all task-run rows as independent observations.

### Feedback instrumentation

Visible example extraction is incomplete for some benchmark tasks. Binary fallback feedback contains less information than example-level feedback, so the distribution of feedback sources is reported as a property of the measurement instrument.

### Evaluation implementation

The HumanEval+ hardened evaluation uses a project-specific sandbox rescorer where the official evaluator is unavailable on the execution platform. This implementation must be validated against the official tool on a supported platform where possible, and known incompatibilities must be disclosed.

### Benchmark scope

HumanEval+ and the call-based LiveCodeBench subset evaluate function-level programming. They do not fully represent repository-level debugging, multi-file dependencies, build systems, or long-horizon software maintenance.

### Provider and model scope

Results are specific to the evaluated Groq-hosted models and their behaviour at the selected temperature. They should not be interpreted as universal properties of all LLMs or inference providers.

---

## Reporting Principles

The dissertation will:

- use final solve rate as the primary measure of pipeline effectiveness;
- distinguish complete-pipeline comparisons from repair-only comparisons;
- report repair rate as within-condition descriptive evidence;
- report cost alongside accuracy;
- preserve task-level pairing in primary statistical analyses;
- distinguish pre-specified analyses from later exploratory mechanism analyses;
- disclose exclusions, scoring deviations, and instrumentation limitations;
- avoid describing independent repetitions as seeds;
- avoid causal claims that require shared initial candidates.

The experiment log retains the dated history of design corrections, rejected alternatives, implementation failures, and post-hoc exploratory analyses. This document presents the final research questions and analysis framework used for dissertation reporting.
