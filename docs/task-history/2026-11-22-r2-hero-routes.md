---
title: Round 2.4 — Figure 1: the forty race, then each player's sample go route
status: in-progress
started: 2026-11-22
completed: ongoing
repo: nfl-bdb-2027
area: results/figures, writeup/final
related_prs: [34]
related_docs: [docs/task-history/2026-11-21-r2-visual-swap.md]
tags: [revision, visualization]
---

# Round 2.4 — Figure 1: the forty race, then each player's sample go route

## Summary

Tyler (2026-11-22): the race alone felt out of place as the hero. Figure 1 should show both the top-speed difference in the forty and its value as a signal. **Design (Tyler):** the McMillan–Thrash forty race, then one sample route per player side by side. Each shows the tracked route path, then his speed against the average WR at the same yards run.

## Context

- The pair is unchanged: `results/same-forty-pair.json`, picked by a Combine-only rule.
- Figure 1 stays one GIF, so the total stays at 8.

## The route rule (approved by Tyler 2026-11-22, written before it ran)

1. **Reps:** each player's GO routes in the Speed Carry outcome set (the #11 vertical reps), not nullified, with target = 1 and pass_result = C, and with tracking through arrival.
2. **Pick:** highest rec_yards. Ties go to the earliest season, then week, then game_id, then play_id.
3. **Fallbacks:** if a player has no qualifying GO, use any vertical (GO, POST, CORNER, WHEEL) by the same order. If none of those qualify either, drop "completed" and use his GO route whose peak is closest to his median vertical peak.
4. **Comparison line:** the mean speed by yards run (1-yd bins, snap onward) over all WR GO routes in the same set.
5. **Disclosure:** this is an outcome-based pick (longest completed go), so the caption says the routes are each player's longest catch, not typical reps.

## What was done

### 2026-11-22 — Rule (orchestrator, Tyler approved)
Agreed in chat and recorded here before any pick script ran.

## Outcome

In progress.

## Where to look for more

- `results/same-forty-pair.json`
