# Strategy: finding the football outcome, and rethinking the hero

Draft v2, 2026-11-24. It folds in the scout's and the design-statistician's reads. This is for Tyler to decide on; nothing below has run.

## Why this

Two things are open:
- **The entry has no football outcome yet.** It shows that Combine clip speed carries to Sunday speed (r 0.42), but not that it changes what happens on a play. Every 2024–26 finalist scored a football result, and the judge caps our Football score at about 7.5 without one.
- **The hero is hard to read.** Figure 1's second and third beats (the Sunday dot frame and the ghost) take effort to follow before the GIF loops.

## 1. What we've tested, and the hard constraint

| Link | Sample | Result |
|---|---|---|
| Combine top speed → Sunday peak speed | 79 players | r 0.42 (0.24 to 0.57) |
| Combine top speed → separation at the throw | late deep throws, 59 players | r 0.05 (−0.15 to 0.25) |
| Game speed → completion, within player | 1,154 targeted verticals | −2.7 pp per yd/s (−5.6 to +0.3); depth confounded |
| Yards per route, target rate, late-throw catch rate and air yards | — | Too noisy or too thin |

**The constraint** (design-statistician; Fisher-z, α 0.05, 80% power):
- **Players are the unit.** A "Combine → outcome" question compares players, so n is about 79 (or 94 for board WRs).
- **The minimum effect.** Detecting it needs an observed partial r of about 0.32 (79) or 0.29 (94). The true correlation needed grows as the outcome gets noisier:

| Outcome reliability | 1.0 | 0.8 | 0.5 | 0.3 |
|---|---|---|---|---|
| ρ needed, 79 players | 0.33 | 0.36 | 0.46 | 0.59 |
| ρ needed, 94 players | 0.30 | 0.33 | 0.42 | 0.54 |

- **Multiple tests:** multiply by about 1.2 for a 6-test correction.
- **Pooling reps doesn't help.** Effective n is about the sum of player reliabilities: roughly 12 for EPA and 23 for separation.
- **Indirect outcomes are a long shot.** An outcome reached only through game speed gets about 0.47 × ρ(game speed, outcome). That would need ρ ≥ 0.7 there, which is unrealistic.
- **So the best candidates** are outcomes that are reliable per player and that the defense or QB reacts to directly.

## 2. Candidates

