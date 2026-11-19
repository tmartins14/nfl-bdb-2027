---
title: DB angle checks and the Speed Carry delivery plan
status: in-progress
started: 2026-11-19
completed: ongoing
repo: nfl-bdb-2027
area: notebooks, results, writeup
related_prs: [16, 17]
related_docs: [docs/angles-reframe.md, docs/task-history/2026-11-18-speed-carry-prereg.md, writeup/plan.md, docs/research/2026-11-12-field-scan.md]
tags: [db, viability, reach, film-queue, writeup]
---

# DB angle checks and the Speed Carry delivery plan

## Summary

Tyler asked whether the sparse DB corner of the field could carry a stronger angle, and how to raise Speed Carry's football score. Two outcome-blind checks both say no:
- **Reach** (a play-level contest model built from each DB's personal Combine motion envelope) isn't viable.
- **A DB arm of Speed Carry** fails the deployment gate.

The plan Tyler chose on 2026-11-19 is to keep Speed Carry as the validated link and make the deliverable a Monday film-review queue (option B), with the writeup and visuals pushed hard (option E). The plan is in `writeup/plan.md`. One record correction: DB 45° back-pedal braking doesn't repeat, so the 0.74–0.80 in `results/viability-combine.json` is an artifact. No Combine feature was joined to a game outcome.

## Context

- Speed Carry (PR 17) is pre-registered but scored about 4/10 on football with the scout, who called it "fast players are fast".
- The field scan counts about 6 DB-specific notebooks, against 45+ on speed and 40+ on cuts.
- Tyler suggested choosing a topic to maximise the weighted rubric. Football, Writeup and Viz together are 70%.

## What was done

### 2026-11-19 — Reach viability (design statistician; `notebooks/reach_viability.py` → `results/reach-viability.json`)
- **Verdict: not viable.** The rule, written before the run, was P(gain CI > 0) ≥ 0.6. It reached 0.07–0.10 at the strongest justifiable strength.
- **Braking doesn't repeat.** DB 45° back-pedal braking has an attempt ICC of 0.03 [−0.19, 0.21] with the truncated 2024 class excluded (n 70).
  - The 0.74–0.80 in `results/viability-combine.json` comes from 2024 clips that stop before the break: the 2024 mean peak decel is about 0.03 yd/s², against 3.5–3.8 for the other classes.
  - Braking from four drills cross-correlates −0.18 to 0.30.
- **Personal envelopes are almost the generic envelope.** After shrinkage, the personal time margin correlates 0.999 with the generic one (difference SD 0.044 s on about 1 s). Effective n is about 100. Play geometry buys almost no power.
- **Scout:** 5/10 football as pitched. About 7/10 if rebuilt on coverage assignment, but that version (266–774 reps) never exceeds 17% power.

### 2026-11-19 — DB arm of Speed Carry (design statistician; `notebooks/db_speed_carry_check.py` → `results/db-speed-carry-check.json`)
- **Verdict: DROP.**
- **Rule:** man-assigned DB, mutual nearest at the snap, vertical routes. That gives 674 reps, but only 21 DBs with ≥ 2 forty attempts and ≥ 10 reps.
- **Deployment share is 1.0** under both estimators. A man DB's peak speed on a vertical is set by the rep, not by him.
- **Reliability is nominally 0.36,** but its interval is −0.74 to 0.75.
- **Pooling with WR/TE** narrows the interval by only 9%, short of the 15% bar. If the DB carry is zero, pooling costs power (0.68 → 0.59 at ρ 0.3).
- **Side check:** WR gauntlet peak deceleration shows no truncation artifact.
  - On core covariates (n 86) it repeats at 0.62, and 0.58 with class FE.
  - The n-25 five-covariate figure is fragile (0.17 with class FE).

### 2026-11-19 — Delivery plan (scout, then ideator on Opus)
- **Scout:** spec for the Monday film-review queue, raising football to about 6/10.
- **Ideator:** writeup and visual plan, predicting about 7 weighted.
- Both are condensed in `writeup/plan.md`.

## Key decisions

- **Tyler, 2026-11-19:**
  - B + E as the plan of record, with the DB check (C) in parallel. C has now failed.
  - On the data-science floor: in practice only the speed family repeats (forty top speed, and maybe the acceleration build constant τ). WR gauntlet deceleration also repeats, at n 86, but is untested.

## Outcome

- Reach and the DB arm are dropped.
- **Open for Tyler, all in `writeup/plan.md`:**
  - #12 demoted to descriptive (PR 17);
  - the ghost-vs-median queue comparison;
  - whether to pre-register a rep-level cost check as test #13.

## Where to look for more

- `results/reach-viability.json`
- `results/db-speed-carry-check.json`
- `writeup/plan.md`
- PR 17
