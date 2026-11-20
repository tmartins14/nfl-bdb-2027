---
title: Speed Carry pre-registration
status: in-progress
started: 2026-11-18
completed: ongoing
repo: nfl-bdb-2027
area: docs, notebooks, results
related_prs: [16]
related_docs: [docs/angles-reframe.md, docs/WORKFLOW.md, docs/task-history/2026-11-18-phase-b-reframe.md, docs/task-history/2026-11-13-pull-burst-prereg.md]
tags: [preregistration, transfer, wr, te, db, matchups]
---

# Speed Carry pre-registration

## Summary

A draft pre-registration for Tyler's review. It covers two tests from the reframe Tyler approved on 2026-11-18 (option 1 in `docs/angles-reframe.md`).
- **Test #11, Speed Carry.** How much of a receiver's or tight end's Combine forty top speed shows up as his peak speed on vertical routes in regular-season games, within position.
  - **Sample:** 79 players.
  - **Simulated precision:** 95% interval about ±0.21. If the true ρ = 0.3, the interval clears zero 69% of the time.
- **Test #12, Speed Exchange Rate.** In early-career WR-vs-DB reps where both players were tracked at the Combine, how many yards of separation one yd/s of Combine speed gap buys. It was pitched as an upper bound. **Demoted to descriptive (Tyler, 2026-11-19)** after its outcome failed the rule 6 reliability gate in Stage 1.
  - **Sample:** 2,136 reps.
  - **Simulated precision:** half-width 0.33 yd per yd/s. If the true effect is zero, the "bounded" conclusion (U < 0.5 yd) is reached 77% of the time.

**Status:**
- Nothing has been joined to a game outcome.
- Both Stage-2 scripts refuse to run until Tyler commits a lock marker carrying their exact hashes.

## Context and disclosures

**Tyler's decisions (2026-11-18):**
- **Option 1:** Speed Carry as primary, with Speed Exchange Rate as one bound.
- **Rule 1 exception:** for this transfer estimand, draft pick and NGS are reported alongside the result, not partialled out (`docs/WORKFLOW.md`).

**The question's shape was changed after 10 nulls.** The family is in `results/pull-burst.json` `bh`: A1, A2, B, Kick-Slide, Get-Off, C-prime (p 0.073), VSP (p 0.043), Z1, R1 and Pull Burst. Every BH-adjusted p is ≥ 0.367.

**Looks that weren't pre-registered and touch these data:**
- **Phase C part 2:** top speed vs WR vertical-route share, r 0.17 [−0.01, 0.36], n 66 (`results/phase-c-new-angle-checks.json`). It's a usage outcome, not this one, but it's correlated with eligibility.
- **VSP:** forty top speed vs separation on the same vertical routes. That's a different outcome, but the same routes and feature.
- **H2H, WR side:** reuses the VSP and A2 separation outcome, already seen at 0.02 [−0.21, 0.27] (`results/angle-vsp.json`).
- **Outcome-blind work that shaped this choice:**
  - the Stopwatch Gap settling and mis-rank checks;
  - `results/reframe-game-structure.json` (game-side SDs and reliabilities);
  - `results/reframe-power-sim.json`;
  - `results/reframe-deployment-check.json`.
- **The deployment check's compact covariate set** was fixed after a first full-set pass saturated the model. It's game-only.

**Blindness until the lock:** no one opens other entrants' notebooks that report a Combine-vs-game speed correlation.

## Pre-registration #11: Speed Carry (draft, not locked)

Code: `notebooks/speed_carry_stage2.py`, which holds the pinned definitions in its docstring.

### Population
- **Who:** Combine WR and TE, drafted or not.
  - At least 2 usable forty attempts (rule 6: reliability as used).
  - At least 10 REG vertical routes (GO/POST/CORNER/WHEEL) in 2023–25.
