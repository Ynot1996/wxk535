# Project state at submission (1 Sep 2026)

## 1. Where things stand

| | |
|---|---|
| **Report** | `report/Kang-wxk535.pdf`. 62 pages total; **40 countable** against the 40-page limit (front matter counts, bibliography and appendices do not). Builds clean: 0 errors, 0 unresolved references or citations. |
| **Slide deck** | Submitted to the inspector as `Slide-wxk535.pdf`, 10 pages, on time. |
| **Demonstration** | Held and passed. |
| **Experiments** | Closed 2026-08-12. 6,810 report-grade task-runs plus a 2,460-run supplement; 945 quarantined runs retained under `lcb_main_*` as the record the harness audit is computed from. |
| **Code** | 37 files. **44 tests, all passing** (offline, mocked LLM, no API key). Two exercise the execution sandbox and need a writable temp directory. |

**Deliverables.** Slide deck 14 Aug (submitted), demonstration 17–28 Aug
(held), report 1 Sep. The GitLab repository at the deadline is the code
submission; Appendix B of the report describes it.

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
- **The correction is not what produces the null.** Uncorrected, not one of the
  twelve diagnosis contrasts is significantly positive in any cell; the two
  smallest p-values among them (0.057, 0.108) both belong to *negative*
  differences. Say this when asked whether Holm was too strict.
- **Cost:** resampling is cheapest per problem solved in all four cells, by
  1.8× (HumanEval+ 70B) to 4.2× (LiveCodeBench 8B). Per cell: 1.8× / 3.1× /
  2.7× / 4.2×. Diagnoser calls are 36–42% of tokens in C2–C4.
- **Mechanism, strong model** (LiveCodeBench 70B): timeouts are 36.0% of all
  C1–C4 attempts — the largest category after assertion failures — and 71.1% of
  them returned only the content-free message. Of the 326 C3/C4 failing attempts
  whose hidden verdict was a timeout, the diagnoser said `logic` 94.2% of the
  time and named a performance-related class 2.8% of the time.
- **Mechanism, weak model** (LiveCodeBench 8B): 94.9% of assertion failures
  carried the expression, the expected value and the observed value; diagnosis
  agreement beat the majority-class base rate by +0.4 and −0.6 pp; agreement did
  not predict repair success.
- **Supplementary run** (shared initial candidate, HumanEval+ 70B, 2,460 runs):
  solve rates replicate within 0.4 pp. On repair rate — a controlled contrast,
  all conditions entering repair on the same 72 task-runs — feedback is worth
  **+25.0 pp** (Holm 0.007) against +4.1 on solve rate, and **C4 − C3 = −15.3 pp**
  (interval excludes zero, Holm 0.051).
- **Harness defect:** 27 of 63 LCB tasks (42.9%) returned an identical error in
  all 15 cells, 16 of them `syntax_error`; after the rebuild, 0. 945 task-runs
  quarantined and re-collected.

**LiveCodeBench sample** (computed 2026-08-16 by `scripts/lcb_task_dates.py`;
output committed to `analysis/lcb_task_dates.json`): 175 rows in the release,
**63 survive the filter chain and all 63 were run** — the sample is not a
truncation. Contest dates **2025-01-11 → 2025-04-05**, all leetcode, 20 hard /
26 medium / 17 easy. All 63 postdate the Llama 3.x pretraining cutoff
(December 2023) by 13–16 months. There is **no date filter in the loader**: say
"the sample's dates span January to April 2025", never "I filtered by date".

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
contrasts — four adjacent (C1−C0, C2−C1, C3−C2, C4−C3) and two cumulative
(C3−C0, C4−C0), defined in `scripts/analyse.CONTRASTS`. Correction is per cell,
not across cells, because the cells answer different questions. All three tests
are reported even where they disagree.

