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

## Rule for Q-E2: does vertical-route speed go with production? (2026-11-20; v2 after critic + scout; approved by Tyler 2026-11-20 to run Step 1 gates; stopped at the gates, see What was done)

The judge's top-ranked gain (`writeup/final/judge.md`): the #11 outcome is a movement trait, and nothing yet links it to a football result. Post-lock and exploratory. It sits **outside** the BH family (m stays 11) and is disclosed as an added look. **Nothing below has been computed, and no production number has been joined to a speed number.**

### Question
**Q-E2.** Do the receivers who reach higher peak speeds on vertical routes also gain more per vertical route, once role, talent and team passing are allowed for?
- **Population:** WR + TE, the 79 players of #11.
- **Why it matters:** it tests whether the trait the forty predicts goes with production, the link Writeup §2 leans on.

### What has already touched these data (disclosure)
- **VSP** (Phase C): Combine forty top speed vs separation on the same vertical routes. Null.
- **Target rate:** its week-to-week reliability was profiled, game-only (`results/viability-game.json`). It was never joined to speed.
- **Receiving yards** have not been used in any earlier test.
- **Choosing the outcome.** Yards per route was chosen over target rate, catch rate and air yards before any join, though target-rate reliability was already known.

### The coupling problem, and the fix (critic and scout, independently)
- **The problem.** The #11 peak window runs from the snap to the pass's arrival (`notebooks/speed_carry_stage2.py`). A deep target lengthens the window, which raises his peak, and the same play produces the yards. A quick throw elsewhere cuts the window and scores 0. Role adds to this: the first read runs full speed and the decoy throttles down. Left alone, this coupling could make the link appear with no real relationship.
- **Fix 1, cross-fitting (primary):** speed from odd weeks against yards from even weeks, and the reverse, averaged. No play contributes to both sides.
- **Fix 2, a sensitivity:** the speed side taken only from his **untargeted** vertical routes. Their window doesn't depend on his own target.

### Outcome
**Yards per vertical route run (vYPRR):** total `rec_yards` ÷ total vertical routes, over the #11 route set (GO, POST, CORNER, WHEEL; nullified plays excluded as in #11).
- Incompletions, interceptions, sacks and untargeted routes count 0. Negative yards stay.
- Defensive pass interference counts as 0 yards, and its count is reported.
- Players are weighted equally.
- **Dropped:** the runway-only secondary. Throw timing happens after the snap and is partly caused by speed (a collider), and the set drops plays with no throw.

### Step 1: gates before any join (game-only)
- **Reliability:** the half-week reliability of vYPRR, and of each decomposition outcome (vertical target rate, yards per vertical target). Odd vs even, Spearman-Brown, at least 0.3 (rule 6). An outcome below 0.3 is not run, and is reported as "too noisy to test".
- **Outcome-blind power simulation** (design-statistician):
  - inputs: the real #11 values, simulated outcomes at the measured reliability, and the **cross-fitted, fully adjusted** estimator;
  - reported: the interval width and P(lower > 0) at latent r 0 / 0.15 / 0.3 / 0.45.
  - **If P(lower > 0 | r = 0.3) < 0.5, Tyler decides** whether to run it. The critic expects this to trigger, because cross-fitting halves reliability.

### Estimate
- **Primary, E2a (game-only, cross-fitted):** the partial r of his odd-week #11 outcome with his even-week vYPRR, and the reverse, averaged.
  - **Covariates:**
    - position FE and class FE;
    - log pick with an undrafted flag;
    - the NGS athleticism score (missing values are flagged and their count reported);
    - his shares of GO / POST / CORNER / WHEEL;
    - route-weighted team-season pass yards per dropback, excluding his own.
  - **Inference:** player bootstrap, 2,000 draws, seed 20261118, 95% interval.
- **Reported, E2b (Combine → production):** the same model with his Combine forty top speed in place of game speed (no cross-fit needed). It can't headline.
- **Sensitivities, reported:**
  - WR only (n 58), the version a coach would trust;
  - speed side from untargeted routes only (fix 2);
  - the plain same-route, unadjusted version. If the link shows there but disappears under cross-fitting, it was the window mechanism, not production.