- **A route counts if** the play isn't nullified, the player is tracked at least 2 s after the snap, and the route-window peak is defined.
- **No line-of-scrimmage filter.** The LOS proxy needs a tracked Combine interior lineman on the play, so that filter applies only in the deployment sensitivity.
- **Primary n = 79:**
  - 58 WR and 21 TE; 70 drafted.
  - By class 2023 / 24 / 25: WR 24 / 17 / 17 and TE 8 / 8 / 5.
  - Median vertical routes: WR 115.5, TE 53.
  - Source: `results/speed-carry-stage0.json`.
- **Why earlier counts differed:**
  - The reframe simulation's 68 + 23 allowed 1-attempt players.
  - The deployment check's 61 + 21 required an LOS estimate on every route and had no Combine requirement.

### Feature
- **Definition:** mean forty top speed (yd/s) over usable attempts, with statuses ok and peak_at_end and no end-of-clip drop. All 178 "dropped" attempts reach the 40-yard line.
- **Reliability as used (Spearman-Brown, harmonic-mean k = 2.0):**
  - WR 0.938 [0.89, 0.97]
  - TE 0.957 [0.87, 0.98]
- **Passes the 0.6 gate.**

### Outcome
- **Per route:** the peak raw speed from ball_snap to pass_arrived (snap + 6 s if the pass never arrives).
- **Standardising:** z-scored within season × position over all 102 game-eligible Combine WR/TE players' routes. The scale is fixed for every sensitivity.
- **Per player:** the mean z over his routes, all seasons pooled.
- **Deployment check (game-only):** deployment explains 0.05 / 0.02 of the true between-player variance for WR (n 61) and 0.19 / 0.09 for TE, with an uninformative TE interval. Rule result: "pre-register as designed, deployment as a sensitivity".

### Estimate
- **Primary:** the partial r of the feature with the outcome, given position FE and Combine-class FE. Report the 95% and 99.5% percentile player-bootstrap intervals (2,000 draws, seed 20261118).
- **Reported with it:**
  - **ρ** = r ÷ √(rel_x × rel_y). Both reliabilities are estimated by method of moments on the same FE-residual scale and re-estimated in every bootstrap draw.
  - **SD ratio** (true between-player game SD ÷ true Combine SD, Combine variance taken after class FE within position) per position, as the compression quantity. **Descriptive only:** no wording row, and it can't headline. **No claim is made from the OLS slope:** a slope below 1 is regression to the mean.
  - **Speed Carry per player** (`speedCarry()`, Stage 2 only): the player's outcome minus his fitted outcome from position FE + class FE + position-standardised Combine speed. Reported next to that standardised speed. It drives the hero visual and the featured-play rule. It's descriptive, and the absolute share isn't identified.
  - **Draft pick and NGS** (rule 1 exception): partial r of log pick (with an undrafted flag) and of NGS with the outcome, under the same FE, with 95% and 99.5% bootstrap intervals. Reported, not partialled out.
- **BH p-value:** two-sided bootstrap p for r, 2·min(P(r* ≤ 0), P(r* ≥ 0)) with the +1 correction. In simulation P(p < 0.05) = 0.06 at ρ = 0 (slightly liberal), 0.68 at ρ = 0.3 and 0.97 at ρ = 0.45.

### Pre-written conclusions

**"Carries" claims use the lower bound of r**, which is conservative because attenuation shrinks it. **Bounds on carry use the upper bound of ρ.** Each claim uses whichever scale is less flattering to it.

| Row | Condition | Wording |
|---|---|---|
| R1 | lower95(r) > 0.3 | "Combine top speed carries to vertical routes (r at least L)" |
| R2 | 0 < lower95(r) ≤ 0.3 and upper95(ρ) ≥ 0.3 | "carries; at least r = L, strength not resolved" |
| R3 | lower95(r) > 0 and upper95(ρ) < 0.3 | "carries weakly: detectable, and below ρ 0.3" |
| R4 | interval of r covers 0, upper95(ρ) ≥ 0.3 | "no detectable carry; cannot rule out ρ up to U" |
| R5 | interval of r covers 0, upper95(ρ) < 0.3 | "no detectable carry, and carry is below ρ 0.3" |
| R6 | upper95(r) < 0 | "faster Combine players reach lower vertical-route peaks (unexpected sign)" |