**C4's bundle has four components**, not three: fresh context, artefact-only
input, separate persona, and — because the artefact is the *current* attempt —
no record of what has already been tried. The fourth is disclosed as a threat.
Three explanations for C4's deficit were tested and rejected: verbatim
repetition, cycling through rejected programs, and lost history (the gap is
already open at the first diagnosis, where there is no history to lose — C3
repairs 33 tasks at iteration 1 against C4's 23).

**The isolation is in the Analyzer only.** `c4_indep_rca.analyze()` omits
`coder_history`; `c4_indep_rca.repair()` still uses it, identically to C1–C3.
Stripping history from the Coder as well would confound diagnoser isolation
with Coder amnesia and make C4 − C3 unattributable. This is easy to misread
from the file — check it before answering a question about it.

**Repair rate** is descriptive in the main design because no provider seed was
available, so each condition sampled its own first attempt. The supplementary
run fixes this for one cell.

---

## 5. Known inconsistencies between documents

**The 94.9% figure is a LiveCodeBench number, and slide 7 labels it
HumanEval+.** `report/results.tex:437` has it right: on *LiveCodeBench*, 94.9%
of the 8B's assertion failures carried concrete feedback. The submitted deck's
slide 7 puts "95% of assertion failures had concrete feedback" under a column
headed "8B / HumanEval+". The actual HumanEval+ 8B figure is 57.9%.

The deck cannot be changed — it is submitted. Handle it verbally:

- Always attribute the "failure was visible and diagnosis still did not help"
  evidence to **LiveCodeBench 8B**, following the report.
- If asked about the slide, say the column label is imprecise and the report has
  the correct attribution. Do not defend the slide.
- The argument survives the relocation: on LCB 8B the information was present
  (94.9% concrete) and structured RCA still produced the worst result in the
  study (C3 = 0.127 against C0 = 0.159).

**Feedback is thin on HumanEval+ too**, and the report says so
(`results.tex:449`): roughly three in ten failing attempts there received the
"no examples available" message (30.5% for the 70B, 33.1% for the 8B). Do not
claim HumanEval+ feedback was uniformly concrete — it was not. The defence
against "your executor was too weak" rests on LCB 8B, plus the fact that the
constraint applies identically to all five conditions and so cannot bias a
contrast.

**Per-attempt error-class shares** recomputed 2026-08-16 from `results/`
(C1–C4 attempts): timeouts are 36% on LCB 70B, 13% on LCB 8B, and **0.6% / 0.8%
on HumanEval+**. That last pair is the cleanest single statement of the
observability axis — same environment, harder tasks, dominant failure mode
changes from diagnosable to opaque.

---

## 5b. A candidate program modified the environment mid-experiment (found 2026-08-16)

**What happened.** The sandbox is a subprocess that inherits this process's
environment, so a candidate can install packages. One did. On HumanEval/32 in
`shared_s3_c3`, after three attempts failed with `No module named 'scipy'`, the
Coder wrote:

    try:
        import scipy
        from scipy.optimize import fsolve
    except ImportError:
        import subprocess, sys
        subprocess.check_call([sys.executable, "-m", "pip", "install", "scipy"])

The attempt itself failed (`name_error`), but **the pip call succeeded**:
`.venv/.../scipy-1.18.0.dist-info` has mtime 2026-08-10 21:44:44 local, seven
seconds after that run's timestamp of 21:44:37. (The mount reports UTC; the
one-hour offset was calibrated against four result files whose in-record
timestamps are known.) scipy was absent for the entire study before that moment
and present after it.

**Blast radius: zero analysed task-runs.** Every candidate in the entire corpus
that mentions scipy is on HumanEval/32 - verified by scanning all 17,495 stored
candidates - and HumanEval/32 is excluded by `repairlab/exclusions.py`, so it is
in no denominator. Concretely:

- The HumanEval+ main runs (26-28 July) and both LiveCodeBench main runs
  (1-2 August) predate the event entirely.
- Only `shared_s3_c4.jsonl` and the fifteen `shared_*.rescore.json` files were
  written afterwards, so only those executed in a scipy-available environment.
  No candidate in them imports scipy except on HumanEval/32.

The exclusion of HumanEval/32 was pre-specified in July for an unrelated reason
(the reference check accepts any valid root), and it independently quarantines
this incident. That is luck, not design - say so if asked.

**Related checks, all clean.** The same scan of 17,495 candidates found zero
network use (`requests`, `urllib`, `socket`, `urlopen`, ...), zero filesystem
access (`open(`, `shutil`, `os.remove`, ...), and zero self-inspection
(`__file__`, `inspect.getsource`, `linecache`) - the last matters because the
candidate and the hidden test suite are written to the SAME temporary file, so a
candidate could in principle read the answer key at run time. `eval(` appears 11
times, all on HumanEval/160, where evaluating an arithmetic expression is the
task. `subprocess.` appears once: the incident above.

