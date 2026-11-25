---
title: R7 outcome-blind outcome inventory
status: done
started: 2026-11-24
completed: 2026-11-24
repo: nfl-bdb-2027
area: notebooks/outcome_inventory.py
related_prs: []
related_docs: [docs/strategy/2026-11-24-outcome-strategy.md]
tags: [outcome-blind, reliability, power, cushion, r7]
---

# R7 outcome-blind outcome inventory

## Summary

Step 1 of the outcome strategy (section 6): game-only reliability, n and base rates for the five outcome ideas, raw and over expected, for the 94 board WRs and the Speed Carry 79. No Combine feature was read or joined. Outcomes that pass the bar (reliability at least 0.7, n at least 60) for the board WRs: completion per target, separation on targets and deep targets per vertical route, raw and over expected. Separation passes only raw, which mostly reflects route depth. Cushion fails (0.51 raw, 0.65 over expected).

## Context

The entry has no football outcome yet. Tyler asked for all five ideas to be checked outcome-blind before any rule is written (strategy doc section 6, written before it ran).

## What was done

- `notebooks/outcome_inventory.py` writes `results/outcome-inventory.json` (label "outcome-blind inventory; no Combine data").
- ID sets come from `results/same-forty-board.json`: only nfl_id, position and the in_sunday_sample flag are read. The 79 hash-matches `speed-carry.json`.
- The expectation models are OLS or linear-probability models fit on all route runners, using context only.
- Reliability uses odd vs even weeks over 2023–25 pooled, at least 3 units per half, Spearman-Brown, and a 1,000-draw player bootstrap. Power uses Fisher z with df n − 7 and outcome-side attenuation.
- Checks: `cushion` is the Euclidean distance at ball_snap between the receiver and the defender over him. The same value sits on both rows: 99.6% of equal-value pairs are within 0.1 yd of the snap distance. The receiver's own offense row was used.

## Key decisions

- The under-throw arrival time falls back to the first pass_outcome_* or dropped_pass event when pass_arrived is missing (558 of 1,286 deep targets, mostly incompletions). Base rates are reported by source.
- Deep-per-vertical over expected: when a receiver is the only tracked target in a team-season, the league share is used, plus a missing-indicator level, so those rows aren't dropped.
- Separation on all routes is an extra row, not in the section-6 table.

## Outcome

Done. Not done: any Combine join, the clip-forty correlation, simulated power at the scout's smallest effect, and the film gate for the under-throw proxy. Only 73 of the 94 board WRs have any tracked REG route.

## Where to look for more

`results/outcome-inventory.json`, `notebooks/outcome_inventory.py`, `docs/strategy/2026-11-24-outcome-strategy.md`.