**Sign-flip rule** (coded in `finalRow()`). If any of the four sensitivities flips the sign of the point estimate, the wording drops:

| Raw row | Becomes |
|---|---|
| R1 | R2 |
| R2 | R4 |
| R3 | R5 |
| R4 | stays R4 |
| R5 | stays R5 |
| R6 | stays R6 |

- **The four sensitivities that can trigger it:** 1-attempt added, drafted-only, rookie-season, and deployment-adjusted. The Stopwatch Gap sensitivity can't trigger it.
- **Why R4 stays R4:** dropping R4 to R5 would upgrade the claim, because R5 asserts a bound R4 hasn't shown.
- **How often it fires in simulation:** 41% at ρ = 0, 21% at 0.15, 3% at 0.3, and 0% at 0.45 or above. It rarely changes the final row.
- R4's U is capped at 1.

### Sensitivities
Reported next to the primary. None can rescue a null.

| Sensitivity | n | Simulated half-width at ρ 0.3 | P(lower > 0) at ρ 0.3 |
|---|---|---|---|
| 1-attempt players added | 91 | 0.19 | 0.73 |
| Drafted only | 70 | 0.21 | 0.63 |
| Rookie season only | 73 | 0.21 | 0.58 |
| Deployment-adjusted (compact set; route depth excluded as a mediator; LOS-filtered routes) | 64 | 0.23 | 0.57 |
| Stopwatch Gap: also partial out log pick + undrafted flag, NGS, forty, ten split. Interval only | 79 | 0.23 | 0.19 |

**Route depth reached is excluded as a mediator.** Speed causes depth by arrival. Including it as deployment would push the WR deployment share to 0.98 / 0.73.

### Simulated precision
Source: `results/speed-carry-sim.json`. 2,000 simulations × 2,000 bootstrap draws, run through the same `estimateCarry` function as Stage 2. The real feature values and route counts are used with simulated outcomes. Outcome noise is calibrated to player reliability of WR 0.82 and TE 0.70.

| True ρ | 95% half-width | 99.5% half-width | Coverage | P(R1) | P(R2) | P(R3) | P(R4) | P(R5) | P(R6) |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 0.21 | 0.30 | 0.94 | 0 | .03 | 0 | .35 | .59 | .03 |
| 0.15 | 0.21 | 0.30 | 0.93 | 0 | .24 | 0 | .55 | .21 | 0 |
| 0.3 | 0.20 | 0.28 | 0.95 | .01 | .68 | 0 | .29 | .02 | 0 |
| 0.45 | 0.18 | 0.26 | 0.95 | .16 | .81 | 0 | .03 | 0 | 0 |
| 0.6 | 0.16 | 0.23 | 0.95 | .69 | .31 | 0 | 0 | 0 | 0 |

**R3 is unreachable at this n.** The realistic outcomes are R2 ("carries, strength open"), R4 and R5.

## #12: Speed Exchange Rate (descriptive, not a test)

**Demoted 2026-11-19.** Its outcome failed rule 6's reliability gate (Stage 1: WR-level 0.05, DB-level 0.17).
- Stage 2 still runs `h2h_stage2.py` under the lock.
- The estimate and interval are shown as one descriptive figure.
- **The conclusion rows below are not used for any claim.**
- #12 leaves the BH family.

The definitions below are kept so the figure is reproducible.

Code: `notebooks/h2h_stage2.py`.

### Reps
- **Which plays:** REG 2023–25 pass plays where a Combine WR and a Combine DB are each other's nearest tracked player at ball_snap, with a lateral gap ≤ 2 yd and depth ≤ 10 yd (rule R2). All routes count.
- **"Rookie" really means early-career.** Every Combine-tracked player is from the 2023–25 classes, so each rep is between two players in their first three seasons.
- **Primary:** both players have ≥ 2 usable forty attempts (rule 6).
  - **2,136 reps:** 61 WR, 58 DB, 497 pairs.
  - Median reps per WR 23, per DB 19, per pair 3.
