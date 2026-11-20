---
title: Film meter and post-lock descriptive checks
status: done
started: 2026-11-20
completed: 2026-11-20
repo: nfl-bdb-2027
area: notebooks, results
related_prs: [20]
related_docs: [docs/task-history/2026-11-20-speed-carry-stage2.md, writeup/plan.md]
tags: [film-queue, meter, exploratory, post-lock, power]
---

# Film meter and post-lock descriptive checks

## Summary

After Stage 2, the scout reviewed the results and Tyler approved two pieces of work:
- **A peer-relative release / stem / finish meter, plus four descriptive checks.** Post-lock and exploratory (`notebooks/film_meter.py` → `results/film-meter.json`).
- **An outcome-blind power simulation of "do slow reps cost separation?"** (`notebooks/q5_power_sim.py` → `results/q5-power-sim.json`).

**Main findings:**
- **The locked queue rule doesn't discriminate.** It flags 1,343 of the 1,349 reps it doesn't excuse (99.6%). The meter does discriminate and should be the coach-facing signal.
- **Fair comparison:** the stopwatch forty alone gives r 0.30 [0.11, 0.47], against 0.42 for tracked top speed.
- **Question 5:** dropped for the locked flags. Release-behind is borderline.

## What was done

### 2026-11-20 — Meter (exploratory)
- **Phases:**
  - Release: 2–10 yd run.
  - Stem: 10 yd to pass_forward.
  - Finish: pass_forward to pass_arrived.
  - POST/CORNER show release + finish only; WHEEL shows none.
- **Score:** the gap to the mean ghost, minus the position × phase median gap. The reference was fixed over all 1,349 non-excused reps before any cell was built. Bins at ±1.0 yd/s, the locked threshold, not retuned.
- **Distribution (behind / on pace / ahead):**

| Phase | Behind | On pace | Ahead |
|---|---|---|---|
| Release | 114 | 1,206 | 25 |
| Stem | 130 | 361 | 76 |
| Finish | 398 | 389 | 371 |

- **Raw gaps (unreferenced) are nearly always behind,** with medians of −0.8 / −2.3 / −4.4 yd/s. That's why the locked rule flags almost everything: on routes, receivers almost never run at their Combine speed.

### 2026-11-20 — Descriptive checks (exploratory)
- **Q1, flags vs clip start.** Late-to-speed share against the forty clip's start speed: ρ 0.29 [−0.07, 0.60] (n 35) and 0.25 [0.01, 0.47] (n 76). The pre-written rule (|ρ| ≥ 0.3 with the CI excluding 0) did not fire, so the flags are not shown to track the clip start. The n-76 interval excludes 0 at a smaller size, so disclose that.
- **Q2, press and man.** Flagged vs unflagged is degenerate (6 unflagged reps). Non-excused vs excused reps: man 17.1% vs 26.2%; press 2.1% vs 3.1%.
- **Q3, unique-rep funnel.**
  - 10,908 vertical reps → 9,559 excused → 1,349 non-excused → 1,343 flagged.
  - Flag causes: late to speed 995 (74.1%), never reached 224, dropped before the ball 124.
- **Q4, runway excuse.** 7,803 of 10,908 vertical reps (71.5%) are excused as ball out before runway.
- **F, single-variable comparisons** (same FE and bootstrap as #11, n 79):
  - forty time alone: r 0.30 [0.11, 0.47];
  - ten split alone: 0.09 [−0.14, 0.31].

### 2026-11-20 — Q5 power (outcome-blind for separation)
- **Locked flags:** degenerate (6 unflagged reps). Drop.
- **pass_arrived separation:** unusable. The within-player SD is 11.7 yd, because most defenders aren't tracked.
- **Finish-behind:** drop. The phase starts after the throw, so separation at the throw can't be its consequence.
- **Release-behind vs the rest (separation at pass_forward):**
  - 114 / 1,231 reps, 38 players with both.
  - Half-width 0.39 yd.
  - P(CI<0) is 0.70 at −0.5 yd and 0.24 at −0.25 yd.
  - #12's δ implies about −0.2 yd, so it's borderline.
  - Press is a confounder and would have to be pre-specified.

## Key decisions

- **The meter replaces the locked flag as the coach-facing signal** in the writeup. The locked queue is reported as pre-registered, along with the 99.6% finding.
- **Nothing here is inferential.** Every number is labelled post-lock and exploratory.

## Outcome

**Q5 decision (Tyler, 2026-11-20): dropped.** It isn't pre-registered. The writeup reports it as a limitation: at the throw, a release-phase slowdown's separation cost can be bounded only to about ±0.4 yd. The BH family stays at m = 11.

**Open for the next session:**
- writeup and figures per `writeup/plan.md`, updated for the meter and the fair-comparison framing (the stopwatch forty, not draft pick).

**Notes:**
- `film_meter.py` and `q5_power_sim.py` live under `notebooks/`. A Stage-2 rerun on this branch would refuse; run it at `1b9e0a7`.
- `results/film-meter.json` is 1.7 MB.

## Where to look for more

- `results/film-meter.json`
- `results/q5-power-sim.json`
- `notebooks/film_meter.py`
- `notebooks/q5_power_sim.py`
- `docs/task-history/2026-11-20-speed-carry-stage2.md`
