# Read the Clip, Not Just the Stopwatch: Speed That Carries Deep

## Abstract

Does the Combine's tracking clip say anything the stopwatch doesn't about how fast a receiver will play on Sunday? I used 79 Combine-tracked receivers and tight ends (2023–25 classes) and their 10,908 regular-season vertical routes. The top speed in a receiver's Combine clip goes with his peak speed on verticals (correlation 0.42, against 0.30 for the stopwatch time). It still adds 0.32 beyond the stopwatch, the ten-yard split, draft slot and the NGS score, and the last two show no detectable link on their own. From it I build Speed Carry, which sorts receivers by whether they play above or below their Combine speed, and the pacer, a film-room prototype. For a team choosing a deep threat, read the clip's top speed alongside the forty.

![Two receivers with the same official forty drawn by distance through their Combine clips, ending on their Sunday peak-speed gap and an expected-gap ghost on one deep ball](../../results/figures/f1_race_routes.gif)

**Figure 1.** Same stopwatch, different clip: Jalen McMillan (4.47) and Jamari Thrash (4.46), paired on Combine data alone; McMillan's clip tops out 0.20 yd/s higher. On Sunday his vertical peaks run 0.45 yd/s higher (0.12 to 0.69), against the 0.13 (0.04 to 0.21) the clip gap predicts (§3). On a late post thrown to him, a receiver with Thrash's clip speed would be expected to trail by 0.33 yd (0.11 to 0.56), about a foot, when the ball arrived.

## 1. The Problem

The forty is the number a deep threat gets quoted by, but it times the whole 40 yards, start included. The Combine's tracking clip also records how fast he actually got. Two receivers can share a forty and differ in that top speed (Figure 1), and on a deep route where the ball waits, top speed is what the defender has to match. If the clip's top speed carries to Sunday, and the stopwatch misses part of it, a team choosing between two 4.4s has a second number to read.

## 2. Data and Approach

**Players and Routes.** The 79 Combine-tracked receivers and tight ends (58 WR, 21 TE) with at least 10 regular-season verticals (go, post, corner or wheel) in 2023–25: 10,908 routes. A vertical is the only route that runs the forty's straight line.

**Measures.** On the Combine side, tracked top speed in his forty, averaged over attempts (reliability 0.95). On the game side, his peak speed on verticals, snap to arrival (0.84). Both are compared within position.