- **Sensitivity:** ≥ 1 attempt gives 2,917 reps.
- **Fixed rep sets:** both are fixed by `rep_set_sha256` in `results/h2h-stage0.json`. Stage 2 refuses if the rebuilt set differs.

### Feature and outcome
- **Feature:** the WR's Combine forty top speed minus the DB's (yd/s), each the mean over usable attempts. The gap SD is 0.36 yd/s.
- **Outcome:** `separation_at_pass_forward`. Stage 2 reads it in exactly one function, `joinOutcome`.

### Estimate
- **Estimand:** δ, yards of separation per 1 yd/s of gap, with route fixed effects.
- **Inference:** a leave-one-cluster-out jackknife combining WR, DB and pair clusters, with a t critical value.
- **How the method was chosen:** pre-set rule "null coverage ≥ 0.94, narrowest mean half-width among those; within 0.01 yd, prefer the deterministic jackknife". Null simulation, 2,000 runs, Monte Carlo SE of coverage 0.005:

| Method | Null coverage | Half-width | |
|---|---|---|---|
| **Jackknife, WR + DB − pair clusters, t** | 0.948 | 0.331 | **chosen** |
| Wild bootstrap-t | 0.952 | 0.337 | eligible, wider |
| Pigeonhole bootstrap, percentile / z / t | 0.997–0.998 | 0.458–0.468 | eligible, much wider |
| Bootstrap version of the two-way SE, t | 0.939 | 0.312 | fails the coverage bar |
| Two-way cluster-robust SE, t | 0.931 | 0.305 | fails |
| Two-way cluster-robust SE, z | 0.925 | 0.299 | fails |

- **BH p-value:** two-sided t from the jackknife SE and the interval's degrees of freedom.

### Pre-written conclusions
These are checked in this order. **"Positive" uses the raw-gap lower bound,** which attenuation makes conservative. **"Bounded" uses U = the larger of the raw-gap and the measurement-error-calibrated-gap upper bounds,** the less flattering scale.

| Row | Condition | Wording |
|---|---|---|
| negative | upper95 < 0 | "unexpected sign: the slower player's side gains separation" |
| positive and bounded | lower95 > 0 and U < 0.5 | "speed edge buys separation: δ [L, U]; it buys less than U yd" |
| positive | lower95 > 0, U ≥ 0.5 | "speed edge buys separation: δ [L, U]" |
| bounded | U < 0.5, lower95 ≤ 0 | "a 1 yd/s Combine speed edge buys less than U yd of separation" |
| uninformative | otherwise | "no informative bound" |

### Simulated precision
Source: `results/h2h-sim.json`. 2,000 simulations per cell through the same `estimateDelta`, using the real rep structure and real feature values with simulated separation. Half-width is 0.31–0.33 and coverage 0.941–0.948 at every δ.

| True δ | P(negative) | P(positive) | P(positive and bounded) | P(bounded) | P(uninformative) |
|---|---|---|---|---|---|
| 0 | .03 | .02 | .00 | .77 | .18 |
| 0.1 | .01 | .08 | .00 | .62 | .29 |
| 0.2 | 0 | .21 | .01 | .39 | .40 |
| 0.3 | 0 | .39 | .01 | .21 | .40 |
| 0.5 | 0 | .84 | .00 | .02 | .14 |

### Sensitivities
Reported only. None can headline or rescue a null.
- ≥ 1-attempt rep set (2,917 reps, hash-pinned).
- Combine gap calibrated for measurement error (it also feeds U).
- Route × season fixed effects.
- **Draft pick and NGS:** add the WR − DB gaps in log pick (with undrafted flags) and NGS as covariates. This covers the case where Tyler doesn't extend the rule 1 exception to #12 (see Decision needed).

### Caveats
- **The matched DB may not be the cover man.** `separation_at_pass_forward` measures distance to the nearest defender of any kind, which may not be the matched DB.
- **The simulation is simplified.** It has no pair, play or game random effects. Its variance components come from all 4,395 reps that have separation.
- **2023 is thin:** 196 primary reps (20 WR, 16 DB), per `results/h2h-stage0.json` `by_season`.

