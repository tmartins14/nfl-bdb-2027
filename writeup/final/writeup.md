# The Pacer: Combine Speed That Carries to Sunday, and a Film Card That Shows Where

![A real rookie vertical route, his Combine forty running beside him as the pacer, the meter filling in phase by phase.](../../results/figures/f1_hero.gif)

**Figure 1.** One real rep, picked by a fixed rule. The blue dot is the receiver. The hollow ring is **the pacer**: his own Combine forty, slowed by what a typical receiver at his position gives up on a route in that part of the route, and run along his actual path. The three boxes fill in as each part of the route ends.

**For club staff, in three lines.**
1. On seven of ten vertical routes, the ball is gone before the receiver could reach Combine top speed.
2. When it isn't, his Combine top speed carries: faster Combine receivers reach higher peaks on verticals.
3. We turned that into a prototype Monday film card that shows where on a route a rookie fell off his pace.

## 1. The ball rarely waits

Clubs watch prospects run 40 yards in a straight line and move draft boards on hundredths of a second. A receiver on Sunday runs his straight line only on a vertical route: go, post, corner or wheel. So that's where we looked.

We used every regular-season vertical route from 2023–25 by the 79 receivers and tight ends who were tracked at the Combine and ran at least 10 of them: 58 WR and 21 TE, 10,908 routes in all. For each route, we compared the yards he had run when the ball came out with the yards his own Combine forty needed to reach top speed.

**On 7,803 of the 10,908 (71.5%), the ball was out first** (Figure 2). On most verticals, top speed isn't what the play asks for. A film review that grades a rookie's speed on every go route would mostly be grading the quarterback's clock. That's why the film card below skips those reps before it shows a coach anything.

![Histogram of vertical routes by when the throw came relative to his Combine runway](../../results/figures/f2_runway.png)

**Figure 2.** Yards run when the ball came out, minus the yards his Combine forty needed to reach top speed, for every vertical route. Left of zero, the ball beat the runway.

## 2. When the ball waits, Combine speed carries

Before joining any Combine number to a game number, we wrote down the test, the players, the outcome and six possible verdicts. Then we locked the code to a commit; the analysis refused to run without the lock.

- **Combine side:** top speed in the 10 Hz tracking of his forty, averaged over his attempts. It barely changes from attempt to attempt (reliability 0.95).
- **Game side:** his peak speed on vertical routes, from the snap to the ball's arrival. It's stable across weeks (0.84).

**Result:** within position, faster Combine receivers reach higher peaks on verticals. The correlation is **0.42 (95% range 0.24 to 0.57)**. Allowing for measurement noise on both sides, it's 0.47 (0.27 to 0.64). The verdict we had written in advance: *it carries, at least 0.24; how strongly is not settled.* All five robustness checks give the same verdict (0.32 to 0.46): drafted players only, rookie season only, single-attempt players added, controlling for deployment, and beyond the stopwatch.

![Scatter of Combine top speed against vertical-route peak speed, 79 players](../../results/figures/f3_when_the_ball_waits.png)

**Figure 3.** Each receiver's Combine top speed against his vertical-route peak, both measured against his position group.

**What a front office does with 0.42.** It's a reason to read a different number, not a new ranking. Figure 4 compares what carries to the same game outcome:

- tracked top speed: 0.42;
- the stopwatch forty alone: 0.30;
- the ten-yard split: 0.09;
- draft slot: 0.03;
- the NGS athleticism score: 0.01.

Tracked top speed still adds 0.32 (0.07 to 0.52) after the stopwatch, pick and NGS are all taken out. Draft position prices routes, hands and production, and nobody expects it to predict top speed. But neither it nor the athleticism score tracks the one thing a vertical route asks for. If a team is buying a deep threat, it should read the top speed in the tracking clip, not the time. The gap between 0.42 and 0.30 is not itself settled at 79 players. We say so rather than lean on it.

![Correlations with ranges for tracked top speed, stopwatch forty, ten split, draft pick and NGS](../../results/figures/f4_what_carries.png)

**Figure 4.** What carries to vertical-route peak speed. Each row is a correlation with its 95% range. Filled marks were pre-registered; hollow marks were added after the lock for context.

## 3. The pacer card: a prototype for Monday

If Combine speed shows up on the routes that let it, a coach can use a rookie's own forty as his reference in the weeks before the season gives him one. In rookie weeks 1–4, 107 of 178 player-weeks have no earlier game history to compare against.

**The card** (Figure 1, still form in Figure 5):
- **The pacer** is his forty, minus what receivers at his position typically lose in each part of a route. Comparing a route with a raw forty is useless: receivers almost never run at Combine speed on a route.
- **The ribbon** is ±1 yard per second around the pace line.
- **The meter** reads off the ribbon, for each part of the route: release (2–10 yd), stem (10 yd to the throw) and finish (throw to arrival).
  - Inside the ribbon is **on pace**.
  - Below is **behind**.
  - Above is **ahead**.