**How to present this.** Volunteer it. A threat that was theoretical is now
documented as having occurred once, with its impact bounded to zero by
independent means and its absence elsewhere verified by an exhaustive scan.
Refusing to state it and being asked "could generated code have changed your
environment?" is much worse.

**Fixed forward.** `runner.run` now records an `environment` block in every
config: Python version, platform, interpreter path, package count, and a
SHA-256 of the pinned package list (`runner.environment_fingerprint`). Two runs
can now be proved to have seen the same environment. This does not repair the
collected data; it closes the gap for anything collected from now on. The
stronger fix is Docker behind `run_tests`, already listed as a limitation.

## 6. Open items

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
4. **Consider adding the LCB date span to the report.** The 2025-01 → 2025-04
   range and the December 2023 cutoff make the contamination argument concrete
   rather than asserted. It is a two-sentence addition to the benchmark
   subsection and costs no page budget worth worrying about.
5. **Confirm the Llama 3.1 / 3.3 pretraining cutoff from the model card**
   before quoting December 2023 in the viva.

---

## 7. Fixed since the previous handover (2026-08-14)

- `src/repairlab/benchmarks/livecodebench.py` — the module docstring still
  carried a `STATUS (2026-07-31)` block saying the loader had not been exercised
  against the real download and that "any pass rate from this loader [is] not
  evidential". That predated 1,890 completed runs and the harness audit.
  Replaced with a validated status that records the defect, the two fixes and
  the quarantine. Comment only; no behaviour changed.
- `scripts/lcb_task_dates.py` — new, read-only. Re-derives the studied task set
  with the loader's own filter chain and reports the contest-date span.
- `README.md` — corrected two substantive errors: the cost multiplier was given
  as "1.6× (LCB 70B)" where the measured value is 2.7× and the minimum across
  cells is 1.8× (HumanEval+ 70B); and the test count was 37 where there are now
  41. Also: C1 was described as "raw traceback", which contradicts the
  two-channel design — the Coder never sees hidden-suite output. Added the
  benchmark-sample section, the cost table, the mechanism numbers, and the
  missing scripts and test file to the repository map.

---

## 7b. Reproducibility gaps closed (2026-08-16)

Two figures the report quotes could not be produced by any committed script.
Both now can, and both reproduce the reported values exactly.

- `scripts/analyse_shared_init.py` (new). `analyse.py` matches only the four
  main namespaces, so nothing read `shared_s*`. The new script confirms the
  control holds -- the five episode sets are **identical**, 72 task-runs over 33
  tasks -- and returns C0 0.264 / C1 0.514 / C2 0.500 / C3 0.556 / C4 0.403,
  C1-C0 = +25.0pp (Holm 0.007), C4-C3 = -15.3pp (Holm 0.051). It also reports
  two cumulative contrasts the backup slide omits: C3-C0 = +29.2pp (Holm 0.001)
  and C4-C0 = +13.9pp (Holm 0.192). It reuses `analyse.holm_bonferroni` and
  `analyse.CONTRASTS`, so the correction is provably the same one. Writes
  `analysis/shared_init.md` and `analysis/fig_repair_rate_shared.png` -- the
  supplementary run had no figure before this.
- `scripts/diagnosis_accuracy.py --prefixes lcb_v2_8b,lcb_v2` (new flag). The
  94.2% timeout figure is a LiveCodeBench number and the script matched only
  `main*`. The default output is unchanged.

## 8. How the work has been going

The pattern that has produced the best results: a mechanism gets proposed, then
tested against the full run before it goes into the report. Several have failed
that test and been dropped — three for C4's deficit alone. The report says what
remains unexplained rather than filling the gap, and that is deliberate.

Errors keep being caught by reading rather than by any check: the abstract
overstating cost matching as "the same computation"; a paragraph in Chapter 4
contradicting its own table about which contrast was exactly zero; the README
cost multiplier; the slide-7 benchmark label. Every one surfaced during a
read-through or a recomputation, none from a test. Budget reading time
accordingly.