## Tyler's decisions on the draft (2026-11-18)
- **Rule 1 for #12:** the transfer exception is extended to #12 (`docs/WORKFLOW.md`). The primary has no draft-pick/NGS covariates; the draft-pick/NGS-gap sensitivity is reported next to it.
- **Stage 1:** run before the lock, on this branch. The result is below.

- **#12 (2026-11-19):** demoted to descriptive and removed from the BH family.
- **Film queue (2026-11-19):** the post-lock descriptive analyses below are pre-specified here, because they put the Combine trace next to the #11 outcome.

## Post-lock descriptive analyses (pre-specified 2026-11-19)

**Why these wait for the lock.** The Monday film queue (`writeup/plan.md`, PR 18) compares each receiver's game speed trace with his own Combine forty trace. Game speed on vertical routes is the #11 outcome, so nothing in this section runs before Stage 2 is unlocked.
- Its code goes in `notebooks/` before `code_commit`, so the lock covers it.
- **Code (written 2026-11-19):** `notebooks/film_queue.py`, with 25+ synthetic-trace tests in `tests/test_film_queue.py`.
  - All 32 cutoffs are named constants at the top of the file, each with its football reason and source.
  - `runPostLock()` calls `requireLocked()` and checks `carry_idset_sha256` before any data is loaded. `main()` refuses otherwise (verified).
- **The ghost** is the mean of the player's usable forty attempts on a 0.5-yd distance grid, matching the #11 feature.
- **The gap threshold** is 1.0 yd/s. It's set from football reasoning, with a Combine-only floor rule: max(1.0, 2 × the median attempt-to-attempt speed SD over 5–20 yd). That SD is 0.063 yd/s over 114 WR/TE (`results/film-queue-constants.json`), so the 1.0 minimum binds. Game-side trace noise isn't measured.
- **Attempt band and the "above his Combine best" chip (Tyler, 2026-11-20).**
  - **Band:** each card shows a band from the player's slowest to his fastest usable attempt around the mean ghost. Flags use the mean ghost only.
  - **Chip:** a rep gets it when its game peak ≥ the fastest attempt's top speed + 0.13 yd/s (2 × the Combine noise floor). The chip never excuses, flags or reorders a rep, but the best-rep slot prefers a chipped rep.
  - **Calibration caveat, pinned:** Combine and game sensors may differ, so a chip can reflect offset or a flying start. If more than 25% of players have a chipped rep, the writeup reads the chip as calibration, not performance.
- **Two fields the data lacks:** inline TE alignment and blocking assignments. The TE chip excuse is therefore a trace proxy: speed under 2 yd/s for the first second.

**1. Queue repeatability (pre-written rule).**
- **Measure:** for each player, the share of non-excused vertical reps tagged with each cause (late to speed, dropped before the ball, never reached).
- **Population:** players with at least 5 non-excused reps in each half.
- **Statistic:** Spearman-Brown reliability of the "late to speed" share, odd vs even weeks, with a 95% player-bootstrap interval.
- **Wording:**
  - **"the queue's causes repeat; it describes the player"** only if reliability ≥ 0.3 and the lower bound > 0 (the same bar as rule 6);
  - otherwise, **"the causes don't repeat at this sample; the queue is a review aid, not a diagnosis"**.
- The weeks 1–8 vs 9–18 split is reported alongside as a check.

**2. Ghost vs median queue (descriptive).**
- **The comparison:** build the queue twice.
  - First with the Combine ghost as each rep's reference (the plan).
  - Then with the player's own route-type median of game reps, using prior weeks only, as the reference.
- **Reported:**
  - the share of flagged reps that differ between the two queues, overall and in weeks 1–4 of the rookie season;
  - the number of rookie weeks in which the median queue has no reference at all (fewer than 3 prior reps).
- **No threshold and no claim** beyond describing where the Combine supplies a reference the game history can't yet.

**3. Wording guard.** If #11 lands in R4 or R5, the queue's legend says the ghost is a descriptive reference, not a validated expectation.

## Stage 1 result (2026-11-18, game-only)

