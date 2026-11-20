---
title: Phase E build — coaching packet, technical packet and Writeup
status: in-progress
started: 2026-11-20
completed: ongoing
repo: nfl-bdb-2027
area: writeup, notebooks, results
related_prs: [20, 23]
related_docs: [writeup/mock/judge.md, writeup/plan.md, docs/task-history/2026-11-20-film-meter.md, docs/task-history/2026-11-20-speed-carry-stage2.md]
tags: [phase-e, writeup, presentation, film-queue, meter, exploratory, post-lock]
---

# Phase E build — coaching packet, technical packet and Writeup

## Summary

Phase E turns the locked Speed Carry result and the post-lock film meter into three deliverables: a coaching packet, a technical packet (mostly the public notebook) and the Kaggle Writeup. Tyler's goal (2026-11-20) is an output a club's technical and coaching staff can both use, with presentation as the top priority. The order is: a concept pass that Tyler picks from, then the judge's fixes, then production, then a fresh judge's read with scout and critic sign-offs. **In progress:** the concept pass is done and the queue-validity rule below is written. Nothing in this doc has been run yet.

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

In progress. **Next step:** Tyler picks a concept and approves the rule above. Then run Q-E1, fix the judge's points and produce the three deliverables.

## Where to look for more

- `writeup/mock/judge.md`
- `writeup/concept/`
- `notebooks/film_meter.py`, `notebooks/film_queue.py`
