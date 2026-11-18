---
title: Pull Burst pre-registration
status: done
started: 2026-11-13
completed: 2026-11-13
repo: nfl-bdb-2027
area: docs, notebooks, results
related_prs: [12, 13]
related_docs: [docs/research/2026-11-12-strategy-notes.md, docs/research/2026-11-13-ol-literature.md, docs/WORKFLOW.md, docs/task-history/2026-11-13-ol-top-speed-prereg.md]
tags: [preregistration, ol, pull-drill, draft-market]
---

# Pull Burst pre-registration

## Summary

A draft pre-registration for Tyler's review. **Question:** for drafted offensive linemen, does the speed a player builds in the Combine pull drills (beyond what his stopwatch tests, weight, NGS score and draft slot already say) predict how well he pass-protects in the NFL? **The market observation:** mock-draft stock didn't move on pull speed beyond the official tests (−0.05 [−0.44, 0.29], n 55). The interval is wide and doesn't rule out moderate pricing either way. "Under-valued" is claimed only if the primary hits. **Status:** nothing has been joined to an outcome. It locks only when Tyler approves.

## Context and disclosures

- **Tyler's decisions (2026-11-13):**
  - Build on OL.
  - Name the specific drill the market under-values.
  - Proceed with Pull Burst and pre-register it.
  - This means **dropping the true-r ≤ 0.50 power bar for this angle.** The orchestrator set that bar in strategy notes §10. No OL design can meet it: about 90 linemen would be needed, and 50 qualify.
- **How the drill was found:**
  - The OL inventory (`results/ol-inventory.json`) tested a fixed menu of features across every tracked OL drill.
  - The three-pull top-speed composite was the only one to clear 0.6 beyond the full stopwatch baseline.
  - It was picked because it passed, after many features were tried. Disclosed.
- **It passes in drafted OL only.**
  - Drafted 0.654; all OL 0.558.
  - Complete cases 0.53; stopwatch-only 0.54.
  - Every claim is worded "drafted OL".
- **What the market-weight number is.** −0.05 is from `results/ol-inventory.json`. It's a Combine-vs-market join, not a game outcome, and it has been seen.
  - Raw r 0.29 [0.04, 0.48]; lean-baseline partial +0.05 [−0.22, 0.28].
  - Its baseline differs from this test's: 17 columns including the jumps and bench, but no NGS or pick.
  - Its n is 55, not 50, and the stock data are media mocks, not team boards.
- **The evidence standard is WORKFLOW rule 6:** measurement gates kept; one pre-registered primary estimate with interval, out-of-class gain and film case studies; BH reported, not required.
- **Prior tests and analyses to disclose:**
  - the Phase C 7, VSRP and Z1 (9 tests);
  - the market scan (5 groups);
  - the lineman step-4 correlations (14);
  - the 76 `ol-metrics` cells;
  - the OL inventory feature menu;
  - the OL top-speed draft pre-registration, superseded and never run.

## Pre-registration (draft, not locked)

### Population
- Drafted OL (`combine_position` OL, non-null `draft_overall_pick`) with all three pull drills tracked: n 71.
- REG season only, plays not nullified.

### Feature: Pull Burst
- **First clip:** the clip with the earliest timestamp. If it's unusable, the player is excluded, with no fall-back to a second rep.
- **Per drill:** the top speed in the first clip of OL_PULL_DRILL_FOLD_BLOCK_RIGHT, OL_PULL_DRILL_DEEP_SHORT_PULL_LEFT and OL_PULL_DRILL_LONG_PULL_RIGHT. Top speed is the max of the centred 5-frame moving mean of `s` over the active window, as in `notebooks/ol_inventory.py` / `ol_pull_check.py`.
- **Composite:** z-score each drill across drafted OL, then average the three. No screen drill.
- **What it is:** 89% of clips peak in their last two frames, so it measures speed built over 14–20 yards out of a stance with a turn ("burst"), not a top speed.
- **Reliability as used:** standardised alpha net of the full baseline is 0.654 [0.43, 0.81] (drafted). It was picked from a menu, so 0.654 is optimistic. **Passes the gate on the point estimate.**
- **Recording length is a partial concern.**
  - Reliability stays at 0.68 after adjusting for clip path length and duration.
  - But the composite's partial r with path length given duration is 0.28 [0.02, 0.51]. The long pull alone is 0.73 with path and −0.67 with duration (`results/ol-pull-check.json`).
  - Path length and duration therefore run as a sensitivity.
- **Build order:** means, missing indicators, z-scores and composite SDs are built on drafted OL (n 89 for the covariates, 71 for the pulls) before cutting to the analysis set. Constant columns are dropped on the analysis rows, and the realised k is reported.