- **Decomposition, reported:** E2a with vertical target rate, and with yards per vertical target, as the outcome, if each passes its gate. Target rate is the most player-owned part. Yards per target is mostly QB and coverage.

### Wording (fixed now; uses the lower bound of r, as #11 does)
| Row | Condition | Wording |
|---|---|---|
| P1 | lower95 > 0 | "In an added, exploratory look, receivers with higher vertical peaks also gain more per vertical route (r L to U), after pick, athleticism, route mix and team passing. It's descriptive: it doesn't separate speed from talent, role, targets or who is the first read." |
| P2 | interval covers 0, upper95 ≥ 0.3 | "Not resolved at 79 players: we can't tell whether vertical peak speed goes with yards per route." |
| P3 | interval covers 0, upper95 < 0.3 | "No detectable link, and below 0.3: vertical peak speed is not shown to go with yards per route." |
| P4 | upper95 < 0 | "Unexpected sign: receivers with higher vertical peaks gain less per vertical route. Check clear-out roles first." |

**E2b, fixed wording:**
- lower95 > 0: "Combine top speed also relates to yards per vertical route (r L to U)."
- Otherwise: "Combine top speed is not shown to relate to yards per vertical route at 79 players."

**Rules for the result:**
- **Which version decides:** the primary only. Sensitivities and decomposition are reported and can't change the row.
- **Where it goes:** the result replaces the "speed is not production" limit with one sentence in §2 of the Writeup. No new figure. The full table goes in technical §5.
- **Never say:**
  - that speed causes yards;
  - that the card improves production;
  - "effort";
  - that Combine speed predicts yards, unless E2b's lower95 > 0.
- **Expected football read (scout):**
  - P1 is mostly confirmation;
  - P3 is actionable for pro personnel ("don't pay for tracked speed alone");
  - E2b is the draft-board link.

### Film checks if run (scout)
- The three longest-window targeted verticals of a top-quartile #11 player.
- **Counter-example:** the highest-#11 player's untargeted verticals with the throw before 2.5 s.

## Rule for Q-E3: what does the Combine half of the card add? (2026-11-20; v2 after critic; approved by Tyler 2026-11-20)

The judge's second-ranked gain: the room-only meter (G) repeats as well as the card's meter (C) (C − G +0.02 [−0.19, 0.17]), so "what does the forty add?" is the obvious margin question. Post-lock, exploratory and descriptive. It uses only the 1,349 non-excused reps and the bins defined in Q-E1. **Nothing below has been computed.** Q-E3 grew out of Q-E1's C − G result. Every quantity below is reported in the technical notebook, whichever way it lands.

### Question
**Q-E3.** How often do the pacer (C) and the room alone (G) give different calls on the same part of a route? For which receivers? How should the card be described as a result?

### Quantities
1. **Disagreement rate.**
   - The share of scored cells where the C bin differs from the G bin, overall and by part of the route.
   - The 3 × 3 table of C against G.
   - A 95% player-bootstrap interval (2,000 draws, seed 20261118).
2. **Who drives it.** Spearman ρ between each player's disagreement share and |Combine top speed z within position|, with a bootstrap interval, over the 76 players with non-excused reps. **This holds by construction:** the two scores differ only by his forty. It is reported as a check, not a finding.
3. **One "where the pacer and the room disagree" card, chosen by rule:**
   1. take the most common disagreement type among GO cells (ties go to the type involving the finish, then the stem);
   2. among players with that type, take the one whose |Combine z| is closest to the median |z| of those players;
   3. use his rep of that type that came earliest in the season (then the lowest play id).
   - Drawn as a pair: the room's call beside the pacer's call, on the same rep. Captioned "a typical case, chosen by rule".
   - The next five picks are rendered in the notebook.
4. **A band scaled by part of the route (sensitivity):**
   - each part's band is ±1.0 yd/s × (that position × part's median absolute deviation of C peer scores ÷ the release median absolute deviation);
   - the n behind each median absolute deviation is reported (TE stem has 64);
   - reported: the bin distribution by part, and Q-E1's primary C reliability under the scaled band.

