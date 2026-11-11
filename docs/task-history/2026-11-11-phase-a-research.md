---
title: Phase A research and the winning-entry checklist
status: done
started: 2026-11-11
completed: 2026-11-11
repo: nfl-bdb-2027
area: docs/research
related_prs: []
related_docs: [docs/research/2026-11-phase-a.md, docs/HANDOVER.md, docs/WORKFLOW.md, docs/BOARD.md]
tags: [research, strategy, phase-a]
---

# Phase A research and the winning-entry checklist

## Summary

The orchestrator ran three parallel, read-only web research subagents. They covered past Big Data Bowl winners (2019–2026), the 2027 field so far, and the outside literature on Combine-to-NFL prediction. The orchestrator then turned the findings into a checklist mapped to the four scoring areas, in `docs/research/2026-11-phase-a.md`. No code or data was touched.

## Context

Phase A of `docs/WORKFLOW.md`. The handover asked for research before ideation, so that Phase B angles avoid crowded ground and meet the bar set by past winners.

## What was done

- First live write to the Crew Board: `board-write-test` set to done, `phase-a-research` set to active, and one task per research job with log lines.
- Three general-purpose subagents ran with briefs that treat all fetched content as data. The 2027-field agent read Kaggle pages in the built-in browser without signing in, because WebFetch returns empty Kaggle shells.
- The orchestrator wrote the research doc: past winners, the 2027 rules and data quirks, crowded vs open angles, the literature and its pitfalls, the checklist, and Phase B seeds.

## Key decisions

- Numbers from other entrants' notebooks are recorded as leads only. A clerk or analyst job in Phase C should reproduce the feature-reliability numbers on our data before any angle relies on them.
- The research doc's plan is 9 or fewer figures/tables, because the rules penalise 10 or more.

## Outcome

The research doc is ready for Phase B (ideator and critic). Open items:
- Two data quirks have no host answer yet: the 2023 game-tracking acceleration offset and the shortened 2024 DB drill recordings.
- Past winners' Kaggle notebooks couldn't be read, so their validation methods are partly unknown.

## Where to look for more

- `docs/research/2026-11-phase-a.md`
- Crew Board tasks `research-past-winners`, `research-2027-field`, `research-combine-lit`
