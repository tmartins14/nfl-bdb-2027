---
title: Revision A — a football consequence on verticals where top speed had time to matter
status: done
started: 2026-11-21
completed: 2026-11-21
repo: nfl-bdb-2027
area: notebooks, results
related_prs: [24]
related_docs: [docs/task-history/2026-11-20-phase-e-build.md, writeup/final/judge.md, docs/task-history/2026-11-11-phase-c-feasibility.md]
tags: [revision, post-lock, exploratory, football-consequence]
---

# Revision A — a football consequence on verticals where top speed had time to matter

## Summary

The revision round's first item. An outside review found no football consequence in the entry: "Combine speed predicts game speed" can read as speed predicting speed. **The question:** on vertical reps where the throw came late enough for top speed to matter, does Combine top speed relate to a football outcome? It is post-lock and exploratory, and the rule below is written before any join. **Outcome:** the gates showed no between-player design reaches the power bar (0.28 at ρ 0.3). Tyler chose to run the pre-written between-player estimate anyway, with the critic's fixes. It came back **P2, not settled: r 0.05 [−0.15, 0.25], n 59.** The writeup carries it in one sentence, and no second outcome is tried.

## Context

- Tyler's brief (2026-11-21): use the 1,721 vertical reps where the runway was there. Candidate outcomes: target rate, air yards, EPA. The scout picks one that measures performance, not usage. If the result is null, report it in one sentence, and don't go looking for a second outcome.
- **Count check.** 1,721 = 9,536 thrown verticals − 7,815 thrown before his own forty reached 95% of its peak + 0.3 s (`results/writeup-numbers.json` `runway_margin.time_hist`). The 7,803 in the writeup excludes 12 no-pass excuses from that 7,815. The gate code reproduces 1,721 exactly.
- **Earlier tests on these data** (each disclosed):
  - **Q-E2:** yards per vertical route. Stopped at its gate (reliability 0.27). The rule also ruled out switching to vertical target rate after the gate.
  - **Q-E4:** late-throw speed carry on Q-E4's T_pos set. Stopped at its power gate (0.41 at ρ 0.3).
  - **VSP (Phase C):** Combine top speed against separation on deep verticals. Null, 0.02 [−0.21, 0.27], n 46.

## What was done

### 2026-11-21 — Outcome choice (scout)
- **Primary outcome: separation at the throw (`separation_at_pass_forward`), on every rep in the set, targeted or not.** It is the only candidate produced against a defender, and it exists whether or not he was targeted.
- **Rejected:**
  - **Target rate:** the QB's read plus play design, and Q-E2's decomposition outcome.
  - **Air yards:** depth, which is speed again.
  - **Catch rate and EPA per target:** the QB plus coverage, from about two targets per player.
  - **EPA per route:** Q-E2's yards-per-route outcome again.
- **Disclosure:** on this subset, separation re-tests the VSP null. The subset was chosen after that null was seen.
- Football objections, recorded for the critic:
  - **stacking:** on top at under 1 yd of separation is open;
  - **zone voids** at late throws;
  - **broken plays:** late throws over-represent scrambles and progressions that went elsewhere;
  - **clear-out roles.**

### 2026-11-21 — Gates, outcome-blind (design-statistician; `notebooks/qeA_gates.py` → `results/football-consequence-gates.json`)
Game-only reliability, plus a power simulation using real Combine feature values and simulated outcomes. No join.

