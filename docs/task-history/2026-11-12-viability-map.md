---
title: Viability map
status: in-progress
started: 2026-11-12
completed: ongoing
repo: nfl-bdb-2027
area: notebooks, results
related_prs: [12, 13]
related_docs: [docs/task-history/2026-11-11-phase-c-feasibility.md, docs/task-history/2026-11-11-vsrp-zrange-prereg.md]
tags: [viability, reliability, power]
---

# Viability map

## Summary

An outcome-blind map of where a Combine-to-game link could be detected at all. It covers every position group, three pooled groups, and drafted vs all players. It lists which Combine tracking features repeat beyond the stopwatch, and which game metrics repeat week to week. For each pairing it gives the true effect needed to detect it. **Only one strip is plausibly viable:** Combine forty top speed against in-game speed and burst, in pooled groups (WR+DB, about 95–105 players), needing a true partial r of about 0.43–0.45. Every pairing with a production metric (cushion, targets, separation, YACOE, get-off, pressure) needs a true r of 0.58 or more, which is implausible for Combine measures. No game metric was joined to a Combine feature.

## Context

Nine pre-registered tests (Phase C plus VSRP/Z-Range) found nothing. Tyler asked for a map of viable pairings before any more ideation, and allowed pooling position groups, which the host's "one movement, one position group or one drill" guidance permits.

## What was done

### 2026-11-12 — Combine side (`notebooks/viability_combine.py`, `results/viability-combine.json`)
- **Scope:** 192 usable cells (group × population × drill × feature, with at least 20 players who had 2 attempts). The residual ICC is net of NGS plus the relevant stopwatch times.
- **20 cells repeat at ≥ 0.6:**
  - **Forty top speed** in DB, WR, TE, WR+TE and WR+DB (0.66–0.78).
  - **Forty time to 90% of top speed** in OL, DL and DL+OL (0.64–0.66). Flagged: 85% of forty clips are already moving at the first frame, so the start isn't observed.
  - **Peak deceleration** in the WR gauntlet and the DB 45° back-pedal, all players only, with n of 20–38.
- **What doesn't repeat:**
  - Peak start acceleration repeats nowhere.
  - No shuttle or three-cone tracking feature repeats.
  - Most skill-drill residuals can't be estimated, because many players are missing the three-cone or shuttle time.

### 2026-11-12 — Game side (`notebooks/viability_game.py`, `results/viability-game.json`)
- 98 cells tested; 96 repeat at ≥ 0.3 and 78 at ≥ 0.6. Only OL `pressure_allowed` fails (0.26).
- **Strong:**
  - DL `player_get_off` 0.87
  - WR cushion 0.79
  - WR target rate 0.82
  - WR separation 0.64
  - All game-tracking speed and burst metrics, 0.68–0.97
- **Caveat:** context here was light. Tracking metrics aren't adjusted for role, and WR cushion is 0.79 against 0.56 under the fuller VSRP context. Treat these as upper bounds.

### 2026-11-12 — Cross (`notebooks/viability_map.py`, `results/viability-map.json`)
- **Method:**
  - 119 pairings, matched within group and population.
  - n is estimated as 0.8 × the smaller side, after the 0.77 overlap seen in VSRP.
  - MDE: 80% power at two-sided α 0.005, with 3 baseline covariates.
  - "True r needed" = MDE ÷ √(Combine reliability × game reliability).
- **Best pairings:**

| Group | Combine feature | Game metric | n (est.) | True r needed |
|---|---|---|---|---|
| WR+DB, all | forty top speed | in-game speed / burst | 104 | 0.43 |
| DL+OL, all | forty time to 90% (start-flagged) | in-game speed / burst | 112 | 0.44 |
| WR+DB, drafted | forty top speed | in-game speed / burst | 93 | 0.45 |
| WR+TE, all | forty top speed | in-game speed / burst | 65 | 0.54 |
| WR+TE, all | forty top speed | target rate | 66 | 0.58 |
| WR+TE, all | forty top speed | cushion | 68 | 0.60 |
| DL, all | forty time to 90% | get-off | 58 | 0.64 |
| WR, drafted | forty top speed | separation | 46 | 0.78 |

