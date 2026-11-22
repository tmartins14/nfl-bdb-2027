---
title: Round 2.5 — same-forty pairs test, McMillan as the running example
status: in-progress
started: 2026-11-22
completed: ongoing
repo: nfl-bdb-2027
area: notebooks, results, writeup/final
related_prs: [35]
related_docs: [docs/task-history/2026-11-22-r2-hero-routes.md, docs/task-history/2026-11-21-r2-visual-swap.md]
tags: [revision, analysis, visualization]
---

# Round 2.5 — same-forty pairs test, McMillan as the running example

## Summary

Tyler (2026-11-22): Legette shows the opposite of the claim. The writeup should demonstrate the claim itself: two receivers with the same forty, and the one with the higher tracked top speed runs faster on Sunday verticals.
- This item tests that directly on every same-forty pair.
- It makes McMillan (Figure 1's faster-clip player) the running example, replacing Legette.
- It drops the clock from the forty race.

## Context

- **Why the race can't finish together.** Tracked clips are timed differently from the official forty. Timed from the first frame at 1 yd/s, the tracked 40-yd time runs a median 0.16 s slower than the official time, and only 6 of 73 players are within 0.05 s (Combine data only, checked 2026-11-22). So the race shows speed by distance with no clock, labelled "same official forty".
- **Question:** among receivers with the same official forty, does the one with the faster tracked top speed reach higher Sunday vertical peaks?

## Rule 1: same-forty pairs test (approved by Tyler 2026-11-22, written before it ran)

1. **Pairs:** every two of the 79 players with the same combine_position and the same draft_year, whose official forties are within 0.02 s (`same_forty_pair.isEligiblePair`). That is 97 pairs. They are formed from Combine data only.
2. **Faster clip:** the player with the higher mean tracked top speed over usable attempts (`same_forty_pair.meanTop`). If the two are equal, the pair is dropped and counted.
3. **Outcome:** for each pair, whether the faster-clip player has the higher Sunday vertical peak. The peak is the player-level outcome of the pre-registered test (`ybar` in `speed-carry.json`, within position and season).
4. **Estimate:** the share of pairs where the faster clip wins, with a 95% interval from a player bootstrap. Players are resampled with replacement, and a pair is kept when both of its players are drawn. Seed and draws are `speed_carry_stage2.SEED` and `NBOOT`.
5. **Reading:** a share above 50% supports the claim. Report it whatever it shows. Also report the mean outcome difference within pairs.
6. **Label:** post-lock, exploratory.

## Rule 2: McMillan's review-log rep (approved by Tyler 2026-11-22, written before it ran)

This is the Legette rule (`docs/task-history/2026-11-21-r2-visual-swap.md`), applied to Jalen McMillan (nfl_id 57213) in his rookie season, 2024.
1. Take his 2024 scored vertical reps that were thrown to him and tracked through arrival.
2. Keep those behind pace in his worst part of the route that season.
3. Pick the rep with the most parts behind. Ties go to the bigger shortfall in that part, then the earliest game, then the earliest play.
4. If none qualify, drop "thrown to him".

The GIF opens with his Combine forty (the clip nearest his mean top speed). Figure 3's ring moves to him.

## What was done

### 2026-11-22 — Rules (orchestrator, Tyler approved)
Agreed in chat and recorded here before any script ran.

### 2026-11-22 — Pairs test (analyst; `notebooks/same_forty_pairs.py` → `results/same-forty-pairs.json`)
- 97 pairs and 64 players, with no ties dropped.
- **The faster clip won in 62 of 97: 64% [47%, 80%].** The interval includes 50%, so this is not settled on its own.
- Mean within-pair difference: +0.125 [−0.050, 0.287].
- WR 54 of 86 (63%), TE 8 of 11 (descriptive only).
- **Note:** `buildPool` uses route counts for the 10-route filter. That is the one game-side read in forming pairs, the same as Figure 1's pair.

### 2026-11-22 — McMillan rep (viz; `fig6_pick.py` generalised → `results/mcmillan-pick.json`)
- His worst phase is the finish. 5 of his 19 scored 2024 reps qualify.
- **The fallback fired:** no rep thrown to him was behind in the finish.
- **The pick:** week-8 go route, stem and finish behind, ball thrown elsewhere (complete).
- **GIF:** `f7_mcmillan_log.gif`, 100 frames, 15.9 s. Legette's outputs reproduce byte-identically.

### 2026-11-22 — Figures and writeup
- **Figure 1:** the race beat is drawn by distance, with no clock and no finish line. The footer says why.
- **Figure 5:** the pairs test (`fig_same_forty_pairs.py`), placed after Figure 4. It replaces Legette's race.
- **Figure 6:** McMillan's log replaces Legette's. Figure 3's ring marks McMillan "(Figures 1, 6)".
- 1,952 words; 8 figures plus tables.

## Outcome

**Done.**

### 2026-11-22 — Critic read
- Every number matches `results/`.
- **Wording fixed:**
  - Figure 5 no longer implies separate evidence, because the pairs reuse the same players.
  - Figure 6 states how McMillan was chosen: Figure 1's Combine-picked player, made the example after his Sunday results, with the rep picked by a rule written beforehand.
  - Figure 1 says "by a rule fixed before the pick" and names the standing-start condition.
- **Timing:** `ca89b7b` was committed before `fig6_pick.py` ran for McMillan. Nobody had viewed his review log before then.
- **Left as is:**
  - `mcmillan-pick.json` keeps the generated caption clause.
  - The "film-meter.json" source line still shows in small print.

### 2026-11-22 — Tyler: drop the pairs figure; Figure 5 becomes a forty vs clip scatter (design written before it ran)
- **Question:** at a given official forty, how much does tracked Combine top speed differ? This is the premise of the title, shown with Combine data only. No Sunday value is read or drawn, so no pick rule is needed.
- **Pool:** Figure 1's pool (`same_forty_pair.buildPool`), meaning the 79 players with an official forty and a usable clip.
- **Display:**
  - x = official forty, y = mean tracked top speed over usable attempts.
  - WR filled, TE open, as in Figure 3. One within-position fitted line each.
  - McMillan and Thrash are ringed and named (Figure 1).
- **Numbers (descriptive):**
  - per position, the correlation between forty and top speed, and the residual SD from the line;
  - over the 97 same-forty pairs, the median and the largest top-speed gap in yd/s.
- **The pairs test stays in `technical.md` §10b** and in `results/same-forty-pairs.json`. Its figure leaves the writeup, and the main text no longer cites the 62 of 97.

### 2026-11-22 — Forty vs clip built (`notebooks/forty_vs_clip.py` → `results/forty-vs-clip.json`; `fig_forty_vs_clip.py` → `f5_forty_vs_clip.png`)
- The forty explains most of top speed: r −0.83 (WR, 58), −0.88 (TE, 21). Residual SD 0.16 yd/s (WR), 0.15 (TE).
- Same-forty pairs: 97, median gap 0.15 yd/s, max 0.63.
- The 4.39 column alone runs from about 10.95 to 11.78 yd/s; Isaiah Bond is the top dot (Tyler asked who is farthest right in Figure 3: Bond, +2.5 SD).
- Writeup: Figure 5 swapped, caption says Combine data only and ties the leftover to Figure 4's 0.32. 1,956 words, still 8 of 9.
- Tests: `tests/test_forty_vs_clip.py`.

## Where to look for more

- `results/same-forty-pair.json`, `results/speed-carry.json`
