# Phase E concept: for Tyler's pick

Nov 20, 2026 · orchestrator (Opus), from the ideator (run on Opus), the viz agent and the critic. **Nothing goes to production until Tyler picks.**

`hero_still.png`, `hero.gif` and `style_tile.png` in this folder are **real data**, one real rep, built by `notebooks/concept_hero.py`. They prove the hero can be built. They are not the final design.

## What the real-data proof showed
- **It builds:** the receiver's real path, his Combine forty racing alongside on that same path, the speed strip, and the meter filling in phase by phase. The GIF is 3.3 MB, inside Kaggle's budget.
- **Two problems to fix in production:**
  1. **The strip and the meter disagree.** The strip shows a big orange gap where the meter says "on pace", because the meter judges him against what the typical WR loses in that phase, but the strip draws his raw forty. **Fix:** draw the line that is actually judged, "pace" (his forty minus the typical WR's loss in that phase), with a pale ±1 yd/s ribbon. Inside the ribbon is on pace, below is behind, above is ahead. His raw forty becomes a thin context line. This also settles the judge's "one consistent reference" point.
  2. **The pick rule chose a scramble drill.** "Longest snap to catch" selects broken plays: an 8.6 s hold with a curl back. **New rule, from the ideator:**
     - take the rookie WR with the most non-excused vertical reps;
     - find the most common league-wide GO meter pattern with at least one cell not on pace;
     - take his GO rep with that pattern that sits closest to the pattern's median;
     - break ties by the earliest week.
     The notebook shows the next five reps the rule would pick, so it's visibly not hand-picked.
- **The flying-start worry is smaller than we thought.** Forty clips start at 0.6 yd/s or less (median player). The critic showed that a correction would move the reference by about 0.1 yd. The caveat stays, smaller.

## The three directions (pick one)

Predicted scores are the ideator's estimates and assume the judge's fixes land. The baseline is 6.45.

| | Direction | Look | Predicted |
|---|---|---|---|
| A | **Pace lights** (track broadcast) | Dark background, pacing lights along the sideline, split clock, big type. The most memorable GIF, but it reads as entertainment and prints badly. | about 6.9 |
| **B** | **Film-room clipboard** (recommended) | Paper-white, condensed headers. Cards look like a QC coach's cut-up sheet, with All-22 locators (quarter and clock exist in the data) and "Watch:" questions. The Writeup reads as the memo that goes with the packet. | **about 7.15** |
| C | **Scouting-report editorial** | Long-read: sentence titles, annotated charts, the most room for the carry test. The coaching side feels bolted on. | about 6.95 |

**One visual system, any direction.** Blue is his game run, orange (behind) and deep navy (ahead) are the two off-pace states, light grey is on pace, and hatched grey is excused. Every state also carries a glyph (▼ ● ▲ –) and a word, and the palette is checked in greyscale (see `style_tile.png`). Three glyphs recur through every deliverable: the card, the 3-cell meter and the season strip.

## Name for the reference runner
The judge flagged "ghost", because it echoes the 2026 winner *Ghostbusters* and suggests his raw past self, which is the two-reference confusion.
- **The pacer (recommended).** The meter then reads naturally: behind pace / on pace / ahead of pace.
- **Par.**
- **The rabbit.**

**Working title:** *The Pacer: Combine Speed That Carries to Sunday, and a Film Card That Shows Where.*

## The Writeup storyboard
About 1,720 words, 7 figures and 1 table.

| § | Section | Words | Figure or table |
|---|---|---|---|
| — | Title, with the hero GIF directly under it | — | F1 |
| 0 | For club staff, in three lines | 90 | — |
| 1 | The ball rarely waits (71.5% of verticals never give him the runway) | 220 | F2, runway chart |
| 2 | When it waits, Combine speed carries (r 0.42 [0.24, 0.57]; stopwatch 0.30; pick 0.03; NGS 0.01) | 330 | F3, scatter with plain labels; F4, comparison |
| 3 | The pacer card: a Monday prototype | 220 | F5, one player-week contact sheet |
| 4 | Is the meter stable for the same player? | 170 | F6, repeatability, with either outcome pre-worded |
| 5 | One rookie, chosen by rule | 120 | F7, season strip |
| 6 | Wednesday | 130 | T1, pattern → film question → drill → coordinator lever |
| 7 | How we kept ourselves honest | 140 | — |
| 8 | Limits | 110 | — |

## Coaching packet: format (pick one)
- **A PDF (recommended),** rendered by a notebook section so it's reproducible. Letter landscape, 9 pages:
  1. cover;
  2. how to read a card;
  3. the meter colours;
  4. why most verticals aren't graded;
  5. a sample Monday page;
  6. season strips;
  7. "watch for" prompts;
  8. the Wednesday table;
  9. what the card can't see.
  It prints in greyscale, opens offline, and moves the way cut-up sheets already move through a building.
- **An interactive page:** a private HTML page you could share with clubs. Nicer to explore, but you would have to host and share it, and Kaggle can't embed it.
- **A notebook section only:** cheapest, but it reads as technical, not coaching.

## Technical packet (the public notebook)
1. Figure map.
2. Data and selection.
3. The Combine reference and alignment.
4. The pre-registration in plain words (BH at m = 11, with m = 12 alongside).
5. Speed Carry and its sensitivities.
6. Comparators (post-lock).
7. The runway excuse rules.
8. Building the meter, with a phase-scaled band as a sensitivity.
9. The validity check (Q-E1).
10. The locked queue rule and its 99.6% flag rate.
11. Deployment under both covariate sets.
12. The rep-selection rule and gallery.
13. The ten prior nulls, hashes and commits.

## Queue validity: the rule to approve before it runs
Written in `docs/task-history/2026-11-20-phase-e-build.md`, revised after the critic's review, with nothing run yet.
- **Primary: a game-only meter.** His phase speed against the typical WR's phase speed, with no Combine curve. That is so a per-player error in his Combine curve can't produce repeatability by itself.
- **"Describes the player" survives only if** the game-only meter and the Combine-relative meter (the one the cards show) both reach reliability ≥ 0.3 with a lower bound above 0, odd vs even weeks. Otherwise the meter is "a review aid, not a diagnosis".
- **Power:** only about 35 players qualify, so passing really needs a reliability of about 0.5.
