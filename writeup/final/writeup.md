# Read the Clip, Not Just the Stopwatch: Speed That Carries Deep

**The question.** Two receivers run the same forty. Does the Combine's tracking data say anything the stopwatch doesn't about how fast each will play on Sunday? **The answer:** on deep routes, yes. The top speed in a receiver's Combine tracking clip goes with his peak speed on regular-season verticals (correlation 0.42, against 0.30 for the stopwatch time), and it still adds 0.32 beyond the stopwatch, the ten-yard split, draft slot and the NGS score. Draft slot and the NGS score show no detectable link on their own. For a team looking for a deep threat in rounds 2 and 3, the clip is worth reading alongside the time. Below: why top speed decides only a minority of deep routes (§1), the carry (§2), whether it gets him open (§3, not settled), who carries it (§4), and a film-room prototype (§5).

![Two receivers with the same official forty race their Combine clips; then one typical Sunday route each, his speed against the average receiver's](../../results/figures/f1_race_routes.gif)

**Figure 1.** Same stopwatch, different clip. Jalen McMillan (4.47) and Jamari Thrash (4.46) race their Combine clips over 40 yd: McMillan's top speed is 0.25 yd/s higher in these clips (0.20 averaged over all their attempts). Then Sunday, one typical route each (the one whose peak is nearest his median): 8.0 yd/s for McMillan, 7.4 for Thrash. Over all their verticals, McMillan's peaks run higher by 0.43 of a position group's spread (0.11 to 0.67). Each clip is the player's attempt nearest his mean top speed, so their 40-yd times (4.64 s, 5.03 s) aren't the official ones. I picked the pair from Combine data alone, before looking at their Sunday numbers. One pair illustrates; it doesn't prove.

## 1. The ball rarely waits

A receiver runs the forty's straight line only on a vertical route (go, post, corner or wheel). I used all 10,908 regular-season verticals from 2023–25 by the 79 Combine-tracked receivers and tight ends with at least 10 (58 WR, 21 TE), comparing when the ball came out with when his own forty reached top speed, plus 0.3 s to react.

**On 7,803 of the 10,908 (72%), the ball was out first** (7,803 of the 9,536 with a throw; Figure 2). Top speed decides a minority of deep routes, so where it shows up, and whether the Combine sees it, is the question.

![Histogram of vertical routes by when the throw came relative to when he could reach top speed](../../results/figures/f2_runway.png)

**Figure 2.** Most vertical throws come before a receiver could be at full speed: routes by seconds from when his own forty would reach top speed (plus 0.3 s to react) to the throw.

## 2. Combine top speed carries to Sunday

Before joining any Combine number to a game number, I wrote down the test and six possible verdicts, then locked the code. **Combine side:** tracked top speed in his forty, averaged over attempts (reliability 0.95). **Game side:** his peak speed on all verticals, snap to arrival (0.84).

**Result:** within position, faster Combine receivers reach higher peaks on verticals. The correlation is **0.42 (95% range 0.24 to 0.57)**; corrected for measurement noise, 0.47 (0.27 to 0.64). That lands on the verdict I had written in advance: it carries, and how strongly is not settled. All four checks that could have downgraded it keep it (0.36 to 0.46): drafted only, rookie season only, single-attempt players added, deployment controlled.

![Scatter of Combine top speed against vertical-route peak speed, 79 players](../../results/figures/f3_combine_speed_carries.png)

**Figure 3.** Receivers who were faster at the Combine reach higher peaks on Sunday verticals (correlation 0.42, range 0.24 to 0.57). Both axes compare him with his position group.

**Read a different number.** Against the same outcome (Figure 4), the stopwatch forty gives 0.30, the ten-yard split 0.09, draft slot 0.03 and the NGS score 0.01 (neither of the last two is detectable). Tracked top speed still adds 0.32 (0.07 to 0.52) beyond all four. A team buying a deep threat should read the clip's top speed alongside the time; the 0.42-vs-0.30 gap itself isn't settled at 79 players.

![Correlations with ranges for tracked top speed, stopwatch forty, ten split, draft pick and NGS](../../results/figures/f4_what_carries.png)

**Figure 4.** Tracked top speed carries; the stopwatch time's estimate is lower (the gap isn't settled), and draft slot and NGS show no detectable link. Hollow marks were added after the lock.

## 3. Does the speed win anything?

Faster on Sunday is only half a football answer: a coordinator wants to know whether it gets a receiver open. So I wrote down one more test before running it. It re-tests, on these late throws, a separation null I had already seen on all deep verticals. On deep routes thrown late enough for top speed to matter (1,534 reps, a fixed time per position), does Combine top speed go with his separation at the throw? Separation was picked as the one outcome settled between him and his defender, not by the quarterback's choice; target rate, air yards and yards per route measure usage or depth, or were already too noisy. **As an added exploratory look (test 13), it isn't settled at 59 players (r 0.05, −0.15 to 0.25).** I report it as is and tried no second outcome.

## 4. Speed as he's used