### Baseline (full, k = 13; the same columns the feature was gated on)
- `forty`, `ten_yd_split`, `short_shuttle`, `three_cone`, each with a missing indicator (mean-filled when missing, per `ol_inventory.py`);
- `combine_weight`;
- `ngs_athleticism_score`;
- `ln(draft_overall_pick)`;
- draft-year fixed effects.

**Rules:**
- The lean baseline (forty, ten split, weight, pick, year; k 8) is a sensitivity only.
- **Check before lock:** whether `ngs_athleticism_score` uses tracked speed.
  - If it does, it moves to a sensitivity run, and the feature gate is re-run without it.
  - If reliability then falls below 0.6, the test stops.

### Outcomes
- **Primary:** context-adjusted peak pressure probability allowed, per pass-block snap, pooled over REG seasons. Definition and thresholds (≥ 100 snaps, ≥ 50 per odd/even half) as in `notebooks/ol_metrics.py`. Drafted reliability 0.611. Lower is better. **Hypothesis: a negative partial r.**
- **Key secondary, labelled "playing time":** pass-block snaps per game played (0.953). Hypothesis: positive.
- **Plain-English companion to the primary:** plain pressure rate.
- **Neither the secondary nor the companion can be headlined or change the wording row.** Only the primary decides.
- **Outcome model:** unweighted OLS on each player's mean context-model residual, pooled over his snaps, standardised over the analysis set.
- **Exact overlap** (`results/ol-pull-check.json`), counts only:
  - primary n **50** (18 / 13 / 19 by class 2023 / 2024 / 2025);
  - secondary n 57.
- **Disclosures:**
  - The primary exists only for OL with ≥ 100 pass-block snaps, so it's selected on opportunity. 21 of 71 are excluded.
  - If Pull Burst earns snaps, that cut is a collider. Stage 1 reports exclusions by pick tier and the Pull Burst distribution of included vs excluded players (feature values only, no outcome).
  - The likely bias is toward zero if included players are range-restricted.
  - The context model adjusts for the opponent, not the player's own team or QB.

### Effect estimate
- **Model:** OLS of the standardised outcome on baseline + Pull Burst.
- **Primary estimate:** the partial r of Pull Burst, with a 95% percentile player-bootstrap interval (2,000 draws, seed 20261111). The bootstrap is unstratified, and the full regression is refit in every draw.
- **Out-of-class gain:**
  - Leave one draft class out (2023 / 2024 / 2025), comparing pooled n-weighted RMSE for baseline vs baseline + Pull Burst.
  - The held-out year effect uses the mean of the training-year effects.
  - The ΔRMSE interval comes from a player bootstrap that redoes the whole leave-one-class-out run in each draw. **"Improves" means the ΔRMSE interval is entirely below 0.**
  - Disclosed: training sets of 31–37 players with k ≈ 14 make out-of-class error likely to worsen even if the effect is real.
- **BH family, fixed now:** 10 tests (the 9 prior tests + this primary). The adjusted p is reported, not required.
- **How results get worded:**

| Result | Wording | "Under-valued" sentence |
|---|---|---|
| Stage-1 stop (an outcome or feature gate fails) | "not testable at this sample" | none |
| Interval excludes 0 in the hypothesised direction and the ΔRMSE interval is below 0 | "evidence that, in drafted OL" | "the pull drills carry signal mock stock didn't move on" |
| Interval excludes 0 in the hypothesised direction, ΔRMSE not below 0 | "in-sample association that doesn't predict new classes" | none |
| Interval leans the right way, covers 0, ΔRMSE below 0 | "consistent with, not established" | "possibly under-valued" |
| Interval leans the right way, covers 0, ΔRMSE not below 0 | "consistent with, not established; no out-of-class gain" | none |
| Interval excludes 0 the wrong way | "pull burst goes with *more* pressure allowed" | none |
| Point estimate the wrong way, interval covers 0 | "no evidence" | none |

**If any sensitivity flips the sign of the point estimate, the wording drops one row.**

- **Sensitivities** (reported next to the primary; none can rescue a null):
  - the lean baseline;
  - adding `combine_height` and `arm_length`;
  - adding mean clip path length and duration;
  - the player's main team-season (the one with the most pass-block snaps) as a fixed effect in the outcome model;
  - all OL, labelled as failing the feature gate (0.558);
  - excluding the 12 exploratory OL risers from strategy notes §3–4.