Files: `notebooks/speed_carry_stage1.py` → `results/speed-carry-stage1.json`. Seed 20261118, 1,000 player-bootstrap draws, odd/even NFL week, seasons pooled. Both population hashes matched before anything was computed. Combine values never shared a table with an outcome.

**#11 outcome reliability (Spearman-Brown):**
- WR 0.830 [0.722, 0.898], n 57. One WR has routes in only one half.
- TE 0.687 [0.242, 0.908], n 21.

The STOP rule (WR < 0.3) didn't fire, and neither did the re-simulation rule (WR outside 0.72–0.92 or TE outside 0.55–0.85). The simulated precision table stands. The WR lower bound sits at the edge of the band.

**#12 outcome reliability** (route-FE residual of separation, primary rep set):
- WR-level 0.05 [−0.48, 0.38], n 52.
- DB-level 0.17 [−0.67, 0.58], n 45.

Separation at pass_forward carries almost no player-level signal at these rep counts.
- **This fails WORKFLOW rule 6's outcome gate (≥ 0.3).** The draft's "report only, no stop rule" for #12 contradicted rule 6. That was an orchestrator error, and it goes back to Tyler (see PR 17).

**Usage look** (Combine side only; included = ≥ 10 vertical routes):

| Position | Included vs excluded | Speed difference | SMD |
|---|---|---|---|
| WR | 58 vs 24 | +0.05 yd/s | 0.17 [−0.28, 0.66] |
| TE | 21 vs 11 | +0.02 yd/s | 0.08 [−0.65, 0.75] |

There's no clear sign that eligibility selects on Combine speed. The intervals are wide.

