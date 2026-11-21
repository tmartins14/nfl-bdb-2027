---
title: Revision C — two coined names, plain words for the rest
status: done
started: 2026-11-21
completed: 2026-11-21
repo: nfl-bdb-2027
area: writeup/final, notebooks, results/figures
related_prs: [28]
related_docs: [docs/task-history/2026-11-21-rev-b-respine.md]
tags: [revision, writeup, vocabulary]
---

# Revision C — two coined names, plain words for the rest

## Summary

The outside review counted too many coined terms: pacer, meter, runway, Speed Carry, card, excused reps and room-relative. Two names survive: **Speed Carry** (the metric) and **the pacer** (the visual reference line). "Meter", "runway", "room-relative", "excused reps" and "card" are gone from the writeup's main text, every displayed figure string and the coaching copy, replaced with plain words. **Done.** Stacked on item B (PR 28).

## What was done

### 2026-11-21

**Writeup** (orchestrator):
- Table 2's header now reads "The calls show".
- The stability paragraph says "against his position group" and "the pacer's version".
- The film-rule bullet says "skipped".
- What remains is the image filename `f2_runway.png` (a path, not displayed text) and "film room" (plain English).

**Coaching copy** (orchestrator):
- The packet is "The pacer: a Monday film aid".
- "Card" becomes "clip", "the meter" becomes "the calls", and the runway line becomes "before he could reach full speed".
- Kept:
  - `[FIG: one card with ...]`, which is a builder key and never displayed;
  - "the room", meaning the coaches' meeting room, on two lines.

**Figures** (viz). Displayed strings only, never code identifiers or JSON keys:
- F2: "thrown before he could reach top speed" and "the throw came after he could reach top speed".
- The stability chart, the Monday page, the hero gallery, the pacer-vs-position pair, the coach versions and the PDF footer: "position group", "calls", "film clip" and "skipped".
- `src/bowl/style.py`: the state label "excused" is now "skipped".
- **Regenerated:**
  - F1 (v2), F2, F3, F4 and F7;
  - the coach versions;
  - the Monday page, the gallery and the Q-E3 pair;
  - `results/coaching-packet.pdf`.
- **Check:** grepping the SVGs for the banned words finds only source-footer file paths (`results/film-meter.json`).

## Outcome

**Done.** **Not checked:** the PDF's extracted text (no PDF text tool in the venv). Its strings come from the cleaned copy and code.
- `notebooks/concept_hero.py` (the Phase E concept prototype) still uses the old words. It is not in any deliverable.

## Where to look for more

- `writeup/final/coaching_copy.md`
- `notebooks/figs_evidence.py`, `notebooks/film_card.py`, `notebooks/coaching_packet.py`
