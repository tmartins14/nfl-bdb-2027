# Novelty scan: Stopwatch Gap (A) and Two Gears (B)

Date: 2026-11-12. About 25 searches and fetches. All fetched content was treated as data.

- **A, Stopwatch Gap:** tracked Combine 40 top speed beyond what the forty time or 10-yd split predicts ("the gap") predicts NFL in-game top speed. Outputs are an "equivalent forty" and a list of prospects the stopwatch mis-ranks.
- **B, Two Gears:** forty top speed carries over to in-game top speed but not to in-game burst in the first 1.5 s after the snap.

## 1. Kaggle BDB 2027 (nfl-big-data-bowl-2027)

| Source | Date | What it shows | Closeness |
|---|---|---|---|
| https://www.kaggle.com/competitions/nfl-big-data-bowl-2027/code (sorted by votes), /discussion | checked 2026-11-12 | **Could not read.** WebFetch gets only the page title, because the page is rendered by JavaScript. The public Kaggle API returns 401 without a sign-in. The in-app browser hit a reCAPTCHA gate, which I did not try to get around. Web search found no indexed 2027 notebooks or threads. | Unknown. **Tyler should check this by hand** (Code tab sorted by votes and by recent; Discussion; search "top speed", "forty", "40", "split", "acceleration"). |
| https://frontofficesports.com/article/nfl-data-competition-will-focus-on-what-matters-at-scouting-combine/ | 2026-10-07 | Competition announcement: 2023–25 Combine tracking for selected players plus their NFL tracking. No analysis. | Unrelated (context) |
| https://www.sportsvideo.org/2026/10/08/nfl-announces-ninth-annual-big-data-bowl-powered-by-aws/ | 2026-10-08 | Official announcement. Secondary coverage says per-player Combine rankings include top speed, 10-yd split, speed at 10 yds and acceleration. | Unrelated (context). These metrics will be on every entrant's radar. |

## 2. NFL Next Gen Stats

| Source | Date | What it shows | Closeness |
|---|---|---|---|
| https://www.nfl.com/photos/next-gen-stats-how-combine-testing-shows-up-in-the-nfl-0ap3000001019042 | ~2019 (undated) | NGS anecdotes linking Combine tests to NFL tracking metrics. Barkley's 4.40 forty matches his 21.9 mph ball-carrier top speed. Donald's 10-yd split matches his time to sack. The Watts show split order reversing in games. | Adjacent to A and B. Anecdotes only. It uses the timed 40, not tracked Combine speed. |
| https://nfl.com/videos/next-gen-stats-how-did-nfl-s-fastest-players-of-2018-perform-at-their-com-420845 | 2018 | Video: the fastest in-game players of 2018 vs their Combine times. | Adjacent to A (anecdotal) |
| https://amp.nfl.com/videos/top-speed-at-10-yards-in-40-yard-dash-next-gen-stats ; https://nfl.com/videos/top-5-fastest-wr-speeds-in-40-yard-dash-at-2025-nfl-scouting-combine-next-gen-stats ; https://bleacherreport.com/articles/25402011-nfl-combine-2026-next-gen-stats-jeremiyah-love-sonny-styles-and-top-performers | 2024–2026 | NGS publishes tracked Combine 40 max speed (e.g. Worthy 23.62 mph on his 4.21) and speed at 10 yards as leaderboards. | Adjacent. The input metric is public, but nothing links it to game speed or to a residual over the forty. |
| https://www.nbcsports.com/nfl/profootballtalk/rumor-mill/news/player-tracking-data-gains-value-at-the-combine-after-puka-nacua-stood-out-last-year | 2024-03-04 | NGS gauntlet top speed (Nacua 20.06 mph on a 4.57 forty; Coleman 20.36 on a 4.61) is framed as "plays faster than he runs". It notes there is little history to validate it. | **Closest in spirit to A.** It uses the gauntlet drill, not 40 top speed. The evidence is anecdotal with no model or game-speed outcome. |
| https://abc7chicago.com/post/is-the-40-yard-dash-becoming-obsolete-at-the-nfl-combine/14487763/ | ~2024–25 | Teams value play speed over the 40. Repeats the Nacua gauntlet example. | Adjacent to A (framing) |
| No NGS or NFL article found that systematically compares Combine tracked speed with NFL game speed. | — | — | — |

## 3. Club, industry and public analytics

