# Phase B angles: candidates and the shortlist

Nov 11, 2026 · orchestrator (Opus), from the ideator (Fable) and the critic (Opus)

## TL;DR

- **Five angles go to Phase C,** framed by a "which numbers can a scout trust" gate table:

  | Angle | Group | Bet |
  |---|---|---|
  | Indy Twin | DB, replicated on WR | Combine max acceleration (A0) beyond max speed (S0) |
  | Flip-and-Go | DB | The back-pedal flip |
  | Second-Effort | DL | Re-acceleration after the move |
  | Mirror Lag | OL | Lateral reversal in the wave |
  | Gauntlet Retention | WR | Speed held through catches |

  Nine angles were cut or merged.
- **Power is the binding constraint.** About 60–70 usable players per group can detect a partial r of about 0.35–0.45 beyond the baseline. The literature's best effects are around 0.2–0.3. Expect mostly nulls and report them honestly.
- **Most position drills were tracked once per player.** Feature reliability can be measured only for a few drills, which pushed the shortlist toward the forty, gauntlet, DB 45° back-pedal, DL pass-rush drill and within-rep measures.
- **TE is out as a headline.** Only 23 TEs have ≥ 50 routes, so it is descriptive at most.
- **Run first in Phase C:** the odd/even-week reliability of each per-player outcome. If the outcomes don't repeat, nothing can pass. That check uses no Combine data, so it can't leak.
- **The FDR family is fixed now at 6 primary tests,** with BH at q = 0.05.

## How this was made

1. **Counts first.** The clerk counted analysable players per position group and drill: `scripts/count_power.py` → `results/phase-b-counts.json`. These are the only numbers in this doc that are ours. Anything else marked *lead* comes from the Phase A research and hasn't been reproduced.
2. **Ideation.** The ideator generated 14 angles from `docs/research/2026-11-phase-a.md`.
3. **Prune.** The critic checked each angle for power, confounding, reliability and outcome validity against the counts, and cut the list to the shortlist below.

### Shared conventions (every angle)
- REG season only (`games.season_type`). Drafted players only, so inference covers that population.
- Baseline: `draft_overall_pick` + `ngs_athleticism_score`. Show the gain with leave-one-class-out (2023/2024/2025) and intervals.
- Declare the number of tests in advance and apply FDR.
- Compute acceleration as ds/dt from `s`, or standardise it within season (2023 offset, *lead*). Take Combine distance from x/y, never `dis`. Detect the drill start from speed.
- Report test–retest reliability before using a feature, where repeat attempts exist (see below).

## Power inputs (from `results/phase-b-counts.json`)

| Group | At Combine | Drafted | Any REG play | ≥100 REG plays | Per-opportunity outcome with ≥50 plays | Tracked forty + ≥100 REG plays |
|---|---|---|---|---|---|---|
| DB | 122 | 97 | 96 | 73 | 74 with ≥50 coverage snaps | 62 |
| DL | 118 | 89 | 98 | 77 | 82 with ≥50 pass rushes (`player_get_off` set) | 60 |
| OL | 121 | 89 | 91 | 69 | 70 with ≥50 pass-block snaps (`pressure_allowed` set) | 56 |
| TE | 42 | 31 | 33 | 21 | 23 with ≥50 routes | 18 |
| WR | 107 | 77 | 83 | 63 | 69 with ≥50 routes | 57 |

**Caveats on these counts (from the critic):**
- They're ceilings. They aren't restricted to drafted players or to players with the drill tracked, so the realistic n is probably 10–20% lower.
- "Coverage snaps" means non-null `coverage_assignment`, and DL have it on 79 players, so the field is likely filled for pass rushers too. DB 74 is "defensive pass snaps", not man-coverage snaps.
- "Pass rushes" means non-null `player_get_off`, which drops rushes that never cross the line. That denominator selects on the outcome, so Phase C must rebuild it from dropbacks × `blitzing`.
- The meaning of a null `pressure_allowed`, and whether `player_play` has one row per player per play, haven't been checked.
- Classes and seasons are unbalanced. The 2025 class has only one season of games (rookie year), so a leave-out-2025 fold tests on rookies only, while older classes mix in later career stages.

**Most position drills were tracked once per player.** Players with two or more tracked attempts:

| Group | Drills with repeat attempts for most players | Single-attempt drills (repeats for ≤ 14 players) |
|---|---|---|
| DB | Forty 93/102, 45° back-pedal 119/122, line drill 82/85 | 90° break-to-ball, box, gauntlet, W drill, both Teryl Austin drills, shuttle, 3-cone |
| DL | Forty 84/93, pass-rush drill 106/118 (two sides = two moves), short zone breaks 39/40 | Wave/lateral reaction, four-bag, body control, run-and-club, hoop (10/109), shuttle, 3-cone |
| OL | Forty 84/95, pass-rush drop 118/120 (two reps differ in side and stance) | Five-yard wave, all three pull drills, mirror, screen, shuttle, 3-cone |
| TE | Forty 32/34, gauntlet 39/41, corner route 29/30 | Other route drills, over-the-shoulder, block explosion |
| WR | Forty 82/94, gauntlet 93/107 | Every route drill (≤ 14 repeats each), over-the-shoulder, shuttle, 3-cone |

Checked against `event_id` as well as `attempt`: separate events don't hide extra reps. Shuttle and 3-cone tracking cover only 19–54 players per group.

A second attempt isn't always a like-for-like repeat:
- The DL pass-rush drill's two sides are different moves (swim vs rip).
- The OL drop's two reps differ in side and stance.
- The DB 45° and gauntlet repeats may be mirrored directions.
- `SHORT_ZONE_BREAKS` may bundle three different breaks.

Drill names also vary in spelling (`LINE` 33 vs `LINE_DRILL` 85, the two over-the-shoulder spellings, the two mirror-drill spellings, the two speed-out spellings), so per-drill counts are split until the names are merged.

**Power.** Fisher-z, 80% power, a 3-variable baseline (pick, NGS, one covariate). Smallest detectable partial r, at α = 0.05 / at the FDR-adjusted α ≈ 0.008:

| n | 70 | 60 | 45 | 23 |
|---|---|---|---|---|
| Detectable r | 0.34 / 0.41 | 0.36 / 0.44 | 0.42 / 0.51 | 0.59 / 0.69 |

The literature's best Combine–performance r is about 0.2–0.3 (*lead*), and that's without a draft-pick control. Unreliable features and outcomes shrink observed r further. **Expect mostly nulls, and plan to report them as estimates with intervals.** Per-play models don't add power for a player-level predictor, because the unit is the player.

## The shortlist

The critic's overall verdict is **weak, but sound**. The design is right: per-opportunity outcomes, the baseline, leave-one-class-out and fixed gates. Power is what will decide it. The pruning used counts only, never outcome data, so no outcome results have shaped the choice yet.

The hook, from the ideator: **"The stopwatch times the start; tracking times the restart."** Stopwatch times and the NGS athleticism score measure the first move from a standstill. Every shortlisted angle measures what happens after it: the flip, the reversal, the re-acceleration, speed held through a catch, and acceleration separated from top speed. The baseline is blind to all of these by construction.

### A. Indy Twin: DB primary, WR replication (2 tests)
- **Question:** does Combine max acceleration (A0) add anything beyond max speed (S0) and the baseline?
- **Changed from the ideator's version:** the "Combine minus game A0 gap" is dropped. It uses game data from the same seasons as the outcome, which is leakage. Game-side A0 and S0 stay as like-for-like checks with intervals only.
- **Phase C test:**
  1. Fit Combine A-S envelopes from ds/dt, with coordinates resampled to the 1/60-yd grid so 2025 matches 2023–24.
  2. Measure A0 reliability with an odd/even split-half across drills.
  3. Compute the player-level partial r of A0, beyond pick + NGS + S0, with leave-one-class-out (LOCO):
     - DB: ball-flight gain per target (separation at `pass_forward` minus distance at `pass_arrived`), adjusted for air time, man/zone and depth
     - WR: `separation_at_pass_forward` per route
- **Kill if:** Spearman-Brown reliability of A0 is below 0.6; or the partial r is below 0.15; or the out-of-class error doesn't improve in at least 2 of 3 folds.
- **Main confounds:**
  - Role and snap selection by pick (CB vs S, how much man coverage).
  - Measurement differences by class (2025 coordinate precision; the 2024 DB truncation feeding the envelope).
- **Risk:** start acceleration barely repeats for DB and WR (0.26 / 0.02, *lead*). This is the most likely angle to die at the reliability gate.

