# Strategy notes before the crowd-informed ideation pass

Nov 12, 2026 · Tyler's notes, with orchestrator responses.

**Decided (Tyler, 2026-11-12):** the estimation standard in section 2 is adopted, and recorded as standing rule 6 in `docs/WORKFLOW.md`.

## 1. Design the output for team staff (Tyler)
Tooling, interactivity and animation look highly valued. The audience is team staff, so the output should be built for them, not for a data science team.

**Response: agree, with three qualifications.**
- **The judges are club analytics staff and tracking vendors,** the people who'd build or run the tool. So "built for staff" wins Football (30%) and Viz (20%). Data Science (30%) is still scored by analysts who will check the method.
- **Past winners animated millions of game frames.** This year's natural animation is the same player's Combine clip next to his Sunday clip. Both are tracked, so it can be built.
- **The submission format is a Kaggle writeup:** markdown, embedded visuals and an attached public notebook. A live interactive tool would be a link out, and judges may not click it. The GIF or static version has to carry the idea alone. *Unsure:* whether external interactive links are allowed or valued. Ask in the discussion forum, or check the rules page.

## 2. Are our test thresholds right when the unit is the player? (Tyler)
Is this a year where science and art blend more than in past years?

**Our current bar:**
- feature reliability ≥ 0.6 beyond the stopwatch
- outcome reliability ≥ 0.3
- partial r ≥ 0.15
- out-of-class error improved
- a discovery at BH q 0.05 across all tests so far (9–10, so p ≤ 0.005)

**Response: keep the measurement gates; reconsider the discovery bar.**
- **Keep the reliability gates and the out-of-sample check.** They test whether the numbers are real, not whether the result is significant. A drill number that doesn't repeat can't support a scouting claim at any sample size.
- **Reconsider the BH discovery bar as the test for "do we have an entry."** We set it ourselves; the rubric doesn't ask for it. At about 50–100 players it demands effects the Combine almost never produces. So it mostly tells us "not proven," not "not useful." The rubric asks for "claims backed by data" and "appropriate models".
- **The alternative is an estimation standard, not a looser one:**
  - one pre-registered primary estimate, with its interval and its out-of-sample gain;
  - honest disclosure of every earlier test;
  - wording that matches the evidence ("consistent with", "worth X in expectation", not "proves").
- **Use hierarchical (partial-pooling) models across positions.** WORKFLOW already names them as the Phase E default. Pooling borrows strength across groups, which is the correct small-sample response and raises effective n without lowering the bar.
- **Yes, more art this year, but art supports claims and never makes them.** The art is named-player case studies, film checks (the 2024 winner validated against film), the side-by-side animation and a usable tool. Every claim in the writeup still traces to a number in `results/` (CLAUDE.md). The pitch can be bold; the claims stay calibrated.
- **Decision for Tyler:** switch the go/no-go standard from "BH discovery" to "pre-registered estimate + out-of-sample gain + film case studies". This changes WORKFLOW's kill rules, not any gate file.

## 3. Combine stock vs rookie performance (exploratory, 2026-11-12)
**Tyler's framing:** a step toward finding the angle, not the angle itself. Find where the draft market over- or under-weights the Combine, then investigate why with tracking.

**Data:** Grinding the Mocks expected draft position, 2 weeks before vs 2 weeks after the Combine. It's public and was published for this competition, saved at `data/raw/external/gtm/`. 413 of 510 players match.

**Outcome:** games started per season, beyond what the draft slot predicts. Script and results: `notebooks/combine_stock.py`, `results/combine-stock.json`.

| Group | n | Stock change vs performance, partial r [95% CI] | Risers vs slot | Fallers vs slot |
|---|---|---|---|---|
| DB | 71 | −0.11 [−0.33, 0.15] | +0.1 | +0.6 |
| DL | 72 | −0.19 [−0.41, 0.03] | +0.2 | **+2.1 [0.2, 4.1]** |
| OL | 69 | +0.10 [−0.10, 0.28] | **+2.4 [0.1, 4.8]** | +0.7 |
| WR | 59 | −0.19 [−0.43, 0.08] | −0.2 | +1.3 |
| TE | 20 | −0.42 [−0.69, 0.03] | −3.5 (n 4) | n 1 |

**Reading:**
- No group's interval excludes zero. These are leads, not findings.
- The lean is that the market over-weights the Combine for DL, WR, TE and DB: fallers do better than their slot. It under-weights it for OL: risers do better than their slot.
- The actual pick tracks the post-Combine market more closely than the pre-Combine market at every position except TE. Teams do follow the Combine move.