| # | Outcome | Decided by | Decision it changes | Prior verdict (stats) |
|---|---|---|---|---|
| **A** | **Cushion**: the corner's pre-snap distance (`cushion`), all routes | The defense | GM: which same-forty receiver corners will play off, which opens the underneath routes | **Likely passes.** Hundreds of routes each, and defenses react to known speed |
| **B** | **Deep targets per vertical route run** (recast from aDOT; raw aDOT is just route mix) | QB and play call | OC: how to deploy him | **Likely passes.** It is usage, and is labelled as such |
| C | **Under-throw proxy**: decelerating or turning back at arrival (there's no ball tracking) | QB ball placement | QB coach; it also feeds the pacer's "behind" flag | **Fails power** (about 2 late deep targets per player). Film feasibility only |
| D | **Separation on all throws** | Performance | Coordinator | **Fails.** Reliability about 0.3; the 72% early throws dilute it; it re-uses the r 0.05 test |
| E | **EPA, yards per target, YAC over expected** | QB, line, scheme | — | **Fails.** Reliability ≤ 0.3; not specific to the clip |
| F | **Career starts and snaps** | The club itself | — | **Fails.** Draft slot drives it; the 2025 class has one season |

**Controls for A** (scout):
- man/zone (Cover-3 corners bail by rule);
- wide vs slot vs bunch/stack (stacks are off by rule);
- down and distance (third-and-long);
- red zone;
- opponent.

**Fairest version of A:** compare him with his teammates on the same snap, which fixes the coverage call and the situation.

**Biggest objection to A:** corners play off *reputation* (the forty, draft slot), not the clip. Holding the official forty in the model is the whole test.

## 3. Design (if Tyler approves)

1. **Measure first, outcome-blind.** Game-only reliability (odd vs even weeks), n of players, base rates, and the clip–forty correlation for A and B. No Combine join.
2. **Pass bar:** reliability ≥ 0.7, plus simulated power ≥ 0.5 at the scout's smallest meaningful effect.
3. **At most 2 primaries** (A and/or B), on all routes or all targets, for the 94 board WRs.
   - Fix the minimum-routes rule before the join, because playing time tracks speed.
   - **Model:** outcome ~ clip top speed + official forty + position/class fixed effects + team-season effects. Report both coefficients: "beyond the stopwatch" is the clip coefficient.
   - **State in advance** whether alignment is a control or a mediator.
4. **False positives:** one max-T permutation test across the primaries, shuffling the Combine feature within position × class.
   - **Not class holdouts:** the 2025 class is about 25 players, so a holdout confirms a true 0.3 only about 25% of the time.
   - **Not odd/even weeks as a holdout:** both halves contain the same players, so it is a reliability check, not a holdout.
5. **Subsets are written predictions,** reported as interaction estimates and labelled exploratory (they need about 4× the n):
   - the cushion effect is larger against man, larger outside and larger on neutral downs;
   - it grows later in the rookie season, once there's tape on him.
6. **Film gate for C** before any use: grade blind, on all-22, the 10 go/post targets with the largest drop in speed before arrival, plus 10 unflagged ones. The question is "did he wait or turn for the ball?" Counter-examples: back-shoulder balls, box-outs, sitting down against zone.
7. **Each run** gets a rule written and approved first, joins the disclosed family (test 15 onward), and is reported whatever it shows.

## 4. Proposed order

1. Outcome-blind inventory and power for A and B (design-statistician). About one session.
2. Tyler picks the primaries; rules; approval.
3. Run once; critic and scout read; film check (scout's picks for A).
4. Rethink the hero around the result.

## 5. Hero rethink (decide after step 3)

**The problem:** three beats with three units (the clip race, Sunday averages, a ghost in yards) in one looping GIF.

**Options:**
- **(a) Hero = the Combine race only.** Short, with one message. The Sunday gap and the ghost become a small static figure in §3.
- **(b) A static two-panel hero:** Combine top speeds on the left, Sunday peaks on the right, with the same two players. It needs no animation to read.
- **(c) Keep the GIF, but slow it:** hold each beat about 4 s, with one headline per beat, and pause on the final frame.

If cushion comes back positive, the natural hero becomes "same forty, different clip, and the corner plays off the faster one". That's a field picture showing two receivers and their cushions, which judges read instantly.

## 6. Step 1 scope: all five ideas, raw and derived (Tyler, 2026-11-24, written before it ran)

Tyler asked to check all five ideas, and to add derived "over expected" versions where a raw stat mixes in context.

This step is **outcome-blind toward the Combine**. It uses game data only; no Combine number is read or joined. It measures, for each outcome: per-player reliability (odd vs even weeks, Spearman-Brown to the full season), n of players, and base rates. Players are the 94 board WRs and the 79, used as an ID list only.

**Expectation models** for the "over expected" versions:
- They are fit on **all** receivers in `player_play`, not only ours.
- They use context only: never the player's identity, his speed or any Combine feature.
- The player-level outcome is his mean residual.

| Idea | Raw | Derived (over expected) |
|---|---|---|
| 1. EPA | EPA per target | **EPA over expected:** EPA minus a model on air yards, down, distance, yard line, man/zone, route. **YAC over expected:** `yards_after_catch` − `expected_yards_after_catch`. **Completion over expected:** completion minus a model on air yards, man/zone, route and throw time |
| 2. Separation, all throws | `separation_at_pass_forward` on all targets | **Separation over expected:** minus a model on route, man/zone, air yards, throw time, alignment |
| 3. Deep throws to him | deep targets (20+ air yards) per vertical route run | **Over expected:** minus a model on route mix, team-season pass rate deep, down/distance |
| 4. Under-throws | the share of deep targets where he decelerates sharply or turns back before arrival (receiver tracking; there is no ball) | **Over expected:** minus a model on air yards, throw time, coverage |
| 5. Cushion | mean pre-snap `cushion` per route | **Cushion over expected:** minus a model on alignment, man/zone, down, distance, yard line, opponent team-season. **Teammate-relative:** his cushion minus his teammates' on the same snap |

**Bar to pass:**
- reliability ≥ 0.7 (Spearman-Brown, full season), and n ≥ 60 players;
- plus the ρ needed for 80% power, from the §1 table, reported per outcome.

**Not done in this step:** any Combine join, and any test of the Combine link. Each passing outcome then needs its own rule, approved by Tyler, before it is joined.
