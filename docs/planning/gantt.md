# Project Timeline (Gantt)

Project start 8 Jun 2026 · Registration 19 Jun · Slide deck 14 Aug ·
Demo 17–28 Aug · Report (max 40 pp) 1 Sep.

```mermaid
gantt
    dateFormat  YYYY-MM-DD
    axisFormat  %d %b
    todayMarker stroke-width:2px,stroke:#e07a5f

    section Scoping
    Proposal & scoping        :done,    p1, 2026-06-08, 2026-07-04
    Registration (milestone)  :milestone, done, 2026-06-19, 0d
    Supervisor meeting 2       :milestone, m2, 2026-07-03, 0d

    section Research
    Literature review          :active,  lit, 2026-06-08, 2026-07-27
    System design & planning    :         des, 2026-07-05, 2026-07-11
    Build substrate (LangGraph) :         bld, 2026-07-06, 2026-07-19
    Pilot experiments C0/C1/C3  :         pil, 2026-07-14, 2026-07-19
    Away (batch runs unattended):         away, 2026-07-20, 2026-07-30
    Full experiments            :         exp, 2026-07-31, 2026-08-13
    Analysis & figures          :         ana, 2026-08-08, 2026-08-18

    section Deliverables
    Report writing              :         rep, 2026-08-03, 2026-09-01
    Slide deck (due 14 Aug)     :         sld, 2026-08-08, 2026-08-14
    Demo prep & demo            :         dmo, 2026-08-14, 2026-08-28
    Report due (milestone)      :milestone, crit, 2026-09-01, 0d
```