## 4. Tracking behind the lineman stock moves (exploratory, 2026-11-13)
Descriptive only; these buckets' outcomes had already been seen. Script and results: `notebooks/lineman_stock_tracking.py`, `results/lineman-stock-tracking.json`.

**What moved the market** (stock change on official tests):
- **WR, DB and OL:** the forty time. **OL** also the broad jump.
- **DL:** no official test clearly. Skipped tests dominate: no vertical goes with a fall of −1.27 [−2.13, 0.04].

**OL risers vs steady OL:**
- Forty tracked top speed is +0.77 SD [0.10, 1.39] higher.
- Mirror-drill peak lateral speed is +0.59 SD [0.06, 1.12] higher.
- Within risers, top speed tracks how far they beat their slot: Spearman +0.76 [0.11, 0.96], n 10.

**DL fallers:** no tracking difference clears zero. Tracking vs stopwatch residuals lean positive but cover zero.

**Measurement flags:**
- 92–96% of lineman forty clips open already moving, so start-based forty features are clipped. Only top speed is trustworthy.
- DL and OL drill features barely repeat (raw ICC 0.02–0.30), and the mirror and wave drills have one attempt per player.

**Leads:**
1. **OL forty top speed:** the market may under-price lineman top-end speed.
2. **DL opt-outs:** the market may over-penalise DL who skip tests. The tracking may cover what the skipped tests miss.

Both need fresh pre-registration on the full group, not just the bucket.

## 5. OL open-field drills, outcome-blind (2026-11-13)
Script and results: `notebooks/ol_open_field.py`, `results/ol-open-field.json`. Drafted OL, n 89.

**The pull drills end before top speed.** Top speed lands in the last 2 frames on 84–94% of pull clips. Fold, deep and long pulls cover 14–20 yd over 3.6–4.8 s, so they measure burst over a short pull, not top speed. The screen drill is longer: 24 yd, 42% end at the last frame.

**Consistency across the pull drills:**
- Inter-drill r is 0.36–0.43.
- A composite pull speed (n 75) has alpha 0.66 [0.48, 0.79].

**Beyond the stopwatch:**
- 0.63 with missing-indicator fill (n 71).
- 0.53 on complete cases (n 25).
- 0.54 on stopwatch only (n 54).
- About at the 0.6 gate or below, with wide intervals.

**Link to the forty:**
- Composite pull speed correlates 0.37 with raw forty top speed.
- It correlates −0.23 [−0.47, 0.08] with forty top speed beyond the official forty, ten split and weight. So pull speed is not the same trait as the forty top-speed residual behind the OL-riser lead.

**Counts:**
- Tracked forty: 71 of 89 drafted OL.
- Game tracking: 84 of 89 drafted OL, median 790 plays.

**Verdict:** OL open-field speed is not established as a Combine trait beyond the stopwatch. The OL lead rests on forty top speed alone, about 60–70 players.

## 6. What an OL success metric looks like (game data only, 2026-11-13)
Script and results: `notebooks/ol_metrics.py`, `results/ol-metrics.json`. 121 Combine OL, 48,314 pass-block snaps. Week-to-week reliability is the odd/even split.

**Repeats:**
- Plain pressure rate 0.61 (n 64).
- Context-adjusted peak pressure probability 0.62 (n 64). Least redundant with pressure rate (r 0.74).
- Raw peak probability 0.85. Likely carries team/scheme.
- Pass-block snaps per game 0.96 (n 74). Independent of pressure (r −0.12); mixes health and coach trust.

**Doesn't repeat:**
- Sack rate 0.21.
- Late-minus-early "fade": 0.10–0.21.
- Play-type differences.
- Early, late and late-and-close splits on their own: 0.37–0.51, with wide CIs.

**Versatility:**
- T/G/C labels have no left/right.
- Only 4 of 68 OL played two positions at 100+ snaps, so too rare to measure.

**Run blocking:** nothing in the data measures it.

**Gate question raised the same day:**
- OL forty top speed repeats at 0.47 single-attempt beyond the stopwatch (0.64 as a 2-attempt average).
- Recommendation: switch the gate to the reliability of the feature as used (the attempt average), apply it to all past tests, and record the change. Waiting on Tyler.

