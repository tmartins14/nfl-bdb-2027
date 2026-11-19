# Writeup plan: Speed Carry + the Monday film queue

Nov 19, 2026 · orchestrator (Opus), from the scout and the ideator (run on Opus). **Plan of record, chosen by Tyler on Nov 19 (options B + E).** No result numbers exist yet. Stage 2 of the pre-registration (PR 17) hasn't run.

## The entry in one line

**Speed Carry**, the pre-registered test (WR + TE, n 79), is the Combine-to-game link. **The deliverable is a Monday film-review queue:** for each rookie receiver, each vertical route's speed trace is compared with his own 10 Hz Combine forty, "the ghost", to show where he fell behind and whether it was his fault or the play's. **The plan works whichever way the test lands.**

**Working title:** "Race Your Ghost: A Monday Film Queue Built on Each Rookie's Own Combine Forty". Alternative: "Speed Carry: Where the Forty Goes on Sunday".

## The queue (scout spec)

- **Who uses it and when:**
  - **Monday:** the WR quality-control coach builds the corrections cut-up.
  - **Wednesday:** the passing-game coordinator acts on a repeated "late to speed against press" by freeing the release (motion, stack, bunch, off-ball) or moving clear-out calls.
  - **Bye week:** the development trend.
- **Pool:** each REG vertical route (GO/POST/CORNER/WHEEL). The game speed trace is aligned on distance with his Combine forty trace.
- **Step 1, auto-excuse** (cutoffs pinned before Stage 2):
  - ball out before he had the runway;
  - back-shoulder or timing ball;
  - play over elsewhere;
  - scramble, sack or no pass;
  - TE chip release.
- **Step 2, flag the rest by trace shape:**
  - late to speed (the gap opens inside 10 yd, tagged press/man for context);
  - speed dropped before the ball;
  - never reached speed.
- **Order:** up to 4 flagged reps, then 1 best rep (teaching tape), then 1 excused low-peak rep (the counter-example). Use a rolling 3-week cut-up if a player-week has fewer than about 3 vertical routes.
- **The card, read in 10 seconds:**
  - top-down path with the ghost dot;
  - speed-vs-distance strip, game against ghost, with the yard where the gap opens marked;
  - one cause tag;
  - context chips;
  - the All-22 locator.
  - Speed is shown relative to his own norm only.

## The writeup (about 1,850 words, 6 figures + 1 table)

| # | Section | Words | Figure or table |
|---|---|---|---|
| 1 | Monday, 9 a.m.: one rep in coach language | 200 | Fig 1, the hero card (GIF + still) |
| 2 | The question | 150 | — |
| 3 | The queue: a season of reps down to 6 clips | 300 | Fig 2 funnel: reps → excused (by reason) → flagged (by cause) → 4 + 1 + 1 |
| 4 | The pre-registered test | 350 | Fig 3. A: Combine vs game peak. B: the six wording rows as a ladder, with the realised interval and the simulated band |
| 5 | Does the queue hold up? | 300 | Fig 4: cause mix repeats (odd vs even weeks, weeks 1–8 vs 9–18), blind-audit inset |
| 6 | A worked season, chosen by rule | 250 | Fig 5: weekly small multiples |
| 7 | Wednesday: cause → coaching point → drill → coordinator move | 150 | Table 1 |
| 8 | How we kept ourselves honest (box, about 110 words) | 150 | — |
| 9 | Limits | 100 | — |

- **Colour:** blue (game) and orange (gap) only. Grey is the ghost and excused reps.
- **Language:**
  - sentence titles;
  - two named things only, Speed Carry and the ghost;
  - coach verbs.
- **Never say:**
  - "effort" or "loafing";
  - "games compress speed";
  - an absolute share of Combine speed;
  - "carries weakly" (unreachable at n 79);
  - that the queue improves play or is used by clubs.
- **If the test lands in R4/R5:** the ghost is labelled a descriptive reference, not a validated expectation.
- **Traps:**
  - making the scatter or r the hero;
  - a queue that reads as "slowest reps", which is a GPS report.
  - **Lead with the ghost's acceleration curve and the auto-excuse step.**

**Predicted scores (ideator, as pitched):** Football 7, Data Science 6, Writeup 7.5, Viz 8, about 7 weighted. The scout's football estimate is about 6.

## Decisions (Tyler, 2026-11-19)

1. **#12 head-to-head is demoted to descriptive:** one figure, no inference. BH m = 11 (PR 17).
2. **Ghost vs median queue: approved as a descriptive comparison.** It runs **after the lock**: the game speed trace is the #11 outcome, so putting the Combine trace next to it before Stage 2 would break outcome-blindness. Pre-specified in the PR 17 pre-registration.
3. **Queue repeatability rule: pre-written in PR 17.** It uses the Spearman-Brown reliability of each player's "late to speed" share, odd vs even weeks.
   - **≥ 0.3 with lower bound > 0:** "the causes repeat".
   - **Otherwise:** "a review aid, not a diagnosis".

## Still open

- **Rep-level cost check (scout's +1 point):** do flagged, non-excused reps lose separation or EPA against the same player's same-route reps? This would be **test #12** in the BH family now that the old #12 is out. It needs pre-registration before anyone looks, and a rep-level reliability check of the cost outcome first.
- **Before the lock:** the queue code (auto-excuse cutoffs and cause rules) must be written and committed so that `code_commit` covers it.

## The angle we considered and rejected: "conventional wisdom fails the floor"

A pure "this Combine drill measures nothing" angle fails three ways:
- **Eligibility:** it has no game link.
- **Crowding:** measurement audits are 25+ notebooks, and the field already says "speed travels, cuts don't".
- **Football:** a null tells a club what not to do.

It earns about 100 words in the honesty box instead: only the speed family repeats beyond the stopwatch; there were 10 disclosed nulls; and the 2024 45° back-pedal clips are truncated before the break (our own data-quality finding).

## What the checks ruled out (Nov 19)

- **Reach (DB envelopes):** not viable (`results/reach-viability.json`).
- **A DB arm of Speed Carry:** drop (`results/db-speed-carry-check.json`).
- Details are in `docs/task-history/2026-11-19-db-angle-checks.md`.