### B. Flip-and-Go: DB (1 test, shares A's DB outcome)
- **Phase C test:**
  1. Check whether the 2024 45° reps contain a speed trough followed by re-acceleration.
  2. Count the usable players: drafted, with ≥ 50 coverage snaps and ≥ 10 targets.
  3. Measure the ICC of transition time across attempts. Check that the two reps aren't mirrored directions first.
  4. Compute the partial r of transition time with ball-flight gain.
- **Kill if:** usable n is below 45; or the ICC is below 0.5; or the partial r is below 0.15.
- **Main confounds:**
  - Missingness by class from the truncation.
  - Press vs off alignment and how much man coverage the player plays.

### C. Second-Effort: DL (1 test; crowded ground)
- **Phase C test:**
  1. Build the rush denominator from dropbacks (`pass_result != ""`) × `blitzing`, not from get-off.
  2. Fix the long-dropback cut before looking at outcomes (for example 2.5 s to `pass_forward`).
  3. Check reliability three ways:
     - the swim-vs-rip correlation of post-bag re-acceleration
     - an odd/even-week split-half of the pressure rate
     - the partial r beyond pick + NGS + weight + the Combine first-10-yd split
  4. Use game get-off only in a sensitivity analysis, because it's measured after the Combine.
- **Kill if:** the cross-move r is below 0.4; or the outcome split-half is below 0.3; or the partial r is below 0.15.
- **Main confounds:**
  - Weight, and edge vs interior alignment.
  - Pick → passing-down usage and double-teams.

### D. Mirror Lag: OL (1 test)
- **Phase C test:**
  1. Measure the odd/even split-half of reversals in the five-yard wave.
  2. Measure the split-half of the pressure-allowed rate on long dropbacks, excluding `unblocked_pressure`.
  3. Compute the partial r beyond pick + NGS + weight + T/G/C.
- **Kill if:** the reversal split-half is below 0.6 (a higher bar, because the halves come from the same rep); or the outcome split-half is below 0.3; or the partial r is below 0.15.
- **Main confounds:**
  - Tackle vs interior, and LT assignment by pick.
  - QB time to throw and the team's protection scheme.
- **Risk:** pressure allowed is rare per snap, so the per-player rate may not repeat. This is the angle most exposed to the outcome-reliability doubt.

### E. Gauntlet Retention: WR (1 test; absorbs Catch Carry)
- **Phase C test:**
  1. Count WRs with at least k targeted crossers. Fix k before looking (for example 15).
  2. Measure the ICC of gauntlet retention across attempts, checking direction.
  3. Compute the partial r beyond pick + NGS + forty top speed. Enter forty top speed as a covariate, not as a ratio denominator, to avoid a spurious ratio correlation with NGS.
- **Kill if:** n is below 45; or the ICC is below 0.6; or the partial r is below 0.15.
- **Main confounds:**
  - Forty speed.
  - Route depth, QB timing and separation at the throw.
- **Open choice, decided before Phase C:** which is the primary outcome?
  - YAC over expected: a performance measure, but possibly unreliable.
  - The catch-point speed ratio: closer to the drill, but a movement rather than a performance.

  The critic was unsure which to pick; see "Decisions for Tyler".

### F. Scout's Trust Index (framing, no extra tests)
- A gate table over A–E only: repeats → transfers like-for-like → adds to the baseline.
- It becomes the writeup's limits section, so the nulls are part of the story.
- Restricting it to the shortlist's features keeps it from turning into a forking-path machine.

### Test accounting
- **FDR family: 6 primary tests** (A ×2, B, C, D, E), BH at q = 0.05.
- An angle that dies at a pre-outcome gate counts as p = 1. Reliability gates are thresholds on estimates, not tests.
- Like-for-like transfer links get intervals only.
- Secondary outcomes are robustness checks and can't rescue a failed primary.
- Any re-tuning and re-testing on the same data adds to the count.

### Before Phase C starts
1. **Outcome reliability first.** Run an odd/even-week split-half (Spearman-Brown) of each primary per-player outcome, adjusted for context, at the planned thresholds. It uses no Combine features. This is the doubt that would most change the ranking.
2. **Fix the counts in `scripts/count_power.py`:**
   - restrict to drafted players with the drill tracked
   - tabulate the values of `coverage_assignment` and `pressure_allowed`
   - rebuild the rush denominator from dropbacks
   - check one row per player per play
   - merge drill-name variants
   - add a draft_year × season cross-tab
   - add recording durations per drill and class, to test the 2024 DB truncation lead
