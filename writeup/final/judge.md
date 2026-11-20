# Judge's read of the Phase E build (2026-11-20)

Ideator acting as the judging panel, on Opus. It read `writeup/final/writeup.md` with its figures, the coaching copy and the technical packet. The baseline is the mock's 6.45 (`writeup/mock/judge.md`). **This read was taken before the critic's and the judge's own cleanup edits were applied**; those edits are listed at the bottom.

## Scores

| Criterion | Mock | Now | Change | Why |
|---|---|---|---|---|
| Football (30%) | 6 | 6.5 | +0.5 | The overreaches are gone and it reads as one product in coach language. The outcome is still peak speed, not winning. |
| Data Science (30%) | 6.5 | 7.0 | +0.5 | The validity rule was written first and its fail is reported. The clip-start result is honest and the BH family disclosed. Some new number and unit slips (since fixed). |
| Writeup (20%) | 7 | 7.5 | +0.5 | It leads with the runway and carry findings, presents the card as a prototype, and states real limits. |
| Visualization (20%) | 6.5 | 7.5 | +1.0 | A real animated hero, real cards, plain-label F3, F6 and a useful F7. |

**Weighted: 7.05 (from 6.45).** Likely placement: about top 10–25. A finalist slot is unlikely without a football consequence for the outcome.

## The mock's weak points
- **Queue validity: fixed in honesty, not in result.** The meter fails its pre-set bar, and the Writeup says so.
- **"First part of his forty":** fixed.
- **"Deployment 2–5%":** fixed. Both covariate sets are shown.
- **"Separate at the finish":** the claim is gone, but the band's scale artifact remains. It is now disclosed in §5 and the limits.
- **One reference:** fixed (the pacer).
- **Internal labels:** fixed after this read (JSON keys and "Spearman-Brown" removed from footers).
- **Clip-start ρ:** fixed.

## Top remaining changes (judge's ranking), for Tyler to decide
1. **Give the outcome a football consequence** (about Football +0.5–0.8). For example, on the reps where the runway was there, test whether peak speed or meter state relates to target rate, catch rate or air yards. It would be post-lock and exploratory, with the rule written first.
2. **Justify the Combine part of the card** (about +0.3 each on Football and DS). The room-only meter repeats as well as the card's (C − G +0.02). Options:
   - report how often C and G disagree;
   - show a card where the pacer changes the verdict;
   - scale the band by part of the route;
   - or call the card "room-relative with a Combine overlay".
3. **Clean up the inconsistencies:** done in this PR (list below).

## Edits applied after this read (judge and critic)
- §1 and Fig 2 now describe the time test, matching the figure, and give the denominator (1,372 no-throw).
- **§2 retitled** "On vertical routes, Combine top speed carries" (the outcome is all verticals, not only reps where the ball waited). F3's title changed to match.
- **Robustness wording** is "the four checks that could downgrade the verdict"; beyond-stopwatch is marked as an interval with little power.
- **Overclaims cut:**
  - "tracks the one thing";
  - "not the time" (now "alongside");
  - "the Combine curve isn't doing the work" (now "not shown", with the C − G range);
  - "clip start doesn't drive it" (now with release ρ −0.23);
  - "one more season would settle it";
  - "the first ten found nothing".
- **Deployment** is labelled WR only, n 61, with the compact-set history in the notebook.
- **Limits added:** speed is not production; the band's finish scale.
- **Figures:**
  - F4's title no longer says "barely";
  - F5 shows every scored rep;
  - F6's caption names all three versions;
  - figure footers drop JSON keys.
