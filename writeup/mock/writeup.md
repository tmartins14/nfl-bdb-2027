# Race Your Ghost
### A Monday film queue built on each rookie receiver's own Combine forty

*Mock-up, 2026-11-20. Numbers come from `results/` except where a figure is marked illustrative.*

## 1. Monday, 9 a.m.

It's week 3. The receivers coach has 40 minutes before the corrections meeting and a rookie who ran eleven vertical routes on Sunday. On four of them, the ball came out before he could have reached full speed. On three, the play went elsewhere. Four are worth his time.

On one of those four (Figure 1), a translucent grey dot runs beside him: his own forty from Indianapolis, replayed at 10 Hz in the same lane. He matches it out of his release. Through the stem he's on pace with the room. With the ball in the air, he falls behind, by more than his peers usually do. The card doesn't say why. It says where to look: *"Finished under his peers' curve with the ball in the air. Watch: adjusting to the throw, or tracking it late?"*

That card is the product. The rest of this writeup explains why each part of it can be trusted, and where it can't.

**Figure 1.** The 10-second film card. The game trace is blue and his Combine ghost grey, with the band showing the spread of his own forty attempts. Orange marks where he fell behind. Below are the release, stem and finish meter, the cause, the context and the coaching prompt.

## 2. The question

Every February, clubs watch prospects run 40 yards in a straight line and move draft boards on hundredths of a second. No receiver runs a straight 40 on Sunday. Two questions follow:
1. How much of a receiver's Combine speed shows up on the routes that ask for it?
2. Can his own Combine rep become the reference a coach uses before the season has given him any game history?

We study vertical routes (go, post, corner, wheel) for the 79 receivers and tight ends who were tracked at the 2023–25 Combines and ran at least 10 regular-season vertical routes: 58 WR and 21 TE.

## 3. The queue: a season of reps down to two clips a week

For every vertical route we align the receiver's game speed with his Combine forty, measured by distance run. Then two filters cut the cut-up down to the reps that teach something (Figure 2).

**First, excuse what the play caused.** A rep leaves the queue if:
- the ball came out before he could have reached top speed;
- it was a back-shoulder or timing throw;
- the play went elsewhere before his peak;
- there was no pass;
- he was a tight end chipping off the line.

The first rule does most of the work. **On 71.5% of vertical routes, the ball is out before the receiver could reach his Combine top speed.** That's the first football finding here. Top speed is the question on only a minority of verticals. On the rest, what matters is the first part of his forty.

**Then, score what's left against the room.** Raw comparisons with the ghost are useless as a flag, because receivers almost never run at their Combine speed on a route. The median gap to the ghost is −0.8 yd/s through the release, −2.3 in the stem and −4.4 in the finish. So each phase is scored against the typical gap for his position:
- **behind:** more than 1.0 yd/s worse than his peers;
- **on pace:** within 1.0 yd/s;
- **ahead:** more than 1.0 yd/s better.

The reference was fixed before any card was built.

Of the 1,349 vertical reps that survive the excuses:
- the **release** is almost always on pace (1,206 on pace, 114 behind, 25 ahead);
- the **finish** splits three ways (398 behind, 389 on pace, 371 ahead).

Receivers separate from their peers at the end of the route, not the start. The median weekly cut-up is two clips.

**Figure 2.** From 10,908 vertical reps to the Monday page. Excuses by reason, then the meter by phase.

## 4. Does Combine speed carry? The pre-registered test

Before linking any Combine measure to a game outcome, we wrote down the test, the population, the outcome and six possible verdicts. Then we locked the code to a commit; the analysis refused to run until the lock existed.

- **Feature:** the receiver's Combine forty top speed from tracking, averaged over his attempts. Reliability 0.95.
- **Outcome:** his peak speed on vertical routes from the snap to the ball's arrival, standardised within season and position. Week-to-week reliability 0.84.

**Result.** Within position, controlling for draft class, **r = 0.42 [0.24, 0.57]**. Corrected for measurement error in both, ρ = 0.47 [0.27, 0.64]. The pre-written verdict that applies:

> *"Combine top speed carries to vertical routes; at least r = 0.24, strength not resolved."*

**Figure 3.** **A:** each receiver's Combine top speed (standardised within position) against his vertical-route peak. **B:** the six pre-written verdicts, with our interval and the range the outcome-blind simulations expected.

Five sensitivity analyses land on the same verdict, with r from 0.32 to 0.46:
- drafted players only;
- rookie season only;
- one-attempt players added;
- adjusting for deployment (route mix, alignment, depth, timing);
- beyond the stopwatch.