- **Reading:**
  - Single-group production links need true effects of 0.6–0.9 beyond pick, NGS and the forty. That's why nine tests found nothing.
  - The one plausible strip is **translation:** Combine tracked speed showing up in game tracking speed, beyond the stopwatch, in pooled groups. It matches the host's example theme "tracking metrics against stopwatch times".
  - Even there, the true effect needed (about 0.43) is large.

### 2026-11-12 — Ideation inside the strip (ideator), then critic prune
**Ideator: six angles.**
- **Stopwatch Gap (SG).** Tracked forty top speed beyond the official forty, ten split, NGS and pick → in-game speed ceiling.
- **Open-Field Carryover.**
- **Two Gears.** Combine top speed carries to the game ceiling but not to first-1.5 s burst.
- **Cash-Out Rate.**
- **Hidden Speed.**
- **Shelf Life.**

**Critic** (verdict weak): keep SG as the primary and Two Gears as an interval-only layer; drop the other four.

**Top risks, and how to guard against them:**
- **Pooling WR+DB inflates reliability and lets position confound the link.** Use position fixed effects and standardise within season × position.
- **Year-specific tracking offsets.** Use Combine-year fixed effects and report the sign per class.
- **The residual may only be the shape of the speed curve.** Word the claim as "top-end profile".

**Scoring risk:** game speed is behaviour, not production.

**Critic's expectation:** a true partial r of 0.15–0.30, so 10–35% power at α 0.005.

### 2026-11-12 — SG settling check (`notebooks/viability_sg_check.py`, `results/viability-sg-check.json`)
Outcome-blind. Game ceiling is standardised within season × position. The Combine residual is net of forty, ten split, NGS, pick + undrafted flag, position FE and year FE. Overlaps are exact counts of IDs.

| WR+DB | Overlap n | True r needed |
|---|---|---|
| ≥ 2 clean attempts (end-of-clip drop) | drafted 45 / all 50 | 0.79 / 0.72 |
| ≥ 2 attempts, no drop | drafted 91 / all 100 | — |
| ≥ 1 attempt (feature = mean of available attempts) | drafted 104 / all 114 | **0.48 / 0.45** |

**Reliabilities:**
- Within-position game ceiling: 0.81 drafted and 0.83 all, against 0.92 pooled. Pooling had inflated it, as the critic said.
- Combine residual ICC: 0.70 drafted and 0.71 all, on the no-drop set.
- Two Gears layer: `peak_accel_1p5s` is 0.91 within position.

**The end-of-clip drop is wrong for this drill.** All 178 dropped attempts reach the 40-yard line; their clips end at x = 50.3–52.7. So a peak at the clip end means the player is still accelerating at the line, not a cut-off recording. Top speed is defined within the 40, and those attempts stay in.

**Single-position SG** (WR or DB alone) needs a true r of 0.63–0.69, so it isn't viable.

### 2026-11-12 — Three novelty checks for Stopwatch Gap (Tyler asked for all three)
**1. Novelty scan** (`docs/research/2026-11-12-novelty-scan.md`). Both parts are "known in principle but not quantified from Combine tracking".
- **Closest prior work:**
  - Ferraiola's "Linear Play Speed Adjusted 40" (2024) runs game speed back to a forty, but uses no Combine tracking.
  - Clark et al. (2019) found top speed explains about 94% of forty time.
  - Little & Williams (2005) treat acceleration and top speed as separate qualities.
- **Kaggle 2027 notebooks: titles only.** The notebook bodies wouldn't load for the agent or in Chrome, so content wasn't checked.
- **Titles worth checking by hand:**
  - "Kinematic Translation of Combine Sensor Dynamics" (28 votes)
  - "BDB27 EDA: Combine Tracking Meets NFL Tracking"
  - "Combine Tracking Audit: Speed r=0.95, Start r=0.28" (the known audit)
- **Kill rule:** not triggered, but not fully cleared until those are read.

**2. Clock mis-rank** (`notebooks/sg_misrank.py`, `results/sg-misrank.json`). Combine data only. Covers WR+DB, all players: n = 196.
- **Gap SD:** 0.33 mph.
- **Real-gap share** (beyond attempt noise): **0.38** [0.31, 0.48].
- **Median equivalent gap** among real gaps: **0.050 s** of forty (90th percentile 0.079 s). 19% of all players have a real gap ≥ 0.05 s.
- **Speed-tier disagreement:** 0.28, against 0.16 expected from noise alone.
- **Kill rule** (real share < 0.15 or median < 0.02 s): **alive in all 6 cells.**
- **Caveat:** the gap is fit in-sample, and NGS isn't in this model.

