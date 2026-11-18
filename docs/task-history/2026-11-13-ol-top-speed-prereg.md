---
title: OL top speed pre-registration
status: superseded
started: 2026-11-13
completed: ongoing
repo: nfl-bdb-2027
area: docs, notebooks, results
related_prs: [12, 13]
related_docs: [docs/research/2026-11-12-strategy-notes.md, docs/WORKFLOW.md, docs/task-history/2026-11-12-viability-map.md]
tags: [preregistration, ol, top-speed, draft-market]
---

# OL top speed pre-registration

## Summary

A draft pre-registration for Tyler's review. **Question:** does an offensive lineman's tracked forty top speed, beyond what his official forty, ten-yard split and weight already say, predict how well he plays relative to his draft slot? **The frame:** the draft market appears to under-react to OL who test well. OL whose mock-draft stock rose across the Combine beat their slot by about 2.4 starts a season. **The test** is whether the Combine tracking shows what the market under-prices. **Status:** nothing has been run. It locks only when Tyler approves.

## Context and disclosures

- **Where the idea came from, stated at its true strength.** An exploratory look at OL Combine risers (n 12).
  - Their *raw* tracked top speed was +0.77 SD above steady OL. The official forty already explains that.
  - On the feature tested here (top speed beyond the forty, ten split and weight), risers vs steady OL is only +0.10 SD [−0.57, 0.76] (`results/lineman-stock-tracking.json`).
  - The only support for this residual is a Spearman +0.76 within the risers, at n 10. It was the best of 14 correlations tried.
  - Those outcomes have been seen, and the 12 risers are part of this test population.
- **The reliability rule changed after this feature failed it.**
  - On 2026-11-13, the gate moved from single-attempt reliability to reliability of the feature as used (the mean of two attempts).
  - Under the old rule, OL forty top speed failed at 0.47. Under the new rule it passes at 0.64.
  - The change was applied to every past test (`results/gate-recheck.json`).
  - The writeup must say so.
- **The evidence standard is WORKFLOW rule 6:** measurement gates kept; one pre-registered primary estimate with interval, out-of-class gain and film case studies; BH reported, not required.
- **Prior tests to disclose:**
  - the Phase C 7, VSRP and Z1 (9 in total);
  - the exploratory market scan (5 groups);
  - the lineman step-4 correlations (14);
  - the 76 `ol-metrics` reliability cells, all in `docs/research/2026-11-12-strategy-notes.md`.

## Pre-registration (draft, not locked)

### Population
- `combine_position` = OL; drafted and undrafted (undrafted pick = 260 plus an undrafted flag).
- **Primary:** players with ≥ 2 tracked forty attempts. With 3 or more attempts, the first two by time order are used.
- **Sensitivity:** ≥ 1 attempt. It's labelled as failing the gate, because single-attempt players sit at 0.47.
- **Speed-spike rule:** drop an attempt whose smoothed top speed falls outside the OL median ± 4 MAD, and count drops.
- REG season only, plays not nullified.

### Feature
- **Forty tracked top speed:** the max of the centred 5-frame moving mean of `s` per attempt, averaged over the player's attempts.
- **No end-of-clip drop:** all lineman clips reach the 40-yard line.
- **Reliability as used:** 0.64 drafted, 0.61 all. Passes the gate.

### Baseline
**The baseline covariates:**
- `ln(draft_overall_pick)` and an undrafted flag
- `ngs_athleticism_score`
- official `forty` and `ten_yd_split`
- `combine_weight`
- draft-year fixed effects

**Rules:**
- **Missing tests:** the primary uses complete cases. A sensitivity adds missing indicators.
- **Sensitivity:** add `combine_height` and `arm_length`. Both are measured before the draft, priced by the market, and tied to tackle vs guard.
- **Not in the baseline:** game T/G/C position. It's decided after the draft, so it's a mediator.
- **Check before lock:** whether `ngs_athleticism_score` uses tracked speed. If it does, it controls away the feature, and it moves to a sensitivity run.

### Outcomes (Tyler picks the primary before lock)
Both come from `notebooks/ol_metrics.py`, with definitions and thresholds as recorded in `results/ol-metrics.json`. Both are measured as the player's season-level value, and the baseline includes the pick, so the estimate is "beyond the draft slot".

- **Option A, quality:** context-adjusted peak pressure probability per pass-block snap. Reliability 0.62, n 64. Lower is better. Hypothesis: a negative partial r.
- **Option B, trust:** pass-block snaps per game played. Reliability 0.96, n 74. Higher is better. Hypothesis: a positive partial r.
- **Primary: A (recommended by the orchestrator and the critic; Tyler confirms at lock).** B is the key secondary, labelled "opportunity": it's confounded by team pass volume and the depth chart.
- **A is selected on opportunity:** it exists only for players with ≥ 100 pass-block snaps. Stage 0 reports how many are excluded, by pick tier.
- **A's context model adjusts for the opponent, not the player's own team or QB.** That's disclosed, and a sensitivity adds a team-season intercept.
- **Pooling:** all REG seasons pooled per player, as in `notebooks/ol_metrics.py`.
- **Reasons for this choice:**
  - A is a per-snap performance measure, the "game performance" the rubric asks for.
  - The exploratory signal came from games started, which is close to B. So A is the fresher test and B the closer replication.
  - Plain pressure rate (0.61) is reported next to A as the plain-English version.
