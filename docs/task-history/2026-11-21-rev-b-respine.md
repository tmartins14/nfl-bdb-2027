---
title: Revision B — re-spine the writeup around the carry finding
status: done
started: 2026-11-21
completed: 2026-11-21
repo: nfl-bdb-2027
area: writeup/final
related_prs: [25, 26, 27]
related_docs: [docs/task-history/2026-11-21-rev-a-football-consequence.md, docs/task-history/2026-11-21-rev-f-anchor.md, docs/task-history/2026-11-21-rev-e-figures.md]
tags: [revision, writeup]
---

# Revision B — re-spine the writeup around the carry finding

## Summary

The outside review found the writeup built around its weakest finding (the film card) while its strongest finding sat in a secondary section. That finding: tracked Combine top speed carries to Sunday beyond the stopwatch, draft slot and the NGS score. This item re-orders the writeup around the carry finding, retitles it (Tyler's pick), adds the football-consequence result from item A, and cuts the card material to one short prototype section. **Done:** 1,858 words, 8 figures and tables. Items C (vocabulary), D (honesty sections) and G (Table 1) follow as their own PRs, stacked on this branch.

## Context

- Tyler's order: hook (the ball rarely waits) → the carry finding (Figures 3 and 4) → the football consequence (item A) → the leaderboard with its gut check → a short "what a coach does on Monday" section presenting the card as a prototype → one limits paragraph.
- **Title:** the ideator proposed three (run on Opus, because Fable needed usage credits). Tyler picked "Read the Clip, Not Just the Stopwatch: Speed That Carries Deep" (2026-11-21).
- This branch merges items A (PR 25), F (PR 26) and E (PR 27), so it can cite their results and figures. Merge those first.

## What was done

### 2026-11-21 — Draft (orchestrator)

**New order:**

| § | Section | Contents |
|---|---|---|
| — | Lede | Figure 1 (Ferguson, item F) and the Day 2 finding |
| 1 | The ball rarely waits | Figure 2 |
| 2 | Combine top speed carries to Sunday | Figures 3, 4 and 5 (the same-forty race, item E caption) |
| 3 | Does the speed win anything? | Item A's pre-written result, in one paragraph |
| 4 | Who carries it, and who doesn't | Table 1 |
| 5 | Monday: a prototype for the film room | Figure 6 (Odunze's review log, credited to the earlier rule) and Table 2 |
| 6 | How we kept ourselves honest | Left for item D to compress |
| 7 | Limits | Adds separation's blind spots (stacking, zone voids) |

**Cuts:**
- **The card material** (old §3 and §4) is now §5, about 170 words of prose. The meter-stability text moved into §6 for item D to compress.
- **The Monday page** (old Figure 6) is dropped, per item E.
- **The "two rooms" lede** is now one Day 2 sentence.

**Numbers:** every new number comes from `results/`:
- `football-consequence.json`: 1,534 reps; r 0.05 [−0.15, 0.25]; n 59;
- `bh-family.json` `alongside_m13`: 0.013;
- `same-forty-clips.json` and `same-forty-pair.json`: 0.25, 0.20, 4.64, 5.03;
- `anchor-v2.json`: 32 yards and the phase pattern.

**Word count:** 1,858, counted as every word except image alt text, with tables included (the merged version was 1,964 by the same count).

## Outcome

**Done.**
- **Next items:**
  - C: vocabulary in the main text, figure titles and coaching copy;
  - D: compress §6 and §7;
  - G: reframe Table 1.
- **After those:** the critic, scout and judge read the final version.

## Where to look for more

- `writeup/final/writeup.md`
- `writeup/final/judge.md`
