---
title: Phase E build — coaching packet, technical packet and Writeup
status: done
started: 2026-11-20
completed: 2026-11-20
repo: nfl-bdb-2027
area: writeup, notebooks, results
related_prs: [20, 23, 24]
related_docs: [writeup/mock/judge.md, writeup/plan.md, docs/task-history/2026-11-20-film-meter.md, docs/task-history/2026-11-20-speed-carry-stage2.md]
tags: [phase-e, writeup, presentation, film-queue, meter, exploratory, post-lock]
---

# Phase E build — coaching packet, technical packet and Writeup

## Summary

Phase E turns the locked Speed Carry result and the post-lock film meter into three deliverables: a coaching packet, a technical packet (mostly the public notebook) and the Kaggle Writeup. Tyler's goal (2026-11-20) is an output a club's technical and coaching staff can both use, with presentation as the top priority. The order is: a concept pass that Tyler picks from, then the judge's fixes, then production, then a fresh judge's read with scout and critic sign-offs. **Done:** all three deliverables are drafted with real figures. Q-E1 came back "a review aid, not a diagnosis", so every "describes the player" line is cut. The fresh judge's read is 7.05 (from 6.45). The scout and critic signed off after their edits were applied.

## Context

- The mock (PR 23) scored 6.45/10 in the judge's read (`writeup/mock/judge.md`). Tyler called it "technically rigorous but very underwhelming in presentation".
- The judge's weakest point is queue validity. The locked flags cover 99.6% of non-excused reps. Their 0.80 repeatability is measured against a fixed Combine curve per player, so any error in that curve repeats automatically, and the flying start in most forty clips is exactly that kind of error.

## Question (written before building)

**Q-E1. Are the meter's flags stable for the same player once his fixed Combine curve is taken out of the score?** WR + TE, the 79 players of #11, non-excused REG vertical reps. About 35 players will qualify (≥ 5 scored reps in each half). Post-lock and exploratory: labelled that way everywhere, and never used for a confirmatory claim.

## Pre-written rule for Q-E1 (2026-11-20, before any run; revised after the critic's review, still before any run)

Nothing below has been computed. Code goes in `notebooks/queue_validity.py` and writes `results/queue-validity.json`. Reps come from `film_meter.buildReps()`, with the same id-set hash check.

### Why the first draft was replaced (critic, 2026-11-20)
- **The first draft corrected the reference for a flying start.** That correction is close to a no-op. `trimForty` starts each clip at the last frame at or under 0.5 yd/s (`viability_combine.START_S`), and player clip-start speeds have a median of 0.60 yd/s (`results/film-meter.json` `B_Q1_clip_start`). So the virtual standing start would be about 0.1 yd, under the 0.5-yd grid.
- **Peer-relative scoring subtracts one median per position and phase.** A per-player error in his Combine curve therefore moves all his cells in both halves the same way, and it repeats automatically. That is the judge's objection, and the first draft didn't answer it.

### Three versions of the meter, same reps, phases and bins (±1.0 yd/s)
- **G, game-only (primary):** the phase's mean game speed minus the position × phase median of that quantity over all 1,349 non-excused reps. It doesn't use the Combine curve at all.
- **C, Combine-relative (what the cards show):** the existing meter (`film_meter.phaseGaps` → `peerScores`), unchanged.
- **C′, Combine-relative with matched starts:** as C, but both traces have distance 0 at their first frame at or above 1.0 yd/s (`viability_combine.RUN_S`, already locked). This treats both the same way, and absorbs pre-snap motion and the clip start. Report C′ alongside C, not as a gate.
- Every position × phase median is computed once, over all non-excused reps, before any cell is binned.

### Quantities
1. **The outcome, for each player:** the share of his release and finish cells that are behind.
   - Stem is left out: it exists only when he runs more than 10 yd before the throw, so it tracks QB timing.
   - A scored rep has a release or a finish cell (WHEEL reps have none and drop out).
   - Odd vs even weeks. Spearman-Brown reliability of the two half-shares, with a 95% player-bootstrap interval (2,000 draws, seed 20261118). Players need ≥ 5 scored reps in each half (`film_queue.MIN_REPS_PER_HALF`).
   - Computed for G, C and C′ on the same players.
2. **Reported, never gating:**
   - release-only and finish-only shares;
   - weeks 1–8 vs 9–18;
   - the same split for the player's target share and GO share, to show how stable role is;
   - **C − G:** the gap in reliability, which shows how much of the meter's repeatability comes from the Combine curve.
3. **What the queue filters:** the share of non-excused reps with any behind cell, under G and under C. Descriptive.
4. **Clip-start check:**
   - Spearman ρ of each player's C share against his mean clip-start speed, with a 95% bootstrap interval.
   - Population: all players with non-excused reps.
   - ρ and its full interval are always reported.

