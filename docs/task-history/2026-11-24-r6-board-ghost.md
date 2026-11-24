---
title: Round 6 — board uncertainty and a ghost on a targeted rep
status: done
started: 2026-11-24
completed: 2026-11-24
repo: nfl-bdb-2027
area: notebooks, results, writeup/final
related_prs: [45]
related_docs: [docs/task-history/2026-11-24-r5-ghost-board.md]
tags: [revision, analysis, visualization]
---

# Round 6 — board uncertainty and a ghost on a targeted rep

## Summary

These are the round-5 judge read's top two changes, against the 2024–26 finalists. Tyler approved both rules on 2026-11-24, before anything ran. Both are post-lock and exploratory.
1. Give the same-forty board (Table 2) uncertainty, and test its rival explanation.
2. Move the ghost receiver to a rep thrown to McMillan, and animate the gap.

## Rule C — board uncertainty and the official-clip check (approved by Tyler 2026-11-24, written before it ran)

Combine data only. No Sunday value is read.

1. **Pool:** unchanged, the 94 WRs (and 34 TEs) in `same-forty-board.json`.
2. **Per-player range:** for players with 2 usable attempts (82 WRs), compute each attempt's own residual (attempt top speed minus the position line). The range is the lower to the higher. Players with 1 attempt get no range and are marked.
3. **Board reliability:** the between-attempt reliability of the residual among the 2-attempt players (single-attempt ICC, stepped up to the mean of 2 by Spearman-Brown). This uses the same method as test 11's feature reliability. An interval comes from a player bootstrap (`speed_carry_stage2.SEED`, `NBOOT`).
4. **Official-clip check:** the data doesn't record which attempt set the official forty.
   - **Proxy:** the usable attempt with the fastest tracked time to 40 yd (`same_forty_pair.timeToForty`).
   - **Fallback:** if that clip ends short of 40 yd, use the other attempt. If both end short, use the attempt with the higher top speed.
   - Recompute every residual from that one attempt and refit the position line.
   - **Report:** the Spearman rank correlation between the mean-based and proxy-based boards; how many of the top 5 and bottom 5 stay in the top 10 and bottom 10; and Thrash's and Bond's ranks under both.
5. **Reading, set in advance:**
   - If the rank correlation is ≥ 0.8 and at least 4 of each 5 stay, the writeup says the board holds on the official-time clip.
   - Otherwise, the writeup says the board depends on which clip is used, and shows the range column.
6. **Writeup:** Table 2 gains a range column, e.g. "+0.51 (+0.45 to +0.57)". One clause gives the reliability, and one the official-clip check.
7. **Output:** `notebooks/same_forty_board.py` (extended) → `results/same-forty-board.json` (new keys).

## Rule D — ghost on a targeted rep (approved by Tyler 2026-11-24, written before it ran)

1. **Reps:** McMillan's `own_curve` late-throw verticals (2024–25) in the Speed Carry set that meet all of these:
   - not nullified;
   - tracked through the ball's arrival;
   - not a sack or scramble;
   - **targeted (target = 1);**
   - his speed at the throw frame is at least 95% of that rep's `vmax_route`.
2. **Pick:** the rep whose `vmax_route` is nearest his median over the step-1 reps. Ties go to the earliest game_id, then play_id. Catch, yards and EPA are never read.
3. **Fallback,** in order:
   - drop the 95%-at-throw condition;
   - then drop the late-throw (`own_curve`) condition, keeping "targeted" and "tracked through arrival".
   - The fallback used is stated in the caption.
4. **Ghost:** the same construction as round 5. It matches his speed until he first reaches 95% of the rep's peak, then runs slower by d = `clip-edge-yards.json` `sunday_yards.mcmillan_thrash.sunday_peak_diff_ydps`, through to arrival. The gap at arrival is recorded.
5. **Display:**
   - Animate the gap opening, from his 95% frame to arrival, in the zoom view.
   - Drop the full-length panel.
   - Mark the slope's expected 0.13 yd/s on the Sunday dot frame, beside the observed 0.45.
   - Keep the source line short.
6. **Writeup:** Figure 1's caption replaces "a go route where the pass went elsewhere" with the new rep, which was thrown to him. That rep must be a different play from Figure 6's.
7. **Output:** `hero-routes.json` `ghost_targeted`. The round-5 ghost is kept and marked superseded.

## Word budget

There are 32 words of headroom. To make room, tighten Figure 1's caption and §4, aiming for about −60 words.

## What was done

### 2026-11-24 — Rule C (analyst; `same_forty_board.py` → `same-forty-board.json` `rule_c`)
- **WR reliability:** single-clip ICC 0.70 (0.54 to 0.81). Stepped up to two clips, 0.82 (0.70 to 0.90).
- **Official-clip stand-in board:** rank correlation 0.914. 4 of 5 at each end are retained. The verdict is "holds".
  - Bond stays 1st. Thrash moves from 90th to 87th.
  - Choices: 79 players used the fastest clip, 3 the other clip, and 12 had one clip.
- **TE:** rank correlation 0.84, holds.
- **Flagged, not deviations:**
  - When only one clip reaches 40 yd, the "other attempt" fallback is used.
  - Attempt residuals use the existing mean-based line.
  - Rice's range is wide (+0.10 to +0.42).

### 2026-11-24 — Rule D (viz; `hero_routes.py --targeted` → `hero-routes.json` `ghost_targeted`)
- **Counts:** 97 verticals with an arrival; 23 late-throw, of which 2 were targeted and at 95% when thrown. No fallback fired.
- **Pick:** both reps sat equally far from the median (8.55), so the tie went to the earlier game: 2024 week 16 vs DAL, a post, vmax 9.45, thrown at 97% of peak. It is a different play from Figure 6's.
- **Ghost:** d = 0.126 yd/s, T = 2.6 s, gap at arrival 0.33 yd.
- **Figure:** the gap is animated as it opens. The full-length panel is dropped. The Sunday frame marks the 0.13 his clip predicts. The GIF is 50 frames, 19.1 s and 0.17 MB.

### 2026-11-24 — Writeup
- Table 2 gains ranges and one sentence on reliability and the official-clip check.
- §4 is tightened by about 50 words.
- Figure 1's caption is rewritten for the targeted post.

### 2026-11-24 — Critic and scout reads
- **Critic: holds, once the wording is fixed.** Applied:
  - "his two-clip average repeats at 0.82";
  - "rebuilt from his faster clip alone" (it was not the official clip);
  - Rice and Higgins are marked † for leaving the top or bottom 10 on one clip;
  - Figure 1 gives 0.13 (0.04 to 0.21) as "against", not "more than";
  - the ghost gap carries its interval (0.11 to 0.56, `clip-edge-yards.json` `mcmillan_thrash` at the same T = 2.6 s).
- **Scout: yes-with-change.** Applied:
  - the Rice note in the Table 2 caption (5th to 26th);
  - §4 notes that speed's pre-snap effect (a corner's cushion) is unmeasured;
  - "settled … isn't settled" is reworded.
- **Not changed:** the figure's "expected from his clip: 0.13" label, which is already accurate.
- **Word count:** trimmed the Gut Check to stay under 2,000.

## Outcome

**Done.** The final word count and figure/table count are in the PR.

## Where to look for more

- `results/same-forty-board.json`, `results/hero-routes.json`, `notebooks/same_forty_pair.py`
