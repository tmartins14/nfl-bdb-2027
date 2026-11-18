# Phase B reframe: change the question's shape

Nov 18, 2026 · orchestrator (Opus), from the scout, design statistician, ideator and critic. **For Tyler's angle decision, which locks Nov 24.**

## TL;DR

- **The old shape is closed.** Ten pre-registered player-level partial-r tests (beyond draft pick + NGS) were all null (`results/pull-burst.json` `bh`, m = 10). At this sample that shape needs a true r of 0.43–0.6 (`results/viability-map.json`). The reframe changes the estimand, not the feature.
- **Recommended primary: Speed Carry.** How much of a player's Combine forty top speed shows up as his peak speed on vertical routes in games, within position.
  - **Estimand:** a measurement-error-corrected correlation (ρ).
  - **Sample:** WR+TE, n = 91.
  - **Simulated precision:** 95% CI half-width 0.22. If true ρ = 0.3, the interval clears zero 77% of the time.
  - **Status:** it would be **test #11**, and no Combine feature has been joined to game speed yet.
- **Recommended second: Speed Exchange Rate.** A rookie-vs-rookie WR–DB head-to-head that bounds how many yards of separation a Combine speed gap buys.
  - **Sample:** 2,917 reps.
  - **Simulated precision:** half-width 0.28 yd per yd/s. If the true effect is zero, the upper bound lands below 0.5 yd 90% of the time.
  - **Status:** pitched as a bound, not a discovery. It would be **test #12**.
- **Dropped as a test: Craft Yards (separation over expected).** It can't be tested without repeating VSP, which has already been seen. It survives only as a descriptive film layer.
- **Critic's verdict on both survivors: weak.** Both are honest and precise enough. The risk is that judges read Speed Carry as "fast players are fast" (sensor validation) in the most crowded cluster of the field (45+ notebooks).
- **Before the lock**, the critic asks for one game-only check: how much of the between-player spread in vertical-route peak speed is explained by deployment (route mix, depth, alignment, time to arrival). If deployment explains more than about half, Speed Carry measures usage, not transfer.

## Decision for Tyler

**Decided 2026-11-18: option 1.** Tyler approved Speed Carry as primary with Speed Exchange Rate as one bound. The rule 1 exception is now in `docs/WORKFLOW.md`. The deployment check runs next, and its result is below.

| Option | What it means | If chosen |
|---|---|---|
| **1. Speed Carry primary + Speed Exchange Rate as one bound (recommended)** | Story: "What the Forty Buys", with capacity, then how much carries, then what it buys. Craft Yards is descriptive only. | Run the deployment check (game-only), then pre-register #11 and #12 by Nov 24 |
| 2. Speed Carry alone | Simplest. Most exposed to the "sensor validation" and crowding markdown | Same check; one pre-registration |
| 3. Neither; take Phase C's Stopwatch Gap or stop | SG needs a true r of 0.45 (`results/viability-sg-check.json`) | Back to the Nov 12 fork |

**Also needed from Tyler:** WORKFLOW standing rule 1 ("the baseline is draft pick plus NGS") doesn't fit a transfer estimand. Options 1 and 2 need you to restate it for this angle, for example: "the estimand is transfer, not incremental prediction; draft pick is reported, not partialled out". **If you stay silent:** nothing is pre-registered or joined, and the Nov 24 lock slips.

## How this was made

1. **Scout.** Five club decisions, each with a performance (not usage) outcome. The three required items and two of its own.
2. **Design statistician.** Designs for the top three. It ran outcome-blind power simulations on the real Combine feature side (real players, real forty top-speed attempts, real rep and pair structure) with simulated outcomes. Seed 20261118, 2,000 simulations per cell.
   - Code: `notebooks/reframe_game_structure.py` (game side only: counts, labels, variance components; no Combine measurement loaded) and `notebooks/reframe_power_sim.py`.
   - Results: `results/reframe-game-structure.json`, `results/reframe-power-sim.json`.
