---
title: Round 3, Fix 1 — Figure 1's Sunday reps from routes where speed mattered
status: in-progress
started: 2026-11-23
completed: ongoing
repo: nfl-bdb-2027
area: notebooks, results/figures, writeup/final
related_prs: []
related_docs: [docs/task-history/2026-11-22-r2-hero-routes.md]
tags: [revision, visualization]
---

# Round 3, Fix 1 — Figure 1's Sunday reps from routes where speed mattered

## Summary

An outside review found that both of Figure 1's "typical" Sunday reps had the ball out before the player could reach top speed. Those are the reps §2 says top speed doesn't decide, so the hero contradicts the argument. This fix keeps the McMillan–Thrash Combine race and re-picks one Sunday rep per player from the late-throw set, using a rule the scout wrote before anything ran.

## Context

- **The late-throw set** (`own_curve`, `notebooks/qeA_gates.py`, 1,721 reps): a pass was thrown, and the throw came at or after his own mean-forty time to 95% of peak, plus 0.3 s.
- **Counts before the new conditions** (Speed Carry verticals tracked through arrival, thrown after his top-speed time):
  - McMillan: 23 of 147.
  - Thrash: 6 of 98.

## Rule (scout, 2026-11-23; written before it ran; approved by Tyler 2026-11-23)

1. **Reps:** his `own_curve` reps in the Speed Carry vertical set (GO, POST, CORNER, WHEEL), not nullified, tracked through arrival, and:
   - (a) not a sack or scramble;
   - (b) a standing start: under 1 yd/s at the snap frame;
   - (c) at top speed by the throw: his speed at the throw frame is at least 95% of that rep's `vmax_route`.
2. **Median:** his median `vmax_route` over the step-1 reps, targeted or not.
3. **Pick:** the rep nearest that median. Among reps within 0.10 yd/s of the median, a targeted rep wins; the targeted rep nearest the median is chosen. Target never filters reps or sets the median. Catch, yards and EPA are never read.
4. **Ties:** earliest game_id, then play_id.
5. **Fallback, for both players at once:**
   - if either player has no rep after step 1, drop (b);
   - if there is still none, drop (c);
   - if there is still none, use (a) only.
   - If there is no targeted rep in the band, take the rep nearest the median.
6. **Same rule for both players.** The pick stands whichever player it favours. There is no re-pick: if Thrash's rep matches or beats McMillan's, Tyler either keeps it or drops the Sunday beat.
7. **Display:**
   - the throw marker on each speed curve, and the peak labelled;
   - the comparison line is the average WR `own_curve` rep of the same route type.
8. **Caption:** one clause giving the counts (N qualifying of 147 / 98) and naming any dropped condition. The shown peaks are late-throw reps, a different quantity from the all-vertical 0.43, and the caption does not set them side by side as if they were the same.
9. **Label:** post-lock, exploratory. The pick goes to `results/hero-routes.json`.

## What was done

## Outcome

## Where to look for more

- `notebooks/hero_routes.py`, `notebooks/fig_race_routes.py`, `notebooks/qeA_gates.py`
