---
title: Round 8 — Design the clip-alone and two-step chain tests
status: in-progress
started: 2026-11-25
completed: ongoing
repo: nfl-bdb-2027
area: notebooks, results
related_prs: [47, 48]
related_docs: [docs/strategy/2026-11-24-outcome-strategy.md, docs/task-history/2026-11-25-r7-rule-e.md, docs/task-history/2026-11-24-r7-outcome-inventory.md]
tags: [design, power, outcome-blind, r8]
---

# Round 8 — Design the clip-alone and two-step chain tests

## Summary

Rule E found no detectable link between the Combine clip and deep targets or completion *beyond the official forty*, at about 0.2 power. Tyler chose to look at two other routes to a football outcome (2026-11-25): (1) the clip alone, not beyond the forty, and (3) a two-step chain through Sunday speed. This step is design only and outcome-blind. No Combine feature is joined to a game outcome. Each design that passes then needs its own rule, approved by Tyler, before it runs.

## Context

- The clip–forty correlation is −0.85 for these players (`results/rule-e-step0.json`), so a "beyond the forty" test has little variation left to work with.
- The competition asks for a link from Combine tracking to game performance. It does not require beating the stopwatch.
- Already on file: Combine clip → Sunday peak speed, r 0.42 (test #11, `results/speed-carry.json`). Within player, game speed → completion on targeted verticals is −2.7 pp per yd/s (−5.6 to +0.3), confounded by depth (test #14, `results/speed-to-result.json`).

## Questions (written before any build)

1. **Clip alone.** For board WRs, does mean Combine clip top speed go with a reliable game outcome (deep targets per vertical route, over expected; completion per target), with class fixed effects and no forty in the model? What power does this have at the real n and reliability, and what share of any such link would the forty carry on its own (the disclosure a judge will ask for)?
2. **Two-step chain.** Link a: Combine clip → Sunday peak speed (#11, done). Link b: Sunday speed → a play or player outcome, using game data only, where the sample can be plays rather than players. Which link-b outcome and design gives usable precision, how does it avoid the depth confound that muddied #14, and what can the chain honestly claim (an indirect effect, its interval, and what it does not show)?

## What was done

### 2026-11-25 — Outcome-blind design (design-statistician; `notebooks/r8_design_power.py` → `results/r8-design-power.json`)

All outcomes are simulated; no Combine feature was joined to a game outcome and no raw data was read. Seed 20261125.

- **Question 1, clip alone (class FE, no forty).** Power for deep_per_vertical_oe as a single two-sided test: 0.27, 0.54 and 0.80 at true ρ 0.2, 0.3 and 0.4. Max-T over two outcomes: 0.18, 0.42, 0.71.
  - **Not new information on #15/#16's data.** By the omitted-variable identity, the clip-alone slope equals the both-in clip slope plus the forty slope times the slope of the forty on the clip. Rule E already reports all three, so this can only be reported as an estimate derived from #15/#16, not as a blind test.
  - The forty disclosure can't separate the two at this n. The share of variance they have in common is uninformative (q10–q90 runs from about 0 to 0.99). Proposed: the clip-alone row is the only one with a verdict; the forty-alone row gets an interval only; the commonality pieces are descriptive.
  - The only genuinely new join is separation_targets (power 0.55 at ρ 0.3). It would be the third look at separation, after qeA and #13.
- **Question 2, chain.** Ranked: **B2**, then B4, B3, B1.
  - **B2:** within player, separation at the throw per yd/s of peak speed in a fixed early window, on all vertical routes. That is about 5,460 reps, 79 players and about 77 team-season clusters. MDE80 is 0.09 to 0.17 yd per yd/s, depending on the within-player SD of the exposure.
  - **B2's main risk:** an unmeasured rep-level confounder could add about 1.5 MDE of bias.
  - **The chain** (Combine SD → Sunday speed → separation): its lower 95% bound is above 0 with probability 0.64 at β 0.1 and 1.0 at β 0.2. It is a model-based translation into football units, not a causal effect, and nothing beyond the stopwatch.
  - **B1** (#14's reps with an air-yards control) is a sensitivity of #14, not a new test, because those reps and both #14 estimates are already seen.
- **Game-only to-do list before any rule** (Kaggle or laptop, nine items): `design_catalog.game_only_todo_for_analyst`. The key items are the within-player SD of the exposure, how often separation is filled on routes with no target, and c, the match between #11's peak and the early-window peak.
- **Loose end:** ruff flags 8 implicit string joins in `designCatalog`. Notebooks are outside the lint gate, and the warnings don't affect results.

## Outcome

In progress. Design done. Waiting on Tyler for two things: how to handle question 1 (a derived estimate from #15, or the new separation_targets join), and whether to run the game-only to-do list for B2 on Kaggle or the laptop. Raw data isn't in the cloud session.

## Where to look for more

`docs/strategy/2026-11-24-outcome-strategy.md`, `results/outcome-inventory.json`, `results/rule-e-step0.json`, `results/speed-to-result.json`.
