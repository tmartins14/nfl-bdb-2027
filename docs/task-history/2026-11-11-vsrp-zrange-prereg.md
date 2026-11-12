---
title: VSRP and Z-Range pre-registration
status: done
started: 2026-11-11
completed: 2026-11-11
repo: nfl-bdb-2027
area: docs, notebooks, results
related_prs: [12]
related_docs: [docs/task-history/2026-11-11-phase-c-feasibility.md, docs/angles.md, docs/WORKFLOW.md]
tags: [preregistration, wr, vsrp, z-range]
---

# VSRP and Z-Range pre-registration

## Summary

A pre-registration for two WR ideas. **Vertical Speed Respect Premium (VSRP)** asks whether Combine tracked top speed earns a receiver extra cushion from NFL defences, beyond draft pick, the NGS athleticism score and the official forty. **Z-Range** measures how widely a receiver is used across alignments (outside, slot, tight or backfield). It's a supporting metric next to VSRP, plus one Combine-link test that runs only if a tracked braking feature first proves it repeats. Z-Range measures usage, not performance, so a judge may not count it as "game performance"; VSRP is the headline. The rules below were locked by Tyler on 2026-11-11, before any cushion or alignment value was joined to a Combine feature.

## Context

- Phase C ended with no discovery in a family of 7 tests (`docs/task-history/2026-11-11-phase-c-feasibility.md`).
- Vertical Speed Premium (VSP) came out with the wrong sign: fast WRs had relatively more separation on short routes than on vertical ones (−0.31 [−0.54, 0.00]). `cushion` had been removed from VSP's context because defences may give fast WRs more room.
- **Disclosure:** VSRP was conceived after seeing VSP's result. It is a new hypothesis, not a rescue of VSP, and the writeup must say so. Its evidence counts only from the tests below.
- Tyler prefers the format past winners used: a named, actionable metric with a positive finding and a strong hero visual. Cushion fits that and is a direct NFL game measurement, so it satisfies the "link Combine tracking to game performance" rule.
- Z-Range comes from Tyler's scouting view: top receivers (Drake London, Jaxon Smith-Njigba, CeeDee Lamb) line up anywhere, which helps a coach scheme them open. "Z" is a nod; in most playbooks the Z is the flanker and the line-up-anywhere role is the "move" receiver. Z-Range is a working name.

## Pre-registration (locked 2026-11-11, Tyler)

### Questions
| Test | Group | Question | In FDR family? |
|---|---|---|---|
| **R1 VSRP** | WR | Does Combine tracked top speed predict context-adjusted cushion beyond pick + NGS + official forty? | Yes |
| **Z1 Z-Range link** | WR | Does a Combine tracked braking feature predict Z-Range beyond pick + NGS + height + weight? Runs only if the feature passes its gate. | Yes |
| S1 Conversion | WR | Does a player's cushion over expected go with more short-route separation? | No, interval only |
| S3 Respect by alignment | WR | Is R1's effect similar in the slot and outside? | No, interval only |
| S4 No drop-off | WR | Is a player's separation similar in the slot and outside? | No, descriptive |

### Shared rules (carried from Phase C)
- REG season only. Drafted players with `combine_position` = WR. Rows with `play_nullified_by_penalty` excluded.
- **Context adjustment:** a play-level OLS of the outcome on context only, fit on all players' rows (no player or Combine features). A player's outcome is his mean residual.
- **Outcome reliability:** odd/even-week split-half, Pearson across players, Spearman-Brown corrected, 95% player-bootstrap interval. **Floor 0.3.** Below it the test dies before any Combine feature is joined.
- **Effect:** OLS of player outcome on baseline + feature, standardised. Partial r with a 95% bootstrap interval (2,000 player resamples, seed 20261111) and a two-sided t-test p. Pooled n-weighted leave-one-class-out RMSE across 2023/2024/2025.
- **Kill rules:** n below 45 kills the test outright, with no rescue decision; partial r below +0.15 (the sign must match the hypothesis); pooled LOCO RMSE not strictly below baseline.
- **FDR: one family of 9,** the Phase C 7 plus R1 and Z1, BH at q = 0.05. This is the family that decides a discovery. R1 tests VSP's own after-the-fact explanation on the same WRs with the same feature, so a separate family of 2 would be a forking path. A test that dies at a gate counts as p = 1. A lone hit needs p ≤ 0.0056. The family-of-2 adjustment may be shown, labelled as secondary.
- **Reproducibility:** row order pinned (`maintain_order=True`, sorts on `nfl_id`), floats rounded to 6 decimals, output byte-identical on rerun.
- Data read through `bowl.paths.rawDataDir()`. Scripts print a few lines and write JSON to `results/`.