### Wording (fixed now)
- **Disagreement ≥ 15% of scored cells:** "The pacer and the room give different calls on N% [lo, hi] of scored parts of the route. They differ only by his forty, so by construction this concentrates on receivers far from their position's average (ρ X [lo, hi]). Disagreement shows the forty moves the call, not that it improves it. Which call is right is a film question; Figure X shows one typical case."
- **Disagreement < 15%:** "The pacer and the room rarely disagree (N% [lo, hi]). The card is effectively scored against the room, with his forty drawn for reference." All three deliverables then describe the card as "room-relative, with his Combine forty as the reference line".
- **The 15% threshold** is a judgement made before computing, not derived from how often a coach would see the difference.
- **Never say** the pacer's call is more accurate than the room's, or that the forty improves the card.
- **The scaled band:**
  - The cards keep ±1.0 yd/s unless Tyler decides otherwise **before** the run.
  - It never upgrades Q-E1's wording.
  - Fixed text for it: "The scaled band evens out each part's spread by construction, so a smaller finish behind-share under it is expected and says nothing about the artifact's cause."

## Rules for the anchor and the leaderboard (2026-11-20; v2 after critic; approved by Tyler 2026-11-20)

From `docs/presentation-themes.md`. Both are descriptive. They use the #11 outcome, which is already unblinded, and nothing new is joined.

### Anchor (`results/anchor.json`)
- **The anchor is the Figure 1 rep and player,** under the rule already approved (Key decisions). Nothing is re-picked.
- **Combine attempt for the GIF prologue:** the usable forty attempt whose top speed is closest to his mean. With two attempts both are equally close, so the rule takes the earlier one; it says so.
- **What the prologue states:** it shows one real attempt, and the card's pacer is built from the **mean** of his usable attempts (`film_queue.meanGhost`).
- **Recorded:** the rule text, the ids, the attempt index and his Speed Carry value.
- **"Never chosen for his outcome":** the rule picks on non-excused volume and the league's most common meter pattern only.

### Leaderboard (`results/leaderboard.json`, Table 2): gate first, names last
1. **Gate, computed before anyone sees names:**
   - Speed Carry's own odd/even-week reliability (fitted part held fixed, Spearman-Brown, game-block bootstrap);
   - each player's P(in the top 10) and P(in the bottom 10) from a game-block bootstrap (2,000 draws, seed 20261118).
   - **If reliability < 0.7, or fewer than half the top 10 have P(top 10) ≥ 0.5:** no ranked table. It becomes unranked "ends" (players whose interval excludes 0, either side), or is dropped if no player's interval excludes 0.
2. **Metric:** Speed Carry per player (`results/speed-carry.json` `speed_carry_metric`): his vertical-peak outcome minus what position, class and his Combine speed predict. Positive means he reaches higher vertical peaks than his forty predicts.
3. **Intervals:** 95% from resampling his **games** (2,000 draws, seed 20261118), with the fitted part held fixed. It covers game-to-game noise only, not model-fit error, so it is too narrow, most for extreme forties. Say so under the table.
4. **Columns:** name, position, class, draft slot, vertical routes, Speed Carry [interval], 95% rank interval, and Combine top speed vs his position.
5. **Required text:**
   - "Speed Carry sorts receivers into ends, not ranks (reliability R [lo, hi])."
   - "Not adjusted for draft slot, athleticism, role or targets. A low value can reflect role (decoy and quick-game routes run shorter windows), QB timing or his Combine clip, and is not a judgement of the player."
6. **Gut check:** the scout writes one paragraph after seeing the list. Surprises are shown, never hidden.
7. **Never say:** "effort", "plays harder", "underrated", "sleeper", "undervalued", or "doesn't play to his speed".

## Rule for the "same forty, different clip" pair (2026-11-20; v2 after critic; approved by Tyler 2026-11-21, Option A: replaces F6)