## 7. Gate change: reliability measured as the feature is used (Tyler, 2026-11-13)
**The rule:** for a mean over 2 attempts, the single-attempt ICC is stepped up by Spearman-Brown. It applies to every past test (`notebooks/gate_recheck.py`, `results/gate-recheck.json`) and is recorded in WORKFLOW rule 6.

**Re-checked verdicts:**

| Feature | Single attempt | Mean of 2 | Verdict |
|---|---|---|---|
| Kick-Slide Start (OL) | 0.51 | **0.68** | fail → pass |
| Get-Off Twin (DL) | 0.53 | **0.69** | fail → pass |
| OL forty top speed, drafted / all | 0.47 / 0.44 | **0.64 / 0.61** | fail → pass |
| C′ Gauntlet Retention (WR) | 0.39 | 0.56 | still fails |
| A2 A0 (WR), Z1 braking | — | already composites | unchanged |

**What this means:**
- Kick-Slide and Get-Off are re-checked, not revived. They now clear the feature gate, but their effect tests never ran, and running them needs Tyler's say-so.
- **The viability map was built under the old rule,** so its single-attempt residual ICCs understate features used as attempt means. For example, DL+OL forty top speed goes from 0.52 to about 0.69.

## 8. Kick-Slide and Get-Off re-checked (outcome-blind, 2026-11-13)
Script and results: `notebooks/lineman_angles_check.py`, `results/lineman-angles-check.json`.

**Forty "start" acceleration:**
- Under a rest-start rule, 90–93% of lineman forty clips have no rest frame, so the start isn't observed.
- The feature is peak acceleration in a clip that opens already moving at 0.5–1.0 yd/s.
- Mean-of-2 reliability passes only after trimming the fastest-moving 7% of clips: OL 0.66, DL 0.65. On all clips it fails: OL 0.58, DL 0.52.

**Position drills:**
- OL pass-rush drop: every feature fails, at about 0. The two reps go in opposite directions from different stances, so they aren't repeats of the same thing.
- DL pass-rush drill: features pass only at n 22 (short shuttle is mostly missing). They all fail with the missing-indicator version (n 62).

**Overlap with game outcomes (drafted):**
- OL 36 and DL 26–33.
- The true r needed is 0.69–0.98 at α 0.05.

**Verdict:** Kick-Slide and Get-Off are both dead.

**This also hits the OL top-speed pre-registration.** OL with 2 forty attempts and outcome A overlap at about 36 drafted, below the n ≥ 45 line. The draft pre-registration therefore can't headline.

## 9. Candidate comparison (2026-11-13)
"True r needed" is at 80% power. Field counts are from `2026-11-12-field-scan.md`.

| Candidate | Group, n | Tracking feature passes? | True r needed | Field crowding | Football read | Tool / interactive potential |
|---|---|---|---|---|---|---|
| Stopwatch Gap | WR+DB, ~100–114 | Yes (forty top speed, ~0.7) | ~0.45 (α 0.005); lower at α 0.05 | Very crowded (45+) | Mock judge 4/10; "half new" | High: an equivalent-forty lookup, a mis-rank board, a noise threshold |
| Reactive Discount | WR+DB pooled, ~100+ | Yes (same feature) | Not yet checked | Sparse (1 related title) | Fresh: what the forty confirms by role | High: a per-role "forty discount" table; one player's Indy rep vs stem vs chase animation |
| OL top speed (market frame) | OL, ~36 drafted / ~45 all | Barely (0.64; lower bound 0.35) | ~0.75+ | Sparse | Thin: the riser signal didn't survive the residual | Medium: a market-overreaction board by position |
| Kick-Slide | OL | No (start not observed; drills about 0) | — | — | Dead | — |
| Get-Off | DL | No | — | Crowded | Dead | — |
| Deployment Dividend | WR+DB+TE | Yes | ~0.45+ | Crowded (15+) | Backwards for a team audience (Tyler) | Medium |
| Market frame alone | All groups, ~70 each | No tracking, so it can't stand alone | — | Sparse | Strong hook | High: an interactive riser/faller board |

**Reading:**
- The binding constraint is the Combine side. Only forty top speed repeats, and only WR+DB pooling gives n ≥ 100.
- The Reactive Discount is the only candidate that is unique, pooled and unchecked.
- The market frame is the strongest hook but needs a tracking link to score.

## 10. OL angle search loop (Tyler, 2026-11-13)
**The brief:** run everything back through the ideator for creative OL hypotheses, critique and test them outcome-blind, and return with at least 3 viable angles. The key is naming the specific drill that is under-valued relative to in-game success.