3. **Ideator.** Names, hero visuals and hooks for the top three. It ran on Opus, not Fable, because Fable needed usage credits (see Friction in the PR).
4. **Critic.** Pruned to two. It checked that the simulator never reads a real game outcome alongside a Combine feature (`reframe_power_sim.py:319,431,501-506`; `reframe_game_structure.py:181-189`), and it re-verified the n and half-widths below.

**Name mapping.** Cells in `results/reframe-power-sim.json` use `A1_`, `A2_` and `R2_` keys. To avoid clashing with the prior family's A1, A2 and B, this doc uses **T-Vert** (`A2_vertical_WR_TE`), **T-Ceiling** (`A1_ceiling_WR_TE_DB`) and **H2H** (`designB_matchups`, `R2_any_aligned|sep_at_fwd|all|WR`).

## Club decisions (scout)

| # | Decision: who, when, what changes | Combine signal | Performance outcome | Scout verdict |
|---|---|---|---|---|
| A | Position coach and coordinator, rookie weeks 1–8: shrink or expand the package ("is the game too fast for him?"). Also the speed prior for roles that hide speed (slot WR, TE) | Forty top speed | Peak speed on vertical routes (GO/POST/CORNER/WHEEL) before the ball arrives. Raw season top speed is sensor validation plus usage | Raw: not football. Conditioned: interesting; best as the measurement backbone |
| B | DC or CB coach in the weekly plan (roll help to a speed mismatch or stay in man); GM at the board (what a speed gap buys in a direct rep) | Forty top-speed gap, WR − DB | Separation at pass_forward when the two are matched | Actionable in principle; n hinges on defender ID |
| C | WR coach and OC in season: option and choice routes for "route runners", clear-outs for "track guys"; pro personnel | Combine speed as capacity | Separation beyond what route, coverage and speed predict | Actionable, but a crowded cluster |
| D | DB coach at rookie camp: press or off | Top speed + 45° back-pedal decel | Separation allowed by cushion bucket | Not actionable (thin n; 2024 back-pedal clips cut short) |
| E | Performance staff: max-velocity exposure, return-to-play | Combine max as ceiling | None in this data (no injury data) | Not football here |

**Objection behind every item:** clubs put GPS on their own players from minicamp. A Combine capacity number keeps unique value only in a rookie's first weeks, and for players whose role never asks for a straight-line max.

## Designs and simulated precision (design statistician)

**Measurement.** Forty top speed has a true within-position SD of about 0.27 yd/s against attempt noise of about 0.09. The reliability of the attempt mean is 0.93–0.99 (`combine_measurement_model`). The constraint is between-player spread, not noise.

| Design | Estimand | Unit, effective n | 95% CI half-width | P(interval clears 0) at true 0.3 / 0.45 / 0.6 | File |
|---|---|---|---|---|---|
| **T-Vert** | Within-position ρ: true Combine top speed vs player peak on vertical routes (≥ 10 routes) | Player; WR 68 + TE 23 = **91**; outcome reliability 0.83 | 0.22 | 0.77 / 0.99 / 1.0 | `designA_transfer.A2_vertical_WR_TE` |
| T-Ceiling | Same, outcome = season 95th-percentile speed (≥ 100 plays) | Player; WR 57, TE 18, DB 60 = **135**; reliability 0.90 | 0.17 | 0.93 / 1.0 / 1.0 | `designA_transfer.A1_ceiling_WR_TE_DB` |
| DB explosive | Same, outcome = DB pursuit on plays of 20+ yd | Player; 65; reliability 0.43 | 0.46 | 0.26 / 0.46 / 0.74 | `designA_transfer.A3_explosive_DB` (dropped) |
| **H2H** | δ: yd of separation at pass_forward per 1 yd/s Combine top-speed gap, route FE, two-way clustered | Rep; **2,917 reps**, 72 WR / 66 DB / 686 pairs, design effect 2.1 → ≈ 1,380 effective reps | 0.29 yd per yd/s | at δ = 0.1 / 0.2 / 0.3: 0.13 / 0.30 / 0.53 | `designB_matchups["R2_any_aligned\|sep_at_fwd\|all\|WR"]` |
| Craft Yards (C1) | Between-WR separation per yd/s, route + coverage adjusted | Player; 63 WR | 0.27 (r scale) | at r 0.15 / 0.30 / 0.45: 0.20 / 0.59 / 0.91 | `designC_soe` (not outcome-blind: ≈ VSP) |