| Source | Date | What it shows | Closeness |
|---|---|---|---|
| https://josephferraiola.substack.com/p/linear-play-speed-adjusted-40-model | 2024-06-25 | "Play Speed Adjusted 40": converts WRs' in-game max speed on deep routes (with height and weight) into an adjusted forty, then compares it with the actual forty (Nacua 4.57 actual vs 4.45 adjusted). | **Closest output to A's "equivalent forty".** The direction is reversed (game to forty), it uses no Combine tracking, it covers WRs only, and it says nothing about acceleration. |
| https://www.cbssports.com/nfl/draft/news/2020-nfl-draft-evaluating-on-field-speed-for-henry-ruggs-and-other-top-wide-receiver-prospects/ | 2020 | Film-estimated college game mph for WR prospects, ranked against forty rank. Tags players "game speed > timed speed" or the reverse (Claypool, Jefferson). | **Adjacent and close to A's "mis-ranked" list.** It uses film estimates, not Combine tracking, and has no validation. |
| https://www.insidehook.com/sports/measuring-the-difference-between-game-speed-and-timed-speed-in-the-nfl | 2021-01-15 | Timed vs playing speed (Patriots grade both). DK Metcalf example. Qualitative. | Adjacent to A (concept) |
| https://www.ncaa.com/news/trackfield-outdoor-men/article/2025-12-30/can-fastest-nfl-players-beat-ncaa-track-stars-heres-what-numbers-say | 2024–25 (repost) | Search summaries say it claims no correlation between forty and NFL max mph, citing Howard (4.59) and Ginn (4.28), who both hit about 22 mph. Page body didn't load, so this is secondhand. | Adjacent to A. An anecdotal counter-claim: a clean forty-to-game-speed test would settle it. |
| https://sumersports.com/the-zone/nfl-combine-by-position-how-do-the-40-yard-dash-and-other-drills-predict-nfl-success | ~2023–24 | Combine drills vs NFL success by position (2019–22 classes). The forty is weak (r < 0.30). College-tracking speed estimates are slightly better for RBs. | Adjacent. The outcome is success, not game speed, and it uses no Combine tracking. |
| https://pff.com/news/40-yard-dash-vs-football-production-do-faster-running-backs-deliver-more | ~2024 | Forty vs RB production. | Unrelated or loosely adjacent |
| https://skillcorner.com/fr/articles/pass-rushing-explosiveness-in-american-football-86437 | ~2024 | In-game pass-rush explosiveness metric from broadcast tracking. Not linked to the Combine. | Adjacent to B (outcome side only) |
| https://zippy-dinosaur-150.notion.site/Directional-Force-in-Practice-Shrine-Bowl-Box-Defender-Analysis-2eaf4e2f164e80c6bd89f0ac747c6ef5 | ~2025–26 | Student project: Shrine Bowl practice tracking. Peak speed and peak acceleration don't separate NFL vs non-NFL defenders, but mass-scaled directional acceleration does. | Adjacent to B (speed vs acceleration as separate qualities) |

## 4. Sports-science literature

| Source | Date | What it shows | Closeness |
|---|---|---|---|
| Clark, Rieger, Bruno, Stearne, *JSCR* 33(6):1542–50, "The NFL Combine 40-yd Dash: How Important is Maximum Velocity?" (https://lida.sport-iat.de/ta/Record/4054398) | 2019 | 2016 Combine sprint profiles: vmax explains about 94% of variance in the 36.6 m (40-yd) time, about 72% at 10 yds. Fast and slow runners have similar acceleration relative to vmax. | **Important for A.** The forty is already mostly a top-speed test, so A's residual will be small and noisy. A must show the residual is reliable and not just timing error. |
| *JSCR* 39(2):e121–28, "Position-specific differences in speed profiles among NFL scouting combine participants" (https://lida.sport-iat.de/ta/Record/4089847) | 2025 | vmax, tau and amax derived from the forty and its splits (n = 2,156), by position. No game outcome. | Adjacent to A and B (split-derived two-quality profile, but no game link) |
| Little & Williams, *JSCR* 19(1):76–78, "Specificity of acceleration, maximum speed, and agility" (https://e-space.mmu.ac.uk/3518) | 2005 | 106 pro soccer players: 10 m acceleration and flying 20 m max speed share only about 39% of variance. They are treated as separate qualities. | **Known in principle for B** |
| Djaoui et al., *JSCR*, "Maximal sprinting speed of elite soccer players during training and matches" (researchgate link in search) | 2017 | Players hit about 92% of tested 40 m max speed in matches. Wide players get closer than central players. | Adjacent to A: tested top speed transfers to match top speed in soccer. |
| Massard, Eggers & Lovell, "Peak speed determination in football: is sprint testing necessary?" (https://lida.sport-iat.de/ta/Record/4048744) | 2018 | 10 Hz GPS peak speed across matches agrees with gate-tested peak speed (r about 0.84). | Adjacent to A (tested vs match top speed, soccer) |
| Josse, "The Truth About Athlete Speed in the NFL", SimpliFaster (https://simplifaster.com/articles/nfl-speed/) | ~2018 | Argues the forty mixes acceleration and top speed and favours a flying-10. Returned 403, so this is known from secondary summaries only. | Adjacent to A and B (concept) |

## Verdicts

**A, Stopwatch Gap: known in principle but not quantified from Combine tracking.**
- The idea that a player plays faster than he runs is well established, and the "adjusted forty" exists as a format (Ferraiola, 2024).
- NGS publishes tracked Combine 40 max speed. Nacua and Coleman are the standard anecdotes, but those use gauntlet speed.
- I found no work that models tracked 40 top speed beyond the forty or 10-yd split and tests it against NFL game top speed.
- Caveat: I could not read Kaggle 2027 notebooks or discussions, and that is where an overlap is most likely.

What would make A clearly new:
- An out-of-sample test that the gap adds to forty plus split in predicting NGS game max speed, by position.
- A reliability check showing the gap is not timing noise. Clark 2019 makes this essential: vmax already explains about 94% of the forty.
- An "equivalent forty" calibrated in the Combine-to-game direction.
- A named list of mis-ranked prospects, validated on later game speed.

**B, Two Gears: known in principle but not quantified from Combine tracking.**
- Sports science treats acceleration and max velocity as separate qualities (Little & Williams 2005; split-based vmax/tau profiles at the Combine).
- NGS anecdotes (Watt brothers) hint that split order doesn't carry over to burst.
- I found nothing showing, with Combine tracking against NFL tracking, that forty top speed carries over to game top speed but not to 0–1.5 s post-snap burst.

What would make B clearly new:
- A side-by-side carry-over test: Combine top speed vs Combine early acceleration, each against game top speed and game burst, by position.
- An explicit dissociation with intervals, for example the top-speed-to-burst link near zero while the acceleration-to-burst link is positive.