**"Viable" is fixed here, before any results:**
1. The Combine feature repeats as used, with reliability ≥ 0.6 beyond the stopwatch baseline (point estimate; lower bound reported).
2. The game outcome repeats at ≥ 0.3.
3. Exact overlap n ≥ 45. Pooled designs are allowed, with outcomes standardised within position.
4. The true r needed is ≤ 0.50 at two-sided α 0.05 with 80% power, with k = the baseline covariate count.
5. A named drill and a football reason a coach would recognise.
6. **Market weight** (does the drill move mock-draft stock?) is reported, not required. It's what makes the "under-valued" claim.

**Outcome-blind throughout:** no Combine feature is joined to a game outcome until Tyler approves a pre-registration.

### Loop result (2026-11-13)
**Inputs:**
- Literature: `docs/research/2026-11-13-ol-literature.md`. No published link from OL drill tracking to the NFL. SumerSports says the 3-cone is under-weighted for tackles; arm-length cutoffs look over-weighted.
- Inventory (`results/ol-inventory.json`): of every OL Combine measure, only the three-pull-drill top-speed composite clears 0.6 beyond the full stopwatch baseline, at 0.654 drafted (0.558 all). Wave, mirror, drop and screen features fail.

**Ideator: 7 hypotheses.**

**Critic** (verdict: fails as a set):
- No OL design can reach true r ≤ 0.50 on a pressure outcome. It would need n ≈ 90, and only 62 drafted OL have the outcome.
- **H1 Pull Burst:** test.
- **H4 Riser Audit:** supporting (the market-weight piece).
- **H6 Record It Twice:** supporting (no game link).
- **Dropped:** H2 role (it's usage), H3 OL vs DL mistake (circular, built on seen outcomes), H5 quick-game (the outcome was chosen for how well it repeats), H7 skippers (jumps aren't tracked).

**H1 checks** (`notebooks/ol_pull_check.py`, `results/ol-pull-check.json`), with the critic's spec fixed first: drafted, full baseline k = 13, all three pulls, no screen drill.
- **Artefact check:** the composite isn't about clip length (partial r with path length 0.06, with duration −0.06). Reliability after adjusting for path and duration is 0.68. The trait is real.
- **Overlap (drafted):**
  - all 3 pulls: 71;
  - ∩ adjusted peak pressure probability: **50**;
  - ∩ snaps per game: **57**.
- **True r needed:** pressure 0.71 (fails); snaps per game **0.52** (fails narrowly; 0.495 on the lean baseline, which doesn't decide).
- **Market weight:** not detectably priced, −0.05 [−0.44, 0.29], n 55.

**Verdict under the fixed definition:** 0 viable OL angles. H1 is the closest: the trait is real and unpriced, but the sample ceiling at OL makes criterion 4 unreachable.

## 11. Reactive Discount, outcome-blind check (2026-11-13): killed
Tyler's order: Pull Burst alternative rules, then Reactive Discount, then lock Pull Burst. Script `notebooks/reactive_discount_check.py` → `results/reactive-discount-check.json`. No Combine feature was joined to any game measure.
- **Design:** Combine forty top speed (as used, mean of 2) vs game peak speed before the throw (A: snap → pass_forward) and after it (B: pass_forward → end), WR+DB pooled within position.
- **Gates pass:**
  - Combine reliability is 0.75–0.78.
  - A and B reliability is 0.72–0.90.
  - Overlap is 48 drafted and 53 all, which only just clears 45.
- **Why it dies:**
  - Within a player, A and B are almost the same trait: corrected r(A,B) 0.92–0.99 for WR+DB, and at or above 1 for WR.
  - With r_CA 0.3 and true r_AB 0.95, the largest possible true difference r(C,A) − r(C,B) is about 0.31.
  - The detectable true difference is 0.30–0.37. That fails the 0.25 bar set before the run and sits at or beyond what's mathematically possible.
  - The single-test version (Combine → reactive residual) needs a true r of 0.63–0.70. That residual's reliability is only 0.49–0.58.
  - The WR after-catch variant has 15 players.
- **Football read:** a player's top speed after the ball is out is the same speed he shows before it. That finding contradicts the "reactive drills translate" premise, but this sample can't make it a claim.
- **Prior joins of Combine speed to game measures,** for disclosure: VSP, VSRP, C′ and route counts. No game *speed* measure has ever been joined, so the Stopwatch Gap outcome is still unseen.