## Multiple testing
- **The BH family is fixed now:** m = 11 (10 prior + #11). The adjusted p is reported, not required (rule 6).
- **#11 is the only confirmatory claim.** #12 is descriptive: one figure, no inference.
- **Craft Yards is descriptive only,** with no interval on Combine speed.

## Stages
1. **Stage 0 (done, outcome-blind):** counts, eligibility reconciliation and feature reliability (`results/speed-carry-stage0.json`, `results/h2h-stage0.json`). Simulations: `results/speed-carry-sim.json`, `results/h2h-sim.json`.
2. **Stage 1 (game-only, before the lock):**
   - **#11:** compute the pinned outcome's odd/even-week split-half reliability (Spearman-Brown) in the 79-player set, per position.
     - **Stop** if WR is below 0.3.
     - **Re-run the simulation** if WR moves outside 0.72–0.92 or TE outside 0.55–0.85 (±0.10 / ±0.15 around the simulated 0.82 / 0.70). The re-run rewrites the precision table above before the lock.
   - **#12:** compute the WR-level and DB-level split-half reliability of route-adjusted separation on the primary rep set. The draft said "report only, no stop rule". That contradicts WORKFLOW rule 6's outcome gate (≥ 0.3), and the result failed it (see Stage 1 result).
3. **Lock:** Tyler writes and commits `docs/prereg/speed-carry.lock`. Both scripts check it through `notebooks/prereg_lock.py`. It holds:
   - `code_commit`: the commit whose `notebooks/` and `src/` are locked. Stage 2 refuses if either changes afterwards, including imported modules.
   - `carry_idset_sha256`, `h2h_rep_set_sha256` and `h2h_ge1_rep_set_sha256`, all from the Stage-0 results files. Stage 2 refuses if a rebuilt population differs.
4. **Stage 2 (the join):** `SPEED_CARRY_STAGE2=1`, only after Tyler's go-ahead.
   - **Verified:** the refusals with the env var unset and with no lock marker.
   - **Code-commit check verified (2026-11-18):** against commit `24ebd99`. A clean tree passes, while a non-ancestor commit and an uncommitted edit under `notebooks/` are both refused.

## Shuffled-outcome dry run (2026-11-20, before the lock)

All three Stage-2 paths ran end to end on the real data with outcomes deliberately scrambled. The Combine-to-game link is broken by construction, so the dry run reveals nothing about any result.
- **How it's built:** `notebooks/prereg_dryrun.py` sets `SPEED_CARRY_DRYRUN=1`, which refuses if `SPEED_CARRY_STAGE2` is also set. Each script has one mandatory scramble point, a seeded derangement (seed 20261120) applied inside the outcome builder:
  - #11: player outcomes across players within position;
  - #12: separation across reps within route;
  - the queue: rep owners across same-position players.
- **Where outputs go:** only to the four `*-dry-run.json` names, through an allowlist. 21 tests in `tests/test_prereg_dryrun.py`.
- **Derangements:** zero fixed points everywhere, except one in the #12 ≥ 1-attempt set, where one route has a single rep. That's reported in the JSON.
- **Result:** no data-loading, join, shape or runtime bugs, and nothing was changed because of an output. All estimates are finite.
- **Sizes and runtimes:**

| Script | Runtime | Output size |
|---|---|---|
| #11 | 30 s | 27 KB |
| #12 | 29 s | 3 KB |
| Queue | 41 s | 6 KB summary; 3.1 MB cards (3,248 cards) |

  - The cards file isn't committed.
  - **Size rule:** if the real cards file exceeds 5 MB, the band arrays drop to every second grid step.
- **What the dry run doesn't exercise:**
  - #12's jackknife under cluster-correlated noise (the within-route scramble breaks the clusters);
  - comparability across sensitivities, because each table is scrambled independently.

## Critic review (2026-11-18): needs fixes, all applied
- **Lock:** it now covers all of `notebooks/` and `src/` through `code_commit`, plus id-set and rep-set hashes, in a shared `notebooks/prereg_lock.py`. The out-of-repo deployment cache is removed; the deployment sensitivity builds from raw data.
- **H2H wording:**
  - A wholly negative interval now gets a "negative" row instead of being labelled "bounded".
  - The bound uses the less flattering of the raw and calibrated gaps.
- **Rule 1 reporting:**
  - #11 now computes the draft-pick and NGS quantities it promised.
  - #12 has a draft-pick/NGS sensitivity, and its rule 1 status goes to Tyler.
- **Pinned in code:** the Speed Carry metric, the sign-flip rule and both BH p-values.
- **Descriptive only:** the SD ratio, now with class FE, and the 99.5% interval.
- **Doc:**
  - Stage 1 thresholds are now explicit.
  - The usage-selection risk is added, as is the statement that no per-position interval is reported.
  - The method table lists all 8 methods.
  - The untraceable 2023 count is replaced.
- **The design statistician corrected one fix of mine.** On a sign flip, R4 stays R4: R5 would assert a bound R4 hasn't shown.

## Known risks
- **Crowding and "fast players are fast."** The likeliest result under a literature-scale effect is R2, which leaves this risk where it is. The football value has to come from the decision framing (rookie weeks 1–8, roles that hide speed) and the film, not from the number.
- **The outcome reliability is approximate.** The simulation used scalars from a slightly different population and scale. Stage 1 fixes this.
- **Not simulated:** the SD-ratio precision and the rookie-season standardisation. The deployment-adjusted cell reuses the unadjusted ICC.
- **The 99.5% percentile interval rests on about 5 draws per tail.**
- **Class FE has 3 levels.** TE has only 5 players in 2025.
- **No per-position inference is coded.** No WR-only or TE-only interval will be reported for #11. TE n is 21.
- **Selection on usage.** The ≥ 10-vertical-route rule selects players who run vertical routes, and that usage correlates with speed (Phase C part 2, r 0.17). This restricts range on both sides and biases r toward zero. The deployment sensitivity doesn't address it. Stage 1 reports the Combine-speed distribution of included vs excluded WR/TE (as Pull Burst did). That is a usage look, not an outcome look, and it's disclosed.
- **The 99.5% interval is descriptive.** No wording row uses it.

## Where to look for more
- `docs/angles-reframe.md`
- `notebooks/speed_carry_stage2.py`
- `notebooks/speed_carry_sim.py`
- `notebooks/h2h_stage2.py`
- `notebooks/h2h_sim.py`
- `results/speed-carry-*.json`
- `results/h2h-*.json`