### R1 VSRP settings
- **Rows:** WR route snaps (non-null `route_ran`) with `lined_up_position` WR or SLOT_WR and non-null `cushion`. TE and backfield snaps are dropped: `cushion` is missing on 18% of TE and 100% of RB/FB snaps.
- **Missing cushion** (checked 2026-11-11 on all drafted Combine WR route snaps, no Combine join): 5% overall, 1.2% outside, 9.1% slot. By down 4–6%. Zone 5.8%, man 3.1%. Null rows are dropped. A sensitivity run adds each player's null share as a covariate.
- **Outcome:** context-adjusted `cushion`, player mean residual. Threshold ≥ 50 such snaps per player; reliability halves need ≥ 20 each.
- **Context covariates:**
  - `lined_up_position` (WR / SLOT_WR)
  - on vs off the line (defined under Z-Range)
  - `receiver_alignment`
  - `down` and `yards_to_go`
  - yards to the end zone, binned 1–10 / 11–20 / 21–50 / 51+
  - score difference
  - `quarter`, plus a prevent flag: 4th quarter with the defence leading by 9 or more
  - `in_motion_at_ball_snap`
  - defensive team-season
- **Left out of context on purpose:**
  - **`team_coverage_man_zone` and `team_coverage_type`.** Coverage choice may itself be the defence's response to speed (press man vs off zone), so controlling for it could hide the effect. A sensitivity run adds them back. It's reported next to the primary and can't rescue a null primary.
  - **Offensive team-season.** It would absorb the player's own signal.
  - **Field vs boundary.** Nothing in the data gives the ball's hash position.
- **Reading:** alignment is partly a result of speed (fast WRs may be kept outside), so R1 measures **respect within alignment**. A sensitivity run without the alignment covariates is reported and doesn't decide anything.
- **Feature:** mean `top_speed` over a player's forty attempts (`attemptFeatures`). Population: ≥ 2 tracked forty attempts, the same population whose feature reliability Phase C measured.
- **Baseline covariates:** `draft_overall_pick`, `ngs_athleticism_score`, official `forty`.
- **Expected direction:** positive. Faster than his forty and draft slot suggest means more cushion.
- **`cushion` definition** (competition data page, read 2026-11-11): "Pre-snap distance in yards between the receiver and their primary coverage defender."
  - **Settled:** it's in yards, it's measured before the snap, and it uses the receiver's primary coverage defender, not just the nearest defender.
  - **Not documented:** the exact frame, how the primary defender is chosen in zone, and what makes it null. The likeliest reading is that null means no primary defender was assigned, which fits the much higher null rate in the slot.
  - **What this means for R1:** a fast WR's room mostly shows up as a larger value, not as a null, so the outcome isn't cut off at a distance. The remaining risk is that defences leave fast WRs unassigned more often.
  - **Missingness check, fixed now:** report the correlation between each player's null share and top speed, beyond the R1 baseline, next to R1. If it's above 0.3 in absolute value, R1 is reported with that caveat and the null-share sensitivity run is shown alongside.
- **Line of scrimmage** (same page): `yardline_number` is the distance to the nearest goal line (1–50), and tracking `x` runs 0–120 along the field. That confirms the conversion under Z-Range.

### Z-Range settings
- **Alignment buckets,** per route snap, **3 buckets (locked):**
  - **Outside:** `lined_up_position` = WR.
  - **Slot:** SLOT_WR.
  - **Tight/backfield:** TE, RB or FB.
  - X vs Z (on vs off the line) is **not** a bucket. It mostly follows the formation (which side the TE is on), and on/off-line errors would add range only to outside-heavy WRs. An X/Z split is shown descriptively only.