3. **Reproduce the audit notebook's reliability numbers** on our data before relying on them (the Phase A hand-off).

### Decisions for Tyler
- **Is DB worth two of six tests (A and B)?** They share an outcome, so a DB-specific quirk would hit both. The alternative is to drop B and run 5 tests, a smaller FDR family.
- **E's primary outcome:** YAC over expected or the catch-point speed ratio.
- **C is on crowded ground.** It stays because the post-move phase and the corrected denominator are distinct from public work. It's the first to drop if Phase C needs to shrink.

## All 14 candidates

Each entry gives the hypothesis, rival explanations, outcome, Combine features and hero visual, plus the critic's verdict.

### 1. Flip-and-Go · DB · open, like-for-like
- **Hypothesis:** a shorter back-pedal-to-drive transition at the Combine predicts a shorter transition on man-coverage snaps in games. The game transition predicts peak closing speed during ball flight, beyond the baseline.
- **Rivals:** draft capital buys easier matchups; scheme (press vs off vs zone) sets how often a back-pedal happens; size and length; the 2024 recordings are truncated, so data is missing by class.
- **Outcome:** per man-coverage snap with a back-pedal at the snap (game `o` vs `dir`): frames from the speed trough to drive speed. Per target: peak closing speed toward the receiver between `pass_forward` and `pass_arrived`.
- **Features:** 45° back-pedal drill, break phase: transition time, deceleration into the trough, re-acceleration out. The flip is inferred from a `dir` reversal, since there's no Combine `o`. Line drill as fallback.
- **Hero visual:** the Combine rep beside a game snap for the same player, with speed traces and the transition window shaded.
- **Verdict:** **Keep, conditional (B).** n ≈ 40–45: 122 drill players, minus the 2024 class if truncated, crossed with coverage snaps and drafted status. Detectable r 0.43 / 0.52. Reliability measurable (119 with repeats). Worst problem: the truncation removes the largest class, so data is missing by class and a LOCO fold is lost.

### 2. Ball-Flight Gain · DB · open
- **Hypothesis:** a smaller tracking COD deficit (3-cone time minus forty time at matched distance) predicts more ground gained on the receiver while the ball is in the air.
- **Rivals:** air time and throw depth; zone defenders start farther away; 3-cone skippers aren't random; receiver quality.
- **Outcome:** per target, separation at `pass_forward` minus distance at `pass_arrived`, with air time and man/zone as covariates.
- **Features:** 3-cone or shuttle composite against the player's own forty.
- **Hero visual:** COD deficit against baseline-residual gain, plus one animated play.
- **Verdict:** **Cut; its outcome becomes the shared DB outcome.** n ≈ 15–20 (3-cone 24, shuttle 28). Detectable r ≈ 0.65 / 0.75. Almost no repeats. Drill skippers are missing not at random (top picks skip).

### 3. Lateral Re-Start · DL · open (run defence)
- **Hypothesis:** faster lateral reversal in the wave/lateral-reaction drill predicts a higher rate of being near the ball carrier on run snaps, beyond the baseline plus weight.
- **Rivals:** alignment (nose vs 3-tech); one-gap vs two-gap scheme; weight; run-down rotation.
- **Outcome:** per run snap, within 2 yd of the carrier at `first_contact`/`tackle`. Cross-check with tackles and assists per run snap.
- **Features:** `FRONT_START_WAVE_DRILL_AND_LATERAL_REACTION`, cue-free reversal duration, deceleration and re-acceleration.
- **Hero visual:** the wave rep beside a cutback pursuit, with reversal windows shaded.
- **Verdict:** **Cut.** n ≈ 65–75, but 0 repeat attempts. Reversal time includes reaction to a coach's cue that isn't recorded. Being near the carrier mostly reflects alignment and gap scheme.