**How I Tested It.** I fixed this test and its possible verdicts before joining its outcome to any Combine number. It is one of 16 tests on these data, all disclosed in the notebook (§4's four are added checks); adjusted across all 16, its p is 0.016.

**How Often Top Speed Decides.** I compared when the ball came out with when his own forty reached top speed, plus 0.3 s to react. **On 7,803 of the 10,908 (72%), the ball was out first** (7,815 of the 9,536 with a throw, 82%; Figure 2). With a reaction allowance of 0.2 to 0.5 s instead of 0.3, the share runs 69% to 75%. Top speed decides a minority of deep routes, which caps what any speed measure can be worth; §3 sizes the edge where the ball waits.

![Histogram of vertical routes by when the throw came relative to when he could reach top speed](../../results/figures/f2_runway.png)

**Figure 2.** Most vertical throws come before he could be at full speed: seconds from his own forty's top-speed time (plus 0.3 s) to the throw.

## 3. Results: Combine Top Speed Carries to Sunday

Within position, faster Combine receivers reach higher peaks on verticals. The correlation is **0.42 (95% range 0.24 to 0.57)**; corrected for measurement noise, 0.47 (0.27 to 0.64): it carries, and how strongly is not settled. It holds in four checks (0.36 to 0.46): drafted only, rookie season only, single-attempt players added, deployment controlled.

![Scatter of Combine top speed against vertical-route peak speed, 79 players](../../results/figures/f3_combine_speed_carries.png)

**Figure 3.** Faster at the Combine, higher peaks on Sunday verticals (correlation 0.42, 0.24 to 0.57), both within position.

**Read a Different Number.** Against the same outcome (Figure 4), the stopwatch forty gives 0.30, the ten-yard split 0.09, draft slot 0.03 and the NGS score 0.01 (neither of the last two is detectable). Tracked top speed still adds 0.32 (0.07 to 0.52) beyond all four, though the 0.42-vs-0.30 gap itself isn't settled at 79 players.

![Correlations with ranges for tracked top speed, stopwatch forty, ten split, draft pick and NGS](../../results/figures/f4_what_carries.png)

**Figure 4.** Tracked top speed carries; the stopwatch's estimate is lower (gap not settled); draft slot and NGS show no detectable link.

![Official forty against tracked Combine top speed for 79 receivers, with McMillan and Thrash ringed](../../results/figures/f5_forty_vs_clip.png)

**Figure 5.** Combine data only: the stopwatch gets most of top speed, not all: a typical receiver sits 0.16 yd/s off his position's line, and same-forty pairs differ by up to 0.63 yd/s. Figure 4's 0.32 credits that leftover.

**What the Edge Is Worth in Yards.** For a typical same-forty pair, the clip's edge is worth about 0.25 yards of ground on a deep ball (0.08 to 0.43, from the slope alone), and about 1.0 for the widest pair. That is the share of the top-speed gap that carries to Sunday with the forty held fixed, times the median 2.6 s from first reaching 95% of top speed to the ball's arrival on deep balls where it waited. It is ground, not separation; defenders aren't tracked. The same slope expects about 0.13 yd/s of McMillan's 0.45 (Figure 1), so McMillan shows the idea; the slope gives the size to expect. Between two receivers with the same forty, the clip is a tiebreaker.

**A Board for Draft Day.** Table 2 ranks 94 wide receivers by how far his clip top speed sits from what his forty predicts, including 36 too thin on Sunday to score. Between two same-forty receivers, the higher one is faster than his time predicts. His two-clip average repeats at 0.82 (0.70 to 0.90), and the board holds when rebuilt from his faster clip alone (rank correlation 0.91).

| Receiver | Forty | Clip vs. forty, yd/s (range over his clips) | Scored Sunday |
|---|---|---|---|
| Isaiah Bond (2025) | 4.39 | +0.51 (+0.49 to +0.54) | yes |
| Justin Shorter (2023) | 4.55 | +0.37 (+0.35 to +0.39) | no |
| Jadon Haselwood (2023) | 4.66 | +0.34 (+0.32 to +0.37) | no |
| Jalin Hyatt (2023) | 4.40 | +0.34 (+0.31 to +0.37) | yes |
| Brenden Rice (2024)† | 4.50 | +0.26 (+0.10 to +0.42) | no |
| … | | | |
| Jamari Thrash (2024) | 4.46 | -0.25 (-0.28 to -0.21) | yes |
| Jayden Higgins (2025)† | 4.47 | -0.26 (-0.35 to -0.18) | yes |
| Rome Odunze (2024) | 4.45 | -0.27 (-0.29 to -0.24) | yes |
| Ladd McConkey (2024) | 4.39 | -0.31 (-0.41 to -0.22) | yes |
| Konata Mumpfield (2025) | 4.59 | -0.32 (-0.37 to -0.27) | yes |

**Table 2.** The same-forty board: top and bottom 5 of 94 receivers (2023–25), clip top speed minus the speed his forty predicts within position. Combine data only; full board in the notebook. A tiebreaker, not a draft grade. †Leaves the top or bottom 10 on his faster clip alone (Rice 5th to 26th): watch both reps before using him.

## 4. Does the Speed Win Anything?

Faster on Sunday is only half a football answer: does it get him open? Separation at the throw, decided between him and his defender rather than by the quarterback, isn't settled on late deep throws (1,534 reps, 59 players; r 0.05, −0.15 to 0.25). Within each receiver, on all 1,154 targeted verticals, a faster run-up to the throw didn't bring more completions (−2.7 points per yd/s, −5.6 to +0.3), though faster reps were also deeper throws (+7.5 air yards per yd/s), which this added check doesn't control. Nor, beyond the forty, did the clip go with how often he was targeted deep or completed (68 and 63 receivers); with the clip and forty this close, those checks rule out only large effects. None sees what speed buys before the snap, like a corner's cushion. Speed carries from the Combine to Sunday; on these data it doesn't yet show up in catches.

## 5. Speed as He's Used

**Speed Carry** is how much higher or lower a receiver's vertical peaks run than his position, class and Combine speed predict, as his team uses him (Table 1). It sorts receivers into ends, not ranks: reliability 0.78 clears my 0.7 bar, but its range (0.64 to 0.87) doesn't. Role and QB timing sit inside it, and it ignores draft slot and targets: a low value can mean decoy or quick-game routes, or his Combine clip, never a verdict on the player.

**The Gut Check.** In the full top and bottom 10 (notebook §10b), straight-line burners Arian Smith and Derius Davis rank high, with three tight ends. The bottom fits known roles: Darnell Washington, an in-line tight end, and Rashee Rice, on a short, catch-and-run diet. Surprises: late picks Ronnie Bell and Jalen Brooks, slow at the Combine, near the top; first-rounder Xavier Legette, fast at the Combine, near the bottom.

| Player | Combine top speed (vs position) | Speed Carry (range) | Rank range | Verticals |
|---|---|---|---|---|
| **Top end** | | | | |
| Jimmy Horn (WR) | +0.73 | +0.72 (+0.45 to +0.98) | 1–6 | 36 |
| Ronnie Bell (WR) | -1.34 | +0.65 (+0.42 to +0.85) | 1–7 | 73 |
| Devontez Walker (WR) | +0.73 | +0.59 (+0.30 to +0.90) | 1–12 | 42 |
| Dallin Holker (TE) | +0.17 | +0.44 (-0.03 to +0.79) | 1–44 | 17 |
| Ben Sinnott (TE) | +0.19 | +0.43 (+0.22 to +0.63) | 3–18 | 47 |
| **Bottom end** | | | | |
| Malik Washington (WR) | -0.38 | -0.46 (-0.63 to -0.28) | 67–78 | 159 |
| Elijah Higgins (WR) | -0.52 | -0.51 (-0.68 to -0.32) | 68–79 | 153 |
| Elic Ayomanor (WR) | +0.13 | -0.55 (-0.72 to -0.36) | 70–79 | 177 |
| Rashee Rice (WR) | -0.52 | -0.59 (-0.74 to -0.43) | 72–79 | 121 |
| Darnell Washington (TE) | +1.07 | -0.71 (-0.92 to -0.48) | 74–79 | 100 |

**Table 1.** Top and bottom 5 of 79 by Speed Carry (top and bottom 10 in the notebook). Combine top speed is in SDs within position. Ranges cover game-to-game noise only, not model fit, so they run too narrow, most for extreme forties.

## 6. Monday: A Prototype for the Film Room

**The pacer** is his own forty, slowed by what receivers at his position typically lose in each part of a route; the position group does most of the scoring, and his forty is mostly the reference line. On Monday it points a coach at a deep rep where he fell behind it, in the release, the stem or the finish, and asks one film question: what told him to slow, his job, the coverage or the throw? It flags; the tape grades. Its calls repeat only 0.62 (−0.06 to 0.82) between odd and even weeks, short of my pre-set bar, so it is a prototype review aid, not a measure of the player.

![Jalen McMillan's Combine forty, his 2024 review log, then one highlighted rep played with the pacer beside him](../../results/figures/f7_mcmillan_log.gif)

**Figure 6.** McMillan's Combine forty becomes his pacer; his 2024 review log points to a week-8 go route where he fell behind in the stem and finish, with the ball thrown elsewhere. I chose him as the example after seeing his Sunday results.

## 7. Limits

Speed is not production: yards per vertical route was too noisy to test (it repeats week to week at 0.27), separation on late throws isn't settled (§4), and separation misses a receiver stacked on top of his man or running into a zone void. Most defenders are untracked and a "behind" finish can be an underthrow, so the calls ask, not decide. The fixed ±1 yd/s band also reads a third of finishes as behind (34%, against 5% under a band scaled by part). Tight ends are 21 players, tracking ends in 2025, and the prototype's value to coaches is argued, not measured. Every test and miss is in the notebook.

*Coaching packet (PDF) and the full technical notebook are attached. Every number above is produced by code in the notebook.*
