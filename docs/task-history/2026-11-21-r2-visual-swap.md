---
title: Round 2.3 — visual swap: same-forty race as hero, Figure 6 as a GIF
status: done
started: 2026-11-21
completed: 2026-11-21
repo: nfl-bdb-2027
area: results/figures, writeup/final
related_prs: [33, 34]
related_docs: [docs/task-history/2026-11-21-rev-f-anchor.md, docs/task-history/2026-11-21-rev-e-figures.md]
tags: [revision, visualization]
---

# Round 2.3 — visual swap: same-forty race as hero, Figure 6 as a GIF

## Summary

The judge's top change after the revision round: the hero should match the title. So the same-forty race becomes Figure 1, and Figure 6 becomes a GIF in which the review log highlights one rep and that rep then plays with its pacer (Tyler's idea, 2026-11-21). Ferguson's pacer clip leaves the writeup. **Done:** 1,963 words, 6 figures and 2 tables (8 of 9). Legette also gets a same-forty race (Figure 5) and his forty opens Figure 6 (Tyler, 2026-11-22).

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

## Legette's same-forty partner rule (approved by Tyler 2026-11-22, written before it ran)

Figure 1's pair rule (`notebooks/same_forty_pair.py`), with Legette fixed. It uses Combine data only and reads no game-side value to pick.
1. **Partners:** 2024 WRs in the 79 whose official forty is within 0.02 s of his 4.39.
2. **Clean pairs only:** every usable attempt of both players has status ok, and Legette's slowest clip top speed is above the partner's fastest.
3. **Pick:** the clean pair with the largest gap in mean top speed. Ties go to the smaller forty gap (in hundredths), then the lower partner nfl_id.
4. **Fallback:** if no pair is clean, drop the clean condition and re-apply step 3.
5. **Clip per player:** the usable attempt nearest his mean top speed, as in Figure 1.
6. **Sunday strip:** shown as it comes out, even if the partner peaks higher. The caption says Legette was picked after his results were seen.

Placement (Tyler): a new figure in §4, next to the gut check. Figure 5 also opens with Legette's own Combine forty clip, chosen by the same nearest-mean rule.

## What was done

### 2026-11-21 — Rule (orchestrator, Tyler approved)
The player and the rule were agreed in chat and recorded here before the pick script ran.

### 2026-11-21 — Pick (`notebooks/fig6_pick.py` → `results/fig6-pick.json`)
- The worst phase is the finish.
- None of his 16 scored 2024 reps was thrown to him, so the fallback fired as written.
- The pick is game 2024120803, play 1333, week 14: a go route, on pace off the line, behind in the stem and the finish, the ball thrown elsewhere (incomplete). Three reps qualified.
- Week 14 has two scored reps with identical calls, so the log outlines the week ("one of these 2").
- Tests: `tests/test_fig6_pick.py`.

### 2026-11-21 — Figures (viz)
- **Figure 5:** `notebooks/fig7_legette_gif.py` → `results/figures/f7_legette_log.gif` (700 × 536, 69 frames, 121 KB). The log runs for 3 s, then the rep plays with the pacer and holds.
- **`film_card.py`:** `prepBundleV2` and `heroFrameV2` gained optional arguments. The f1 output is byte-identical.
- **`writeup_figures.py`:** `figF7`'s week drawing is split out as `drawWeekBlocks`. F3's ring now marks Legette ("Figure 5") from `fig6-pick.json`.
- **Fixes after review:** the footnote and legend no longer overlap; the throw labels read "ball thrown (elsewhere)".

### 2026-11-21 — Writeup and packet (orchestrator, scout read)
- **Moves:** the race is Figure 1, under the opener. The review log is Figure 5. The technical packet's figure map, §10b and the run order are updated, and the notebook is rebuilt.
- **Scout:** the rep is a fair film question only if the caption names the innocent reasons for slowing, because he slows before the throw. The caption now asks "what told him to slow (his job on the play, the coverage, the quarterback's eyes)?" Figure 1 now says "averaged over all their attempts" and "0.43 of a position group's spread".
- **Left open:**
  - Thrash's clip time (5.03 s against an official 4.46 s) has no confirmed cause, so no clause was added.
  - The source line "results/film-meter.json" shows the word "meter" in small print, as the old F7 did.

### 2026-11-22 — Legette's forty and same-forty race (Tyler's follow-up)
- **Pair** (`notebooks/legette_pair.py` → `results/legette-pair.json`, `legette-clips.json`). The analyst ran the rule committed at `d2ddd75`; the fallback was not needed.
  - The partner is Ladd McConkey, with a mean top-speed gap of 0.47 yd/s.
  - The other candidates: Pearsall (0.32, clean), Wilson (0.27, clean), Cowing (not clean).
  - Sunday difference: +0.10 [−0.09, +0.29], not settled. Legette −0.11, McConkey −0.21; both are below the group average.
  - Tracked 40-yd clip times are 4.97 s and 4.52 s, against an official 4.39 s for both.
- **Race GIF:** `fig_same_forty.py --pair legette` → `f8_legette_same_forty.gif` (700 × 820, 50 frames). Figure 1's output is unchanged.
- **Figure 6** now opens with his Combine forty: the clip nearest his mean top speed, official 4.39 s, tracked top 11.4 yd/s. 120 frames, 17.9 s.
- **Writeup:** Figure 5 sits in §4 after Table 1. The review log is now Figure 6, and F3's ring reads "(Figures 5, 6)".
- **Scout:**
  - The numbers match.
  - "That shortfall is his low Speed Carry" overreached, because McConkey is also below prediction (−0.21). It now reads "below what his Combine speed predicts: his low Speed Carry".
  - The caption now explains the slower tracked forty: his clip builds speed later.
  - Figures 5 and 6 read as one story; don't add a third Legette item.

## Outcome

**Done.** The coaching packet still uses Ferguson's clip and Odunze's log, which is fine for a separate deliverable.

## Where to look for more

- `notebooks/fig6_pick.py`, `notebooks/fig7_legette_gif.py`
- `results/fig6-pick.json`
