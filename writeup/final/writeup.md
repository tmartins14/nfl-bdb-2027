# Read the Clip, Not Just the Stopwatch: Speed That Carries Deep

## Abstract

Does the Combine's tracking clip say anything the stopwatch doesn't about how fast a receiver will play on Sunday? I used 79 Combine-tracked receivers and tight ends (2023–25 classes) and their 10,908 regular-season vertical routes. The top speed in a receiver's Combine clip goes with his peak speed on verticals (correlation 0.42, against 0.30 for the stopwatch time). It still adds 0.32 beyond the stopwatch, the ten-yard split, draft slot and the NGS score, and the last two show no detectable link on their own. Whether that speed gets him open isn't settled. From it I build Speed Carry, which sorts receivers by whether they play above or below their Combine speed, and the pacer, a film-room prototype. For a team looking for a deep threat in rounds 2 and 3, the clip is worth reading alongside the time, as a tiebreaker: on a deep ball where the ball waits, the typical same-forty gap is worth about a quarter-yard of ground, not separation.

![Two receivers with the same official forty drawn by distance through their Combine clips; then one typical Sunday route each, his speed against the average receiver's](../../results/figures/f1_race_routes.gif)

**Figure 1.** Same stopwatch, different clip. Jalen McMillan (4.47) and Jamari Thrash (4.46) drawn by distance through their Combine clips, with no clock because tracked clips are timed differently from the official forty. McMillan's top speed is 0.20 yd/s higher over all attempts. Then one typical Sunday route each (standing start, peak nearest his median): 8.0 yd/s against 7.4. Over all verticals, McMillan's peaks run 0.43 of a position group's spread higher (0.11 to 0.67). A rule fixed beforehand picked the pair from Combine data alone; one pair illustrates, it doesn't prove.

## 1. The Problem

The forty is the number a deep threat gets quoted by, but it times the whole 40 yards, start included. The Combine's tracking clip also records how fast he actually got. Two receivers can share a forty and differ in that top speed (Figure 1), and on a deep route where the ball waits, top speed is what the defender has to match. If the clip's top speed carries to Sunday, and the stopwatch misses part of it, a team choosing between two 4.4s has a second number to read.

## 2. Data and Approach

**Players and Routes.** The 79 Combine-tracked receivers and tight ends (58 WR, 21 TE) with at least 10 regular-season verticals (go, post, corner or wheel) in 2023–25: 10,908 routes. A vertical is the only route that runs the forty's straight line.

**Measures.** On the Combine side, tracked top speed in his forty, averaged over attempts (reliability 0.95). On the game side, his peak speed on verticals, snap to arrival (0.84). Both are compared within position.

**Pre-Registration.** Before joining any Combine number to a game number, I wrote down the test and six possible verdicts, then locked the code. It was my eleventh pre-registered test on these data; none of the first ten reached its verdict. Adjusted across all 13 tests, its p is 0.013 (its raw p sits at the bootstrap's floor). Everything after the lock (Figures 1, 2 and 5, Figure 4's hollow marks, §4, §5 and §6) is labelled exploratory, and each piece was written down before it ran.

**How Often Top Speed Decides.** I compared when the ball came out with when his own forty reached top speed, plus 0.3 s to react. **On 7,803 of the 10,908 (72%), the ball was out first** (7,803 of the 9,536 with a throw; Figure 2). Top speed decides a minority of deep routes, so the question is whether the Combine sees it where it does.

![Histogram of vertical routes by when the throw came relative to when he could reach top speed](../../results/figures/f2_runway.png)

**Figure 2.** Most vertical throws come before he could be at full speed: seconds from his own forty's top-speed time (plus 0.3 s) to the throw.

## 3. Results: Combine Top Speed Carries to Sunday

Within position, faster Combine receivers reach higher peaks on verticals. The correlation is **0.42 (95% range 0.24 to 0.57)**; corrected for measurement noise, 0.47 (0.27 to 0.64). That lands on the verdict I had written in advance: it carries, and how strongly is not settled. All four checks that could have downgraded it keep it (0.36 to 0.46): drafted only, rookie season only, single-attempt players added, deployment controlled.

![Scatter of Combine top speed against vertical-route peak speed, 79 players](../../results/figures/f3_combine_speed_carries.png)

**Figure 3.** Faster at the Combine, higher peaks on Sunday verticals (correlation 0.42, 0.24 to 0.57), both within position.

**Read a Different Number.** Against the same outcome (Figure 4), the stopwatch forty gives 0.30, the ten-yard split 0.09, draft slot 0.03 and the NGS score 0.01 (neither of the last two is detectable). Tracked top speed still adds 0.32 (0.07 to 0.52) beyond all four. A team buying a deep threat should read the clip's top speed alongside the time; the 0.42-vs-0.30 gap itself isn't settled at 79 players. **In Yards, the Edge Is Small.** On deep balls where the ball waited, a median 2.6 s (middle half 2.0 to 3.6) passes between first reaching 95% of his peak and the ball's arrival. Over it, the median same-forty gap (0.15 yd/s) is 0.4 yards; holding the forty fixed, about 0.25 carries to Sunday (0.08 to 0.43, slope uncertainty only), 1.0 for the largest gap. That is ground, not separation (defenders aren't tracked): a tiebreaker.