- **Motion:** snaps with `in_motion_at_ball_snap` TRUE or null are dropped from Z-Range, because `lined_up_position` may be set before the motion.
- **Z-Range:** normalised Shannon entropy over the 3 buckets (0 = always in one spot, 1 = an even split). Threshold ≥ 100 non-motion route snaps. Reliability is the odd/even-week split, floor 0.3.
- **No context adjustment for the primary.** Alignment is a coach's choice, and team-season scheme drives part of it. A sensitivity version subtracts the mean Z-Range of the player's team-season WR room (other Combine WRs only, because those are the only ones tracked) and is reported next to the primary.
- **On vs off the line** (an R1 context covariate and the descriptive X/Z split): the WR's depth behind the line of scrimmage at the `ball_snap` frame of game tracking. Tracking holds Combine players only, so there's no ball frame. The line comes from `yardline_side`, `yardline_number` and `play_direction`, converted to the tracking x-axis (0–120 yd including end zones, 10 yd offset). `yardline_number` is a whole number, so the line carries up to ±0.5 yd error.
  - **The cut** is set in Stage 0 at the low point between the two peaks of all WRs' snap-depth histogram, limited to 0.5–2.0 yd, and falls back to 1.0 yd if there's no clear low point. This reads no outcome.
- **Z1 feature: braking into the first break of the post-corner route drill,** on `POST_CORNER_ROUTE_LEFT` and `POST_CORNER_ROUTE_RIGHT`, the only drill tracked in both directions. Rule, fixed now:
  - **Smoothing:** a centred 5-frame moving mean of `s`. Acceleration = ds/dt on the smoothed speed.
  - **Break frame:** the first local maximum of smoothed speed where speed is at least 80% of that clip's peak.
  - **Entry speed:** smoothed speed at the break frame.
  - **Braking:** the most negative ds/dt in the 1.0 s after the break frame.
  - **Combining:** mean over attempts within each direction; the player feature is the mean of left and right.
  - **Bad clips:** a clip with no qualifying break frame is dropped and counted.
- **Z1 feature gate:** left vs right correlation, Spearman-Brown corrected. Both sides are first residualised on the Z1 baseline (pick, NGS, height, weight) plus entry speed, because braking scales with approach speed.
  - Computed **within each draft class** and pooled by n-weighted Fisher-z, since recording lengths differ by year and would inflate a pooled correlation.
  - Stage 0 reports whether left is always run before right. If it is, that's disclosed as a possible practice or fatigue effect.
  - **Must be ≥ 0.6.** Phase C found braking doesn't carry across different drills (r ≈ 0.07), so this gate may well fail. If it fails, Z1 is p = 1, and Z-Range stays a supporting metric.
- **Z1 baseline:** pick, NGS, `combine_height`, `combine_weight`. Size goes in because bigger receivers are usually kept at X.
- **Expected direction:** positive. Better braking means more alignments.

