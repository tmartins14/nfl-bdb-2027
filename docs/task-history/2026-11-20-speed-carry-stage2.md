---
title: Speed Carry Stage 2 results
status: done
started: 2026-11-20
completed: 2026-11-20
repo: nfl-bdb-2027
area: results
related_prs: [17, 19]
related_docs: [docs/task-history/2026-11-18-speed-carry-prereg.md, writeup/plan.md, docs/prereg/speed-carry.lock]
tags: [stage2, speed-carry, film-queue, results]
---

# Speed Carry Stage 2 results

## Summary

Stage 2 of the locked pre-registration ran on 2026-11-20. Tyler's lock (PR 19) points at code commit `8ebddd1`.
- **#11 Speed Carry:** row R2, "carries; at least r = 0.24, strength not resolved".
  - Combine forty top speed correlates with peak speed on vertical routes at r = 0.42 [0.24, 0.57] within position, n 79. Disattenuated, ρ = 0.47 [0.27, 0.64].
  - All five sensitivities land in R2, and no sign flips.
- **Rule 1 quantities:** draft pick and NGS show almost no relationship with the same outcome: r 0.03 and 0.01, with intervals spanning zero.
- **#12, descriptive only:** δ = 0.14 [−0.15, 0.43] yd per yd/s.
- **Film queue:** its "late to speed" share repeats: Spearman-Brown 0.80 [0.62, 0.92] odd vs even weeks, n 35. Pre-written wording: "the causes repeat; it describes the player".
- **Caveats** are listed under Outcome.

## Context

- The pre-registration, critic review, Stage 1 and the shuffled dry run are in `docs/task-history/2026-11-18-speed-carry-prereg.md`.
- Tyler committed `docs/prereg/speed-carry.lock` (PR 19, merged into master).

## What was done

### 2026-11-20 — Run at the locked commit
- **Why not master:** master also carries PR 18's `notebooks/reach_viability.py` and `notebooks/db_speed_carry_check.py`, added after `code_commit`. The lock correctly refuses there.
- **Where it ran instead:** `1b9e0a7` (the lock commit on `claude/speed-carry-prereg`). Its `notebooks/` and `src/` are byte-identical to `8ebddd1`. Neither added notebook is imported by any Stage-2 script.
- **The run:** `SPEED_CARRY_STAGE2=1`, in order `speed_carry_stage2.py --stage2`, `h2h_stage2.py --stage2`, `film_queue.py --run-post-lock`. All lock and hash checks passed.
- **Outputs:**
  - `results/speed-carry.json`
  - `results/h2h-stage2.json`
  - `results/film-queue.json`
  - `results/film-queue-cards.json` (3.1 MB, under the 5 MB cap)

### Results

**#11, primary (`results/speed-carry.json`):**
- r = 0.416 [0.241, 0.572]; 99.5% interval [0.155, 0.620] (descriptive).
- Bootstrap p = 0.001, which is the floor at 2,000 draws.
- Reliabilities: feature 0.95, outcome 0.84.
- ρ = 0.466 [0.275, 0.643].
- Final row R2. No sensitivity flipped the sign.

**Sensitivities**, all R2:

| Sensitivity | n | r | 95% interval |
|---|---|---|---|
| 1-attempt added | 91 | 0.46 | [0.29, 0.59] |
| Drafted only | 70 | 0.41 | [0.21, 0.58] |
| Rookie season | 73 | 0.36 | [0.16, 0.53] |
| Deployment-adjusted | 64 | 0.41 | [0.16, 0.61] |
| Stopwatch Gap (also partials pick, NGS, forty, ten split; interval only) | 79 | 0.32 | [0.07, 0.52] |

**Rule 1 quantities, reported, not partialled:**
- log pick: r 0.03 [−0.18, 0.24]
- NGS: r 0.01 [−0.20, 0.23]

**Descriptive:**
- SD ratio (game ÷ Combine): WR 1.10 [0.82, 1.52]; TE 0.72 [0.36, 1.36].
- Speed Carry across 79 players: SD 0.28, range −0.71 to 0.72 (z units).

**#12, descriptive (`results/h2h-stage2.json`):**
- δ = 0.14 [−0.15, 0.43], 2,136 reps.
- The bound is 0.46, but it's not used as a claim.
- All sensitivities are similar.

**Film queue (`results/film-queue.json`):**
- **Volume:** 10,908 vertical reps, 79 players, 1,695 player-weeks. The median queue has 2 clips.
- **Flags:**
  - late to speed: 1,134
  - never reached: 252
  - dropped before the ball: 134
- **Excused reps:** 9,559 of 10,908.
  - ball out before runway: 7,803
  - no pass: 1,402
  - play over elsewhere: 209
  - back-shoulder or timing: 137
  - TE chip: 8
- **Repeatability (pre-written rule passes):**
  - odd vs even weeks: 0.80 [0.62, 0.92], n 35;
  - weeks 1–8 vs 9–18: 0.72 [0.31, 0.91], n 30.
- **"Above his Combine best" chip:** fires for 1 of 79 players and 1 of 10,908 reps. It's below the 25% calibration cutoff, so it reads as performance. In practice, receivers essentially never exceed their Combine best on vertical routes.
- **Ghost vs median:**
  - 91% of flagged reps differ between the two queues. All the differences are ghost-only; the median queue flagged no rep the ghost didn't.
  - In rookie weeks 1–4, 107 of 178 player-weeks have no game-history reference at all.

## Outcome

**Caveats the writeup must carry:**
1. **"Late to speed" may partly be the ghost's start.**
   - 85% of forty clips start with the player already moving (`docs/task-history/2026-11-12-viability-map.md`), so the ghost's early speed is likely higher than a route release can match.
   - 75% of flags are "late to speed", the cause that opens inside 10 yd.
   - The rule was locked, so it stands. Word it as "behind his Combine curve in the first 10 yd", not as a technique diagnosis.
   - Its repeatability could reflect a stable release style, or deployment such as press frequency and alignment, which the repeatability check doesn't adjust for.
2. **The runway excuse removes 72% of vertical reps.** The ball usually comes out before a receiver could reach Combine top speed, so the queue covers the long-developing minority of vertical routes. That's football, not a bug, but say it.
3. **Ghost vs median isn't apples to apples.** The median rule (≥ 1 yd/s below the prior-week median peak) almost never fires, while the ghost rule reads trace shape. Report the weeks 1–4 "no reference" count as the clean point, and the 91% as a comparison of two different rules.
4. **The best-rep slot filled only 8 times.** It needs a non-excused rep above the player's own norm. Treat the teaching-tape slot as rare.
5. **Stopwatch Gap is a sensitivity.** Its interval clears zero, against a simulated power of 0.19. It can be reported as an interval, not headlined.
6. **BH family:** the doc fixes m = 11 after #12's demotion, but the code's notes say m = 12. Compute the adjusted p in the writeup step at m = 11, with m = 12 shown alongside.

**Next:** writeup and figures, per `writeup/plan.md`.

## Where to look for more

- `results/speed-carry.json`
- `results/h2h-stage2.json`
- `results/film-queue.json`
- `results/film-queue-cards.json`
- `docs/task-history/2026-11-18-speed-carry-prereg.md`