- **Not used:** sack rate, late-game fade and play-type splits, because they don't repeat (`results/ol-metrics.json`).

### Effect estimate
- **The model:** OLS of the standardised outcome on baseline + feature.
- **The primary estimate:** the partial r of top speed, with a 95% player-bootstrap interval (2,000 draws, seed 20261111).
- **The bootstrap interval** is a percentile interval.
- **Out-of-class gain:** leave-one-draft-class-out (2023 / 2024 / 2025), with pooled n-weighted RMSE for baseline vs baseline + feature.
  - The held-out class's year effect can't be estimated, so its prediction uses the mean of the training-year effects.
  - Report ΔRMSE with a player-bootstrap interval. "Improves" means pooled ΔRMSE < 0.
- **Reported, not required:** the BH-adjusted p across all tests to date.
- **How results get worded:**
  - The interval excludes 0 in the hypothesised direction and the out-of-class error improves: "evidence that".
  - The interval leans the right way but covers 0: "consistent with, not established".
  - The estimate points the wrong way: reported as such.
  - The interval excludes 0 but the out-of-class error worsens: "in-sample association that doesn't predict new classes".
  - The interval covers 0 but the out-of-class error improves: "consistent with, not established".
- **Contamination check:** re-run excluding all 12 exploratory risers. If the sign flips or the estimate drops by more than half, the result is worded "not established".
- **Measurement gates:**
  - the feature (passed above);
  - the feature's mean-of-2 reliability, recomputed in Stage 0 on the exact baseline (with weight and year). It needs ≥ 0.6 on the point estimate, and the lower bound is reported. Below 0.6, the test stops;
  - the outcome's reliability, rechecked in this population. Below 0.3, the test stops;
  - n ≥ 45 complete cases. Below 45, the result is an interval only and is never a headline. This is fixed now, not decided later.

### Supporting layers (descriptive, intervals only)
- **Market layer:** among OL with Grinding the Mocks data, top speed vs Combine stock change, and whether the top-speed effect differs for risers vs others. This is exploratory; risers were already seen.
- **Film case studies:** the 5 largest positive and 5 largest negative top-speed gaps. Each gets the Combine forty clip next to game clips; this is the hero visual. Game clips are 3 pass-block snaps per player, drawn at random (seed 20261111), not hand-picked.
- **The pull-drill composite:** it doesn't relate to the top-speed gap (−0.23), so it can't be the mechanism. It's reported to show we looked.

### Stages
1. **Stage 0, counts and the feature gate,** with no outcome join:
   - complete-case n per outcome, by class;
   - players excluded by the snap threshold, by pick tier;
   - the feature's mean-of-2 reliability on the exact baseline.
2. **Stage 1, outcome gate:** recheck the outcome's reliability in the Stage 0 population.
3. **Stage 2, effect:** only after Tyler's go-ahead.

### Known risks
- **n.** About 62 drafted / 84 all OL have 2 attempts, and the pass-blocking threshold will cut that. The primary may land near 45–60.
- **Mechanism.** We don't know why OL top speed would matter. Pulling didn't connect, and open-field play is the likely story, but the data can't show it (there's no run-blocking measure).
- **Power is low** (critic, 2026-11-13).
  - About 50 players and about 9 parameters leaves df ≈ 40. That needs an observed partial r of about 0.43 for 80% power.
  - Measurement error shrinks the effect by about 0.63, so the true r would need to be about 0.68.
  - A plausible true r of 0.05–0.30 gives roughly 6–20% power and an interval of about ±0.30.
  - The writeup is planned around an interval: "consistent with, not established", or a null.

## Critic review (2026-11-13): needs fixes, applied
- All open choices are locked except the primary outcome, which Tyler confirms.
- The motivation is restated at its true strength.
- The leave-one-class-out year effect and the wording rules are defined.
- The feature gate is recomputed on the exact baseline at Stage 0.
- Opportunity selection for A is reported.
- Height and arm length run as a sensitivity; the NGS check happens before lock.
- A contamination run excludes the risers.
- Case-study clips are random.
- The full test count is disclosed.

## What was done

### 2026-11-13 — Draft written
No data was run for this draft. It builds on the exploratory analyses in `docs/research/2026-11-12-strategy-notes.md` sections 3–7.

## Outcome

Planned. Next: critic review, then Tyler's review and choice of primary outcome.

## Where to look for more
- `docs/research/2026-11-12-strategy-notes.md`
- `results/combine-stock.json`, `results/lineman-stock-tracking.json`, `results/ol-open-field.json`, `results/ol-metrics.json`, `results/gate-recheck.json`

### 2026-11-13 — Overlap count from the Kick-Slide/Get-Off check
- `results/lineman-angles-check.json` puts drafted OL with 2 forty attempts and outcome A at about **36**, below the locked n ≥ 45 line. All-OL is likely about 45.
- Under this plan the result would be an interval only, with a true r needed of about 0.75 or more. Not locked; parked for the candidate comparison.

### 2026-11-13 — Superseded
Tyler chose Pull Burst (`docs/task-history/2026-11-13-pull-burst-prereg.md`) as the OL angle. This draft was never locked or run.
