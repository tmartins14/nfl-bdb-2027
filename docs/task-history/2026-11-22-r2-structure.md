---
title: Round 2.6 — abstract, problem-then-approach structure, Title Case, shorter captions
status: done
started: 2026-11-22
completed: 2026-11-22
repo: nfl-bdb-2027
area: writeup/final
related_prs: []
related_docs: [docs/task-history/2026-11-22-r2-same-forty-pairs.md]
tags: [revision, writeup]
---

# Round 2.6 — abstract, problem-then-approach structure, Title Case, shorter captions

## Summary

This round acts on Tyler's comments from 2026-11-22, which he held until PR 35 merged:
- use a traditional abstract, then build up the problem and the approach;
- the old §1 ("The ball rarely waits") went straight into method and a data limitation;
- titles and headers in Title Case;
- the figure captions are wordy;
- "Is section 6 common/necessary?"

It changes structure and wording only. No numbers change, and every claim keeps its source in `results/`.

## Plan

**New order:**
1. Abstract.
2. Figure 1.
3. The Problem.
4. Data and Approach. This takes in the pre-registration from old §6, plus the "ball out first" count and Figure 2 from old §1.
5. Results.
6. Does the Speed Win Anything?
7. Speed as He's Used.
8. Monday: A Prototype for the Film Room. This takes in the calls' repeat miss from old §6.
9. Limits. This takes in the locked film rule's failure from old §6.

**Other changes:**
- Old §6 goes away as a section. Its content moves to the places listed above.
- Headers and inline lead-ins are in Title Case.
- Captions are trimmed. The disclosures stay: Figure 1's pick rule, Figure 6's outcome-based choice of player, and the narrow rank ranges in Table 1.
- The voice pass stays with Tyler.

## What was done

### 2026-11-22 — Restructure (orchestrator)
- Applied the plan above.
- Old §6's content moved: the pre-registration and the adjusted p 0.013 to Data and Approach; the calls' repeat of 0.62 to Monday; the failed locked film rule and "every test, rule and miss is in the notebook" to Limits.
- Captions trimmed. Headers and lead-ins are in Title Case.

### 2026-11-22 — Critic read
- All numbers match `results/`.
- **Fixed:**
  - The post-lock list now names Figure 2 and §5, because they sit inside Data and Approach and could otherwise read as part of the locked design.
  - "Top speed is what the defender has to match" is limited to routes where the ball waits.
  - "107 of 178 rookie player-weeks" gets its weeks 1–4 qualifier (`film-queue.json`). The old text lacked it too.
  - Figure 5's caption says "Combine data only" again.

## Outcome

**Done.** 1,959 words, 8 of 9 figures and tables. The voice pass is Tyler's.

## Where to look for more

- `writeup/final/writeup.md`