![Correlations with ranges for tracked top speed, stopwatch forty, ten split, draft pick and NGS](../../results/figures/f4_what_carries.png)

**Figure 4.** Tracked top speed carries; the stopwatch's estimate is lower (gap not settled); draft slot and NGS show no detectable link. Hollow marks: added after the lock.

![Official forty against tracked Combine top speed for 79 receivers, with McMillan and Thrash ringed](../../results/figures/f5_forty_vs_clip.png)

**Figure 5.** Combine data only: the stopwatch gets most of top speed, not all: a typical receiver sits 0.16 yd/s off his position's line, and same-forty pairs differ by up to 0.63 yd/s. Figure 4's 0.32 credits that leftover.

## 4. Does the Speed Win Anything?

Faster on Sunday is only half a football answer: a coordinator wants to know whether it gets a receiver open. So I wrote down one more test before running it. It re-tests, on these late throws, a separation null I had already seen on all deep verticals. On deep routes thrown late enough for top speed to matter (1,534 reps, a fixed time per position), does Combine top speed go with his separation at the throw? Separation was picked as the one outcome settled between him and his defender, not by the quarterback's choice; target rate, air yards and yards per route measure usage or depth, or were already too noisy. **As an added exploratory look (test 13), it isn't settled at 59 players (r 0.05, −0.15 to 0.25).** I report it as is and tried no second outcome.

## 5. Speed as He's Used

**Speed Carry** is how much higher or lower a receiver's vertical peaks run than his position, class and Combine speed predict, as his team uses him (Table 1). It sorts receivers into ends, not ranks: reliability 0.78 clears my 0.7 bar, but its range (0.64 to 0.87) doesn't. Role and QB timing sit inside it, and it ignores draft slot and targets: a low value can mean decoy or quick-game routes, or his Combine clip, never a verdict on the player.

**The Gut Check.** Across the full top and bottom 10 (notebook §10b), the top includes Arian Smith and Derius Davis, known for straight-line speed, and three tight ends. The bottom fits known roles: Darnell Washington, an in-line tight end, and Rashee Rice, on a short, catch-and-run diet. Surprises: Ronnie Bell and Jalen Brooks, late picks with low Combine top speeds, at the top; Xavier Legette, a first-round pick with a high Combine top speed and 321 verticals, at the bottom. Film: Bell's verticals thrown after he could reach top speed (still gaining at 20 yards?); Rice's, split by throws before and after that point (low only on early throws points to role).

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

The same idea can sit beside the tape. **The pacer** is his own forty, slowed by what receivers at his position typically lose in each part of a route; each deep rep gets a call for the release, the stem and the finish (on pace within ±1 yd/s, behind or ahead). Reps where speed wasn't the point are skipped first: the ball out early, back-shoulder or timing throws, the play over elsewhere, no pass, a tight end chipping. That leaves 1,349 of 10,908 across 1,695 player-weeks, fewer than one a week per player, and it needs no game history (107 of 178 rookie player-weeks in weeks 1–4 have none). Each call asks one film question and never grades.

The forty adds little to the call: scored against his position group alone, the calls differ on only 9% (8% to 11%) of route parts, so his forty works as the reference line more than as the judge. The calls don't yet describe the player: they repeat at 0.62 (−0.06 to 0.82) over 35 players, short of my pre-set bar, so this is a review aid.

![Jalen McMillan's Combine forty, his 2024 review log, then one highlighted rep played with the pacer beside him](../../results/figures/f7_mcmillan_log.gif)

**Figure 6.** McMillan's Combine forty becomes his pacer; then his 2024 review log; then one week-8 go route with the pacer: on pace off the line, behind in the stem and finish, ball thrown elsewhere. Film question: what told him to slow (his job, the coverage, the quarterback's eyes)? I made him the example after seeing his Sunday results; a rule written beforehand picked the rep.

| The calls show | Watch for | Practice, once the tape confirms it | Game plan |
|---|---|---|---|
| Release behind, often against press or man | Jammed, a planned hesitation, or squeezed to the sideline? | Releases vs. press | Free him: motion, stack, bunch, off the ball |
| Stem behind | Selling something, reading the safety, or a hand-fight? | Stem at full tempo, eat the cushion | Simplify his reads |
| Finish behind with the ball in the air | Came back for an underthrow, or slowed to find the ball? Check the throw first. | Ball-tracking at speed | Timing throws over shots |

**Table 2.** Each call asks a film question first; drills and game plan follow once the tape confirms it.

## 7. Limits

Speed is not production: yards per vertical route was too noisy to test (it repeats week to week at 0.27), separation on late throws isn't settled (§4), and separation misses a receiver stacked on top of his man or running into a zone void. Most defenders are untracked and a "behind" finish can be an underthrow, so the calls ask, not decide. My locked film rule failed as a filter (it flagged 1,343 of the 1,349 reps it kept), so the pacer's calls replaced it. The fixed ±1 yd/s band also reads a third of finishes as behind (34%, against 5% under a band scaled by part). Tight ends are 21 players, tracking ends in 2025, and the prototype's value to coaches is argued, not measured. Every test, rule and miss is in the notebook.

*Coaching packet (PDF) and the full technical notebook are attached. Every number above is produced by code in the notebook.*
