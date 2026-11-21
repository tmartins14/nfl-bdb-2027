---
title: Revision E — figures that read at column width
status: done
started: 2026-11-21
completed: 2026-11-21
repo: nfl-bdb-2027
area: results/figures, notebooks
related_prs: [24, 26]
related_docs: [docs/task-history/2026-11-21-rev-f-anchor.md, docs/task-history/2026-11-20-phase-e-build.md]
tags: [revision, visualization]
---

# Revision E — figures that read at column width

## Summary

The revision round's figure item. The outside review flagged four problems:
- the Monday page can't be read at column width;
- in the same-forty race the two speed curves overlap, so the gap it claims is invisible;
- the race clips may not be the official attempts;
- the hero is dense.

**Done:**
- **The same-forty figure is rebuilt.** It races on distance, and a zoom panel labels the top-speed gap.
- **The Monday page leaves the writeup.** It stays in the coaching PDF.
- **The hero** was rebuilt and simplified in item F (PR 26).
- **Figures plus tables go from 9 to 8.**

## Context

- In the merged writeup the same-forty race is Figure 5 (`results/figures/f6_same_forty.gif`) and the Monday page is Figure 6 (`f5_monday_page.png`).
- Tyler's brief names them by content, and so does this record.
- Total figures plus tables must stay at 9 or fewer.

## What was done

### 2026-11-21 — Same-forty race (viz; `notebooks/fig_same_forty.py`)
**Clip check, Combine data only.** No usable attempt is within 0.05 s of either official forty, so the shown attempts are kept and the caption keeps its disclosure. Tracked times to 40 yd, in `results/same-forty-clips.json`:

| Player | Official forty | Attempts (tracked) |
|---|---|---|
| Jalen McMillan | 4.47 | 4.64, 4.81 |
| Jamari Thrash | 4.46 | 5.03, 4.90 |

`same-forty-pair.json` and its committed hash are untouched.

**Redesign.**
- **On distance:** the race runs 0–40 yd from a matched start (first frame at 1 yd/s), with speed on the y axis.
- **The gap is labelled:** a zoom panel on the top of the curve marks the gap, "0.25 yd/s, these clips". The footnote gives the mean over all attempts, 0.20 yd/s.
- **Sunday strip:** each player's vertical peak with its interval, and the difference +0.43 [+0.11, +0.67].
- **Readability:** text 11 pt or larger at 700 px. The GIF is 700 × 740, 51 frames, 0.06 MB.

**Caption (for item B):** "Two receivers with the same official forty (4.47 s, 4.46 s), one Combine clip each, raced over 40 yd. In these clips McMillan's top speed is 0.25 yd/s higher (0.20 across all attempts). The clips are each player's attempt nearest his mean top speed; their 40-yd times (4.64 s, 5.03 s) are not the official ones. One pair, illustration only."

### 2026-11-21 — Monday page: dropped from the writeup
- Cutting it to two cards that read at 700 px would still spend a slot on the prototype, and the re-spine shrinks the prototype to one short section.
- It stays in the coaching PDF and the notebook. Its writeup reference is removed in item B.
- **The freed slot stays empty.**
  - Item A came back not settled, so it gets no chart.
  - The package already has two animations (the hero and the same-forty race).
  - The headroom (8 of 9) leaves room for late fixes.

## Outcome

**Done.**
- **Writeup figures after items B–G:**
  1. the hero GIF;
  2. the histogram of throw timing;
  3. the carry scatter;
  4. the comparators;
  5. the same-forty race GIF;
  6. the review log;
  - plus Table 1 (the leaderboard) and Table 2 (Wednesday). That is 8 in total.
- **Still open:** the scout's readability sign-off on the final set, in the round's final read.

## Where to look for more

- `notebooks/fig_same_forty.py`
- `results/same-forty-clips.json`
- PR 26 (the hero)
