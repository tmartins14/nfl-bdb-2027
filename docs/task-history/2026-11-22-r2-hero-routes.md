---
title: Round 2.4 — Figure 1: the forty race, then each player's sample go route
status: done
started: 2026-11-22
completed: 2026-11-22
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

### 2026-11-22 — First build: single routes (viz)
- **The picks:**
  - McMillan: his longest go catch, 33 yd, 2025 week 17.
  - Thrash: no catch on any vertical in the set, so fallback 2 fired. His go route nearest his median peak was used, and the ball came out at about 8 yd.
- **Problems:**
  - The picks were asymmetric: a best catch against a typical rep.
  - Thrash's rep ended before top speed.
  - One rep each was too noisy: peaks of 7.6 and 7.4 against an average of about 7.5.

### 2026-11-22 — Second build: average go curves (Tyler's pick)
- The curves overlap through 20 yd. The gap after that is mostly route length.
- Averaging curves smooths away the peaks, because peaks fall at different yards.
- The figure came out 700 × 1140. Not used.

### 2026-11-22 — Final: race, then peak dots (Tyler's pick)
- **Dots:** one per vertical route in the Speed Carry outcome set, at `vmax_route` (raw peak from snap to arrival). These are the values whose within-position-and-season z scores give the pair's 0.43.
  - McMillan: 147 routes, mean 7.89 yd/s (7.77 to 8.01).
  - Thrash: 98 routes, mean 7.45 (7.24 to 7.74).
  - WR average: 7.86 over 13,456 routes.
  - Game bootstrap: Figure 1's seed and draws.
- **Files:**
  - `notebooks/hero_routes.py` (`peakDots`) → `results/hero-routes.json`. The route picks and curves are kept but marked not used.
  - `notebooks/fig_race_routes.py` → `results/figures/f1_race_routes.gif` (700 × 800, 38 frames, 14.9 s). Figure 1's old `f6_same_forty` output is unchanged.
- **Writeup:** the Figure 1 caption adds the dots. 1,975 words, still 8 of 9.

### 2026-11-22 — Tyler: not the dots; a typical route each, side by side
**Typical-route rule** (approved by Tyler on 2026-11-22, written before it ran). It replaces the longest-catch rule.
1. **Reps:** the player's GO routes in the Speed Carry outcome set (the #11 vertical reps). Each is not nullified, the ball came out at or after his own top-speed time (his mean Combine forty reaching top speed, + 0.3 s, as in `anchor_v2.runwayS`), and tracking runs through arrival. Caught or not does not matter.
2. **Pick:** the rep whose peak speed (`vmax_route`) is closest to the player's own median vertical peak (all his verticals in the set). Ties go to the earliest game_id, then play_id.
3. **Same rule for both players.**
4. **Fallback:** if a player has no qualifying rep, drop the throw-timing condition.
5. **Display:** the tracked path, then speed by yards run against the average WR go route. Beat 2 replaces the peak dots.

### 2026-11-22 — Amendment (Tyler, written before the re-run)
- **Why:** under the rule above, only 3 of Thrash's 52 go routes qualified. His pick peaked at 6.6 yd/s against a median of 7.4, while McMillan's sat at his median of 7.9. That overstated the gap: 1.3 yd/s shown, against a mean gap of about 0.45.
- **Change:** step 1 now takes all his vertical routes (GO, POST, CORNER, WHEEL), not only GO. Everything else is unchanged: ball out at or after his top-speed time, tracking through arrival, peak nearest his median, the same ties and fallback, and the same rule for both players.
- **Display:** the route type is labelled. The comparison line is the average WR route of the same type.

### 2026-11-22 — Second amendment (Tyler, written before the re-run)
- **Why:** under the all-vertical rule, only 6 of Thrash's 98 verticals qualified. His pick was a post peaking at 8.14 yd/s, 0.73 above his median and above McMillan's 7.88. No rep under the late-throw filter sits near his median.
- **Change:** drop the late-throw condition for both players. The rule is now: all his verticals in the set with tracking through arrival, peak nearest his median, ties to the earliest game then play. No fallback is needed.
- **Display:** a route that ends early because the ball came out before he could reach top speed is labelled as such.

### 2026-11-22 — Third amendment (Tyler, written before the re-run)
- **Why:** under the second amendment, both picks sat at the player's median (7.94 and 7.42), but both were posts run in motion at the snap. Thrash was at about 7 yd/s at the snap, so neither route looked like a forty from a stance.
- **Change:** add a standing-start condition for both players: speed under 1 yd/s at the snap frame. The rest of the second amendment is unchanged: all verticals, tracking through arrival, peak nearest his median, the same ties, the same rule for both.
- **Fallback:** if a player has no standing-start rep, drop the condition for that player and say so.

### 2026-11-22 — Final: typical routes, standing start (third amendment, `eb028dc`)
- **The picks:**
  - McMillan: a go route, 2025 week 16 vs CAR. Peak 7.96 against his median of 7.94. Snap speed 0.32 yd/s.
  - Thrash: a post route, 2025 week 10 vs NYJ. Peak 7.40 against his median of 7.41. Snap speed 0.12 yd/s.
  - Both were thrown elsewhere, with the ball out before he could reach top speed. No fallback fired.
- **Figure:** `f1_race_routes.gif` (700 × 840, 41 frames, 14.3 s). Each column is the route path, then his speed against the average WR route of the same type.
- **Writeup:** the Figure 1 caption names the typical routes and keeps the 0.43 for all verticals.
- **Superseded:** the longest-catch picks, the peak dots, the average curves and the earlier typical-route picks are kept in `hero-routes.json`, marked superseded or not used.

## Outcome

**Done.** Figure 1 is the forty race, then one typical route each.

## Where to look for more

- `notebooks/hero_routes.py`, `notebooks/fig_race_routes.py`
- `results/hero-routes.json`
