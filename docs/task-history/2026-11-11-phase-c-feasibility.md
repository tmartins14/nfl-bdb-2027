---
title: Phase C feasibility sprint
status: done
started: 2026-11-11
completed: 2026-11-11
repo: nfl-bdb-2027
area: notebooks, results
related_prs: []
related_docs: [docs/angles.md, docs/WORKFLOW.md, docs/research/2026-11-phase-a.md]
tags: [phase-c, feasibility, preregistration]
---

# Phase C feasibility sprint

## Summary

A quick test of each Phase B angle against the baseline (draft pick + NGS athleticism score), in two stages. Stage 1 runs the gates that use no Combine-to-outcome link: outcome reliability, the count fixes and a reproduction of the public audit's feature reliability. Stage 2 runs one analyst per angle. The clerk compiles a scoreboard for the Nov 24 decision. Everything below the "Pre-registration" heading was fixed on 2026-11-11, before any outcome value was computed.

## Context

Phase B (`docs/angles.md`) left 3 angles and 4 primary tests. Power is the binding constraint, so most results will be estimates with intervals, not discoveries.

## Pre-registration (locked 2026-11-11)

### Questions
| Test | Group | Question |
|---|---|---|
| A1 Indy Twin | DB | Does Combine max acceleration (A0) predict per-target ball-flight gain beyond pick + NGS + Combine max speed (S0)? |
| A2 Indy Twin | WR | Does Combine A0 predict per-route `separation_at_pass_forward` beyond pick + NGS + S0? |
| B Mirror Lag | OL | Does faster lateral reversal in the five-yard wave predict a lower pressure-allowed rate on long dropbacks beyond pick + NGS + weight + T/G/C? |
| C Gauntlet Retention | WR | Does speed held through the gauntlet predict YAC over expected per reception beyond pick + NGS + forty top speed? |

### Shared rules
- REG season only. Drafted players only. Combine position group from `combine_results.combine_position`.
- **Context adjustment:** fit a play-level model of the outcome on context covariates only (no player or Combine features), using all players' plays. A player's outcome is the mean of their play-level residuals.
- **Outcome reliability:** odd/even-week split-half of the player outcome, Pearson across players at the planned threshold, Spearman-Brown corrected. **Floor 0.3 for every test** (Tyler, Nov 11). Below it, the test dies before any Combine feature is joined.
- **Effect:** OLS of player outcome on baseline + feature, standardised. Report partial r with a 95% bootstrap interval (players resampled, 2,000 draws) and its p-value. Leave-one-class-out (2023/2024/2025) RMSE, baseline vs baseline + feature, per fold.
- **Kill rules** (from `docs/angles.md`): feature reliability below 0.6; partial r below 0.15; out-of-class error not improved in at least 2 of 3 folds; and C only, n below 45.
- **FDR family:** the 4 tests, BH at q = 0.05. A test that dies at a pre-outcome gate counts as p = 1.

### Per-test settings
- **A1 DB outcome:** separation at `pass_forward` minus distance to the receiver at `pass_arrived`, per target where the DB is the nearest defender at `pass_arrived`. Context: air time, `team_coverage_man_zone`, pass depth. Threshold ≥ 15 such targets.
- **A2 WR outcome:** `separation_at_pass_forward` per route. Context: `route_ran`, `team_coverage_man_zone`, `cushion`. Threshold ≥ 50 routes.
- **B OL outcome:** `pressure_allowed` on pass-block snaps with `dropback_duration` **≥ 2.5 s** (Tyler, Nov 11), excluding plays with `unblocked_pressure`. Context: dropback duration, `pass_rushers_encountered`, `lined_up_position`. Threshold ≥ 50 such snaps.
- **C WR outcome:** `yards_after_catch − expected_yards_after_catch` per reception on **all routes**, **k ≥ 10 receptions** (Tyler, Nov 11). Context: `route_ran`, `separation_at_pass_forward`. Forty top speed is a covariate, not a ratio denominator.
- **A0 / S0:** an A-S envelope across all of a player's Combine drills, acceleration from ds/dt on speed (not the `a` column), coordinates on a common 1/60-yd grid. A0 reliability from an odd/even split across drills.