### 4. Second-Effort · DL · crowded
- **Hypothesis:** faster re-acceleration after the swim/rip predicts pressure on long dropbacks, beyond the baseline and `player_get_off`.
- **How it beats the field:** it measures the phase after the move, not get-off or bend. It conditions on dropback length, controls for get-off and splits by move (side of the drill).
- **Rivals:** get-off and weight; QB and protection; double-teams follow draft capital.
- **Outcome:** per rush snap, pressure on dropbacks over a pre-set cut; `time_to_qb_hurry`.
- **Features:** `PASS_RUSH_DRILL`, post-bag phase, by side.
- **Hero visual:** swim and rip speed traces beside a late pressure.
- **Verdict:** **Keep (C).** n ≈ 70–78. Detectable r 0.33 / 0.40. Reliability only as a swim-vs-rip lower bound. Worst problem: the `player_get_off` denominator selects on the outcome, so it's rebuilt from dropbacks. Crowded ground.

### 5. Mirror Lag · OL · open
- **Hypothesis:** shorter lateral reversals in the five-yard wave predict less pressure allowed and later `time_to_pressure_allowed` on long dropbacks, beyond the baseline plus weight.
- **Rivals:** tackle vs guard opponents; the QB holding the ball; unblocked pressure and scheme; early picks face better rushers.
- **Outcome:** per pass-block snap on long dropbacks, `pressure_allowed` excluding `unblocked_pressure`, and `time_to_pressure_allowed`. `peak_pressure_probability_allowed` is a per-play scalar, so no fixed-window claim.
- **Features:** `FIVE_YARD_WAVE_DRILL_SLIDE_AND_SHUFFLE`: reversal duration and re-acceleration averaged across reversals, plus decay within the rep. Several reversals per rep allow a within-rep reliability estimate.
- **Hero visual:** the wave rep beside a long pass set with lateral velocity traces; an out-of-class error bar with and without the metric.
- **Verdict:** **Keep (D).** n ≈ 60–65. Detectable r 0.35 / 0.42. No repeat attempts, only a within-rep split-half. Worst problem: pressure allowed is rare per snap, so the per-player rate may barely repeat. Tackle vs guard follows pick.

### 6. Pull Twin · OL · open, like-for-like (run blocking)
- **Hypothesis:** Combine pull speed predicts game pull speed, and game pull speed predicts run success on pull plays.
- **Rivals:** gap-scheme teams pull far more; weight; the back and box count drive run success; centres and tackles rarely pull.
- **Outcome:** per detected game pull (lateral displacement after the snap on run plays): speed at 5 yd of travel, and play success (EPA > 0 or yards against distance), with team-season as a random effect.
- **Features:** the three `OL_PULL_DRILL_*` drills, first 5 yd after the detected start.
- **Hero visual:** the Combine pull and a game pull for the same player, aligned at the start.
- **Verdict:** **Cut.** Pull drills exist (93–119 players, single attempt), but game pullers are probably 25–40 per sample. Run success on pull plays is a team, back and box-count outcome.

### 7. Set Asymmetry · OL · adjacent to one public notebook
- **Hypothesis:** the left/right gap in set depth in the first second of `PASS_RUSH_DROP` predicts quick pressure when the player lines up on his weaker side.
- **Rivals:** each side uses a different stance (3-point vs 2-point); the team assigns the side; tackle vs guard; draft capital decides who plays LT.
- **Outcome:** per pass-block snap, `quick_pressure` by side (`lined_up_position`). Like-for-like set depth at 1.0 s.
- **Features:** `PASS_RUSH_DROP`, first 1.0 s, rep side from direction.
- **Hero visual:** mirror-image traces for the two reps, sorted by asymmetry.
- **Verdict:** **Cut.** Side is perfectly confounded with stance (right = 3-point, left = 2-point). One rep per side, so the asymmetry's reliability can't be measured, and most OL play one fixed side.

### 8. Pads Speed · TE · open, thin
- **Hypothesis:** route-drill top speed relative to forty top speed predicts game top speed on vertical routes and separation on them.
- **Rivals:** in-line vs flexed alignment; blocking snaps missing from the data; weight; n = 42.
- **Outcome:** per vertical route, top speed before `pass_forward` and `separation_at_pass_forward`.
- **Features:** gauntlet and route-drill top speed over forty top speed.
- **Hero visual:** a three-point line per TE: forty, drill and game top speed.
- **Verdict:** **Cut, descriptive only.** n = 23 (18 with a tracked forty). Detectable r ≈ 0.6–0.7. Blocking snaps are missing, so the routes in the data are selected by role.

