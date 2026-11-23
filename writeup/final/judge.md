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

# Final judge's read, after the presentation-themes round (2026-11-20)

Ideator on Opus, reading the draft with Q-E3, the named anchor (Rome Odunze), the leaderboard and the Combine prologue.

| Criterion | Previous | Now |
|---|---|---|
| Football | 6.5 | 6.5 |
| Data Science | 7.0 | 7.0 |
| Writeup | 7.5 | 7.5 |
| Visualization | 7.5 | 7.75 |

**Weighted: 7.10.** Likely placement is top 10–25.

**Finalist themes:**
- **Landed:** named metric, named leaderboard with a gut check, the validation chart, the coaching use, takeaway captions, a one-paragraph limits section.
- **Partly landed:**
  - the anchor (he isn't in F2, §1 or §2);
  - animations (one GIF, against the finalists' 2–3).

**Applied after this read:**
- the leaderboard range: a player-resampled 0.64–0.87 is added;
- Tyler's call: the top and bottom 10 are shown as unranked ends with rank ranges;
- the finish-band numbers (34% against 5%) are in the limits;
- F4's title, label and tag are fixed;
- Holker is named in the gut check;
- the Figure 1 caption no longer says he "worked back to the ball";
- "per rookie" is now "per player";
- the "Speed Carry" name collision is fixed;
- the tables are renumbered;
- the prologue says "clip time".

**Judge's top remaining gains** (not done; each needs a rule written first):
1. **A rule-picked "same forty, different clip" pair as the Day-2 visual** (about Football +0.4, Viz +0.2). It could replace F2 or F6 and would add a second animation slot.
2. **Make the scouting finding the spine:** retitle around reading the clip, not the stopwatch, and move F4 ahead of the runway section (about Writeup +0.3).

# Judge's read of the final draft (2026-11-21)

Ideator on Opus, after the same-forty pair (Figure 5), the Table 1 trim to the top and bottom 5, and the critic's fixes.

| Criterion | Previous | Now |
|---|---|---|
| Football | 6.5 | 6.75 |
| Data Science | 7.0 | 7.0 |
| Writeup | 7.5 | 7.25 (before the fixes below) |
| Visualization | 7.75 | 7.75 |

**Weighted: 7.13.** Likely placement is top 10–25.

**Fixed after this read:**
- the Fig 5 caption and technical §5b said Thrash is in Table 1's bottom end; they now say "bottom 10 (notebook)";
- "beat even their fast forties" now reads "beat what their fast Combine speed predicts";
- the reliability sentence now says the range doesn't clear the 0.7 bar;
- the technical figure map's F5/F6 labels are fixed;
- §2 now says the outcome includes the quick-clock reps the card skips;
- the Fig 5 caption is shorter.

**Not done** (each needs a rule written first, or more figure work):
1. **The carry test on the 1,721 reps where the runway was there,** to reconcile §1 and §2. Post-lock and exploratory, about +0.25 on DS and Football.
2. **Re-sync the Fig 5 race** on matched starts or on distance, and annotate the top-speed gap. About +0.3 on Viz.

# Judge's read after the revision round (2026-11-21)

Ideator acting as the judging panel, run on Opus (Fable needed usage credits). It read `writeup/final/writeup.md` with all six embedded figures (F1 and F5 as final frames), and skimmed the coaching copy and technical packet. Branch `claude/rev-g-table-reframe`, after the critic's and scout's final-read fixes.

| Criterion | Previous (7.13 read) | Now | Why |
|---|---|---|---|
| Football (30%) | 6.75 | 7.0 | The Day-2 spine ("tracked top speed adds to the stopwatch; pick and NGS don't") is now the claim. Test 13 came back null, so the outcome is still speed, not winning. |
| Data Science (30%) | 7.0 | 7.25 | Test 13's rule was written first, its null is reported, and the 13-test adjustment is clean. In Fig 5, Thrash's clip runs 5.03 s against his official 4.46. The pacer's Combine part changes only 9% of calls. |
| Writeup (20%) | 7.25 | 7.5 | Tighter, with the finding up front and the honesty in one paragraph. §5 still spends about a quarter of the words on a tool the text says is unvalidated. |
| Visualization (20%) | 7.75 | 7.75 | F2, F3 and F4 are clean, and F5 is a strong idea. But the hero is still the pacer, which doesn't match the title. F1's footnote collides with the legend. F7 is busy and doesn't name Odunze. |

**Weighted:** 0.3 × 7.0 + 0.3 × 7.25 + 0.2 × 7.5 + 0.2 × 7.75 = 2.10 + 2.175 + 1.50 + 1.55 = **7.33**.
- Likely placement is about top 10–20, and a finalist slot is unlikely.
- This panel scores lower than the outside reviewer did, so compare the change (+0.2), not the level.

## The outside review's weaknesses
1. **Built around its weakest finding:** partly. The title, §2 and F4 lead with the carry, but Figure 1, §5, Table 2, F7 and the whole coaching packet are still the pacer.
2. **No football consequence:** not fixed. It was tested honestly (r 0.05, −0.15 to 0.25) but came back null, so the claim still ends at "faster".
3. **Flat anchor:** partly. The McMillan–Thrash pair works. Odunze's log in F7 is still mostly grey and has no story.
4. **Too many coined terms:** fixed. Only Speed Carry and the pacer remain.
5. **Defensive tone:** partly. §6 is compressed, but nearly every caption still ends in a disclaimer ("not evidence", "never a verdict", "argued, not measured").
6. **Hard-to-read figures:** partly. F2, F3 and F4 are fixed. F1 is dense: the pacer line jumps at 10 yd and at the throw. F7 needs a key to read.
7. **Leaderboard partly measures role:** partly. "Speed as he's used" names the problem but doesn't remove it, so a scout still can't act on Table 1.
8. **No headroom** (added by the orchestrator; the judge's brief listed seven): fixed. 1,819 words (from 1,964) and 8 figures plus tables (from 9).

## Top remaining changes, by expected gain
1. **Re-spine the visuals (about +0.15 weighted; no new rule).**
   - Make F5, the same-forty race, the hero. Move the Ferguson pacer clip into §5.
   - Put Odunze's name in F7's title.
   - Separately, a judge will catch Thrash's 5.03 s clip. Either show top speed across all of his attempts in the race, or pick the clip nearest the official time. Picking a different clip needs a rule written first.
2. **A second football link, from game speed to the result (about +0.1 to +0.2; rule first, post-lock).**
   - On late throws, test within players whether reps at or above pace at the throw go with completion or EPA on targeted verticals.
   - That gives the chain Combine → peak → outcome without needing defenders.
   - Write the power gate first and report the result even if it's null.
3. **Cut §5 to one paragraph plus F7, and spend the freed ~300 words on the carry (about +0.1; partly rule first).**
   - Add the reconciliation test on the 1,721 late-throw reps (rule first).
   - Add a plain draft-day conversion: what 0.2 yd/s of Combine top speed means for Sunday peaks, in position-group units (Fig 5's own units).

**Honest ceiling:** even with all three changes, I'd put this at about 7.6–7.8. "Faster Combine receivers run faster on Sunday" is a modest insight. Finalists usually show a mechanism that changes a decision. 8.5+ needs change 2 to come back positive, and that isn't in our control.

**Orchestrator's notes on the read:**
- The critic and the scout both read this final version and signed off once their fixes were applied (task records `docs/task-history/2026-11-21-rev-*.md`).
- Change 2 is a within-player design. Item A's critic warned that within-player designs on these reps mostly detect confounding, such as coverage and the throw going to the open man. Any rule for it should answer that first.

## Judge read — round 3 final (2026-11-23, Opus; Fable needed paid credits)

The ideator acted as the judging panel, on Opus. It read `writeup/final/writeup.md` (1,820 words, 6 figures and 1 table) and all six PNGs; F1 and F7 were read as their final frames. Fable was not used because it needed paid usage credits.

| Criterion | Previous (7.33 read) | Now | Why |
|---|---|---|---|
| Football (30%) | 7.0 | 7.25 | The quarter-yard answers "what does a GM do at r 0.42?": use it as a tiebreaker between same forties, and it is sized honestly. The outcome is still speed, not winning (separation is null). "Rounds 2 and 3" is asserted, not tested. |
| Data Science (30%) | 7.25 | 7.25 | The yards rule was written first and its amendment is disclosed. But its interval covers slope uncertainty only, and "0.4 yards, of which 0.25 carries" is hard to parse. Test 12 is never named. |
| Writeup (20%) | 7.5 | 7.75 | One spine now: the pacer is down to a paragraph and a figure. §3's last paragraph is the densest in the piece, and its "In Yards" heading is buried mid-paragraph. |
| Visualization (20%) | 7.75 | 8.0 | The hero now matches the title. It is picked by rule and drawn by distance, and the Thrash clip problem is gone. But the Sunday gap is a line of text, not drawn. F1 shows two Combine gaps (0.20 in the title, 0.25 in the zoom), and the full-range panel makes the gap almost invisible. F7 is low-resolution, and the pacer still jumps at 10 yd and at the throw. |

**Weighted:** 0.3 × 7.25 + 0.3 × 7.25 + 0.2 × 7.75 + 0.2 × 8.0 = 2.175 + 2.175 + 1.55 + 1.60 = **7.50** (+0.17).

**Likely placement:** top 10–20. A finalist slot is still unlikely. 7.50 sits just under the 7.6–7.8 ceiling the last read set; the missing piece is the second football link.

**Against Ghostbusters.**
- **Where it matches or beats the 2026 winner:**
  - rigour: a locked test, every null disclosed, and a pick-plus-NGS baseline (our research found no outcome validation for Ghostbusters);
  - a named metric;
  - a Monday use;
  - an animated hero.
- **Where it falls short, which is where finalists are separated:** Ghostbusters scored a football result against a counterfactual defender, a new method, drawn on the field. This entry's outcome is speed, its method is a correlation, its edge is a quarter-yard, and its hero is a line chart. It is honest but modest.

**Top remaining changes, by expected gain** (neither needs a new rule):
1. **Draw the Sunday end of the hero** (about Viz +0.25 and Football +0.1; +0.08 weighted). End the GIF on both players' vertical peaks, marking the observed 0.45 against the 0.13 the slope expects. Or draw the quarter-yard at the catch point. Keep one Combine gap number.
2. **Rewrite §3's yards paragraph** (about Writeup +0.25 and DS +0.1; +0.08 weighted). Lead with one number (about 0.25 yd, range 0.08 to 0.43, and 1.0 for the widest pair). Drop the 0.4 intermediate, give the yards their own heading, and name or drop test 12.

**Orchestrator's notes on the read:**
- The critic and the scout both read the combined round-3 version (master plus PRs 37–39). Their fixes are on `claude/r3-final-reads`:
  - Figure 1 now says the slope expects 0.13 of the 0.45;
  - §3's yards are added to the post-lock list, with the amendment disclosed;
  - the notebook gains the superseded 0.17 and moves the Wednesday table to "notebook only".
- **Not applied:** the scout's suggested line "Clubs already see that number", because nothing in `results/` backs it. That is Tyler's call.

## Judge read — round 4 Part A (2026-11-23, Opus; Fable needed paid credits)

The ideator acted as the judging panel, on Opus. It read `writeup/final/writeup.md` (1,648 words, 6 figures and 1 table) and all six PNGs; F1 and F7 were read as their final frames.

| Criterion | Previous (7.50 read) | Now | Why |
|---|---|---|---|
| Football (30%) | 7.25 | 7.25 | Nothing new on the football side. The tiebreaker use reads more clearly, but the outcome is still speed, and separation is still null. |
| Data Science (30%) | 7.25 | 7.25 | The yards now lead with one number, test 12 is gone and "from the slope alone" is stated. The interval still covers the slope only. §2 says "the question is whether the Combine sees it where it does", but §3 tests all verticals, not the 1,721 late-throw reps. |
| Writeup (20%) | 7.75 | 8.0 | The process wording is down to one sentence, the yards have their own heading and there are 350 words of headroom. The "That is the share… times the median 2.6 s" sentence is still dense. |
| Visualization (20%) | 8.0 | 8.25 | The hero now ends on Sunday, with one Combine gap (0.20) in the title. But the 0.13 the slope expects sits in the caption, not the frame. The final frame is a dot-and-whisker with empty space below it. In F7, the pacer still steps at 10 yd and about 23 yd. Footers still name JSON files. |

**Weighted:** 0.3 × 7.25 + 0.3 × 7.25 + 0.2 × 8.0 + 0.2 × 8.25 = 2.175 + 2.175 + 1.60 + 1.65 = **7.60** (+0.10).

**Likely placement:** top 10–20, at the bottom of the 7.6–7.8 ceiling. A finalist slot is still unlikely.

**Against Ghostbusters.**
- **Closed, on presentation:** one spine, a hero picked by a rule that now ends on Sunday, and stronger rigour (a locked test, every null disclosed, a baseline of draft pick plus NGS).
- **Not closed, on substance:** Ghostbusters scored a football result against a counterfactual defender, using a new method drawn on the field. This entry is still a correlation with a speed outcome and a quarter-yard edge.

**Top remaining changes** (neither needs new data):
1. **Close the §2→§3 gap** (about DS +0.1 and Writeup +0.1; +0.05 weighted). Either report the carry on the 1,721 late-throw reps, which needs a rule written first and is post-lock and exploratory, or reword §2's last sentence so it doesn't promise that test.
2. **Finish the hero and F7** (about Viz +0.25; +0.05 weighted). Draw the slope's 0.13 on F1's final frame, for example as an "expected" tick beside the 0.45 arrow, and trim the empty space. Smooth or label the pacer's steps in F7. Drop the JSON filenames from all footers.

**Orchestrator's note:** change 1 is applied by rewording, not by a new test. §2 now ends "which caps what any speed measure can be worth; §3 sizes the edge where the ball waits." Change 2 is left for Tyler.

## Judge read — round 4 Part B, reframe (2026-11-23, Opus; Fable needed paid credits)

The ideator acted as the judging panel, on Opus. It read `writeup/final/writeup.md` (1,716 words) and all six PNGs, reading F1 and F7 as their final frames.

| Criterion | Previous (7.60, Part A) | Now | Why |
|---|---|---|---|
| Football (30%) | 7.25 | 7.25 | "Size what top speed can win" is a real football framing. But a club analyst will see the 72% as close to expected, since most throws come out before any receiver reaches full speed. "Deep balls" also overstates it: the count is throws to anyone, at release. A GM's action is still a tiebreaker. |
| Data Science (30%) | 7.25 | 7.0 | The new headline is a count that rests on one assumption (his forty plus 0.3 s), with no sensitivity check and no interval. It has two numerators (7,803 vs 7,815). It also exposes a gap: on most reps the outcome window ends before top speed is possible, yet §3 still tests all verticals, not the 1,721. |
| Writeup (20%) | 8.0 | 7.75 | The hook and the two-question setup are better. But the abstract's yards sentence doesn't parse ("where the ball waits the edge…"), and the title leads with a cap on the entry's own finding. |
| Visualization (20%) | 8.25 | 8.0 | The hero no longer matches the title: the title's finding is F2, a static chart. F2 says "skipped", which only makes sense after §6. Part A's items are still open: no 0.13 "expected" mark on F1, empty space in F1, the pacer steps in F7, and JSON footers. |

**Weighted:** 0.3 × 7.25 + 0.3 × 7.0 + 0.2 × 7.75 + 0.2 × 8.0 = 2.175 + 2.10 + 1.55 + 1.60 = **7.43** (−0.17).

**Likely placement:** top 10–20. A finalist slot is unlikely.

**Against Ghostbusters.**
- **Rigour:** unchanged and still ahead, with a locked test, a pick-plus-NGS baseline and every null disclosed.
- **Substance:** the gap is the same. Ghostbusters scored a football result against a counterfactual defender, drawn on the field. This entry's headline is now a timing count, and its link is still a correlation with speed.

**Did the reframe beat Part A's spine?** No, not as written. The 72% works best as §1's framing, not as the title. Leading with it caps the result before the reader sees it, and it pulls the title away from the hero.

**Top remaining changes:**
1. **Restore Part A's title and keep the 72% as the setup in §1** (about +0.15 weighted, no new rule). Say "vertical routes", not "deep balls". Use one numerator. Fix the abstract's yards sentence.
2. **Run the carry on the 1,721 late-throw reps, plus a check on how the 72% moves with the 0.3 s reaction time** (about DS +0.25 and Football +0.1; +0.1 weighted). Write the rule first; this is post-lock and exploratory. With this headline, this is the test a judge will ask for first.
