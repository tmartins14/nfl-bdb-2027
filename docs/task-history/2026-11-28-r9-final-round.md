---
title: Round 9 — Rule E on the record, a static hero, polish and the coaching packet
status: done
started: 2026-11-28
completed: 2026-11-28
repo: nfl-bdb-2027
area: writeup/final, notebooks, results/figures
related_prs: [47, 48]
related_docs: [docs/task-history/2026-11-25-r7-rule-e.md, docs/task-history/2026-11-23-r3-hero-late-reps.md, docs/strategy/2026-11-24-outcome-strategy.md]
tags: [revision, writeup, visualization]
---

# Round 9 — Rule E on the record, a static hero, polish and the coaching packet

## Summary

After the exhaustive search for a Combine → football-metric link came back with nothing, Tyler chose to stay with the speed story (2026-11-28) and approved four parts: bring Rule E (tests 15 and 16) onto the writeup; replace the three-beat hero GIF with a static two-panel figure (option b); finish the judge's polish list; and bring the coaching packet and notebook in line. He added one fix to the prototype: the review log must highlight one route, the one played next, not "one of these 3". No new analysis: every number was already in `results/`.

## Context

- Rule E (round 7) was merged into the strategy branch only, so master's writeup still said 14 tests and an adjusted p of 0.014.
- Tyler (round 7): the hero GIF's second and third beats are hard to follow before it loops.
- The round-8 design work (`claude/ccr-…` branch, `r8_design_power.py`) is outcome-blind simulation only; no Combine feature was joined to a game outcome, so the disclosed family stays at 16.
- Part 5, logged here for later: Tyler will pull the film of the Figure 6 rep himself, and wants to try the `brag` skill for a short video instead of a voice-over. Nothing to build yet.

## What was done

### 2026-11-28 — Part 1: Rule E on the record (orchestrator)
- §2: "one of 16 tests … (§4's four are added checks); adjusted across all 16, its p is 0.016" (`rule-e-outcomes.json` `bh_family_m16`).
- §4 gains one sentence: beyond the forty, the clip didn't go with deep targets or completion (68 and 63 receivers), and those checks only rule out large effects.
- Notebook: a Rule E entry under change 1 (§10b), the BH note at m = 14 and m = 16 (§3), and the §3b status list.

### 2026-11-28 — Part 2: static hero (viz; `notebooks/fig_hero_static.py` → `f1_same_forty_two_days.png`)
- Left: both Combine clips by yards run, zoomed on the top, dotted lines at each player's mean top speed over his attempts (gap 0.20 yd/s).
- Right: average Sunday vertical peaks with game-bootstrap intervals, 0.45 (0.12 to 0.69), and an arrow for the 0.13 the forty-held slope predicts.
- Same numbers as the GIF. The GIF (`fig_race_routes.py`) and the ghost move to the notebook; the ghost sentence leaves the Figure 1 caption and is kept in §3b.
- The new file has its own name, because `f1_hero.png` is the older Ferguson/Odunze hero still cited in the notebook.

### 2026-11-28 — Part 3: polish
- Figure footers no longer name JSON files (Figures 2, 3, 4, 5 and 6). Only the footer text changed; checked against the SVG diffs.
- §6 cut from about 105 to about 80 words. The removed clauses are kept in §3b.
- **Figure 6, one route:** the review log fades, and only the picked rep's three blocks (release on pace, stem behind, finish behind) are drawn on top with an outline and the label "This rep is played next: week 8, go route". The rep that plays next is that same rep.
- Figure 6's pacer steps: left as is. The pacer note already points at the step, and the part boxes under the chart name each part.
- The ghost's field reference no longer applies (the ghost left the writeup).
- Writeup: 1,965 words; 6 figures and 2 tables.

### 2026-11-28 — Part 4: coaching packet and notebook
- The packet follows McMillan, the writeup's running example, not Odunze and Ferguson.
  - Pages 1 and 2: his week-8 rep's card.
  - Page 5: his 2024 week-8 Monday page (new `film_card.prepBundlePlayer`, `--hero-key`).
  - Page 6: his 2024 review log.