### Supporting layers (descriptive, intervals only)
- **Market weight:** the Pull Burst partial correlation with Combine stock change, already computed: −0.05 [−0.44, 0.29], n 55. It's the "not detectably priced" claim.
- **Riser audit** (H4, exploratory): the stock change split into the part the stopwatch explains vs the tracking residual.
- **Record It Twice** (H6): a reliability card for every OL drill, with the validity ceiling √(rel_f × rel_o), plus recording fixes: capture pulls 5 yd longer, same-side drop reps, a second mirror rep.
- **Film case studies:** the 5 highest and 5 lowest Pull Burst residuals. Each gets its pull clip next to 3 pass-block snaps drawn at random (seed 20261111), not hand-picked. Hero visual: two linemen with the same forty, pulling side by side.
- **Tool:** a quadrant board of Pull Burst vs forty, coloured by the NFL outcome and sized by draft slot.

### Stages
1. **Stage 0 (counts and feature gate): done,** outcome-blind (`results/ol-inventory.json`, `results/ol-pull-check.json`).
2. **Before lock, outcome-blind:**
   - Write the Stage-2 script and commit it.
   - Simulate the full Stage-2 pipeline at n 50, k 13 and the observed reliabilities, at true r 0.1, 0.2 and 0.3. Report how often each wording row is reached.
   - Run the NGS check.
3. **Stage 1, outcome gate:**
   - recheck adjusted peak pressure probability reliability in the 50-player overlap (≥ 0.3 or stop);
   - report exclusions by pick tier;
   - report the Pull Burst distribution of included vs excluded players.
4. **Stage 2, effect:** only after Tyler's go-ahead.

### Known risks
- **Power is low.**
  - At n 50 and k 13, 80% power needs a true r of about 0.71 (`results/ol-pull-check.json`). At the feature reliability's lower bound (0.43) it's about 0.85.
  - The interval half-width is about ±0.34 (1/√34).
  - Plan the writeup around an interval.

## Critic review (2026-11-13): needs fixes, applied
- **Rescue paths closed:** the secondary and the companion can't headline.
- **Build order, first-clip rule and outcome model are pinned.**
- **Team fixed effect:** defined as the main team-season.
- **Bootstrap and ΔRMSE:** refit per draw, and the ΔRMSE interval must sit below 0.
- **NGS stop rule** added.
- **Snap selection:** collider risk disclosed, with feature-only reporting.
- **Market wording** softened, with the full numbers disclosed.
- **Wording table** completed.
- **Recording-length claim** softened.
- **Power** restated from `results/`.
- **BH family** fixed at 10.
- **The Stage-2 script and a power simulation** come before lock.
- **Mechanism.** Pulling is a run-game skill, and there's no run-blocking measure. The pass-protection link is "burst out of a stance with a turn".
- **Drafted only,** and the feature was picked from a menu.

## What was done

### 2026-11-13 — Draft written
Built from the OL angle loop in `docs/research/2026-11-12-strategy-notes.md` §10. No outcome has been joined to the feature.

## Outcome

Done. Row 6, "no evidence". See the result entry at the end.

## Where to look for more
- `docs/research/2026-11-12-strategy-notes.md` §3–10
- `docs/research/2026-11-13-ol-literature.md`
- `results/ol-inventory.json`, `results/ol-pull-check.json`, `results/ol-metrics.json`

### 2026-11-13 — Stage-2 script and power simulation (outcome-blind)
- **The Stage-2 script** (`notebooks/pull_burst_stage2.py`) refuses to run without `PULL_BURST_LOCKED=1`. Its `--dry-run` uses simulated outcomes and passes (`results/pull-burst-dry-run.json`).
- **Choices the analyst made:**
  - The main team-season fixed effect uses dummies only for team-seasons with ≥ 2 players (k 22). A full set would be saturated.
  - "Drop one row" follows the ladder 1 → 2 → 3 → 4 → 6.
  - Pick tiers are 1–32 / 33–96 / 97+.
  - 8 of the 12 exploratory risers are in the primary set.
- **The simulation** (`results/pull-burst-sim.json`): 1,000 sims per cell, 200 inner bootstrap draws, run on the real feature and baseline rows.
  - **Rows 1 and 3 (the only rows with an "under-valued" sentence) are never reached at any true r from 0 to 0.3.** The ΔRMSE interval never falls below 0 at n 50, k 13 (median half-width about 0.44).
  - Row 2 ("in-sample association") is reached 2% at true r 0 and 22% at true r 0.3.
  - Row 4 ("consistent with, not established; no out-of-class gain") is reached 48% at true r 0 and 66% at true r 0.3.
  - The median interval half-width is about 0.34.
- **NGS check:** can't be determined from the data. The script has a `NGS_TRACKED` constant, False by default.
- **What this means:** as written, this test can't produce a positive headline at this sample, whatever the truth. Tyler decides before lock.

