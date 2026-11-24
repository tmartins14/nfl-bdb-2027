---
title: Round 5 — ghost-receiver hero beat and the same-forty board
status: in-progress
started: 2026-11-24
completed: ongoing
repo: nfl-bdb-2027
area: notebooks, results, writeup/final
related_prs: [41, 43]
related_docs: [docs/task-history/2026-11-23-r4-polish.md, docs/task-history/2026-11-23-r3-hero-late-reps.md, docs/task-history/2026-11-23-r3-clip-yards.md]
tags: [revision, visualization, analysis]
---

# Round 5 — ghost-receiver hero beat and the same-forty board

## Summary

Tyler picked changes 2 and 3 from the judge read against the 2024–26 finalists (2026-11-24). Neither runs a new test.
- **Change 2:** a ghost-receiver beat in the hero. It draws the clip's expected edge on the field, the way the 2026 finalists drew their counterfactuals.
- **Change 3:** a same-forty board. It ranks every Combine-tracked receiver by how far his clip top speed sits from what his forty predicts, using Combine data only.

## Designs (written before anything ran)

### Change 2 — ghost receiver
- **The rep:** McMillan's late-throw go route (2024 week 8 vs ATL). An approved rule already picked it (`hero-routes.json` `late_throw_routes.picks.faster_clip`, rule in `docs/task-history/2026-11-23-r3-hero-late-reps.md`). It is a rep where the throw came after he reached top speed. No new pick is made.
- **The ghost:** a receiver on the same path with the same forty, but Thrash's Combine clip speed.
  - Before McMillan first reaches 95% of that rep's peak, the ghost's speed equals his.
  - From that frame to the ball's arrival, the ghost runs slower by d, the expected Sunday peak difference for the pair's Combine gap with the forty held fixed. d = `clip-edge-yards.json` `sunday_yards.mcmillan_thrash.sunday_peak_diff_ydps`, about 0.13 yd/s.
  - The ghost's position is McMillan's path, shortened by the accumulated distance deficit along it.
- **The mark:** the ground gap at arrival (the sum of d × dt), labelled in yards. As a check, it should sit near `sunday_yards.mcmillan_thrash.yards_at_median_T` (0.33 at the median T). The rep's own T will differ, and both are reported.
- **Display:** a field view of the rep: McMillan, the ghost and the ball's arrival point, with the gap marked. It is an extra beat at the end of Figure 1, after the Sunday frame. It is labelled as an expected gap, not an observed one.
- **What it isn't:** separation. Defenders aren't tracked.

### Change 3 — same-forty board
- **Pool:** every Combine WR and TE (2023–25 classes) with an official forty and at least one usable clip attempt (status ok or peak_at_end, as `same_forty_pair.usableTops`). This includes players outside the 79 with too few Sunday verticals.
- **Residual:** mean tracked top speed minus the within-position least-squares line on the official forty (as `forty_vs_clip.fitStats`). The line is fitted on the whole pool, per position.
- **Board:** WRs ranked by residual (yd/s). The writeup shows the top 5 and bottom 5 WRs as Table 2, with columns class, official forty, clip top speed, residual, and whether he is in the Sunday sample (the 79). The full board, including TEs, goes in the notebook and `results/same-forty-board.json`.
- **Combine data only:** no Sunday value is read or shown, except the yes/no Sunday-sample flag.
- **Purpose:** a draft-day tool. Among same-forty receivers, a positive residual is the clip saying he's faster than his time.

## What was done

## Outcome

## Where to look for more
