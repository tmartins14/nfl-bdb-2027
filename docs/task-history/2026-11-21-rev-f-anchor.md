---
title: Revision F — a new anchor rep for Figure 1
status: in-progress
started: 2026-11-21
completed: ongoing
repo: nfl-bdb-2027
area: notebooks, results/figures
related_prs: [24]
related_docs: [docs/task-history/2026-11-20-phase-e-build.md]
tags: [revision, anchor, hero, post-lock, exploratory]
---

# Revision F — a new anchor rep for Figure 1

## Summary

The revision round's anchor item. The outside review called the Figure 1 anchor flat:
- Rome Odunze was picked for his vertical volume;
- his Speed Carry is +0.00;
- his hero rep ends on "check the throw first".

The scout wrote a fixed rule for a vivid, real rep, and Tyler approved it (2026-11-21), with the new rep used in Figure 1 only. It is an outcome-based pick made after every result had been seen, so the writeup says so in one clause. Odunze stays in the notebook and in the review log (Figure 7).

## Context

- `results/leaderboard.json` (Table 1) and every receiving result are already unblinded, so this pick is post hoc by construction. It illustrates; it is not evidence.
- The earlier anchor rule (`notebooks/anchor.py`) picked on volume and the most common meter pattern, never on outcome.

## Rule (scout, 2026-11-21; approved by Tyler 2026-11-21; committed before the pick is run)

1. **Pool:** Table 1's printed top end (5 rows of `leaderboard.json` `table.top`), keeping players whose game-bootstrap Speed Carry interval excludes 0. That is Jimmy Horn, Ronnie Bell, Devontez Walker and Ben Sinnott. Dallin Holker drops out at −0.03.
2. **Reps:** his vertical routes (GO, POST, CORNER, WHEEL; not nullified) where:
   - `target` = 1 and `pass_result` = C;
   - `t_forward` ≥ his own runway time: the time his mean Combine forty (`film_queue.meanGhost`) reaches 95% of its peak, + 0.3 s. This is Figure 2's own-curve test;
   - the rep is one of the 1,349 non-excused scored reps, so the pacer view exists;
   - tracking runs through arrival.
3. **Pick:** the rep with the highest `rec_yards`.
4. **Tie-breaks, in order:**
   1. the larger runway margin (`t_forward` minus the runway time);
   2. the higher Speed Carry of the player;
   3. the earliest season, then week;
   4. the lowest `game_id`, then `play_id`.
5. **Next five:** the next five reps in the same order across the pool, recorded so the pick visibly isn't hand-chosen.
6. **Fallback:** if fewer than six reps qualify, extend the pool to the notebook's top 10, in Table 1 rank order, keeping the interval-excludes-0 filter.
7. **Recorded in `results/anchor-v2.json`:**
   - the rule text and the ids;
   - his Speed Carry with its interval;
   - `rec_yards`;
   - the runway margin;
   - his phase pattern, reported but never used to pick;
   - the GIF prologue attempt, chosen by `anchor.closestToMean` as before.

**Disclosure clause (fixed now, used in the Figure 1 caption):** "Picked by a fixed rule written after Table 1 and every receiving result had been seen (his longest catch on a vertical thrown after he could reach top speed, from Table 1's top end), so it illustrates the metric and is not evidence for it."

**Scope (Tyler):** the new rep replaces Figure 1 only. Odunze stays in the notebook and in Figure 7, and the writeup says so.

## What was done

Pending: run the rule, then rebuild the Figure 1 GIF from it. The rebuild is simplified to read at about 700 px, following item E: fewer labels, bigger text, one takeaway.

## Outcome

In progress.

## Where to look for more

- `notebooks/anchor.py` (the old rule)
- `results/leaderboard.json`
- `notebooks/film_card.py` (the hero GIF)
