# Handover — state of the project as of 2026-08-14

## 1. Where things stand

| | |
|---|---|
| **Report** | 53 pages total, **body 32** against a 40-page limit. Builds clean: 0 errors, 0 unresolved references or citations. |
| **Slide deck** | Submitted to the inspector as `Slide-wxk535.pdf`, 10 pages, on time. |
| **Backup slides** | 7 slides, separate file, not submitted — for the Q&A only. |
| **Experiments** | Closed. 6,810 report-grade task-runs plus a 2,460-run supplement. |
| **Code** | 28 files, ~4,000 lines. 39 offline tests pass (2 sandbox-permission failures are environmental). |

**Deadlines.** Slides were due 14 Aug (done). Demo 17–28 Aug: 5-minute talk,
then 15–20 minutes of questions. Report due 1 Sep.

---

## 2. The study in one paragraph

Five conditions form a ladder over a fixed generate–execute–repair pipeline;
only the feedback step changes. **C0** best-of-4 resampling with no feedback,
**C1** raw execution feedback, **C2** free-form self-diagnosis, **C3**
schema-constrained self-RCA, **C4** the same schema produced by an isolated
Analyzer in a fresh context — the multi-agent step. Each adjacent difference
prices one design decision. Run on HumanEval+ (162 analysed tasks) and
LiveCodeBench (63), with Llama 3.3 70B and 3.1 8B, three repetitions per cell.

---

## 3. Numbers that get quoted

**Solve rate** (HumanEval+ plus-scored):

| Benchmark | Model | C0 | C1 | C2 | C3 | C4 |
|---|---|---|---|---|---|---|
| HumanEval+ | 70B | 0.829 | 0.870 | 0.870 | **0.877** | 0.858 |
| HumanEval+ | 8B | **0.720** | 0.700 | 0.710 | 0.673 | 0.681 |
| LiveCodeBench | 70B | 0.254 | 0.286 | **0.296** | 0.280 | 0.280 |
| LiveCodeBench | 8B | **0.159** | 0.127 | 0.148 | 0.127 | 0.101 |

- **C1 − C0, 70B HumanEval+: +4.1 pp.** Bootstrap [+1.0, +7.4] excludes zero;
  McNemar Holm p = 0.008 survives; Wilcoxon Holm p = 0.124 does not. Claimed as
  the study's *best-supported* contrast, not as surviving any correction.
- **C2 − C1 = 0.000** for the 70B on HumanEval+ (p = 1.000). In the other three
  cells +1.0 to +2.1 pp, every interval spanning zero.
- **Cost:** resampling is cheapest per problem solved in all four cells, by
  1.8× to 4.2×. Diagnoser calls are 36–42% of tokens in C2–C4.
- **Mechanism, strong model:** 36% of LCB failures were timeouts; 71% of those
  got only the content-free message; where the verdict was a timeout the
  structured RCA said `logic` 94.2% of the time.
- **Mechanism, weak model:** 94.9% of its failures had concrete feedback;
  diagnosis agreement beat the majority-class base rate by +0.4 and −0.6 pp;
  agreement did not predict repair success.
- **Supplementary run** (shared initial candidate, HumanEval+ 70B, 2,460 runs):
  solve rates replicate within 0.4 pp. On repair rate — a controlled contrast,
  all conditions entering repair on the same 72 task-runs — feedback is worth
  **+25.0 pp** (Holm 0.007) against +4.1 on solve rate, and **C4 − C3 = −15.3 pp**
  (interval excludes zero, Holm 0.051).
- **Harness defect:** 27 of 63 LCB tasks (42.9%) returned an identical error in
  all 15 cells, 16 of them `syntax_error`; after the rebuild, 0. 945 task-runs
  quarantined and re-collected.

---

## 4. Decisions that should not be revisited without a reason

**Research questions.** Quoted verbatim from the metrics specification sent to
and confirmed by the supervisor on 2026-07-08. An earlier "correction" had
replaced them with a later repository revision; that was reversed. Do not
paraphrase them again.

**Generative AI.** The School permits it for project work and report drafting
with oversight, subject to a declaration naming the tools and what each
contributed. The University-level guidance separately prohibits using it to
reduce length to meet a word limit — so page-count trimming is done by hand.

**Statistics.** McNemar's exact test (binary paired outcome), bootstrap CIs
resampling *tasks*, Wilcoxon signed-rank (the paired counterpart of the
Mann–Whitney U the supervisor asked about), Holm–Bonferroni over each cell's six
contrasts. All three are reported even where they disagree.

**C4's bundle has four components**, not three: fresh context, artefact-only
input, separate persona, and — because the artefact is the *current* attempt —
no record of what has already been tried. The fourth is disclosed as a threat.
Three explanations for C4's deficit were tested and rejected: verbatim
repetition, cycling through rejected programs, and lost history (the gap is
already open at the first diagnosis, where there is no history to lose — C3
repairs 33 tasks at iteration 1 against C4's 23).

**Repair rate** is descriptive in the main design because no provider seed was
available, so each condition sampled its own first attempt. The supplementary
run fixes this for one cell.

---

## 5. Open items

1. **8 pages of headroom.** The body was trimmed 48 → 32; Methodology went 16 → 6
   and Discussion 8 → 4. Check the read-through for anything cut too far,
   especially: the two test channels (oracle-leakage control), what each of the
   three invariant tests asserts, and the real state of cost matching. Those are
   what an inspector probes.
2. **Three markers remain** in the report: `appendix.tex:13` (check each GenAI
   episode against your recollection), `frontmatter.tex:49` (declaration wording
   against this year's handbook), `frontmatter.tex:58` (exact tool versions).
3. **No supervisor meeting since early July.** He confirmed the RQs and asked for
   the U-test; results and the statistics were emailed on 6 Aug; no reply.
4. **README headline table** still shows 0.877 at three decimals where the report
   settled on the same value — check they agree.

---

## 6. Tools built along the way

| | |
|---|---|
| `scripts/replay.py` | Reconstructs any task-run from the stored record — the task prompt, every candidate, the feedback shown, each diagnosis, the per-call cost — using the same history function the run used. `--list` shows tasks that needed a repair. Good for the demo. |
| `docs/code_walkthrough.md` | All 28 files: what each does, why it exists, and the question most likely to follow. Ends with five things to be able to say without looking. |
| `scripts/run_shared_init_experiment.sh` | The supplementary experiment, resumable, ~45 minutes. |
| `scripts/lcb_harness_audit.py` | The instrument validation, including the oracle probe checked against a deliberately corrupted harness. |

---

## 7. How the work has been going

The pattern that has produced the best results: a mechanism gets proposed, then
tested against the full run before it goes into the report. Several have failed
that test and been dropped — three for C4's deficit alone. The report says what
remains unexplained rather than filling the gap, and that is deliberate.

Two errors were caught by reading rather than by any check: the abstract
overstating cost matching as "the same computation", and a paragraph in Chapter 4
contradicting its own table about which contrast was exactly zero. Both were
found during the first full read-through.
