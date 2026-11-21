---
title: Revision D — one honesty paragraph, one limits paragraph
status: done
started: 2026-11-21
completed: 2026-11-21
repo: nfl-bdb-2027
area: writeup/final
related_prs: [28, 29]
related_docs: [docs/task-history/2026-11-21-rev-b-respine.md]
tags: [revision, writeup, tone]
---

# Revision D — one honesty paragraph, one limits paragraph

## Summary

The outside review found the tone defensive. Hedges appeared in nearly every section, and two whole sections (meter stability, and how we kept ourselves honest) were about process. The winners used one limits paragraph. **Done:**
- §6 is now one honesty paragraph (about 120 words) that points to the notebook.
- §7 is one limits paragraph.
- Repeated hedges are cut, so each caveat is said once.

The writeup is 1,731 words, and the evidence discipline is unchanged in the notebook. Stacked on item C (PR 29).

## What was done

### 2026-11-21 — Edits (orchestrator)

**§6 (honesty), from about 190 words to 130:**
- **Kept:**
  - verdicts written first;
  - eleventh pre-registered test, none of the first ten reached its verdict;
  - the adjusted p, now stated once here (0.013 at m = 13, `results/bh-family.json` `alongside_m13`);
  - the failed film rule (1,343 of 1,349);
  - what is exploratory;
  - the calls missing the describe-the-player bar (0.62, −0.06 to 0.82, n 35);
  - a pointer to the notebook.
- **Removed:** the quoted "carries weakly" line, a phrase on the project's never-say list.

**§7 (limits), one paragraph:**
- **Kept:**
  - production (0.27; separation not settled);
  - separation's blind spots;
  - untracked defenders and underthrows;
  - the band artifact (34% vs 5%);
  - tight end n and tracking years;
  - value to coaches not measured.
- **Dropped:** the ±0.4 yd release bound. No claim in the re-spined text depends on it any more.

**Hedges said twice, now said once:**

| Hedge | Where it stays | Where it was cut |
|---|---|---|
| The 0.42-vs-0.30 gap isn't settled | §2 text | Figure 4 caption |
| Ranges least trustworthy at extreme forties | Table 1 caption | Gut-check paragraph |
| "Not a grade" | §5 | Figure 6 caption |
| Adjusted p | §6 | §3 |

§5's two "honest limits" sentences are shortened and point to §6.

## Outcome

**Done.** 1,731 words; 8 figures and tables.
- Item G (the Table 1 reframe) is next, then the round's final reads.

## Where to look for more

- `writeup/final/writeup.md`
- `writeup/final/technical.md` and the public notebook, which keep the full evidence record