### Supporting pieces (outside the family, intervals only)
- **S1 Conversion:** player short-route separation residual (HITCH/SLANT/OUT/FLAT; VSP's context model) on player cushion residual from R1. It's largely mechanical, since more cushion at the snap raises separation at the throw. It's never shown without R1 and never counts as a finding.
- **S2 Press snaps: dropped** (critic, 2026-11-11). Picking low-cushion snaps selects on the very thing speed is meant to cause. It would also re-run VSP's deep-only effect (0.02) as a hidden extra test.
- **S3 Respect by alignment:** R1 refit separately on slot and outside snaps (≥ 20 each), with the two partial r values and intervals shown side by side. It keeps only players used in both spots, so it's a narrower group than R1. It's not part of the hero visual.
- **S4 No drop-off:** a player's slot minus outside separation residual (≥ 15 routes each), shown against Z-Range. It only covers players with enough snaps in both spots, which cuts off the low end of Z-Range. That's stated on the chart.

### Stages
1. **Stage 0, counts only, no outcome values.** Players with ≥ 50 cushion snaps and ≥ 2 forty attempts. Players with ≥ 100 route snaps for Z-Range. Players with both post-corner drills tracked, and the left/right run order. Share of WR route snaps with a usable `ball_snap` frame. The snap-depth cut. If R1's count is below 45, R1 is dead.
2. **Stage 1, gates, no Combine-to-outcome link.** Cushion reliability, Z-Range reliability, Z1 braking feature reliability. Results go to Tyler.
3. **Stage 2, effect tests,** only after Tyler's go-ahead on the Stage 1 results. R1 and Z1 (if alive), then S1, S3 and S4.

### Hero visual concept (not built)
"The respect curve": Combine top speed on the x-axis, cushion over expected on the y-axis, one dot per WR, with named players labelled.

### Known risks
- **Power.** R1 likely has about 45–60 WRs. At about 47 WRs with 3 covariates, the governing p ≤ 0.0056 can reliably detect only partial r around 0.50 (critic's estimate; about 0.43 at p 0.025). A real but smaller effect will show as an interval that crosses zero, which is the most likely result.
- **Scheme confounding.** Some defences play off coverage on everyone. Defensive team-season in the context model handles most of this; it can't handle a defence choosing off coverage because of the receiver's reputation, which is the effect itself.
- **Draft pick and reputation.** Defences respond to reputation, and reputation tracks draft pick. That's why pick is in the baseline: VSRP is credited only for speed beyond what the draft slot already says.

## What was done

### 2026-11-11 — Draft written
Drafted from the conversation after Phase C. The only data touched was categorical label sets: WR `lined_up_position` (WR, SLOT_WR, TE, RB, FB), `receiver_alignment` and `in_motion_at_ball_snap` value counts, the game-tracking header (it has an `event` column) and the drill name list. No outcome values were read.

### 2026-11-11 — Critic review: needs fixes, applied
- **Applied:**
  - One family of 9 tests decides a discovery.
  - n below 45 kills a test outright.
  - Power restated at the governing threshold.
  - The cushion definition must be closed before lock. Closed the same day from the competition data page; a missingness check was added.
  - TE and backfield snaps dropped from R1.
  - Prevent flag and binned field position added to the context model.
  - Respect is read as within alignment.
  - Z-Range locked at 3 buckets, with motion snaps dropped.
  - The braking rule and its gate fully specified.
  - The snap-depth cut fixed by rule.
  - Field vs boundary dropped (no data source).
  - S2 dropped.
  - Limits added to S1, S3 and S4.
- **One data check, at the critic's suggestion:** null rates of `cushion` by alignment, down and coverage, on drafted Combine WR route snaps, with no Combine join. Recorded under R1.

### 2026-11-11 — Locked; DB version deferred (Tyler)
- Tyler locked the pre-registration as written.
- A DB mirror (fast DBs allow less cushion) was raised and deferred to keep one position group at a time. DB rows do carry `cushion`: 63 of 97 drafted Combine DBs have ≥ 50 non-null rows. If R1 succeeds, the DB version gets its own pre-registration.

### 2026-11-11 — Stage 0 counts (`results/vsrp-stage0.json`, `notebooks/vsrp_stage0.py`)
Only counts, null flags and tracking x at the snap were read. No outcome value was computed or joined to a Combine feature. 33,274 drafted Combine WR route snaps, REG season.

**R1:**
- **47 WRs** qualify (18 / 15 / 14 by class), against a kill line of 45.
  - 61 have ≥ 50 cushion snaps.
  - 60 have ≥ 2 tracked forty attempts.
- 46 of the 47 have ≥ 20 snaps in each odd/even-week half.
- Median 298 cushion snaps per player.
- **Risk:** the effect test needs pick, NGS and the official forty too, and any of those missing would cost a player. Losing 3 kills R1. Stage 1 counts complete cases before computing anything.

**Z-Range:** 55 WRs with ≥ 100 non-motion route snaps (24 / 17 / 14).

**Z1:**
- 49 WRs have both post-corner sides tracked.
- Most have only 1 attempt per side.
- **Left was run before right for all 49.** Any left/right difference is mixed up with run order, as the pre-registration says to disclose.

**Snap frames:** 99.7% of WR route snaps have a `ball_snap` frame. The line-of-scrimmage convention checks out: median depth is 1.37 yd outside and 1.53 yd slot, and no snaps show a player more than 1 yd past the line.

**On/off-the-line cut: the 1.0 yd fallback.**
- Outside-WR depths have one main peak (about 1.15 yd), with no clear low point between on and off the line.
- Rule details the analyst set and recorded in the JSON: a 3-bin moving mean, and "clear" means the low point isn't at the window edge and is below 0.7× the smaller peak.
- **Reading:** with the whole-yard line spot, on vs off the line is a noisy measure. It stays an R1 context covariate as locked, but it carries little information, and the descriptive X/Z split should be read loosely.

### 2026-11-11 — Stage 1 gates (`results/vsrp-stage1.json`, `notebooks/vsrp_stage1.py`)
No game outcome was joined to any Combine feature.

| Gate | n | Reliability | 95% CI | Verdict |
|---|---|---|---|---|
| R1 complete cases | 47 of 47 | | | R1 alive (kill line 45) |
| Cushion, all drafted WRs | 60 | 0.56 | [0.21, 0.77] | **Pass** (floor 0.3) |
| Cushion, the R1 players | 46 | 0.48 | [−0.04, 0.75] | Pass on the point estimate; the interval reaches below 0 |
| Z-Range | 54 | 0.92 | [0.86, 0.96] | **Pass** |
| Z1 braking, net of baseline + entry speed | 49 | 0.25 | [−0.32, 0.62] | **Fail** (gate 0.6), so Z1 is p = 1 |

**Context and sensitivities:**
- **Context model:** 35,863 rows across all players, R² 0.12.
- **Sensitivity reliabilities** (descriptive):
  - All drafted WRs: with coverage 0.50, without alignment 0.48.
  - The R1 players: with coverage 0.40, without alignment 0.38.
- **Room-adjusted Z-Range:** 0.96, n = 44.
- **Raw left/right braking:** 0.14.
- **Z1 classes:** only the 2023 and 2024 classes ran the post-corner drill.

**Choices the pre-registration didn't fix** (made by the analyst before any values were computed, and listed in the JSON):
- Z-Range needs ≥ 40 snaps per half.
- The "without alignment" sensitivity drops `lined_up_position` and `receiver_alignment` but keeps on/off line. The locked text named all alignment covariates, so this is a small departure and the run is descriptive only.
- `down` is categorical.
- A clip's peak is the maximum of the smoothed speed.
- The smoothing window shrinks at clip edges.
- 3 clips with a cut-off post-break window are kept.
- The room mean uses room-mates with ≥ 20 snaps.

**What this means:**
- **R1 goes to Stage 2.** Its outcome is noisier than hoped: cushion only partly repeats for the 46 R1 players (0.48).
- **That cuts R1's power further.** An outcome that only partly repeats shrinks any true effect toward zero, so a true partial r of 0.5 would show up nearer 0.35. That's below what p ≤ 0.0056 can detect at n = 47, so R1 is unlikely to be a discovery. Its realistic value is an estimate with an interval.
- **Z-Range is very stable** but now has no Combine link, so it's a descriptive metric only.
- **Phase C's new-angle checks already pointed this way:** braking doesn't repeat in Combine route drills.

### 2026-11-11 — Stage 2: R1 VSRP effect (`results/angle-vsrp.json`, `notebooks/vsrp_stage2.py`): dead
Tyler asked for the stages to run until a verdict of dead.

**Effect** (n = 47, 18 / 15 / 14 by class):
- **Partial r of top speed:** +0.10 [−0.15, 0.40], p = 0.52.
- **Zero-order:** −0.02 [−0.28, 0.27].
- **Leave-one-class-out error,** baseline vs baseline + speed:

  | Fold | Baseline | + speed |
  |---|---|---|
  | 2023 | 0.404 | 0.429 |
  | 2024 | 0.314 | 0.327 |
  | 2025 | 0.450 | 0.449 |
  | Pooled | 0.393 | 0.406 (worse) |

**Kill rules:**
- n ≥ 45 passes.
- **Partial r ≥ 0.15 fails.**
- **Pooled error below baseline fails.**

**Missingness check:** null share vs top speed is +0.05 [−0.28, 0.37], below 0.3, so no caveat.

**Descriptive refits** (they can't rescue a null):
- with null share: 0.09
- with coverage in context: 0.12
- without alignment: 0.12

All p ≥ 0.43.

**BH across the family of 9:** R1 adjusts to 1.0. **No discoveries.**

**Per the stop rule,** S1, S3 and S4 were not run, and no variant was tried.

**What this means:** Combine top speed doesn't predict the cushion defences give beyond pick, NGS and the forty. That also counts against the after-the-fact explanation for VSP's wrong sign.

**Choices made by the analyst** (listed in the JSON):
- Null share is computed before null rows are dropped.
- Both variables are residualised on the baseline for the null-share partial correlation.
- The BH inputs for C′ and VSP are read from their result files.

## Outcome

Done. Both tests are dead: Z1 at its feature gate (braking doesn't repeat, 0.25), and R1 at its effect test (+0.10, p = 0.52). The 9-test family has no discovery.
- **What carries forward is descriptive:**
  - Z-Range is a very stable usage metric (0.92).
  - Cushion partly repeats (0.56 across drafted WRs).
- The DB mirror of VSRP stays deferred. With R1 null there is no WR result for it to mirror.
- Next is Phase D (Tyler).

## Where to look for more
- `docs/task-history/2026-11-11-phase-c-feasibility.md` for VSP's spec, result and the shared methods.
- `notebooks/phase_c_angle_vsp.py` and `notebooks/phase_c_vsp_outcome.py` for the context-model and feature code R1 reuses.
- PR [#12](https://github.com/tmartins14/nfl-bdb-2027/pull/12) for Phase C.
