# Read the Clip, Not Just the Stopwatch: Speed That Carries Deep

## Abstract

Teams buy receiver speed on a stopwatch. What do they get on Sunday? I used 79 Combine-tracked receivers and tight ends (2023–25 classes) and their 10,908 regular-season vertical routes. The speed arrives: the top speed in a receiver's Combine tracking clip goes with his peak speed on verticals (correlation 0.42, against 0.30 for the stopwatch; the gap between them isn't settled), and it adds 0.32 beyond the stopwatch, ten-yard split, draft slot and NGS score. What it wins him doesn't show up: I found no link to separation, deep targets or completions, though only large gains are ruled out. So the clip checks the speed a team is buying; it doesn't grade the receiver. From it I build a same-forty board, Speed Carry and a film-room prototype.

![Two same-forty receivers' Combine speeds beside their Sunday speeds](../../results/figures/f1_race_sunday.gif)

**Figure 1.** Same stopwatch, different clip: Jalen McMillan (4.47) and Jamari Thrash (4.46) drawn yard by yard through one Combine forty each (not timed; the clip may not be his official run). Over two attempts each, McMillan tops out 0.20 yd/s higher (0.25 in the clips shown); on Sunday his vertical peaks run 0.45 yd/s higher (0.12 to 0.69), against the 0.13 (0.04 to 0.21) the clip gap predicts (§3).

Watch both runs on the NFL's YouTube channel (on-screen times are unofficial): [McMillan](https://www.youtube.com/watch?v=4KsePUUwryY&t=547s), [Thrash](https://www.youtube.com/watch?v=4KsePUUwryY&t=1253s).

## 1. The Problem

Teams judge a receiver's speed before he has run one NFL route, usually by his forty. That time covers the whole 40 yards, start included. The Combine's tracking clip also records how fast he actually got, and two receivers can share a forty but not a top speed (Figure 1).

A team paying for speed needs two answers: which number tells you how fast he will play on Sunday, and does that speed win him anything? The answers pull apart, and that is why this matters: top speed carries to Sunday (§3), but I found no sign that it gets him open or brings catches (§4). Speed is a trait to check, not a grade to pay for.

## 2. Data and Approach

**Players and Routes.** The 79 Combine-tracked receivers and tight ends (58 WR, 21 TE) with at least 10 regular-season verticals (go, post, corner or wheel) in 2023–25: 10,908 routes. A vertical is the only route that runs the forty's straight line.

**Measures.** On the Combine side, tracked top speed in his forty, averaged over attempts (reliability 0.95). On the game side, his peak speed on verticals, snap to arrival (0.84). Both are compared within position.

**How I Tested It.** I fixed this test and its possible verdicts before joining its outcome to any Combine number. It is one of 16 tests on these data, all disclosed in the notebook (§4's four are added checks); adjusted across all 16, its p is 0.016.

**How Often Top Speed Decides.** I compared when the ball came out with when his own forty reached top speed, plus 0.3 s to react. **On 7,803 of the 10,908 (72%), the ball was out first** (Figure 2; 69% to 75% if he needs 0.2 to 0.5 s). Top speed has time to matter on a minority of deep routes, which caps what any speed measure can be worth.

![Throw time against time to top speed](../../results/figures/f2_runway.png)

**Figure 2.** Most vertical throws come before he could reach full speed.

## 3. Results: Combine Top Speed Carries to Sunday

Within position, faster Combine receivers reach higher peaks on verticals. The correlation is **0.42 (95% range 0.24 to 0.57)**; corrected for measurement noise, 0.47 (0.27 to 0.64): it carries, and how strongly is not settled. It holds in four checks (0.36 to 0.46; notebook).

![Combine top speed against Sunday peak speed](../../results/figures/f3_combine_speed_carries.png)

**Figure 3.** Faster at the Combine, higher peaks on Sunday verticals, within position.

**Read a Different Number.** Against the same outcome (Figure 4), the stopwatch forty gives 0.30, the ten-yard split 0.09, draft slot 0.03 and the NGS score 0.01. Tracked top speed still adds 0.32 (0.07 to 0.52) beyond all four, though the 0.42-vs-0.30 gap itself isn't settled at 79 players.

![Five Combine and draft measures compared](../../results/figures/f4_what_carries.png)

**Figure 4.** Tracked top speed carries; the stopwatch's estimate is lower (gap not settled); draft slot and NGS show no detectable link.

![Official forty against tracked top speed](../../results/figures/f5_forty_vs_clip.png)

**Figure 5.** The stopwatch gets most of top speed, not all: a typical receiver sits 0.16 yd/s off his position's line, and same-forty pairs differ by up to 0.63 yd/s.

**What the Edge Is Worth in Yards.** For a typical same-forty pair, the clip's edge is worth about 0.25 yards of ground on a deep ball (0.08 to 0.43, from the slope alone), and about 1.0 for the widest pair. That is the share of the gap that carries to Sunday, over the median 2.6 s he spends near top speed before a late deep ball arrives. It is ground, not separation.

**A Board for Draft Day.** Table 1 ranks 94 wide receivers by how far his clip top speed sits from what his forty predicts. The higher man is faster than his time says. His two-clip average repeats at 0.82 (0.70 to 0.90), and the board holds when rebuilt from his faster clip alone (rank correlation 0.91).

| Receiver | Forty | Clip vs. forty, yd/s (range over his clips) | Scored Sunday |
|---|---|---|---|
| Isaiah Bond | 4.39 | +0.51 (+0.49 to +0.54) | yes |
| Justin Shorter | 4.55 | +0.37 (+0.35 to +0.39) | no |
| Jadon Haselwood | 4.66 | +0.34 (+0.32 to +0.37) | no |
| Jalin Hyatt | 4.40 | +0.34 (+0.31 to +0.37) | yes |
| Brenden Rice† | 4.50 | +0.26 (+0.10 to +0.42) | no |
| … | | | |
| *Jalen McMillan, 46th* | *4.47* | *-0.02 (-0.04 to 0.00)* | *yes* |
| … | | | |
| Jamari Thrash | 4.46 | -0.25 (-0.28 to -0.21) | yes |
| Jayden Higgins† | 4.47 | -0.26 (-0.35 to -0.18) | yes |
| Rome Odunze | 4.45 | -0.27 (-0.29 to -0.24) | yes |
| Ladd McConkey | 4.39 | -0.31 (-0.41 to -0.22) | yes |
| Konata Mumpfield | 4.59 | -0.32 (-0.37 to -0.27) | yes |

**Table 1.** The same-forty board: top and bottom 5 of 94 receivers (2023–25): clip top speed minus the speed his forty predicts. Combine data only; full board in the notebook. †Leaves the top or bottom 10 on his faster clip alone: watch both reps.

**Not a Ranking of Receivers.** Three of the bottom five were top-34 picks; the top five hold two undrafted men and nobody taken before pick 73. Table 1 sorts how well a forty describes a man's top speed, not how well he plays, and across all 94 it is unrelated to draft slot (0.02, −0.20 to 0.23). McConkey's 4.39 oversells his top speed and says nothing about the rest of his game. I asked this after seeing the names, and my first guess, that the table splits early burst from late speed, failed: ten-yard splits don't track it (−0.06, −0.29 to 0.16).

## 4. Does the Speed Win Anything?

Not that I can detect.
- **Separation at the throw,** decided between him and his defender rather than by the quarterback, isn't linked to Combine top speed on late deep throws (1,534 reps, 59 players; r 0.05, −0.15 to 0.25).
- **Completions:** within each receiver, on 1,154 targeted verticals, a faster run-up didn't bring more (−2.7 percentage points per yd/s, −5.6 to +0.3), though faster reps were also deeper throws, which this check doesn't control.
- **Beyond the forty,** the clip didn't go with how often he drew deep targets (68 receivers) or his completion rate (63).
- **The stakes:** throws late enough for top speed to show weren't detectably worth more than earlier ones (0.21 against 0.31 expected points per target; difference −0.10, −0.36 to 0.17).

These samples are small, so they exclude only large gains, and none sees what speed buys before the snap, like a corner's cushion.

**What to Do With It.** On this evidence, don't move a receiver up a board for speed alone. Use the clip to break a tie between two you already grade the same for a deep role, to look again at a slow forty with a fast clip, and to know what full speed looks like for him, so that a slow route on Sunday becomes a question for the film (§6).

## 5. Speed as He's Used

**Speed Carry** is how much higher or lower a receiver's vertical peaks run than his position, class and Combine speed predict (Table 2). It sorts receivers into ends, not ranks (reliability 0.78, 0.64 to 0.87). Role and QB timing sit inside it: a low value can mean decoy or quick-game routes, never a verdict on the player.

**The Gut Check.** Straight-line burners Arian Smith and Derius Davis rank high, with three tight ends. The bottom fits known roles: Darnell Washington, an in-line tight end, and Rashee Rice, on a short, catch-and-run diet. One surprise near the bottom: first-rounder Xavier Legette, fast at the Combine.

| Player | Combine top speed (vs position) | Speed Carry (range) | Rank range |
|---|---|---|---|
| **Top end** | | | |
| Jimmy Horn (WR) | +0.73 | +0.72 (+0.45 to +0.98) | 1–6 |
| Ronnie Bell (WR) | -1.34 | +0.65 (+0.42 to +0.85) | 1–7 |
| Devontez Walker (WR) | +0.73 | +0.59 (+0.30 to +0.90) | 1–12 |
| Dallin Holker (TE) | +0.17 | +0.44 (-0.03 to +0.79) | 1–44 |
| Ben Sinnott (TE) | +0.19 | +0.43 (+0.22 to +0.63) | 3–18 |
| *Jalen McMillan (WR), 40th* | *-0.08* | *+0.00 (-0.13 to +0.12)* | *27–56* |
| **Bottom end** | | | |
| Malik Washington (WR) | -0.38 | -0.46 (-0.63 to -0.28) | 67–78 |
| Elijah Higgins (WR) | -0.52 | -0.51 (-0.68 to -0.32) | 68–79 |
| Elic Ayomanor (WR) | +0.13 | -0.55 (-0.72 to -0.36) | 70–79 |
| Rashee Rice (WR) | -0.52 | -0.59 (-0.74 to -0.43) | 72–79 |
| Darnell Washington (TE) | +1.07 | -0.71 (-0.92 to -0.48) | 74–79 |

**Table 2.** Top and bottom 5 of 79 by Speed Carry (10 each in the notebook). Combine top speed is in SDs within position. Ranges cover game-to-game noise only, so they run too narrow.

## 6. Monday: A Prototype for the Film Room

**The pacer** is his own forty, slowed by what a typical receiver at his position loses in each part of a route. It flags a deep rep where he fell behind, in the release, stem or finish, and asks the film one question: what told him to slow, his job, the coverage or the throw? The tape grades. Its calls repeat only 0.62 (−0.06 to 0.82) between odd and even weeks, so it is a review aid, not a measure of the player.

![McMillan's 2024 review log, then one rep beside the pacer](../../results/figures/f7_mcmillan_log.gif)

**Figure 6.** McMillan's 2024 review log (one box per rep), then a week-8 go route beside the pacer: behind in the stem and finish, ball thrown elsewhere. I chose him after seeing his Sunday results.

## 7. Limits

Yards per vertical route was too noisy to test (it repeats week to week at 0.27), and separation misses a receiver stacked on top of his man or running into a zone void. A "behind" finish can be an underthrow, so the calls ask, not decide. Tight ends are 21 players, tracking ends in 2025, and the prototype's value to coaches is argued, not measured.

*The coaching packet (PDF) and technical notebook are attached. The notebook recomputes the 0.42 from raw tracking and loads the saved results behind every other number.*
