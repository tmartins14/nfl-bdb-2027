---
title: Round 3, Fix 3 — the clip's edge in yards
status: done
started: 2026-11-23
completed: 2026-11-23
repo: nfl-bdb-2027
area: notebooks, results, writeup/final
related_prs: []
related_docs: [docs/task-history/2026-11-22-r2-same-forty-pairs.md]
tags: [revision, analysis]
---

# Round 3, Fix 3 — the clip's edge in yards

## Summary

Figure 5 shows that same-forty pairs differ in tracked top speed by a median of 0.15 yd/s, and by up to 0.63. A judge will ask whether that matters on Sunday. This fix converts the gap into yards on deep balls where the ball waited. It is a description, not a new outcome test, and it is labelled post-lock and exploratory.

## Rule (approved by Tyler 2026-11-23, written before it ran)

1. **Reps:** the `own_curve` late-throw set (`notebooks/qeA_gates.py`, 1,721 reps), keeping those tracked through the ball's arrival.
2. **Time at speed, T:** for each rep, the seconds from the first frame at which his speed reaches 95% of that rep's peak (`vmax_route`) to the ball's arrival frame. Report the median and IQR over reps. As a check, also report the median of player medians.
3. **Combine-gap yards:** gap × T, at the median, Q1 and Q3 of T, for three gaps:
   - 0.15 yd/s, the median same-forty gap (`results/forty-vs-clip.json`);
   - 0.63 yd/s, the largest same-forty gap (the same file);
   - McMillan–Thrash's mean top-speed gap (`results/same-forty-pair.json`).
4. **Sunday version:**
   - b = the OLS slope of his mean raw-centred Sunday vertical peak (yd/s, centred within season and position, as `speed_carry_stage2.zRoutes` `raw_c`) on his mean tracked Combine top speed (yd/s), with position and class fixed effects. These are the 79 players of the primary set.
   - The 95% interval comes from a player bootstrap, using `speed_carry_stage2.SEED` and `NBOOT`.
   - Report the expected Sunday peak difference = b × gap, and its yards = b × gap × T, for the same three gaps.
   - The lock said "no OLS slope claim", so this slope is post-lock and descriptive.
5. **Reading:**
   - This measures distance, not separation, because defenders are untracked.
   - If the yards come out under 1, the writeup says so plainly and frames the clip as a tiebreaker between same-forty receivers.
6. **Output:** `results/clip-edge-yards.json`, from `notebooks/clip_edge_yards.py`.

## Amendment (approved by Tyler 2026-11-23, written before the re-run)

- **Why:** the critic noted that step 4's slope b doesn't hold the forty fixed, while the claim is about two receivers with the same forty.
- **Change:** refit b with the official forty (s) as a covariate, alongside the position and class fixed effects. Same players, bootstrap, seed and draws. Recompute the Sunday yards with it. The writeup uses the amended b.
- **Unchanged:** the Combine-gap yards (steps 1–3). The unamended b stays in the JSON, marked superseded.

## What was done

### 2026-11-23 — First run (analyst; `notebooks/clip_edge_yards.py` → `results/clip-edge-yards.json`, `1bfb6d4`)
- Of the 1,721 late-throw reps, 1,091 have a ball-arrival event, from 76 players. The 630 without one are dropped under "tracked through arrival".
- **T:** median 2.6 s (IQR 2.0 to 3.6).
- **Combine-gap yards:** 0.40 (median gap), 1.63 (max gap), 0.52 (McMillan–Thrash).
- **The first b,** without the forty: 0.43 (0.24 to 0.63).

### 2026-11-23 — Critic, amendment, re-run
- **Critic:** b doesn't hold the forty fixed, but the claim is about same-forty pairs. Tyler approved the amendment (`ccdf8e4`) before the re-run.
- **Amended b:** 0.63 (0.21 to 1.07).
- **Sunday yards at median T:** 0.25 (0.08 to 0.43), 1.02 (0.34 to 1.74) and 0.33 (0.11 to 0.56). The intervals cover slope uncertainty only.
- **Wording fixes from the critic:**
  - T is "from first reaching 95% of his peak to arrival".
  - The IQR is called the "middle half".
  - The abstract says "ground, not separation".
- **Critic: agree.** The RULE string now records the amendment.

### 2026-11-23 — Writeup
- **§3:** "In Yards, the Edge Is Small" adds 3 sentences.
- **Abstract:** one clause on the quarter-yard, framed as a tiebreaker.
- +99 words.
- **Notebook:** a paragraph on the result, plus the run order.

## Outcome

**Done.** The yards come out well under one, so the writeup states it plainly and frames the clip as a tiebreaker.

## Where to look for more

- `notebooks/qeA_gates.py`, `notebooks/speed_carry_stage2.py`
