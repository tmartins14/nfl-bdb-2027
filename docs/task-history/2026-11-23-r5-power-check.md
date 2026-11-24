---
title: Round 5 — outcome-blind power check for change 1
status: done
started: 2026-11-23
completed: 2026-11-23
repo: nfl-bdb-2027
area: notebooks, results
related_prs: []
related_docs: [docs/task-history/2026-11-23-r3-clip-yards.md, docs/task-history/2026-11-21-rev-a-football-consequence.md, docs/task-history/2026-11-20-phase-e-build.md]
tags: [revision, power, outcome-blind]
---

# Round 5 — outcome-blind power check for change 1

## Summary

Before any rule is written for the three "change 1" tests, this checks whether each one can answer its question at our sample. Test 1 (the 72% sensitivity) is a feasible descriptive recount. Test 2 (the carry on late-throw reps) is underpowered at r = 0.30 and borderline at 0.42, and it mostly repeats test 11. Test 3 (game speed to a football result) is underpowered on targeted late reps. It becomes testable only if it is widened to all targeted verticals with player fixed effects, which changes the estimand. Nothing here joined a Combine feature to a game outcome, or game speed to completion, air yards or EPA.

## Context

The project rule is that post-lock analyses get a rule Tyler approves before they run. This power check comes before that rule. The earlier gates (`results/football-consequence-gates.json`) had already found target rate unreliable, and catch rate and air yards untestable between players (14 players with 2+ targets per half).

## What was done

### 2026-11-23 — Power check (`notebooks/power_change1.py` → `results/power-change1.json`)
- **Build:** five separate frames: keys, exposure, peak, outcome and player. The exposure frame never meets the outcome frame. The Combine player frame meets game data only through rep counts. The rep set reproduces 10,908 reps, 1,721 own_curve reps and 238 targeted own_curve reps.
- **Test 1:** feasibility only; the recount was not run. The 7,803 comes from `writeup_numbers.py` (`runwayMargins`/`main`) and from `film_queue.excuseReason`. Both hard-wire `STANCE_ALLOW_S = 0.3`, so the recount needs one parameterised count.
- **Test 2:** game-only odd/even reliability of the late-rep peak is 0.71 (0.47 to 0.86, 55 players). Power comes from `estimateCarry` with attenuation on both sides, run at 500 sims × 500 bootstrap draws.
- **Test 3:** counts, the outcome marginals and the exposure SDs, each computed alone. Simulated outcomes cover designs D0 to D4, under "clean" and "confounded" scenarios. The confounder sizes are assumed and recorded in the JSON. 1,000 sims.

## Key decisions

- **Exposure for test 3:** the pre-throw peak. Peak-through-arrival and ground near the peak need the arrival frame, which only 145 of the 238 targeted late reps have. That availability may depend on the outcome, so those two exposures were not used.
- **No passer ID:** player_play has no QB rows, so team-season stands in for the QB, for both the fixed effects and the clustering.
- **Draws:** the simulation used fewer draws than the defaults (500/500/1,000), to fit the turn limit. Monte Carlo SE is about 0.02.

## Outcome

- **Test 1:** feasible.
- **Test 2:** underpowered at ρ 0.30 (P about 0.46 at k ≥ 8, 57 players) and borderline at 0.42 (0.77, interval width 0.46). Its player mean correlates 0.80 with test 11's all-rep mean. It re-tests Q-E4, which Tyler stopped at its power gate.
- **Test 3, late targeted reps:** underpowered. Design D2 (player FE + controls, cluster by team-season) has power 0.19 at +5 pp per yd/s and 0.63 at +10 pp, with an 80%-power MDE of 11.8 pp. The pooled design D0 has a false-positive rate of 0.24 when confounded, so it is not defensible.
- **Test 3, all targeted verticals:** D4 (1,154 reps, 75 players) has power 0.81 at +5 pp, with an MDE of 4.8 pp, and false positives stay at about 0.03 when confounded. The estimand becomes a common slope across all targeted verticals.
- **Not done:** a D4 variant with a late × exposure interaction, and a simulation of the late-vs-all difference for test 2.
- **Re-used data, to disclose:** test 11 (the same 79 players and peak outcome), Q-E4, the qeA gates, test 13 and the clip-yards rep set.

## Where to look for more

- `notebooks/power_change1.py`, `results/power-change1.json`
- `notebooks/qeA_gates.py`, `notebooks/qe4_late_throw.py`
