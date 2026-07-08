# Project Timeline (Gantt)

Visualisation of the timeline in `../proposal/proposal_v2.md` (section 7).
Project start 8 Jun 2026 · Registration 19 Jun · Slide deck 14 Aug ·
Demo 17–28 Aug · Report (max 40 pp) 1 Sep.

```mermaid
gantt
    dateFormat YYYY-MM-DD
    axisFormat %d %b

    section Scoping
    Proposal and scoping            :done, p1, 2026-06-08, 2026-07-04
    Registration                    :milestone, r1, 2026-06-19, 0d
    Supervisor meeting 2            :milestone, m2, 2026-07-03, 0d
    RQs confirmed                   :milestone, m3, 2026-07-07, 0d

    section Research
    Literature review               :lit, 2026-06-08, 2026-07-27
    Build substrate LangGraph       :bld, 2026-07-06, 2026-07-13
    Smoke test then pilot C0-C4     :pil, 2026-07-08, 2026-07-13
    Hardening and prompt freeze     :hrd, 2026-07-14, 2026-07-19
    Main experiments                :exp, 2026-07-21, 2026-08-08
    Analysis and figures            :ana, 2026-07-28, 2026-08-12

    section Deliverables
    Report writing                  :rep, 2026-08-03, 2026-09-01
    Results chapter draft           :res, 2026-08-11, 2026-08-14
    Slide deck due 14 Aug           :sld, 2026-08-08, 2026-08-14
    Demo prep and demo              :dmo, 2026-08-14, 2026-08-28
    Report due                      :milestone, fin, 2026-09-01, 0d
```
