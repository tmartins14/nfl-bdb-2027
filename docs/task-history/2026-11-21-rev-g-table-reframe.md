---
title: Revision G — Table 1 as speed as he's used
status: done
started: 2026-11-21
completed: 2026-11-21
repo: nfl-bdb-2027
area: writeup/final
related_prs: [30]
related_docs: [docs/task-history/2026-11-20-phase-e-build.md]
tags: [revision, leaderboard, writeup]
---

# Revision G — Table 1 as speed as he's used

## Summary

The outside review found the leaderboard partly measures role: Rashee Rice's place is explained by his short-route diet. The two options were a depth-of-target or route-mix adjustment to Speed Carry, or reframing Table 1 as showing how receivers are used for speed. **Tyler chose the reframe (2026-11-21).** No model is changed. §4 and Table 1 now read "speed as he's used". The scout re-ran the gut check under that framing. **Done.** Stacked on item D (PR 30).

## Context

- **The scout's advice against an adjustment:**
  - Speed causes depth, so a depth-of-target adjustment removes the thing being measured.
  - Depth is an outcome.
  - Any adjustment would re-rank a list that has already been unblinded.
  - §2's deployment check already shows the league-level carry survives deployment (0.36 to 0.46).
- A GM trusts a number he can explain on a phone call, with role named inside it.

## What was done

### 2026-11-21 — Reframe (scout drafts, orchestrator applies)

**§4, retitled "Speed as he's used":**
- Speed Carry is described as how much of his Combine speed shows on Sunday, as his team uses him.
- The ends-not-ranks reliability sentence is kept.
- The role and QB-timing caveat is stated once.

**Gut check, re-read across the full top and bottom 10:**
- Surprises are named: Bell and Brooks at the top, Legette (321 verticals) at the bottom.
- One film line per end:
  - Bell's verticals thrown after he could reach top speed;
  - Rice's, split before and after that point.

**Table 1:**
- New column: "Combine top speed (vs position)", from `results/leaderboard.json` `combine_top_speed_z_within_position`. It shows the Combine half of the framing next to the Sunday half.
- New caption, with "speed as he's used".

**Figure 1 caption fix:** the anchor came from the Speed Carry top 10 (rank 7) through the rule's fallback, not from Table 1's printed top 5. The caption now says so.

## Key decisions

- **Reliability range:** `leaderboard.json` stores two ranges.
  - Game bootstrap: `ci95` [0.49, 0.78].
  - Player bootstrap: `ci95_player_bootstrap` [0.64, 0.87].
  - The writeup keeps the player-bootstrap range, as approved in Phase E after the critic's final read. The game-bootstrap range is wider still, and neither clears the 0.7 bar, which is what the sentence says.
- **No new analysis.**
  - The scout's throw-timing split (is a low value only on early throws?) would make the table actionable, but it is a film suggestion here, not a computed claim.
  - Running it would need its own rule.

## Outcome

**Done.** 1,774 words; 8 figures and tables.
- The final critic, scout and judge reads follow, on the stacked branch.

## Where to look for more

- `results/leaderboard.json`
- `writeup/final/writeup.md` §4