Notes:
- Rows inside a player add reliability, not n. The effective n of T-Vert and T-Ceiling is the player count.
- H2H gains over the old shape because both sides' speed varies. Its half-width is 0.29 against 0.51 for a WR-only player-level slope on the same reps.
- Separation spread caps H2H. The game-only between-WR SD of adjusted separation is 0.21 yd, so δ ≤ 0.78 even if speed explained all of it. Literature-scale effects (r 0.15–0.30) mean δ ≈ 0.1–0.23, so H2H is a bound.
- **H2H defender ID**, fixed outcome-blind: mutual nearest tracked player at the snap, lateral gap ≤ 2 yd, depth ≤ 10 yd. A man-only rule left 398 vertical reps (half-width 0.61) and was dropped.
- H2H null coverage is 0.92, so the final model needs crossed random effects or a wild bootstrap.
- **Simplifications:** normal outcomes, ceiling noise ∝ 1/plays, within-position calibration treated as known, variance components by method of moments on game data only.

## Ranked designs

### 1. Speed Carry (T-Vert primary, T-Ceiling secondary). Critic: weak

- **Decision it serves:** a position coach setting a rookie's package in weeks 1–8, and a scout using the Combine as the speed prior for players whose role hides it.
- **Estimand:** ρ, the within-position correlation of regression-calibrated Combine forty top speed with the player's peak speed on vertical routes (snap → pass_arrived). The model has position FE and Combine-class FE. The outcome is standardised within season × position.
- **Why T-Vert is primary, not the more precise T-Ceiling:** the season ceiling includes deployment (deep vs slot vs blocking roles). Vertical routes hold the demand fixed.
- **Simulated precision:** n = 91, half-width 0.22. P(interval clears 0) is 0.77 at ρ = 0.3. P(lower bound > 0.3) is 0.31 at ρ = 0.45 and 0.86 at ρ = 0.6. Under the null, P(upper bound < 0.3) = 0.74. File: `results/reframe-power-sim.json`.
- **Conclusions, written in advance:**
  - Lower bound > 0.3: "Combine speed carries to Sundays".
  - Interval inside (0, 0.3): "carries weakly".
  - Upper bound < 0.3: "does not carry". This is a publishable bound.
- **Named metric:** **Speed Carry.** Each player's vertical-route peak relative to his Combine top speed, reported relative to the position mean. The absolute share isn't identified, because Combine and game sensors may differ in calibration. Within-position player reliability of the share is 0.71–0.90.
- **Hero visual:** "Race your Combine ghost". An animation of a vertical route with a translucent ghost running the player's own 10 Hz Combine forty in the same lane. Align the two at the 10-yard mark, not at the start: a three-point stance against a route stance would mislead in the first second. A speed strip shows his Combine redline. The static companion carries the inference: Combine top speed (x) against vertical-route peak (y) by position, with the fitted line and band.
  - **Featured play (selection rule):** the WR closest to the fitted line with ≥ 10 vertical routes. Show his highest-share target with pass_length ≥ 20. The counter-clip is his lowest-share target, flagged if it was a timing throw.