### Wording (fixed now)
The cards show C, so "describes the player" needs C to repeat, and needs that repeatability not to be the Combine curve alone, so G must too.
- **G and C both reach ≥ 0.3 with a lower bound > 0:** "For the same player, the meter's flags are stable from week to week (reliability X [lo, hi], n players)." Don't say where the stability comes from: role and QB timing are possible sources, and the role-stability rows are shown next to it.
- **C passes and G fails:** "The flags are stable, but much of that stability comes from his fixed Combine curve. Treat the meter as a review aid, not a description of the player."
- **Otherwise:** "The meter is a review aid, not a diagnosis."
- **In both non-passing cases,** every "describes the player" or "all season" sentence is cut from all three deliverables.
- **If the clip-start interval excludes 0:** add "The flags partly track how his Combine clip started (ρ X [lo, hi])", whichever wording above applies.
- **Note on power:** at about 35 players, an interval clearing 0 needs a reliability of about 0.5. Say that next to the result, whichever way it lands.

## What was done

### 2026-11-20 — Setup and concept pass
- **PR 23 (the mock) is merged** (2026-11-20 17:12 UTC).
- **Concept pass:** the ideator (run on Opus) and the viz agent (a real-data hero still, GIF and style tile) ran in parallel. The results are in `writeup/concept/`.

### 2026-11-20 — Q-E1 run (`notebooks/queue_validity.py` → `results/queue-validity.json`)
- Implemented as written. **n 35, odd vs even weeks:**
  - G (room-only): 0.60 [0.02, 0.81];
  - C (the card's meter): 0.62 [−0.06, 0.82];
  - C′ (matched starts): 0.63 [−0.19, 0.83];
  - C − G: +0.02 [−0.19, 0.17].
- **Coded wording: "The meter is a review aid, not a diagnosis."**
- Clip-start ρ for the C share is 0.09 [−0.15, 0.32], n 76.

### 2026-11-20 — Writeup numbers (`notebooks/writeup_numbers.py`)
- **Runway margin:** the time test reproduces 7,803.
- **The pacer:** `pacerTrace`. The yards-at-arrival figure is sensitive to how the first 2 yd are handled, so it is never printed.
- **Hero pick:** rep `2024092902-621-57130`. Pattern: on pace / on pace / behind.
- **BH family** (`notebooks/bh_family.py`): #11 adjusted p 0.011 at m = 11, 0.012 at m = 12.

### 2026-11-20 — Production
- **Style:** `src/bowl/style.py`.
- **Figures:**
  - F3, F4 and F7: `notebooks/writeup_figures.py`;
  - F2 and F6: `notebooks/figs_evidence.py`;
  - F1 (GIF, still, filmstrip), F5 and the gallery: `notebooks/film_card.py`.
- **Coaching PDF:** `notebooks/coaching_packet.py` → `results/coaching-packet.pdf`, using coach versions of the figures (`COACH_FIGS=1`).
- **Public notebook:** `notebooks/build_public_notebook.py` → `writeup/final/the-pacer-technical.ipynb`.
- The viz agent for F1 and F5 hit the usage limit, so the orchestrator built `film_card.py` itself.

### 2026-11-20 — Reviews
- **Judge (ideator, Opus):** 7.05, recorded in `writeup/final/judge.md`.
- **Scout:** signed off with changes, all applied.
- **Critic:** "not yet", with wording fixes (the "ball waits" framing, denominators, deployment scope, overclaims), all applied.
- Both re-checked the applied edits.

## Key decisions

**Tyler, 2026-11-20, from `writeup/concept/concept.md`:**
- Direction **B, "film-room clipboard"**.
- The reference runner is **"the pacer"**. The judged line is **pace**: his forty minus the typical loss for his position in each phase, drawn with a ±1 yd/s ribbon.
- The coaching packet is a **PDF**, rendered by the notebook.
- **The Q-E1 rule above is approved as written.**
- The hero rep is picked by the ideator's rule:
  1. take the rookie WR with the most non-excused vertical reps;
  2. find the most common league-wide GO meter pattern with at least one cell not on pace;
  3. take his GO rep with that pattern that sits closest to the pattern's median peer scores;
  4. break ties by the earliest week.
  The notebook shows the next five reps the rule would pick.

## Outcome

**Shipped in this PR:**
- `writeup/final/writeup.md` (1,929 words, 7 figures and 1 table);
- `results/coaching-packet.pdf` (9 pages);
- `writeup/final/the-pacer-technical.ipynb`;
- every figure in `results/figures/`.

**Open, for Tyler:**
- **The judge's top two gains.** Both are post-lock and exploratory, and each needs a rule written first:
  - a football consequence for the outcome (targets, catches, air yards on reps where the runway was there);
  - justifying the Combine part of the card (C vs G disagreement; a phase-scaled band).
- **Kaggle upload:** attach `results/` as a dataset; upload the GIF and PNGs as writeup images. Tyler submits.

## Where to look for more

- `writeup/mock/judge.md`
- `writeup/concept/`
- `writeup/final/` (writeup, technical packet, coaching copy, judge's read)
- `results/queue-validity.json`, `results/writeup-numbers.json`, `results/bh-family.json`, `results/coaching-packet.pdf`
- `notebooks/film_meter.py`, `notebooks/film_queue.py`
