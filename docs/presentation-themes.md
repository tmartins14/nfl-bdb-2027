# Presentation themes from past finalists, applied to The Pacer

Nov 20, 2026 · orchestrator. Source: Tyler's brief distilled from the five 2026 finalists, which used the same Writeup format we do. That brief was written for an earlier plan (Pull Burst, OL), so only the themes carry over. The OL specifics, posterior intervals and the "Phase F owns the writeup" split don't apply.

**The six themes, plus the two cross-cutting habits:**
1. one anchor player and play, carried through every step;
2. a named metric;
3. a named leaderboard with a gut check;
4. one validation chart against the baseline;
5. 2–3 animations;
6. a concrete coaching use;
7. captions that state the takeaway;
8. one short limitations paragraph.

| # | Theme | Where we are | Action | Needs |
|---|---|---|---|---|
| 1 | **Anchor player and play,** chosen by a written rule and carried through the method | Partly there. The hero rep and player were picked by rule (`results/writeup-numbers.json` `hero`) and appear in F1, F5 and F7, but not in §1 (runway) or §2 (carry). | Write `results/anchor.json` (rule, player, Combine attempt, game play). Highlight him in F3 and mark his rep in F2, so one player runs through §1–§5. | Tyler: name him or not (see decisions) |
| 2 | **Metric name** | Done: "the pacer" (Tyler's pick, 2026-11-20) and "Speed Carry". | Keep consistent. Locked code keys still say `ghost` and stay as locked. Prose and figures never do. | — |
| 3 | **Named leaderboard with a gut check** | Missing. | A rule first (task doc): a reliability gate before names; then top and bottom 10 of the 79 by Speed Carry with game-bootstrap intervals and rank intervals. If the gate fails: unranked "ends", or no table. Then the scout's one-paragraph football read, with surprises shown, not hidden. It becomes Table 2, the 9th of 9 slots. About 100 words, cut elsewhere. | Tyler: names and the 9th slot |
| 4 | **Validation chart vs the baseline** | Done: F3 (Combine top speed against vertical peak) and F4 (against stopwatch, ten split, pick and NGS). | Highlight the anchor in F3, and make the caption a takeaway. | — |
| 5 | **Animations (finalists embedded 2–3)** | One GIF (F1). | Give F1 a prologue: his actual Combine forty at 10 Hz in Indianapolis, then the same pacer racing his Sunday rep. That's "Combine to Sunday" in one slot. Optionally animate the Q-E3 "pacer changed the call" pair as a second GIF in the technical notebook. | — |
| 6 | **Coaching use, concretely** | Mostly there (§3, §6, coaching packet). | Rewrite §0's three lines as two concrete uses: the Monday WR coach (which reps to pull, one film question) and the Day-2 scout (two receivers with the same forty time; read the tracked top speed alongside it). | — |
| 7 | **Captions state the takeaway** | Missing: captions describe, not conclude. | Rewrite all figure and table captions as one-sentence takeaways, each traceable to `results/`. | — |
| 8 | **Limitations: one short paragraph** | Six bullets. | Compress them to one paragraph of about 90 words. The details stay in technical §11. | — |

**Not adopted:**
- **Posterior intervals:** we use bootstrap intervals throughout, and switching now would add a forking path.
- **A second Combine metric name:** "the pacer" and "Speed Carry" are enough.
- **Saying "Phase E is done" only after a "main model":** the main model was the locked #11 test, which is already run.