- **Critic's problems, most severe first:**
  1. **"A slope below 1 means games compress speed" is built in by regression to the mean.** In the simulation, P(slope upper < 1) is already 1.0 at ρ = 0. Drop that claim, and report the game SD ÷ Combine SD ratio as the compression quantity. For WR, game spread is larger than Combine spread, so there is no compression.
  2. **The ideator's hook "Most can't catch it" depends on the share level, which isn't identified.** Drop it.
  3. **Sensor validation and crowding.** Without the draft-pick baseline, a high ρ reads as "fast players are fast". The title "Combine Top Speed vs Game Top Speed" already exists in the field. The Nov 12 mock judge scored this family 4/10 for football.
  4. **Role and opportunity.** The ≥ 10-vertical-route eligibility selects on usage, which correlates with speed (Phase C part 2: r 0.17 [−0.01, 0.36], n 66, `results/phase-c-new-angle-checks.json`). The window to pass_arrived depends on QB timing and depth. The deployment check below addresses this.
  5. **Season and class offsets.** The simulation used position FE only. The analysis must add class FE and standardise within season × position (as the SG check did), and lock "rookie season only" or "all seasons".

### 2. Speed Exchange Rate (H2H). Critic: weak, keep only as one bound

- **Decision it serves:** a DC or CB coach deciding whether a rookie corner can stay in man against a faster rookie receiver. A GM pricing a speed gap.
- **Estimand:** δ, yards of separation at pass_forward per 1 yd/s of WR − DB Combine top-speed gap. Route FE, two-way clustered by WR and DB, with crossed random effects or a wild bootstrap in the final model.
- **Simulated precision:** 2,917 reps, half-width 0.29. If δ = 0, P(upper < 0.5 yd per yd/s) = 0.90.
- **Pre-written conclusion:** "a full yd/s of Combine speed edge buys less than X yd of separation".
- **Named metric:** **Speed Exchange Rate.**
- **Hero visual (static):** Combine gap (x) against route-adjusted separation (y). Binned means, the slope and band, and a "throwable window" guide that Tyler sets before anyone looks.
  - **Featured play (selection rule):** among the three largest-gap vertical reps where the DB was slower, the one with the most negative residual. Flag it if dropback ≤ 2.5 s.
- **Problems:**
  1. **The WR side is not blind.** It reuses the VSP outcome (deep-only interval 0.02 [−0.21, 0.27], `results/angle-vsp.json`).
  2. **The nearest tracked defender may not be the cover man,** because game tracking holds only Combine players.
  3. **The cluster-robust SE under-covers.**
- **What's new:** the DB side, since the earlier A1 test couldn't build it.

### Dropped
- **Craft Yards (C).** As inference it re-tests VSP, a forking path. As a pure offset metric it may fail the eligibility rule (an explicit Combine-tracking-to-game link). It is kept only as a descriptive film layer, with no interval on Combine speed: an "expected separation ring" at pass_forward, with quadrants for track guy and route runner.
- **DB explosive pursuit** (reliability 0.43), **press or off** (D) and **max-velocity exposure** (E).

## The combined story, if Tyler picks option 1