### Why the C route set changed
Phase B planned crossers with k ≥ 15. A count of receptions per drafted Combine WR (no YACOE values) gave 17 WRs on crossers, 31 on in-breaking routes, 45 on all routes at k ≥ 15 and 54 at k ≥ 10. Crossers would have died at the n ≥ 45 gate, so Tyler chose all routes at k ≥ 10. The crosser-specific story is lost; route family enters as context instead.

## What was done

### 2026-11-11 — Pre-registration
Settings above fixed with Tyler before Stage 1.

### 2026-11-11 — Stage 1 gates
- **Outcome reliability** (`results/phase-c-outcome-reliability.json`), Spearman-Brown odd/even-week r with 95% interval:
  - A2 WR separation: 0.54 [0.02, 0.79], n = 58. **Pass.**
  - C WR YACOE: 0.44 [0.09, 0.68], n = 45. **Pass.**
  - B OL pressure allowed: 0.24 [−0.07, 0.56], n = 62. **Fail: Mirror Lag dies, p = 1.**
  - A1 DB: **infeasible as specified.** Game tracking holds only Combine players (156/318/448 per season), so the nearest defender to the target can't be identified. Counts as p = 1 unless Tyler approves a redefinition (no DB outcome value has been computed).
- `unblocked_pressure` is a rusher-side field, so B excluded whole plays with any rusher flagged (496 rows). OLS was numpy `lstsq` (statsmodels isn't in the venv); B used a linear probability model.
- **Audit reproduction** (`results/phase-c-audit-repro.json`, drafted players, forty only): tracked 10–40 vs official r 0.88–0.99 by group (lead 0.95); first-10 vs official 10-yd split −0.06 to 0.34 (lead 0.28); top-speed retest 0.88–0.97 (lead 0.89–0.98); peak start-acceleration retest DB 0.43, DL 0.63, OL 0.67, TE 0.16, WR −0.20 [−0.41, 0.26] (leads DB 0.26, DL 0.65, WR 0.02). 677 of 793 forty clips open already moving, so the true start isn't observed; the first-10 numbers depend on the trim point. 319 drafted players have a tracked forty.
- **Counts** (`results/phase-b-counts.json`, new keys): one row per player-play confirmed; drill-name variants merged; the 2024 DB 45° recordings are 5.9 s against 11.5 s (2023) and 10.0 s (2025).

### 2026-11-11 — Stage 2 feature definitions (fixed before any feature–outcome join)
- **A2 A0/S0:** per player, pool frames from all Combine drills; speed from `s`; acceleration as ds/dt on a 5-frame centred moving average of `s`. Bin speed in 0.25 yd/s bins from 3 yd/s up; keep the top 2 accelerations per bin; fit `a = A0 · (1 − s/S0)` by OLS. A0 reliability: refit on drills alternately assigned (sorted by drill name) to two halves; Spearman-Brown on the halves.
- **C gauntlet retention:** per gauntlet attempt, the median speed over the frames between the first and last frame at ≥ 80% of that attempt's peak speed; averaged across attempts. ICC across attempts, attempts paired in time order, direction checked. Forty top speed is a covariate.
- **Effect population:** every drafted WR meeting the outcome threshold on complete cases. The split-half per-half requirement doesn't apply here.

### 2026-11-11 — Stage 2 results and scoreboard
- **A2** (`results/angle-a2.json`): A0 split-half Spearman-Brown 0.39 [0.06, 0.62], n = 77, below 0.6. **Killed at the feature gate**; no outcome joined. A0 barely varies across WRs (SD 0.46 on a mean of 8.8 yd/s²).
- **C** (`results/angle-c.json`): effect population n = 44, below 45. **Killed at the n gate**; no feature or outcome value computed. 49 WRs meet the reception and NGS rules, all have a tracked gauntlet, and 5 have no tracked forty (1 of those 5 has an official forty). The Nov 11 pre-registration count of 54 was on all receptions; complete cases give 49.

| Test | Group | Died at | Value | p for FDR |
|---|---|---|---|---|
| A1 Indy Twin | DB | Outcome can't be built | game tracking holds Combine players only | 1 |
| A2 Indy Twin | WR | Feature reliability | 0.39 [0.06, 0.62] < 0.6 | 1 |
| B Mirror Lag | OL | Outcome reliability | 0.24 [−0.07, 0.56] < 0.3 | 1 |
| C Gauntlet Retention | WR | Sample size | n = 44 < 45 | 1 |

No Combine feature has been joined to a game outcome in this repo yet, so every option for Phase D is still clean of outcome peeking.

### 2026-11-11 — Decision: rescue C, plus a short ideation round (Tyler)
- **C amended (locked before any feature or outcome value):** the speed covariate becomes **gauntlet peak speed**, the max of 5-frame smoothed `s` across the player's gauntlet attempts, replacing forty top speed. Effect population: 49 WRs. Everything else in C is unchanged. This is test **C′**; it replaces C in the FDR family, which doesn't grow from this change.
- **Mini Phase B:** the ideator proposes angles built only on features that repeat in `results/phase-c-audit-repro.json` (top speed in every group; start acceleration for DL and OL). Any new test adds to the FDR family.
- **A1** stays p = 1 unless Tyler approves a redefinition.

### 2026-11-11 — C′ result (`results/angle-c-prime.json`)
- n = 49. Retention ICC(2,1) 0.76 [0.58, 0.87] on 43 players with two attempts. **Passes every kill rule.**
- Partial r of retention beyond pick + NGS + gauntlet peak speed: **0.27 [−0.01, 0.51], p = 0.073.**
- Leave-one-class-out RMSE, baseline → + retention: 2023 0.756 → 0.862 (worse), 2024 0.591 → 0.549, 2025 0.865 → 0.811. 2 of 3 folds improve.
- **FDR:** with A1, A2 and B at p = 1, BH at q = 0.05 needs p ≤ 0.0125 for a lone hit, so **C′ is not a discovery.** It is the only test with an estimate, and its interval just includes 0.
- Watch-outs: retention and gauntlet peak speed correlate at 0.81, so the retention coefficient (0.42) sits beside a negative peak-speed coefficient (−0.20), which looks like suppression. The context model explains almost nothing (R² = 0.002). The catch-point speed ratio check is −0.17 [−0.39, 0.09], the opposite sign to the hypothesis.

### 2026-11-11 — Critic on C′: weak
- **Blocker:** retention is mostly a speed level, so the ICC of 0.76 is the reliability of that level. The partial r tests retention net of peak speed, whose reliability may be near 0. Check: the ICC of the retention-on-peak residual across attempts, which uses no outcome.
- **Major:** pooled, n-weighted out-of-class RMSE gets worse with retention (critic's arithmetic: 0.739 → 0.766), and the 2023 fold that gets worse is the largest.
- **Major:** the amendment was outcome-blind but changed the estimand: the speed control now comes from the same drill and frames. A smaller rescue existed: using the official forty for the 1 WR who has one gives n = 45 with the original covariate. Treat it as a substantive amendment.
- **Major:** the C script was edited into C′, so `angle-c.json` had no producing code. Fix: a variant switch in the script.
- **Major:** at n = 49 the detectable r is about 0.41 (α .05), so the test could neither find nor rule out 0.27.
- **Critic's call for Nov 24:** limits-section estimate in the gate table, not the primary angle. It moves up only if the residual ICC is at least 0.6, the zero-order YACOE–retention r is near the partial, and pooled LOCO improves. It dies if the residual ICC is below 0.3.

### 2026-11-11 — C′ follow-up checks (`results/angle-c-prime-checks.json`)
- Retention on per-attempt peak speed: R² 0.63. **ICC(2,1) of the residual: 0.39 [0.09, 0.62]**, 43 players. Per-attempt peak speed ICC 0.67 [0.49, 0.79].
- Zero-order, n = 49: outcome vs retention 0.23 [−0.04, 0.48]; outcome vs gauntlet peak 0.10 [−0.20, 0.39]. The zero-order r is close to the partial, so this isn't pure suppression.
- Pooled LOCO RMSE: baseline 0.739, + retention 0.766 (worse).
- **Status: limits-section estimate,** by the critic's rule (residual ICC between 0.3 and 0.6, pooled LOCO worse). Not a primary angle.
- `notebooks/phase_c_angle_c.py` now takes a `C` / `C_PRIME` argument and reproduces both result files. `angle-c.json` gained one key (1 of the 5 WRs without a tracked forty has an official forty). Reruns differ only at about 1e-15 in floats.

### 2026-11-11 — Mini Phase B: six candidate angles (ideator, not yet pruned)
Built only on features that repeat (top speed in every group; start acceleration for DL 0.63 and OL 0.67). All n values are the ideator's estimates from ceilings, not computed intersections.

| Rank | Angle | Group | Feature | Outcome | Est. n | Outcome reliability |
|---|---|---|---|---|---|---|
| 1 | Get-Off Twin | DL | Forty peak start accel | Mean `player_get_off` per rush (secondary: pressure per rush) | 55–60 | Not run |
| 2 | Vertical Speed Premium | WR | Forty top speed | Separation on GO/POST/CORNER/WHEEL, ≥ 15 routes, with a short-route contrast | 50–55 | 0.54 on all routes |
| 3 | Kick-Slide Start | OL | Forty peak start accel | Mean `peak_pressure_probability_allowed` per pass-block snap | ~55 | Not run |
| 4 | Runway Speed | WR | Forty top speed | YACOE (overlaps C′) | 49 | 0.44 |
| 5 | Chase-Down | DB | Forty top speed | Tackle or assist per explosive play | ~60 | Not run |
| 6 | Pursuit | DL | Forty top speed | Tackle + assist per run snap | — | Descriptive only |

Orchestrator flags:
- **Get-Off Twin** is on the ground Tyler dropped Second-Effort for: a public notebook already reports DL split vs game get-off (r 0.67, 0.35 with weight held fixed).
- **`player_get_off`** selects on the outcome (NA when the rusher never crosses the line).
- **Angles 3 and 4** use model outputs (`peak_pressure_probability_allowed`, `expected_yards_after_catch`) that may already embed player speed.

**Tyler, Nov 11:** Vertical Speed Premium (WR), Kick-Slide Start (OL) and Get-Off Twin (DL) go to a critic prune and then an outcome-reliability gate. C′ stays a limits-section estimate.

### 2026-11-11 — Critic prune of the three new angles (verdict: weak)
- **Vertical Speed Premium (WR): keep-modified.**
  - Primary test is the within-player contrast: mean vertical residual (GO/POST/CORNER/WHEEL) minus mean short residual (HITCH/SLANT/OUT/FLAT), ≥ 15 routes in each.
  - Context: `route_ran`, man/zone, time to throw. **No `cushion`** (it responds to speed reputation, so it sits between feature and outcome).
  - Feature: forty top speed. Covariates: pick, NGS, **official forty**.
  - The deep-only main effect gets an interval only.
  - Selection check (outcome-blind): top speed vs vertical-route share.
- **Kick-Slide Start (OL): keep-modified, conditional on an outcome audit.**
  - `peak_pressure_probability_allowed` is undocumented in the repo. Cut if the host model uses player-level speed or athlete priors, or if the value barely varies across OL on the same play.
  - Feature: early forty acceleration. Covariates: pick, NGS, weight, **official ten-yard split**.
  - Dropback-duration bins in context.
- **Get-Off Twin (DL): cut as a primary test, critic's recommendation.**
  - It restates a public result.
  - Like-for-like transfer gets intervals only by the project's rule.
  - If kept as a gate-table row: the denominator is dropbacks with `blitzing` TRUE, and a rush scores 1 only if `player_get_off` is non-null and ≤ the median. Tyler's choice to keep it stands until he says otherwise.
- **Kill rules for all three:**
  - Feature retest ≥ 0.6 **on the residual** after the angle's covariates (the C′ lesson).
  - Pooled n-weighted LOCO RMSE strictly below baseline.
  - n ≥ 45; outcome reliability ≥ 0.3; partial r ≥ 0.15.
- **FDR: extend the family** to 6 or 7, because the angles were chosen after family 1's results. A lone hit then needs p ≤ 0.0083 (m = 6) or 0.0071 (m = 7). The detectable partial r at n = 50 is about 0.48 at that α (critic's arithmetic).

### 2026-11-11 — Outcome-blind checks (`results/phase-c-new-angle-checks.json`)
| Angle | Residual ICC(2,1) [95% CI] | Raw ICC | Complete-case n | Verdict |
|---|---|---|---|---|
| Vertical Speed Premium (WR): top speed net of NGS + forty | 0.69 [0.52, 0.81] | 0.87 | 46 | **Pass**, goes to outcome gate |
| Kick-Slide Start (OL): early accel net of NGS + weight + 10-yd split | 0.51 [0.24, 0.65] | 0.61 | 45 | **Killed, p = 1** |
| Get-Off Twin (DL): same feature and covariates | 0.53 [0.28, 0.72] | 0.57 | 44 | **Killed, p = 1** (also below n 45) |

- **WR selection check:** top speed vs vertical-route share r = 0.17 [−0.01, 0.36]; 0.29 [0.10, 0.46] among WRs with ≥ 50 routes. Included and excluded WRs don't differ in top speed (−0.08 [−0.20, 0.06]).
- **Kick-Slide audit, moot now:** the probability varies within play (median within-play SD 0.06 against 0.19 between plays) but correlates 0.91 with the `pressure_allowed` rate at player level.
- **Data notes:**
  - `blitzing` is TRUE on 95% of DL rows, so it means "rushing".
  - 73 players' forty attempts carry labels other than 1/2. The audit repro paired by label 1 vs 2 and dropped them; these checks pair by time order.
- **FDR family is now 7:** A1, A2, B, Kick-Slide and Get-Off at p = 1; C′ at 0.073; VSP pending. A lone hit needs p ≤ 0.0071.

### Vertical Speed Premium spec (locked 2026-11-11, before any separation value is joined to a Combine feature)
- **Rows:** REG season, drafted Combine WRs, non-null `route_ran` and `separation_at_pass_forward`. Vertical = GO/POST/CORNER/WHEEL; short = HITCH/SLANT/OUT/FLAT. All other routes are dropped.
- **Context model,** per family, on all players' rows: separation ~ `route_ran` + `team_coverage_man_zone` + seconds from snap to `pass_forward`. Time to throw comes from game-tracking events where the WR is tracked, else from the play's `dropback_duration`; the analyst reports how many rows use each.
- **Outcome:** player mean vertical residual minus mean short residual, with ≥ 15 routes in each family. Reliability is the odd/even-week split of this difference, with ≥ 7 routes per family per half. Floor 0.3.
- **Feature:** mean `top_speed` over forty attempts (`attemptFeatures`). Covariates: pick, NGS, official `forty`.
- **Effect:** partial r with 95% bootstrap CI and p. Pooled n-weighted LOCO RMSE must be strictly below baseline. n ≥ 45, partial r ≥ 0.15. The deep-only main effect gets an interval only.

### 2026-11-11 — VSP outcome gate (`results/phase-c-vsp-outcome-reliability.json`)
- **Premium reliability:** 0.59 [0.21, 0.79], 58 WRs. **Pass** on the point estimate; the lower bound is under 0.3.
- **Descriptive context:** vertical-only 0.49 [0.18, 0.69]; short-only 0.59 [0.23, 0.78].
- **Population:** 60 drafted WRs have ≥ 15 routes in each family.
- **Time to throw:** 99.9% of drafted-WR rows take it from tracking events. It agrees with `dropback_duration` at r 0.99 where both exist.
- **Context R²:** vertical 0.11, short 0.17.
- **Effect test not run yet.** It waits for Tyler's go-ahead.
- **Effect population (Tyler, Nov 11):** ≥ 2 tracked forty attempts, the population the feature reliability was measured on. Expected n = 46.

### 2026-11-11 — VSP effect test (`results/angle-vsp.json`): killed
- **n = 46** (19 / 13 / 14 by class 2023 / 2024 / 2025).
- **Partial r of top speed:** **−0.31 [−0.54, 0.00]**, t-test p = 0.043, two-sided. **The sign is opposite to the hypothesis**, so the partial r ≥ 0.15 rule fails.
- **Zero-order:** −0.22 [−0.48, 0.11].
- **Pooled LOCO RMSE:** 0.4234 → 0.4228. It technically improves, but 2 of 3 folds get worse.
- **Deep-only main effect** (interval only): 0.02 [−0.21, 0.27]. Top speed doesn't move deep-route separation at all.
- **Possible explanation, not a claim:** the negative premium comes from short routes, and `cushion` was removed from context because defences give fast WRs room. More cushion would raise short-route separation for fast WRs. This is untested; testing it would add a fork.
- **BH across the family of 7:** C′ and VSP both adjust to 0.26. **No discoveries.**

### Final Phase C scoreboard
| Test | Group | Outcome | p for FDR | BH-adjusted |
|---|---|---|---|---|
| A1 Indy Twin | DB | Outcome can't be built | 1 | 1 |
| A2 Indy Twin | WR | Feature doesn't repeat (0.39) | 1 | 1 |
| B Mirror Lag | OL | Outcome doesn't repeat (0.24) | 1 | 1 |
| Kick-Slide Start | OL | Feature doesn't repeat net of stopwatch (0.51) | 1 | 1 |
| Get-Off Twin | DL | Feature doesn't repeat net of stopwatch (0.53) | 1 | 1 |
| C′ Gauntlet Retention | WR | 0.27 [−0.01, 0.51]; residual feature reliability 0.39; pooled LOCO worse | 0.073 | 0.26 |
| Vertical Speed Premium | WR | −0.31 [−0.54, 0.00], wrong sign; deep-only 0.02 | 0.043 | 0.26 |

### 2026-11-11 — Reproducibility fix
- Polars `group_by` returned groups in random order, so seeded bootstraps resampled different players on each run.
- Every `notebooks/phase_c_*.py` now pins row order (`maintain_order=True`, sorts on `nfl_id`), and every script's output is byte-identical on rerun.
- No point estimate or gate verdict changed. Bootstrap interval bounds moved by up to about 0.03, and the intervals above are updated to the stable runs.

## Outcome

Phase C is done, with no discovery in the 7-test family (scoreboard above).
- Two tests reached an effect estimate:
  - C′ is weak and positive.
  - Vertical Speed Premium has the wrong sign.
- The gate results themselves are the strongest output: which Combine tracking numbers repeat, and which game outcomes repeat. This is the Scout's Trust Index material.
- Next is Phase D (Tyler, Nov 23–24). Choose between building the entry around the gate table with C′ and VSP as estimates, or a different angle under a new pre-registered family.

## Where to look for more
- `docs/angles.md` — the angles, confounds and kill rules
- `results/` — `phase-c-*.json` and `angle-*.json` once written
