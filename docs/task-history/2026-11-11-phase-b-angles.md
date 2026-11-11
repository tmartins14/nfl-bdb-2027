---
title: Phase B angles and shortlist
status: done
started: 2026-11-11
completed: 2026-11-11
repo: nfl-bdb-2027
area: docs/angles.md
related_prs: []
related_docs: [docs/angles.md, docs/research/2026-11-phase-a.md, docs/WORKFLOW.md, docs/BOARD.md]
tags: [ideation, power, phase-b]
---

# Phase B angles and shortlist

## Summary

The orchestrator ran Phase B of `docs/WORKFLOW.md`. The steps were a clerk count of analysable players per position group and drill, ideation of 14 angles by the ideator, and a power-and-validity prune by the critic down to 5 angles plus a framing table. The result is in `docs/angles.md`. No outcome data was looked at, so the choice isn't fitted to results.

## Context

Phase A research (PR #10) set out crowded and open ground and a checklist. Phase B needs a shortlist of 4–6 angles for the Phase C feasibility sprint, with power checked per position group.

## What was done

- **Clerk (Haiku).** Wrote `scripts/count_power.py` → `results/phase-b-counts.json`: per-group Combine, drafted and REG-play counts, per-drill player and repeat-attempt counts, and per-opportunity outcome counts. The orchestrator checked repeats against `event_id` as well.
- **Ideator.** Produced 14 angles across all five groups, each with a hypothesis, rival explanations, outcome, features and hero visual, plus the hook "the stopwatch times the start; tracking times the restart".
- **Critic (Opus).** Gave each angle a verdict, n and minimum detectable effect, then shortlisted Indy Twin (DB + WR), Flip-and-Go (DB), Second-Effort (DL), Mirror Lag (OL) and Gauntlet Retention (WR), with Phase C tests, kill criteria and a fixed FDR family of 6. It also flagged problems in the count definitions.

## Key decisions

- **Shortlist of 5 plus framing.** TE is out as a headline (23 players with ≥ 50 routes).
- **The FDR family is fixed before Phase C:** 6 primary tests as the critic proposed, then 4 after Tyler's cuts. A dead angle counts as p = 1.
- **The Indy Twin "Combine minus game" gap is dropped as leakage.**
- **Corrected an orchestrator error:** the 2025 class, not the 2023 class, has only one season of games.

## Outcome

Tyler's decisions (Nov 11):
- drop Flip-and-Go
- use YAC over expected as Gauntlet Retention's outcome
- drop Second-Effort

Phase C therefore runs 3 angles and 4 primary tests: Indy Twin on DB and on WR, Mirror Lag and Gauntlet Retention. DL has no angle. Open items before Phase C:
- outcome split-half reliability first
- fix the count definitions (drafted/tracked intersection, the coverage and pressure field values, drill-name merges, the class × season cross-tab, recording durations)

The Crew Board shows the `fable-check` task as still open. The ideator ran without a model error, but this session didn't confirm which model served it.

## Where to look for more

- `docs/angles.md`
- `scripts/count_power.py`, `results/phase-b-counts.json`
- Crew Board tasks `phase-b-counts`, `phase-b-ideate`, `phase-b-prune`, `phase-b-angles-doc`