The judge's top remaining gain (`writeup/final/judge.md`): make the Day-2 finding concrete with names, and add a second animation. Post-lock, exploratory and descriptive.
- **The pair is picked from Combine data by a fixed rule,** and the pick file is committed before any game value is joined.
- **Disclosure:** every pool player's game outcome is already in `results/speed-carry.json` and fed the leaderboard. So the rule is mechanical, but its author had access to game data.

### Question
Two receivers ran about the same stopwatch forty, but their tracking clips show different top speeds. What did each do on Sunday verticals?

### Picking the pair (Combine data only)
- **Pool:** the 79 players of #11 with an official forty (`combine_results.csv` `forty`, recorded to 0.01 s) and the #11 feature (mean tracked top speed over usable attempts).
- **Eligible pairs:** same `combine_position`, same draft class, and `round(forty*100)` within 2 of each other.
- **Clean-clip filter:** every usable attempt of both players has status `ok` (no `peak_at_end`), and every attempt of the faster-clip player beats every attempt of the slower one.
- **The pick:** among the eligible clean pairs, the pair whose top-speed gap is closest to the median gap of those pairs. Ties go to the smaller forty gap, then the lowest pair of nfl_ids.
- **The next five pairs** by distance to that median are listed, so the pick visibly isn't chosen by hand.
- **The pre-join check,** written to the same file: the attempt statuses and attempt range of the top 10 pairs by raw gap. It shows whether the largest gaps are clip artifacts.
- **If no pair qualifies, none is shown.** That is recorded, and §2 keeps its current text.
- **The pick file** is `results/same-forty-pair.json` (`stage: "pick"`), with a hash. It is **committed before any game value is joined.**

### What is then shown (after the pick is committed)
- **The animation (Combine):**
  - **Clips:** both players' chosen forty attempts (each the attempt closest to his mean top speed, earlier on ties), racing in parallel lanes at real 10 Hz, with speed-vs-distance traces drawing in.
  - **Labels:** each player's official forty, mean tracked top speed, draft pick and vertical-route count.
  - **Each clip's tracked time to 40 yd** is shown. If the two differ by more than 0.05 s, or a clip ends short, the caption says so, because the chosen attempt may not be the one that set the official time.
- **The Sunday panel (game):** each player's vertical-route peak outcome (the #11 per-player value), with game-bootstrap intervals and **a game-bootstrap interval for the difference** between the two.
- **Context line:** "Across all 79, the beyond-stopwatch link is r 0.32 [0.07, 0.52] (Figure 4)." This is the Stopwatch Gap sensitivity, 0.317 [0.072, 0.521] in `speed-carry.json`.

### Wording (fixed now)
- **Difference interval above 0 (the faster-clip player is higher):** "Same stopwatch, different clip: <A> ran <fA> and <B> <fB>, but <A> averaged <x> yd/s higher top speed across his forty attempts, and on Sunday he reached higher peak speeds on vertical routes, on average."
- **Point estimate in that direction, but the interval spans 0:** the same sentence, ending "…on average, though not clearly at this many routes."
- **The other direction:** "…yet <B> reached higher peak speeds on vertical routes, on average."
- **Always added:** "One pair is an illustration, not evidence: picked from Combine data by a fixed rule committed before the pair was drawn."

**Never say:**
- that the clip "predicts" the player;
- that one player is better;
- "both ran" the same time, unless the forties are identical.

### Where it goes (Tyler decides before the run)
- **Option A (recommended, and the critic agrees):** it replaces F6 (meter stability) as Figure 6. §2's Day-2 paragraph points to it. F6 moves to the notebook, and its numbers stay in §4's text.
- **Option B:** it replaces F2 (runway). Not recommended: §1 rests on F2.
- The figure and table count stays at 9.

## Rule for Q-E4: the carry on late-throw verticals (2026-11-21; v2 after critic, approved by Tyler 2026-11-21: "Run the gates"; stopped at its power gate, Tyler: "Stop here")

**Why:** the final judge's read flags a tension. §1 says most verticals grade the quarterback's clock, but the #11 outcome averages all verticals. This is post-lock, exploratory and descriptive. **It never replaces or re-words the locked #11 result**: it is reported beside it, and §2's existing clause is kept.