**"What the Forty Buys"**, in four steps:
1. **Capacity:** the Combine forty is measured reliably.
2. **Carry:** Speed Carry, the one confirmatory claim (#11).
3. **Price:** Speed Exchange Rate, one figure, one sentence, one bound (#12).
4. **Craft:** descriptive only. What speed doesn't explain, for film.

This needs at most 4 figures and 3 named quantities. It turns the expected nulls (VSP, and probably H2H) into the story's spine instead of a weakness. **Fallback if ρ < 0.25:** don't lead with Craft Yards, because it fails for the reasons above. Report the "does not carry" bound honestly.

## Disclosure (all of this goes in the writeup)

- **The 10-test family** (`results/pull-burst.json` `bh`): A1, A2, B, Kick-Slide, Get-Off, C-prime (p 0.073), VSP (p 0.043), Z1, R1 and Pull Burst. Every BH-adjusted p is ≥ 0.367.
- **Speed Carry is test #11,** and H2H is #12 if it's shown with an interval. BH is reported at m = 11 or 12, along with the 95% and 99.5% intervals.
- **Looks that weren't pre-registered but shaped this choice:**
  - the Phase C part 2 correlation of top speed with WR vertical-route share, 0.17;
  - the Stopwatch Gap settling and mis-rank checks (outcome-blind);
  - this reframe's game-side SDs and reliabilities (`results/reframe-game-structure.json`).
- **The question's shape was changed after 10 nulls.** Say so plainly.
- **Blindness until the lock:**
  - Don't open other entrants' notebooks that report a Combine-vs-game speed r.
  - So far, no Combine feature has been joined to a real game outcome in this reframe.

## Before the lock (settling check, game-only)

The analyst runs a variance decomposition of the T-Vert and T-Ceiling player outcomes on deployment labels: route mix, slot or wide alignment, target depth, and time to pass_arrived. It uses no Combine join.
- **If deployment explains more than about half of the between-player variance,** Speed Carry needs role adjustment and a re-simulation, or it falls to option 2 or 3.
- **Otherwise,** pre-register.

### Result (2026-11-18, analyst, game-only)

Files: `notebooks/reframe_deployment_check.py` → `results/reframe-deployment-check.json`. Combine data was read for `nfl_id` and `combine_position` only.

The share is the fraction of true between-player variance explained by deployment, with 95% player-bootstrap CIs (1,000 reps, seed 20261118). The deployment set covers route mix, slot or wide, man coverage, air yards, snap-to-arrival time, depth from the line of scrimmage, distance from the sideline and lateral distance from the ball.

| Outcome | n | Reliability | Share: player-level | Share: random intercept | Rule |
|---|---|---|---|---|---|
| **T-Vert WR** | 61 | 0.82 | 0.05 [−0.11, 0.41] | 0.02 [−0.09, 0.13] | **< 0.3: pre-register as designed** |
| T-Vert TE | 21 | 0.70 | 0.19 [−1.37, 1.00] | 0.09 [−0.41, 0.29] | < 0.3, but the CI is uninformative |
| T-Ceiling WR | 49 | 0.90 | 0.49 [0.31, 0.76] | 0.66 [0.39, 1.00] | 0.3–0.5 or > 0.5 |
| T-Ceiling DB | 68 | 0.44 | 0.81 [0.41, 1.00] | 0.49 [−0.04, 1.00] | > 0.5 or 0.3–0.5 |
| T-Ceiling TE | 14 | 0.93 | 0.57 (CI undefined) | 0.76 [−5.9, 1.0] | not identified |

**Reading:**
- **The primary, T-Vert, passes.** Deployment explains little of who reaches higher peak speed on vertical routes. Pre-register it as designed, with deployment adjustment as a sensitivity.
- **The secondary, T-Ceiling, doesn't pass.** About half or more of its between-player spread is deployment, so it measures role as much as speed. Demote it to a descriptive sensitivity, not a secondary estimate. This confirms the critic's choice of T-Vert as primary.

**Caveats to carry into the pre-registration:**
- **Eligibility counts differ from the simulation.** The analyst counted 61 WR + 21 TE for T-Vert, against 68 + 23 in `results/reframe-power-sim.json`. The pre-registration must pin one eligibility definition and re-run the T-Vert power cell at that n.
- **Route depth reached was left out of the primary set** because it's a consequence of speed (a mediator). Including it raises the T-Vert WR share to 0.98 / 0.73. The pre-registration should state this choice and its reason.
- **The compact covariate set was fixed after a first pass with the full set** (28–35 columns), which saturated the player-level regression at these n. It's game-only, but disclose it.
- statsmodels isn't installed in the venv, so the random-intercept REML was hand-written and checked on simulated data.

## What would change the ranking

- **Demote Speed Carry:** a credible GPS-literature prior that like-for-like ρ is below 0.25, or a deployment share above 0.5.
- **Lift H2H:** a man-coverage defender-ID rule giving more than 3,000 vertical reps, or a between-WR separation SD above 0.4 yd.
- **Lift Craft Yards to co-primary:** Tyler accepting a descriptive Craft Yards with no Combine test. The eligibility risk remains.