**3. Mock judge** (ideator as a club analyst):
- **Stopwatch Gap:** "half new". Clubs already see NGS Combine top speed next to the forty. What's new is the residual, the noise floor and the out-of-sample test.
- **Two Gears:** "not new", a null with a slogan. Demote it to a limits figure.
- **Scores as pitched:** Football 4/10, uniqueness 5/10.
- **Biggest markdown:** game top speed reads as sensor validation, not performance.
- **Suggested fix:** chain Gap → game speed → separation on vertical targets (WR) or closing on vertical targets (DB). Scored 7/7 with that change.

**Orchestrator note on the judge's fix:**
- **WR link: already tested.** Phase C VSP's deep-only main effect was forty top speed → vertical-route separation beyond pick + NGS + forty. It came out 0.02 [−0.21, 0.27], n = 46.
- **DB link: can't be built.** Phase C A1 couldn't build it, because game tracking holds only Combine players, so the targeted receiver is rarely tracked.
- **So:** the upgrade path is closed by earlier results. Adding it would be a test whose WR answer we've already seen.

### 2026-11-12 — Field scan, evidence standard, crowd-informed ideation
**Field scan and evidence standard:**
- The field scan is in `docs/research/2026-11-12-field-scan.md`. Stopwatch / forty translation is the most crowded cluster, at 45+ notebooks.
- Tyler adopted the estimation standard (WORKFLOW rule 6).

**Ideator: seven angles.**
- **Deployment Dividend:** speed → role index. Board of players deployed against their profile.
- Move Tag (TE).
- Press License (DB).
- Reactive Discount.
- Both Tracked.
- Ceiling Ledger.
- Chase-Down.

**Critic** (verdict weak):
- **Keep Deployment Dividend, conditionally,** pooled WR+DB with Press License as the DB arm.
- Ceiling Ledger as a film-tool layer only. Move Tag gets intervals only (n 42).
- Drop Reactive Discount, Both Tracked and Chase-Down.

**What already undercuts the WR arm:**
- Phase C part 2 already correlated raw top speed with WR vertical-route share: 0.17 [−0.01, 0.36], n 66. So that outcome is no longer outcome-blind.
- VSRP (speed → cushion) was null.

**Guards if it goes ahead:**
- Lock the index components and weights before any join.
- Baseline: pick + undrafted flag, NGS, forty, ten split, position FE and class FE.
- The primary is one pooled partial r. Per-position hierarchical estimates are secondary.
- Disclose it as about the 11th test.

**Critic's expectation:** a true r of 0.05–0.20, and about a 15–25% chance the interval excludes zero (a guess).

**Settling check, outcome-blind:** the locked index's within-position reliability, the exact n, and the true r needed. If that's above about 0.45, it isn't viable.

**Structural note (orchestrator):** every surviving angle is "residual forty top speed → X". That residual is the only Combine tracking number that repeats beyond the stopwatch, and it's small: SD 0.33 mph, with 38% of players beyond noise.

## Outcome

Map built, ideation pruned, settling check and novelty checks done.
- **The only viable-at-the-margin angle is Stopwatch Gap,** WR+DB, all players: n = 114, needing a true r of 0.45 against an expected 0.15–0.30.
- The likely result is an interval that excludes zero at 0.05 but not at the 9–10 test bar.
- **Waiting for Tyler:** pre-register SG + Two Gears, or take the decision to Phase D.
- **My error, corrected:** the map's 0.8 × overlap estimate happened to land close for one-attempt players (104 against an exact 104 drafted). Its pooled game reliabilities were inflated by between-position spread.
- **Open caveats:**
  - n values are estimates, not exact overlaps.
  - Game reliabilities are upper bounds.
  - The DL+OL feature has an unobserved start.

## Where to look for more
- `results/viability-map.json` has every pairing.
- `results/viability-combine.json` and `results/viability-game.json` have the cells and the analysts' choices.