**Excused reps.** Reps where speed wasn't the point are excused before any card is built:
- ball out before the runway;
- back-shoulder or timing throws;
- the play over elsewhere;
- no pass;
- a tight end chipping.

That leaves 1,349 of the 10,908. A typical player-week yields two cards. Each card carries one "Watch:" question, never a grade.

![A Monday page of film cards for one rookie week](../../results/figures/f5_monday_page.png)

**Figure 5.** A Monday page: one rookie's week, every scored rep as a card, and the excused reps listed by reason.

## 4. Does the meter describe the player? Not yet.

A card is worth a coach's time only if it points at something that is still there next week. Our first check compared each player against his own fixed Combine curve, so any error in that curve would repeat automatically and look like a trait.

**So before running anything, we wrote a stricter rule.**
- Score every rep a second way, against the room only, with no Combine curve at all.
- Split each player's weeks into odd and even.
- Call the meter a description of the player only if both versions repeat: stability of at least 0.3, with the low end of its range above zero.

**The result:**
- the room-only version repeats at 0.60 (range 0.02 to 0.81);
- the card's version repeats at 0.62 (range −0.06 to 0.82);
- 35 players have enough reps in both halves.

The card's version misses the bar, so by our own rule **the meter is a review aid, not a diagnosis**. It points a coach at tape; it doesn't tell him who the player is. Two things in its favour:
- **The Combine curve isn't doing the work.** The two versions differ by 0.02.
- **The clip start doesn't drive it.** Our old locked flags did track how fast each Combine clip started (0.25, range 0.01 to 0.47). The meter doesn't (0.09, range −0.15 to 0.32).

At 35 players, clearing the bar would take stability near 0.5 with a tight range. One more season of rookies would settle it.

![Week-to-week stability of the meter for three scoring versions against the pre-set bar](../../results/figures/f6_stability.png)

**Figure 6.** Week-to-week stability of the meter, odd weeks against even, for the room-only score and the card's score, with 95% ranges. The dashed line is the bar we set in advance.

## 5. One rookie, chosen by rule

The player in Figures 1, 5 and 7 was picked by rule, not by eye: of the 52 rookie receivers, he had the most vertical reps that survived the excuses (38 in his rookie year). Over two seasons, 72 of his vertical reps were scored and 287 were skipped. He was behind pace in 21% of scored phases, most often in the finish.

Read the strip as a review log, not a label. Runs of orange tell a coach which weeks to pull up together. The previous section is why we don't call it "who he is".

![One rookie receiver review log by week](../../results/figures/f7_season_strip.png)

**Figure 7.** One rookie's verticals by week. Each column is a week, each stack one scored rep (release, stem, finish), with excused reps as ticks along the baseline.

## 6. Wednesday

The meter says where to look. The coach decides why.

| The meter shows | Watch for | Practice | Game plan |
|---|---|---|---|
| Release behind, often against press or man | Re-routed, or a planned stutter? | Releases vs. press | Free him: motion, stack, bunch, off the ball |
| Stem behind | Reading leverage, or stacking the defender? | Stem tempo | Fewer option routes until it closes |
| Finish behind with the ball in the air | Adjusting to the throw, or tracking it late? Check the throw first. | Ball-tracking at speed | Timing throws over shots |

**Table 1.** Each meter pattern, the film question it raises, the drill it points to and the coordinator's lever.

## 7. How we kept ourselves honest

- **The verdict was written before we looked.** The test, the outcome and six possible wordings were locked to a code commit.
- **Simulations ran first.** On the real Combine data with simulated game outcomes, they told us what 79 receivers could support. "Carries weakly" was out of reach at that size, so we never claim it.
- **Every earlier test is disclosed.** This is our eleventh pre-registered test on these data. The first ten found nothing; all eleven are reported and corrected together.
- **Our own locked film rule failed as a filter,** and we say so. It flagged 1,343 of the 1,349 reps it didn't excuse. The meter replaced it. The meter, the comparisons in Figure 4 and the stability check in §4 all came after the lock, and are labelled exploratory in the notebook.
- **Deployment, both ways.** With route mix, alignment and timing, deployment accounts for 2–5% of the difference between receivers' vertical peaks. Adding how deep the route got raises that to 73–98%. But depth is partly a result of speed, so the locked analysis treats it as a consequence, not deployment.

## 8. Limits

- **A slow rep's cost isn't shown.** At the throw, the separation cost of a slow release can only be bounded to about ±0.4 yd, so we make no claim either way.
- **Most defenders are invisible.** Game tracking covers only Combine-tracked players. A "behind" finish can also be an underthrow. The card asks; it doesn't decide.
- **Tight ends** are 21 players. Nothing is claimed for them separately.
- **No later season to test on.** Game tracking ends in 2025.
- **Value isn't measured.** The card's value to coaches is argued here, not measured.

*Coaching packet (PDF) and the full technical notebook are attached. Every number above is produced by code in the notebook.*
