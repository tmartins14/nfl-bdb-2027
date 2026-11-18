---
title: Phase B reframe
status: in-progress
started: 2026-11-18
completed: ongoing
repo: nfl-bdb-2027
area: docs, notebooks, results
related_prs: [14, 15]
related_docs: [docs/angles-reframe.md, docs/task-history/2026-11-12-viability-map.md, docs/task-history/2026-11-18-crew-roles.md]
tags: [reframe, power, estimand, transfer, matchups]
---

# Phase B reframe

## Summary

After 10 null player-level partial-r tests, Phase B was rerun with a new shape of question. The scout, design statistician, ideator and critic proposed and pruned designs whose estimand isn't "beyond draft pick + NGS".
- **Two designs survive, both rated weak by the critic:**
  1. **Speed Carry:** within-position transfer of Combine forty top speed to peak speed on vertical routes. WR+TE, n 91, simulated CI half-width 0.22.
  2. **Speed Exchange Rate:** a rookie WR–DB head-to-head bound. 2,917 reps, half-width 0.29 yd per yd/s.
- Everything is in `docs/angles-reframe.md`.
- No Combine feature was joined to a real game outcome. Tyler decides the angle in a `needs-ceo` PR.

## Context

- The viability map (PR 15) showed that the old shape needs a true r of 0.43–0.6 at 50–110 players. The literature expects 0.15–0.30.
- On Nov 18 Tyler agreed to change the question's shape rather than the feature.
- PR 14 added the scout and design-statistician roles.
- The ideator's and critic's standing briefs still enforce the draft-pick baseline. Their briefs here overrode it for the new estimands.

## What was done

### 2026-11-18 — Precondition
The first attempt stopped because `results/viability-map.json` wasn't on `master`. After PR 15 merged, work moved to a worktree on `claude/phase-b-reframe`, branched from `origin/master`.

### 2026-11-18 — Scout
- **Five club decisions:**
  - A: rookie package and speed prior.
  - B: head-to-head matchup.
  - C: route assignment by craft.
  - D: press or off.
  - E: max-velocity load.
- **Ranking:** C > B > A > D > E.
- **Raw in-game top speed** was judged sensor validation plus usage. The vertical-route peak is the performance version.

### 2026-11-18 — Design statistician
- **Outcome-blind simulations:**
  - Real forty top-speed attempts.
  - Real player, rep and pair structure from game data.
  - Simulated outcomes.
  - Seed 20261118, 2,000 simulations per cell.
- **Files:**
  - `notebooks/reframe_game_structure.py` → `results/reframe-game-structure.json`
  - `notebooks/reframe_power_sim.py` → `results/reframe-power-sim.json`
- **Ranking:** transfer first. Separation over expected only as a game-only metric. Head-to-head as a bound.
- Hit its 30-turn cap once and was resumed to report.

### 2026-11-18 — Ideator
- **Names:** Speed Carry, Craft Yards, Speed Exchange Rate.
- **Hero visual:** "Race your Combine ghost".
- **Combined story:** "What the Forty Buys".
- **Model:** ran on Opus, because Fable returned a usage-credit error.

### 2026-11-18 — Critic
- **Checks:** confirmed the simulator is outcome-blind and re-verified n and half-widths.
- **Verdicts:**
  - Speed Carry primary on vertical-route peak, ceiling secondary: weak.
  - Head-to-head as a single bound: weak.
  - Craft Yards as inference: fails.
- **Main findings:**
  - A slope below 1 is regression to the mean, not compression.
  - The share level isn't identified.
  - There's a role and deployment confound.
  - Speed Carry is test #11.
- Hit its 20-turn cap once and was resumed to report.

## Key decisions

- **Vertical-route peak beats season ceiling as the primary, despite lower precision (0.22 vs 0.17).** The ceiling includes deployment; vertical routes fix the demand.
- **Design names avoid A1, A2 and B,** which the prior family already uses. The result keys keep the simulator's names; the doc gives the mapping.
- **Not run:** the critic's deployment variance check. It is game-only, but it is the settling check Tyler should approve with the angle.

## Outcome

- **2026-11-18:** Tyler chose option 1, Speed Carry primary with Speed Exchange Rate as one bound. The rule 1 exception for transfer estimands was added to `docs/WORKFLOW.md`.
- **2026-11-18 deployment check** (`results/reframe-deployment-check.json`, game-only):
  - **T-Vert WR passes:** deployment share 0.05 player-level and 0.02 random intercept, n 61. TE is uninformative at n 21.
  - **T-Ceiling doesn't pass:** WR 0.49 / 0.66, DB 0.81 / 0.49. It is demoted to a descriptive sensitivity.
- **Next:** pre-register #11 (T-Vert) and #12 (H2H bound) before Nov 24.
  - Pin eligibility. The check counted 61 WR + 21 TE, against 68 + 23 in the simulation.
  - Re-run the T-Vert power cell at that n.
  - State that route depth reached is excluded as a mediator (including it raises the WR share to 0.98 / 0.73).

## Where to look for more

- `docs/angles-reframe.md`
- `results/reframe-power-sim.json`
- `results/reframe-game-structure.json`
