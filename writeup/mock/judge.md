# Judge's read of the mock submission (2026-11-20)

Ideator acting as the judging panel, on Opus. The mock is `writeup/mock/mock.html` (text in `writeup.md`, figures in `figs/`). Figures 1 and 6 are illustrative.

## Scores

| Criterion | Score | Why |
|---|---|---|
| Football (30%) | 6 | The runway finding (71.5%) and the excuse rules are real football insight. But the headline (Combine speed shows up as game speed) is the consensus of the most crowded cluster. The outcome is a movement trait, not production, and the queue's value to coaches is argued, not measured. |
| Data Science (30%) | 6.5 | The rigour is finalist-grade: lock, simulated verdicts, ten nulls disclosed, measurement-error-corrected intervals. But the exploratory queue claims have artifacts, and there's no out-of-time check. |
| Writeup (20%) | 7 | Strong hook, plain voice, honest limits. But it's two products with two references (own ghost vs peers), and the §5 table repeats Fig 4. |
| Visualization (20%) | 6.5 | The Fig 1 overlay concept is strong. Fig 3B is opaque to club staff. There's no animation, and Figs 1 and 6 are mock. |

**Weighted: 6.45/10. Placement: top 20 at best, more likely about 15–40.**

## Strongest
1. **The rigour (§4, §8, Fig 3B):** pre-registration, outcome-blind simulations, all prior tests disclosed.
2. **The runway finding (§3, Fig 2):** 7,803 of 10,908 vertical routes never give the receiver the runway.
3. **The comparison (§5, Fig 4):** tracked top speed against the stopwatch forty, ten split, pick and NGS (0.42 / 0.30 / 0.09 / 0.03 / 0.01).

## Weakest
1. **Queue validity (§3, §6).**
   - 99.6% of surviving reps get a cause flag. A peer-median reference would flag only 118 of them.
   - The 0.80 repeatability is against a fixed curve per player, so any error in that curve, such as the flying start, repeats automatically.
   - The clip-start check gives ρ 0.25 [0.01, 0.47] at n 76. That interval excludes zero, but §6 reports only "below 0.3".
2. **Claims the data contradicts.**
   - "What matters is the first part of his forty" sits beside a ten-split r of 0.09.
   - "Deployment explains 2–5%" uses the core covariate set; the depth set gave 73–98%.
   - "Receivers separate at the finish" is partly a scale artifact of a fixed ±1 yd/s band.
3. **Presentation consistency.**
   - Fig 1's title says "his own curve" but its prompt says "his peers' curve".
   - Fig 3 uses internal labels (R2, ybar).
   - Fig 2 has a clipped label.
   - "Ghost" echoes the 2026 winner *Ghostbusters*.

## Eligibility
**Pass, with slight risk:** "performance" here is speed, not results. Mock figures must not be submitted.

## Margin questions
1. What does a GM do differently at r 0.42?
2. If 99.6% of reps are flagged, what is the queue filtering?
3. How repeatable is the peer-relative meter, rather than the ghost-based cause?
4. Why "not fired" when the ρ interval excludes zero?
5. Is a finish that's behind with the ball in the air the receiver, or an underthrow?
6. Which covariates give the 2–5% deployment share?
7. Is the 0.42 vs 0.30 gap itself resolved?
8. Why pool the TEs, and why no out-of-time check?

## Highest-leverage changes, ranked
1. **Rebase the queue on peers or a corrected ghost,** and report the repeatability of the peer-relative meter. Post-lock exploratory. About DS +1, Football +0.3. If it doesn't hold, cut "describes the player".
2. **Make Fig 1 real and animated** (a GIF), use one consistent reference throughout, and replace Fig 6 with real data. Presentation only. About Viz +1 to +1.5.
3. **Fix the three overreaches** (the first-part-of-the-forty line, deployment 2–5% against depth, the phase-band scale artifact). Mostly a rewrite. About DS +0.5, Football +0.3.
4. **Tell one story:** lead with the runway finding and the carry test, and present the queue as a prototype. Drop the §5 table and give Fig 3B plain labels. Presentation only. About Writeup +0.5 to +1.
5. **Add outside evidence:** an out-of-time check, or a football person reviewing about 20 flagged reps with agreement recorded. About Football +0.5, DS +0.3.

## Orchestrator notes
- **There is no 2026 game data.** Game tracking covers 2023–25 only. "Out-of-time" can only mean leave-one-season-out, and that would be post-lock exploratory, not confirmatory.
- **The weak words are mine.** "Separate at the finish", "first part of his forty" and the clip-start wording were my wording in `writeup.md`. The judge is right on all three.
