---
title: Round 9 — Rule E on the record, a static hero, polish and the coaching packet
status: in-progress
started: 2026-11-28
completed: ongoing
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

## Film for Tyler (part 5)

Figure 6's rep: 2024 week 8, ATL at TB, Q4 11:59, 1st and 15 at the TB 22, ATL leading 31–19. McMillan runs a go route; the ball goes short right to Bucky Irving for 6. (game 2024102706, play 3539)

## Outcome

In progress: critic, scout and judge reads next, then the PR.

## Where to look for more

- `notebooks/fig_hero_static.py`, `notebooks/fig7_legette_gif.py`, `notebooks/coaching_packet.py`, `writeup/final/technical.md` §1, §3b and §10b