**Speed Carry** is how much higher or lower a receiver's vertical peaks run than his position, class and Combine speed predict, as his team uses him (Table 1). It sorts receivers into ends, not ranks: reliability 0.78 clears my 0.7 bar, but its range (0.64 to 0.87) doesn't. Role and QB timing sit inside it, and it ignores draft slot and targets: a low value can mean decoy or quick-game routes, or his Combine clip, never a verdict on the player.

**The gut check.** Across the full top and bottom 10 (notebook §10b), the top includes Arian Smith and Derius Davis, known for straight-line speed, and three tight ends. The bottom fits known roles: Darnell Washington, an in-line tight end, and Rashee Rice, on a short, catch-and-run diet. Surprises: Ronnie Bell and Jalen Brooks, late picks with low Combine top speeds, at the top; Xavier Legette, a first-round pick with a high Combine top speed and 321 verticals, at the bottom. Film: Bell's verticals thrown after he could reach top speed (still gaining at 20 yards?); Rice's, split by throws before and after that point (low only on early throws points to role).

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

**Table 1.** Speed as he's used: the top and bottom 5 of 79 receivers by Speed Carry, with rank ranges (full top and bottom 10 in the notebook). Combine top speed is in standard deviations within position. Ranges cover game-to-game noise only, not model fit, so they run too narrow, most for extreme forties.

![Xavier Legette and Ladd McConkey, both 4.39, race their Combine clips; Legette peaks higher, but his Sunday peaks are not clearly higher](../../results/figures/f8_legette_same_forty.gif)

**Figure 5.** Same 4.39 forty: Xavier Legette's clip peaks 0.56 yd/s above Ladd McConkey's (0.47 over all attempts) but builds speed later, so it reaches 40 yd later. His Sunday peaks are only slightly higher (0.10 of a position group's spread, −0.09 to 0.29), below what his Combine speed predicts: his low Speed Carry. I chose Legette after seeing his results; McConkey came by Figure 1's Combine-only rule.

## 5. Monday: a prototype for the film room

The same idea can sit beside the tape. **The pacer** is his own forty, slowed by what receivers at his position typically lose in each part of a route; each deep rep gets a call for the release, the stem and the finish (on pace within ±1 yd/s, behind or ahead). Reps where speed wasn't the point are skipped first: the ball out early, back-shoulder or timing throws, the play over elsewhere, no pass, a tight end chipping. That leaves 1,349 of 10,908 across 1,695 player-weeks, fewer than one a week per player, and it needs no game history (107 of 178 rookie player-weeks have none). Each call asks one film question and never grades.

The forty adds little to the call: scored against his position group alone, the calls differ on only 9% (8% to 11%) of route parts, so his forty works as the reference line more than as the judge. The calls don't yet describe the player (§6), so this is a review aid.

![Xavier Legette's 2024 review log; one rep is highlighted, then plays with the pacer beside him](../../results/figures/f7_legette_log.gif)

**Figure 6.** Legette's Combine forty, which becomes his pacer; his 2024 review log; then one week-14 go route from it with the pacer: on pace off the line, behind in the stem and at the finish. He slows well before the ball goes elsewhere. The film question: what told him to slow (his job on the play, the coverage, the quarterback's eyes)? Legette and this rep were chosen after his results were seen.

| The calls show | Watch for | Practice, once the tape confirms it | Game plan |
|---|---|---|---|
| Release behind, often against press or man | Jammed, a planned hesitation, or squeezed to the sideline? | Releases vs. press | Free him: motion, stack, bunch, off the ball |
| Stem behind | Selling something, reading the safety, or a hand-fight? | Stem at full tempo, eat the cushion | Simplify his reads |
| Finish behind with the ball in the air | Came back for an underthrow, or slowed to find the ball? Check the throw first. | Ball-tracking at speed | Timing throws over shots |

**Table 2.** Each call points to a film question first; drills and game-plan levers follow only once the tape confirms it.

## 6. How I kept myself honest

I wrote each verdict before joining any Combine number to a game number, and locked the code. The carry was my eleventh pre-registered test on these data; none of the first ten reached its verdict, and adjusted together with the other pre-registered tests and the two later ones (13 in all), its p is 0.013 (its raw p sits at the bootstrap's floor). My locked film rule failed as a filter (it flagged 1,343 of the 1,349 reps it kept), so the pacer's calls replaced it. Everything after the lock, including §3, Figures 1 and 5, Table 1 and §5, is labelled exploratory, and each was written down before it ran. The calls missed my pre-set bar for describing the player: they repeat at 0.62 (−0.06 to 0.82) over 35 players. Every test, rule and miss is in the notebook.

## 7. Limits

Speed is not production: yards per vertical route was too noisy to test (it repeats week to week at 0.27), separation on late throws isn't settled (§3), and separation misses a receiver stacked on top of his man or running into a zone void. Most defenders are untracked and a "behind" finish can be an underthrow, so the calls ask, not decide; the fixed ±1 yd/s band also reads a third of finishes as behind (34%, against 5% under a band scaled by part). Tight ends are 21 players, tracking ends in 2025, and the prototype's value to coaches is argued, not measured.

*Coaching packet (PDF) and the full technical notebook are attached. Every number above is produced by code in the notebook.*