The deployment check also showed that deployment explains only 2–5% of who reaches higher peaks on vertical routes. On these routes, peak speed is a trait of the player, not of his role.

Games don't compress speed differences. Among receivers, the spread of game peaks is about the same as the spread at the Combine (ratio 1.10 [0.82, 1.52]).

## 5. What tracking adds over the stopwatch

The fair comparison isn't the draft board. Draft position prices routes, hands, size and production, and nobody expects it to predict top speed. The fair comparison is the stopwatch forty, and Figure 4 shows it.

| Measure (same model, n 79) | r with vertical-route peak |
|---|---|
| Tracked Combine top speed (pre-registered) | 0.42 [0.24, 0.57] |
| Stopwatch forty alone | 0.30 [0.11, 0.47] |
| Ten-yard split alone | 0.09 [−0.14, 0.32] |
| Draft pick (reported) | 0.03 [−0.18, 0.24] |
| NGS athleticism score (reported) | 0.01 [−0.20, 0.23] |
| Tracked top speed beyond pick, NGS, forty and ten split (sensitivity) | 0.32 [0.07, 0.52] |

The tracking clip carries information about game speed that the stopwatch time doesn't. The last row is a sensitivity, so we report its interval and don't headline it. The stopwatch and ten-split rows were computed after the lock, as context.

**Figure 4.** What carries to vertical-route speed, with each row's interval and whether it was pre-registered.

## 6. Does the queue describe the player?

A cut-up is only worth building if the same player shows up with the same problem week after week. We wrote that rule before looking: the causes count as a player trait only if a player's share of reps behind his Combine curve early repeats between odd and even weeks at a reliability of 0.3 or more.

It repeats at **0.80 [0.62, 0.92]** (35 players), and at 0.72 [0.31, 0.91] between the first and second halves of the season. The queue describes the player, not the week (Figure 6).

That flag might simply follow how fast his Combine clip starts, since most forty clips begin with the player already moving. We checked: the correlation is 0.25–0.29, below the 0.3 we'd set for softening the claim. We disclose it anyway.

**Figure 5.** One rookie's season, week by week, on the release, stem and finish meter.

**Figure 6.** Odd-week against even-week share of early-behind reps, one dot per player.

## 7. Wednesday

| What the meter shows | What to watch on film | Practice | Game plan |
|---|---|---|---|
| Release behind, often against press or man | Re-routed, or a planned stutter? | Release vs. press | Free him: motion, stack, bunch, off the ball |
| Stem behind | Reading coverage, or stacking the DB? | Stem tempo | Fewer option routes until it closes |
| Finish behind with the ball in the air | Adjusting to the throw, or tracking it late? | Ball-tracking at speed | Timing throws over shots |

In rookie weeks 1–4, 107 of 178 player-weeks have no game history to compare against. That's the window where the Combine ghost is the only reference a coach has. Practice GPS fills that gap at clubs that have it; the ghost is available before the first snap.

**Table 1.** Each meter flag, the film question it raises, the drill it points to and the coordinator's lever.

## 8. How we kept ourselves honest

- **The verdict was written before we looked.** The test, the outcome and six possible wordings were locked to a code commit, and the analysis refused to run without the lock.
- **Simulations ran first.** On the real Combine data with simulated outcomes, they told us what 79 receivers could support. "Carries weakly" was out of reach at that size, so we never claim it.
- **Every earlier test is disclosed.** This is the eleventh pre-registered test on these data. The first ten found nothing, and all are reported and corrected together.
- **A dry run before the lock.** With outcomes shuffled, it exercised every line of the analysis without revealing the answer.
- **The meter, the descriptive checks and the stopwatch comparison came after the lock** and are labelled exploratory.

## 9. Limits

- **What we didn't test.** We don't show that a slow finish costs separation. The test was underpowered: the best we could do was rule out costs of about 0.4 yards or more, so we dropped it.
- **Speed is not production.** An earlier test found Combine speed doesn't predict separation on deep routes.
- **Measurement.** The ghost's early speed is inflated by flying starts in the Combine clips. That's why every phase is scored against peers, not the raw ghost.
- **Coverage of the data.** Game tracking holds only Combine-tracked players, so most defenders are invisible.
- **Sample.** Tight ends are 21 players, and nothing is claimed for them separately.
- **The tool's value.** The queue's usefulness to coaches is argued, not measured.