- The page-5 copy names the week.
- The notebook's figure map and anchor notes are updated, and the notebook is rebuilt.

### 2026-11-28 — Critic, scout and judge reads, and fixes
- **Critic (weak until fixed):**
  - Figure 1 showed one clip each, a 0.25 gap, under a 0.20 mean-gap label, and no clip is known to be the official run. Now every usable attempt is drawn (two each): both of McMillan's sit above both of Thrash's at the top, and the caption says "over his two forty attempts (both shown)".
  - §4's bounds sentence now says the checks exclude only large positive links, and for completion not a large negative one.
  - Figure 6's footer drops "rule … beforehand".
- **Scout:**
  - The Sunday panel is retitled "0.45 yd/s apart; the clip gap predicts 0.13", with the +0.13 marker as heavy as the 0.45.
  - §4 is in football words: deep targets, completion rate, percentage points.
  - The week-8 rep is a fair example (TB down 12, 11:59 left in the fourth), though a coach may first ask whether it was a clear-out.
  - **Not done:** mph conversions, highlighting the packet's page-6 log, and a check-down subtitle on Figure 6.
- **Judge (finalist scale): 7.58, up from 7.53.**
  - Tables renumbered in reading order (the board is Table 1); the footnote says "Brenden Rice"; the abstract says the 0.42-vs-0.30 gap isn't settled; Figure 6's footer is reconciled with the caption.
  - **Not done:** ringing Thrash on F3, smoothing the pacer steps, and moving F7's "20 yd" label.
- **Writeup:** 1,992 words; 6 figures and 2 tables.

### 2026-11-28 — Round 9b: Tyler's comments on PR 49
- **Figure 1 (Tyler):** take the Combine forty out of the prototype and put it at the top as a race for each player, with a static image of Sunday speed beside it.
  - Tyler chose to race by distance, so both dots finish together. A race on the tracked clock would show a gap the official forties don't: 4.46 s against 4.74 s from the first frame at 1 yd/s.
  - Each player gets a straight 40-yd lane, with a running top-speed readout above both speed curves. The Sunday panel stays static on the right.
  - Script: `notebooks/fig_race_sunday.py` → `f1_race_sunday.gif`, 41 frames, 10.2 s.
  - The static two-panel figure stays in the notebook.
- **Figure 6 (Tyler):** each rep must read as one group, not three blocks.
  - The review log now draws each scored rep as one boxed group of three cells (release, stem, finish), stacked in play order (`writeup_figures.weekRepBins`, `drawWeekReps`).
  - Each week's rep count is asserted against the weekly strip.
  - The Combine-forty opening is dropped, so the GIF is 52 frames, 11.1 s.
  - The packet's review log and the notebook's log use the same layout.
- **Tables (Tyler):** McMillan is shown in italics in both.
  - Table 1: 46th of 94, −0.02 (−0.04 to −0.00) (`same-forty-board.json`).
  - Table 2: 40th of 79 by point estimate, +0.00 (−0.13 to +0.12), rank range 27–56, Combine −0.08 SD, 147 verticals (`leaderboard.json` `players_by_nfl_id`).
- **Critic:** holds. Figure 1's caption now says the clips are drawn yard by yard and not timed, that a clip may not be his official run, and that the clips shown differ by 0.25. The yards sentence names the rep's own peak.
- **Words:** cut to fit, with the removed text kept in notebook §3b. 1,998 words.

## Film for Tyler (part 5)

Figure 6's rep: 2024 week 8, ATL at TB, Q4 11:59, 1st and 15 at the TB 22, ATL leading 31–19. McMillan runs a go route; the ball goes short right to Bucky Irving for 6. (game 2024102706, play 3539)

## Outcome

Done. Parts 1–4 are ready for review. Part 5 (film and the brag video) is Tyler's.

## Where to look for more

- `notebooks/fig_hero_static.py`, `notebooks/fig7_legette_gif.py`, `notebooks/coaching_packet.py`, `writeup/final/technical.md` §1, §3b and §10b
