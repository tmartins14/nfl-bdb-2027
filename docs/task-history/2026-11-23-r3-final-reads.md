---
title: Round 3 — final critic, scout and judge reads
status: done
started: 2026-11-23
completed: 2026-11-23
repo: nfl-bdb-2027
area: writeup/final
related_prs: [37, 38, 39]
related_docs: [docs/task-history/2026-11-23-r3-hero-late-reps.md, docs/task-history/2026-11-23-r3-pacer-cut.md, docs/task-history/2026-11-23-r3-clip-yards.md]
tags: [revision, review]
---

# Round 3 — final critic, scout and judge reads

## Summary

The three round-3 fixes (PRs 37, 38, 39) were merged locally in order, and they merge cleanly. The critic, scout and judge then read that combined version. The combined writeup is 1,820 words, with 6 figures and 1 table. The critic's fixes are applied here. The judge read scored it 7.50, up 0.17. The read ran on Opus because Fable needed paid credits.

## What was done

- **Critic:** the numbers trace. Three fixes are applied:
  - the Figure 1 caption gains "the 79-player slope expects about 0.13 of that" (`clip-edge-yards.json`);
  - the post-lock list includes §3's yards, and the yards-slope amendment is disclosed;
  - `technical.md` records the superseded 0.17 yd, and the Wednesday table is marked "notebook only".
- **Scout:** signed off. Its suggested line "Clubs already see that number" was not applied, because nothing in `results/` supports it.
- **Judge:** the read is appended to `writeup/final/judge.md`.

## Outcome

**Done.** Merge this after PRs 37, 38 and 39. It is stacked on them.

**Open for Tyler:**
- the judge's top two changes: draw the Sunday end of the hero, and rewrite §3's yards paragraph;
- the scout's "clubs already see it" line;
- "rounds 2 and 3" in the abstract, which the body doesn't test.

## Where to look for more

- `writeup/final/judge.md`