**Honest limit, written up front (critic):** which reps qualify depends on when the ball was thrown, and a receiver's speed can affect that (QBs hold the ball for fast deep receivers, or throw early once one is open). The peak window also lengthens with throw time. So this estimate describes **late-throw reps**, not "speed when given the runway", and it can't cleanly separate speed from QB timing.

### Question
**Q-E4.** Within position, does Combine forty top speed correlate with peak speed on vertical routes with a late throw?

### The rep set
- **Primary:** reps whose throw (`t_forward`) comes at or after **T_pos**, which is fixed for everyone in a position group.
  - **T_pos** = the median time to 95% of top speed over all usable forty attempts of that position within the 79, + 0.3 s.
  - It is computed from **the Combine traces of the 79** (no game values), written to the results file before any game join, and never tuned.
  - No-pass reps are excluded.
- **Window and route set:** as #11.
- **Reported only:** the own-curve set (Figure 2's definition), labelled as at risk of feature-dependent selection.
- **No other quantile, offset or minimum is run or reported.** The 95% and the +0.3 s are inherited from the locked film queue.

### Players and outcome
- **Outcome:** the #11 per-route z, averaged over his qualifying reps.
- **Population:** players among the 79 with **at least 12 qualifying reps.** At the #11 per-rep consistency, about 12 reps gives a player-level reliability near 0.3. The share of the 79 that survive is reported, with counts by position.
- **Gates, game-only, before any Combine join:**
  1. **Outcome reliability:** odd vs even weeks, Spearman-Brown. Below 0.3 means it is not run ("too noisy on late-throw reps").
  2. **Outcome-blind power simulation** (design-statistician): real feature values for the surviving players, simulated outcomes at the measured reliability, the same estimator.
     - Reported: half-width and P(lower > 0) at ρ 0.15 / 0.3 / 0.45.
     - **If P(lower > 0 | ρ 0.3) < 0.5, Tyler decides.**

### Estimate
- **The carry:** as `speed_carry_stage2.estimateCarry` (position + class FE, partial r, 2,000-draw player bootstrap, seed 20261118, disattenuated ρ).
- **Selection check (always reported):** the same partial r of the feature against
  - each player's **share of qualifying reps**, and
  - his **mean `t_forward`** on those reps.

  If either interval clears 0, throw timing depends on the feature, and the result carries that caveat in its sentence.

### Wording (fixed now; reported beside the locked 0.42, never instead of it)
| Condition | Wording |
|---|---|
| lower95 > 0 | "On verticals with a late throw (after the position's typical time to top speed), Combine top speed also correlates with peak speed: r X (L to U), n players. Which reps qualify depends on throw timing, which a receiver's speed can affect." |
| interval covers 0, upper95 ≥ 0.3 | "On verticals with a late throw, the correlation isn't resolved at n players (r X, L to U)." |
| interval covers 0, upper95 < 0.3 | "On verticals with a late throw, no detectable correlation; the upper bound is under 0.3 (r X, L to U, n players). Throw timing decides which reps qualify, so this doesn't separate speed from QB timing." |
| upper95 < 0 | "Unexpected sign on late-throw reps (r X, L to U)." |

**Always added when a selection-check interval clears 0:** "Throw timing itself varies with Combine speed here (selection check), so treat this as description of late throws, not of the runway."

**Rules for the result:**
- **Where it goes:** one sentence in §2, added beside the existing clause, which is kept. The full table and the selection check go in technical §4. No new figure.
- **Never say:**
  - that this is the "real" carry;
  - that it upgrades or downgrades the pre-registered verdict;
  - that a null means the all-vertical result is an artifact.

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

### 2026-11-20 — Q-E2 Step 1 gates (`notebooks/qe2_gates.py` → `results/qe2-gates.json`)
Run by the design-statistician, outcome-blind: no speed quantity was joined to a real production number.

**Reliability, odd vs even weeks (n 76):**

| Outcome | Reliability | Gate (0.3) |
|---|---|---|
| vYPRR (primary) | 0.27 [−0.17, 0.62] | fails |
| Vertical target rate | 0.45 [0.11, 0.68] | passes |
| Yards per vertical target | 0.19 [−0.45, 0.55] | fails |

**The rule's decision: "not run: vYPRR is too noisy to test".**

**The power trigger also fired.** P(lower > 0 at r 0.3) was:
- 0.19 for the primary;
- 0.21 for E2b;
- 0.36 for target rate, which was simulated as an extra and isn't in the rule.

No version reaches 0.5. Q-E2 stops here: the "speed is not production" limit stays, and the gate result is disclosed.

**Not done:** target rate was not switched in as the outcome. That would change the outcome after seeing the gate result, which is a forking path.

**Lessons for any future rule:**
- **The P3 wording would have overclaimed.** Under cross-fitting the estimate is attenuated, so P3 ("below 0.3") would land 57% of the time even at a latent r of 0.3.
- **Accepted DPIs never reach the route set:** those plays are nullified.
- **The venv's `bowl` package resolves to the main checkout.** Scripts in this worktree must put the worktree's `src/` first on the path (`PYTHONPATH=<worktree>/src`).

### 2026-11-20/21 — Finalist-themes round
Each rule below was written first, checked by the critic and approved by Tyler before it ran.

**Q-E3** (`results/qe3-disagreement.json`):
- The pacer and the room disagree on 9.1% [7.6, 10.6] of scored parts. That is the "< 15%" branch, so the card is described everywhere as room-relative, with his Combine forty as the reference line.
- The scaled band is a sensitivity only.

**Anchor** (`results/anchor.json`): Rome Odunze, named. Speed Carry +0.002. The Figure 1 GIF now opens on his Combine forty.

**Leaderboard** (`results/leaderboard.json`):
- The gate passed on the point estimate (reliability 0.78).
- A player-bootstrap range of [0.64, 0.87] was added after the critic's final read.
- **Tyler's call:** Table 1 shows the top and bottom 10 as unranked ends with rank ranges.
- The scout wrote the gut check.

**The same-forty pair** (`results/same-forty-pair.json`):
- The pick was made from Combine data only and committed (`ee6f47d`) before the join.
- Jalen McMillan (4.47) vs Jamari Thrash (4.46): McMillan's vertical peaks are higher by 0.43 [0.11, 0.67].
- It is now Figure 5. The meter-stability chart moved to the notebook (Tyler: Option A).

**Final judge's read before the pair:** 7.10.

### 2026-11-21 — Q-E4 Step 1 gates (`notebooks/qe4_late_throw.py` → `results/qe4-tpos.json`, `results/qe4-gates.json`)
- **T_pos, Combine-only, committed first (`b9ae2df`):** WR 3.65 s, TE 3.60 s.
- **Rep set:** 1,517 of 10,908 verticals qualify (16% of the 9,506 with a throw and no no-pass excuse). 41 of the 79 have at least 12 (34 WR, 7 TE); median 13 per player.
- **Gate 1, outcome reliability:** 0.79 [0.50, 0.91], n 39. Passes the 0.3 bar.
- **Gate 2, outcome-blind power** (41 players, 400 sims × 400 boot draws): P(lower95 > 0) is 0.16 / **0.41** / 0.77 at ρ 0.15 / 0.3 / 0.45; half-width about 0.29.
- **Below the 0.5 bar at ρ 0.3, so by the rule Tyler decides.** Nothing joined a Combine feature to a late-throw outcome.
- **Tyler, 2026-11-21: "Stop here."** Step 2 is not run. The Writeup's §2 sentence stays as it is; the gate results go in technical §4 as a stopped check.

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

**Tyler, 2026-11-20 (second round):**
- **Q-E3 rule:** approved.
- **Band:** the cards keep the locked ±1.0 yd/s band, decided before the run. The scaled band is a sensitivity only.
- **Names:** real players are named. That covers the anchor and the leaderboard (Table 2, the 9th slot), if the leaderboard passes its gate.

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
