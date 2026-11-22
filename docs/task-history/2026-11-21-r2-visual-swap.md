---
title: Round 2.3 — visual swap: same-forty race as hero, Figure 6 as a GIF
status: in-progress
started: 2026-11-21
completed: ongoing
repo: nfl-bdb-2027
area: results/figures, writeup/final
related_prs: [33]
related_docs: [docs/task-history/2026-11-21-rev-f-anchor.md, docs/task-history/2026-11-21-rev-e-figures.md]
tags: [revision, visualization]
---

# Round 2.3 — visual swap: same-forty race as hero, Figure 6 as a GIF

## Summary

The judge's top change after the revision round: the hero should match the title. So the same-forty race becomes Figure 1, and Figure 6 becomes a GIF in which the review log highlights one rep and that rep then plays with its pacer (Tyler's idea, 2026-11-21). Ferguson's pacer clip leaves the writeup, and the total stays at 8.

## Context

- **The Figure 6 player is Xavier Legette (Tyler, 2026-11-21).** Tyler's first picks, Xavier Worthy and Christian Watson, have no Combine tracking in this data. Watson was drafted in 2022, and tracking starts with the 2023 class.
- **Why Legette:** first-round (2024, #32), 4.39 forty, Combine top speed +1.26 SD within position, Speed Carry −0.33. He is off the line, unlike Odunze, and he is already §4's surprise.
- **The choice is outcome-based.** He was picked after his results were seen, and the caption says so in one clause.

## The rep rule (approved by Tyler 2026-11-21, written before it ran)

1. **Reps:** Xavier Legette's 2024 (rookie) scored vertical reps (non-excused, from the 1,349). Each was thrown to him (target = 1) and is tracked through the ball's arrival.
2. **Phase:** keep the reps behind pace in the part of the route where he is most often behind in 2024. "Most often" means the highest share of scored 2024 parts binned behind, as `figF7` computes it, on the peer-relative bins of `film-meter.json`. A phase tie goes to route order: release, stem, finish.
3. **Pick:** the rep with the most parts behind.
   - Ties go to the larger shortfall in that phase (the more negative peer score).
   - Then the earliest game, then the earliest play.
4. **Fallback:** if no rep qualifies, drop "thrown to him", then re-apply steps 2 and 3.
5. **Caption clause:** "Legette and this rep were chosen after his results were seen."

## What was done

### 2026-11-21 — Rule (orchestrator, Tyler approved)
The player and the rule were agreed in chat and recorded here before the pick script ran.

## Outcome

In progress.

## Where to look for more

- `notebooks/fig6_pick.py` (to come)