### 2026-11-13 — Alternative out-of-class rules: plan and pass/fail rule, fixed before the run
Tyler chose to simulate alternative rules first (then Reactive Discount, then lock Pull Burst). Outcome-blind: simulated outcomes only, on the real 50-player feature side.
- **Rules to test** (each changes only the out-of-class "gain" test, or the primary interval, never the outcome):
  - R0, current: leave-one-class-out ΔRMSE 95% interval entirely below 0, full baseline (k 13).
  - R1: point ΔRMSE < 0, full baseline.
  - R2: ΔRMSE interval below 0, lean baseline in the out-of-class fit.
  - R3: point ΔRMSE < 0, lean baseline.
  - R4: held-out partial r. Baseline coefficients for the feature and the outcome are fitted on the training classes; the held-out classes' residuals are pooled and correlated. Gain = its 95% interval entirely below 0.
  - R5: R4 with a one-sided 95% bound (the hypothesis is directional).
  - R6: ridge baseline in the out-of-class fit (penalty by inner leave-one-out on the training classes), interval rule.
  - P90: the primary interval at one-sided 95% (two-sided 90%), crossed with each rule above.
- **A rule "works" only if, in both outcome-noise variants:**
  - the "under-valued" sentence (rows 1 or 3) appears in ≤ 10% of sims at true r 0;
  - it appears in ≥ 30% of sims at true r 0.3;
  - and the rate at 0.3 is at least 3 times the rate at 0.
- **If no rule works, option 1 is killed** and Pull Burst goes to lock with the current rules (option 2). If one or more work, the one with the lowest rate at true r 0 among those passing is adopted, and the change is disclosed as made after the first simulation.

### 2026-11-13 — Alternative rules: option 1 killed
`notebooks/pull_burst_rules_sim.py` → `results/pull-burst-rules-sim.json` (1,000 sims per cell, 200 inner draws, outcome-blind).
- **No rule passes in both variants.** Rate of the "under-valued" sentence, true r 0 → 0.3:
  - interval rules R0, R2 and R6: 0.00 → 0.00;
  - held-out partial r R4: 0.00 → 0.02; one-sided R5: 0.00 → 0.07;
  - point ΔRMSE < 0, R1 and R3: 0.11–0.13 → 0.41.
- **The closest miss is R1/R3.** Their rate at r 0 is 0.11–0.13 against the 0.10 limit, about 1–2 Monte Carlo SEs over. Under the rule fixed before the run, that is a fail and is not adopted.
- **The one-sided primary interval changes nothing.** The rows 1-or-3 rates are identical, because the level only moves the row 1 / row 3 split.

### 2026-11-13 — LOCKED (Tyler: "1, 3, and then 2 … do each as far as you can go")
Option 3 (Reactive Discount) was killed outcome-blind (strategy notes §11). Option 2 is to lock this pre-registration as written.
- **Rules:** the current rules R0 and the two-sided 95% primary.
- **Primary outcome:** adjusted peak pressure probability. Hypothesis negative.
- **NGS:** `NGS_TRACKED = False`, so NGS stays in the baseline. Whether NGS uses tracked speed is undetermined, and that's disclosed.
- **Script at lock:** `notebooks/pull_burst_stage2.py` sha256 prefix `4e9bc762a32baa5a`. It runs unedited.
- **Expected result, stated before the run:** the simulation puts row 4 or row 6 as the most likely outcomes, and rows 1 and 3 are unreachable.

### 2026-11-13 — Result (locked run, `results/pull-burst.json`)
- **Gates pass.** Feature 0.654 (n 71); outcome 0.610 (n 50: 18/13/19).
- **Primary:** partial r −0.10 [−0.42, 0.26], n 50, k 13. Two-sided p 0.54; BH-adjusted p 1.00.
- **Out-of-class:** ΔRMSE +0.037 [−0.18, 0.64]. Adding Pull Burst makes new-class predictions slightly worse.
- **Sensitivities:**
  - Pointing the hypothesised way (−0.08 to −0.15): lean baseline, height and arm length, path and duration, all OL, and excluding the risers (n 42).
  - Flipping sign: the main team-season fixed effect (+0.05 [−0.48, 0.47]).
- **Wording.** The primary alone gives row 4. The sign flip drops it one step to **row 6, "no evidence"**, under the locked rule.
- **Secondary and companion:**
  - pass-block snaps per game: +0.04 [−0.30, 0.36], n 57;
  - plain pressure rate: −0.03 [−0.38, 0.34].
- **Selection report:**
  - 21 of 71 were excluded by the snap threshold, 18 of them picks 97+.
  - Included players have Pull Burst +0.23 SD higher than excluded players. Pull speed may go with earning snaps, but the playing-time secondary shows nothing beyond the baseline.
- **This matches the pre-run expectation** (rows 4 or 6 most likely).