### 9. Catch Carry · WR + TE · open (catch point)
- **Hypothesis:** a smaller speed dip through the over-the-shoulder catch predicts a smaller dip through catches in games, and YAC over expected per reception.
- **Rivals:** QB ball placement; scheme and route family; size; ball rows for only 54 players, so the catch is inferred from the speed trough.
- **Outcome:** per reception, `yards_after_catch − expected_yards_after_catch` and a speed-retention ratio.
- **Features:** over-the-shoulder catch phase (min speed / peak speed); the gauntlet.
- **Hero visual:** Combine and game speed traces overlaid, catch at t = 0.
- **Verdict:** **Merged into E.** Over-the-shoulder has a repeat for only 1 WR, and the catch has to be inferred from a speed trough. Its YAC-over-expected outcome moves to E as a candidate primary outcome.

### 10. Gauntlet Retention · WR · open
- **Hypothesis:** holding speed across the gauntlet (relative to forty top speed) predicts catch-point speed on crossers and YAC over expected.
- **Rivals:** route depth and QB timing; scheme; weight; separation at the throw.
- **Outcome:** per crossing route, speed at `pass_arrived` over speed at `pass_forward`; YAC over expected.
- **Features:** gauntlet mean speed, plus the count and depth of speed dips.
- **Hero visual:** the gauntlet speed trace with catch dips marked, beside a crosser.
- **Verdict:** **Keep (E), absorbing 9.** n ≈ 40–60. Detectable r 0.36–0.42 / 0.44–0.51. Reliability measurable (93 with repeats). Worst problem: a ratio over forty top speed shares a denominator with NGS. Use a covariate instead.

### 11. Break Twin · WR · crowded
- **Hypothesis:** game deceleration into the break predicts separation within a route family. Combine deceleration predicts game deceleration only where it repeats across attempts.
- **How it beats the field:** a reliability gate first, matched route geometry, a like-for-like step before separation, and controls for cushion and coverage.
- **Outcome:** per route, peak deceleration before the break and `separation_at_pass_forward`.
- **Features:** WR route drills, the 1 s before the cut.
- **Hero visual:** a reliability table, then a twin animation for the features that pass.
- **Verdict:** **Cut.** Its own reliability gate can't run (≤ 14 repeats per route drill), the cross-drill lead is r ≈ 0.07, and it's crowded.

### 12. Repeatability · WR · open (consistency)
- **Hypothesis:** less spread across Combine attempts predicts less route-to-route spread in games.
- **Rivals:** spread is mostly measurement noise; attempt count; route trees; target volume.
- **Outcome:** within-family SD of route top speed and separation, modelled hierarchically.
- **Features:** SD across attempts of features that repeat well, and the slope over attempt order.
- **Hero visual:** each player's attempts as dots, ordered by spread, with game spread beside them.
- **Verdict:** **Cut.** Only the forty and gauntlet repeat. An SD from 2 attempts is one absolute difference, so the feature is noise by construction.

### 13. Indy Twin · DB primary, WR replication · open, like-for-like
- **Hypothesis:** acceleration–speed (A-S) profiles from Combine and game tracking agree more on max speed (S0) than on max acceleration (A0). The Combine-minus-game A0 gap predicts per-route separation (WR) or ball-flight gain (DB), beyond the baseline.
- **Rivals:** the envelope fit depends on frame count, and high picks play more; role (zone corners rarely sprint); pads and weight; the 2023 acceleration offset.
- **Outcome:** like-for-like game A0 and S0, then per-route separation or per-target gain.
- **Features:** an A-S envelope across all Combine drills (fixed-size quantile or Morin-style regression).
- **Hero visual:** Indy and Sunday A-S lines per player on one axis, with the A0 gap shaded.
- **Verdict:** **Keep, modified (A).** n ≈ 60 per group. Detectable r 0.36 / 0.44. The Combine-minus-game gap was leakage (same-season game data) and grows with opportunity, so the test is Combine A0 beyond S0 + baseline.

### 14. Scout's Trust Index · all groups · framing
- **Hypothesis:** a three-gate table (repeats → transfers like-for-like → adds to the baseline) passes different features for different positions.
- **Rivals:** multiple testing; attempt counts differ by position and class; class-level quirks.
- **Outcome:** reuses one pre-declared per-opportunity outcome per position.
- **Features:** a short pre-declared list per position.
- **Hero visual:** a position × feature table with three gate columns.
- **Verdict:** **Merged as framing (F).** Restricted to the shortlist's features, with every cell in the FDR family. Otherwise it's a forking-path machine.
