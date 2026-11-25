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

### 2026-11-25 — Outcome-blind design (design-statistician)

Pending.

## Outcome

In progress. Next: design-statistician power results, then rules for Tyler to approve.

## Where to look for more

`docs/strategy/2026-11-24-outcome-strategy.md`, `results/outcome-inventory.json`, `results/rule-e-step0.json`, `results/speed-to-result.json`.