**Rep sets:**
- **Own-curve set, 1,721 reps.** Its threshold depends on the feature by construction: Combine top speed tracks the time to 95% of peak (Combine-only partial r 0.46).
- **T_pos set (Q-E4's committed thresholds, WR 3.65 s, TE 3.60 s; all thrown reps), 1,534 reps.**
  - Its threshold is fixed per position, so it removes that dependence.
  - 1,518 reps have a separation value; 214 are targeted.
  - 78 players have at least one rep; 59 have at least 8 and 41 have at least 12.

**Reliability on the T_pos set:**
- Separation, single rep: ICC 0.026.
- Separation, player mean (odd/even, Spearman-Brown): 0.50 [0.11, 0.70]. **Passes the 0.3 gate.**
- Target: 0.17. Fails.
- Air yards and catch rate: only about 14 players have 2 or more targets in each half. **Not testable.**

**Power, P(lower95 > 0) at ρ 0.3 (bar 0.5):**

| Design | Separation |
|---|---|
| (a) player-level partial r, ≥ 8 reps | 0.28 |
| (b) rep-level, all players | 0.34 |

- **No outcome or design clears the bar.**
- Even a perfectly reliable outcome reaches only 0.78 at these player counts.
- The effective n is about 22, because most players have few reps.

**Design (c) clears the bar, but asks a different question.**
- **Question:** within a player, do the reps where he reaches more of his Combine top speed before the throw come with more separation?
- **Model:** player fixed effects, player-clustered standard errors.
- **Power:** 0.51 at a within-player correlation of 0.05, and 0.96 at 0.10. The false-positive rate is about 0.03.
- **Caveat:** within a player his Combine peak is a constant. So (c) asks whether faster reps come with more separation, using his Combine top speed as the yardstick. It is not a between-player Combine link.

## Pre-written rule (draft, 2026-11-21, before any join; awaiting critic and Tyler)

Shared by both options:
- **Rep set:** T_pos, all thrown verticals of the 79 (GO, POST, CORNER, WHEEL; not nullified), with `t_forward` ≥ T_pos[position]. **The no-pass excuse is not applied:** its "≥ 3.5 s and untargeted" arm selects on target.
- **Outcome:** `separation_at_pass_forward` (yd), per rep, targeted or not. Missing values are dropped and counted.
- **Reported always:**
  - the own-curve (1,721) version;
  - a WR-only version;
  - Q-E4's two selection checks (Combine top speed against his share of qualifying reps, and against his mean throw time).
- **Inference:** player bootstrap, 2,000 draws, seed 20261118, 95% interval.
- **Label and family:** post-lock and exploratory. Outside the BH family (m stays 11), and disclosed as an added look.
- **Output:** `results/football-consequence.json`. Code: `notebooks/qeA_consequence.py`.

### Option 1 — between players (the question Tyler asked; power 0.28)
- **Estimate:** `speed_carry_stage2.estimateCarry` with position and class fixed effects. The regressor is mean Combine top speed; the outcome is his mean separation on the set. Players need ≥ 8 reps (n 59).
- **Wording:**

| Condition | Sentence |
|---|---|
| lower95 > 0 | "On verticals thrown late enough for top speed to matter, receivers with faster Combine clips also had more separation at the throw: r X (L to U), n players. Exploratory; it re-tests a null we found on all deep verticals." |
| covers 0, upper95 ≥ 0.3 | "Whether Combine top speed buys separation on those reps isn't settled at n players (r X, L to U)." |
| covers 0, upper95 < 0.3 | "On those reps Combine top speed is not shown to buy separation: r X (L to U), upper bound under 0.3." |
| upper95 < 0 | "Unexpected sign: faster Combine clips came with less separation on those reps (r X, L to U). Check clear-out roles first." |

### Option 2 — within player (powered; a different question)
- **Feature per rep:** the share of his Combine top speed reached before the throw. That is the maximum of his game speed from the snap to `t_forward`, divided by the peak of his mean Combine forty curve (`qeA_gates` `share_peak_pre_throw`).
- **Model:** separation on that share (within-player z) with player fixed effects, plus route-type fixed effects, `t_forward` and man vs zone (`team_coverage_man_zone`). Player-clustered standard errors and a player-bootstrap interval. Players need ≥ 5 reps.
- **Reported:** the standardised within-player slope (yd of separation per within-player SD of share), and the within-player correlation.
- **Wording:**

| Condition | Sentence |
|---|---|
| lower95 > 0 | "On verticals thrown late enough for top speed to matter, a receiver had more separation at the throw on the reps where he got closer to his Combine top speed: X yd per SD (L to U), within the same player. Exploratory; it can't separate speed from coverage he was given." |
| covers 0 | "On those reps, getting closer to his Combine top speed was not shown to come with more separation (X yd per SD, L to U)." |
| upper95 < 0 | "Unexpected sign: on reps where he got closer to his Combine top speed, separation at the throw was lower (X, L to U)." |

- **Always added under Option 2:** "Within a player, his Combine speed is fixed, so this links game speed to separation, with the Combine as the yardstick."
- **Never say:** that speed causes separation; "effort"; that games compress speed; that this upgrades the locked 0.42.

### Where the result goes
- **One paragraph in the re-spined writeup,** after the carry finding. A chart only if it earns the slot freed by dropping the Monday page.
- **If the result doesn't resolve:** one sentence, and no second outcome is tried.

### 2026-11-21 — Critic's read of the draft
**Verdict:** stop. If Tyler wants a sentence anyway, run Option 1 only, with the fixes below. Don't run Option 2 as written.

**Option 2:**
- **Its power is mostly power to detect bias.** Press vs off cushion, contact at the line, the coverage shell and blown coverages raise both his speed and his separation within a player, and r 0.05 is enough.
- **`t_forward` responds to separation** on targeted reps, so adjusting for it, and the T_pos filter itself, conditions on something the outcome affects.
- **The Combine drops out of the estimate:** the share's denominator is constant within a player.
- **It changes the question after the gate** (the Q-E2 forking path), and it doesn't link Combine tracking to games.

**Option 1:**
- **P3 must key on the disattenuated upper bound** (`rho_hi95`, as the locked stage-2 code does), not on r. The mean r̂ at ρ 0.3 is 0.18, so an r-based P3 repeats the Q-E2 trap. Print both r and ρ.
- **Add sensitivities, reported only:**
  - log pick and the NGS score;
  - a winsorised or rank version, since separation is heavy-tailed (within-player SD about 2.3 yd).
- **Family size:** if it runs, it is a 12th test. Disclose #11's adjusted p at m = 12 (0.012).
- **Value:** power 0.28 on a subset of a null already seen. Stopping is consistent with Q-E4, which stopped at 0.41.

**Outcome definition:** zone safeties and stacking both distort separation. Write down the column's source, and check it against tracking on a sample.

### 2026-11-21 — Tyler: run Option 1 with the critic's fixes. Final rule, locked before any join
Option 2 is not run. Everything in "Pre-written rule" above stands except the following, which supersede it.
- **Estimate:** `speed_carry_stage2.estimateCarry` on the T_pos set. Players with ≥ 8 reps (n 59).
  - The regressor is mean Combine forty top speed.
  - The outcome is his mean `separation_at_pass_forward` over the set, targeted or not.
  - Position and class fixed effects.
  - Bootstrap: players, 2,000 draws, seed 20261118 (the project's analysis seed; the gates used 20261121 for simulation only).
  - **Printed:** r [L, U], and the disattenuated ρ [ρL, ρU].
- **Verdict keys:** **P1** on r's lower bound. **P2, P3 and P4** on ρ's upper bound, as the locked stage-2 code does.

| Row | Condition | Sentence |
|---|---|---|
| P1 | r lower95 > 0 | "On verticals thrown late enough for top speed to matter, receivers with faster Combine clips also had more separation at the throw: r X (L to U), n players. Exploratory; it re-tests a null we found on all deep verticals." |
| P2 | covers 0, ρ upper95 ≥ 0.3 | "Whether Combine top speed buys separation on those reps isn't settled at n players (r X, L to U)." |
| P3 | covers 0, ρ upper95 < 0.3 | "On those reps Combine top speed is not shown to buy separation: r X (L to U); even corrected for noise, the upper bound is under 0.3." |
| P4 | ρ upper95 < 0 | "Unexpected sign: faster Combine clips came with less separation on those reps (r X, L to U). Check clear-out roles first." |

- **Sensitivities, reported only; they never change the row:**
  - the own-curve set (1,721);
  - WR only;
  - log pick (undrafted flag) and the NGS score added;
  - separation winsorised at each position's 5th and 95th percentile of reps;
  - Q-E4's two selection checks.
- **Outcome check, before the join:**
  - Record the column's source (`player_play.csv` `separation_at_pass_forward`).
  - On 20 random reps from the set, compare it with the distance to the nearest defender at `pass_forward`, computed from tracking (game-only).
  - Report the median absolute difference.
- **Family:** it is a 12th test. The writeup reports #11's adjusted p at m = 12 (0.012, `results/bh-family.json`).
- **Where it goes:** whatever it shows, one sentence in the re-spined writeup (two if P1), and no second outcome. No new figure unless P1.

### 2026-11-21 — Run (analyst; `notebooks/qeA_consequence.py` → `results/football-consequence.json`)
Implemented as locked at `f98c59c`.

**Sample:** T_pos set, 1,534 thrown reps; 1,518 have separation (16 dropped). n 59 players with at least 8 reps (48 WR, 11 TE).

**Primary:** r 0.054 [−0.147, 0.251].
- The disattenuated ρ is 0.11 [−0.39, 0.66]. The row is keyed on its upper bound.
- **Row P2.** Coded sentence: "Whether Combine top speed buys separation on those reps isn't settled at 59 players (r 0.05, -0.15 to 0.25)."

**Sensitivities (reported only), r [95%]:**

| Version | r [95%] |
|---|---|
| Own-curve set (n 57) | 0.003 [−0.20, 0.21] |
| WR only (n 48) | 0.04 [−0.20, 0.27] |
| + log pick and NGS | 0.13 [−0.09, 0.34] |
| Winsorised | 0.05 [−0.14, 0.25] |
| Selection check: share of his thrown verticals that qualify | 0.11 [−0.10, 0.34] |
| Selection check: mean `t_forward` | −0.04 [−0.33, 0.23] |

- Neither selection check clears 0.
- Two unplanned comparator-only runs are in the JSON only, labelled unplanned.

**Outcome check: not run as specified.**
- Game tracking holds only Combine-matched players, so there are no defenders to measure.
- On the 14 of 20 sampled reps with a matched defender tracked, the column was never larger than that defender's distance, and it matched exactly in 5.
- So the column comes from full tracking, but it is unvalidated here.
- Disclosed in technical §4; the median difference is never quoted.

### 2026-11-21 — Critic's read of the result
**Verdict:** the code matches the locked rule, and P2 follows mechanically.
- **ρ is not trustworthy as a size.** The outcome's estimator reliability is 0.25 (method of moments with class FE), against the gate's Spearman-Brown 0.50 [0.11, 0.70]. Different estimators, consistent, but ρ roughly doubles r, so ρ stays out of prose.
- **The added pick and NGS sensitivity** (r 0.13) partly controls away the feature, because NGS includes the forty. Notebook only.

**Fix applied:**
- Speed Exchange Rate is already test 12 (`results/bh-family.json`), so this is a 13th look.
- `notebooks/bh_family.py` now writes `alongside_m13`. Speed Carry's adjusted p is 0.013 at m = 13 (0.011 at m = 11, 0.012 at m = 12).

**Sentence for the writeup (critic, from results):** "As an added exploratory look (test 13), on deep routes thrown late enough for top speed to matter, whether Combine top speed buys separation at the throw isn't settled at 59 players (r 0.05, −0.15 to 0.25). Counting it, Speed Carry's adjusted p is 0.013 at m = 13."

## Key decisions
- **Separation, not target rate:** performance against a defender, not the QB's choice. Target rate also failed reliability on this set (0.17).
- **T_pos set over the own-curve set:** the own-curve threshold depends on the feature.

## Outcome
**Done.** The pre-written estimate is reported: not settled, r 0.05 [−0.15, 0.25], n 59.
- The re-spined writeup (item B) carries it in one sentence, where the football consequence would have gone.
- The freed words go to the carry finding and the Monday prototype, not to another outcome.
- **Open:** whether separation captures stacking and zone voids. Untested; named in the limits.

## Where to look for more
- `notebooks/qeA_gates.py`
- `results/football-consequence-gates.json`
- `docs/task-history/2026-11-20-phase-e-build.md` (Q-E2, Q-E4)
