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

## Judge read — against all 2024–26 finalists (2026-11-23, Opus; Fable needed paid credits)

Tyler asked for this read on 2026-11-23. The finalist reference is `docs/research/2026-11-23-finalists-2024-2026.md`. It is web-sourced, and some of it is unconfirmed: the method behind 2024's "Pull the Plug", Wendel's 2025 entry, and most of the 2026 finalists. Semi-finalist and honorable-mention cut-offs are not in it, so the placements below are judgment.

These scores are set against the finalist field, so they run about 0.35 below the in-house reads. Compare A with B by the gap between them.

| Criterion | A | B | Why |
|---|---|---|---|
| Football (30%) | 7.0 | 7.0 | The use is a tiebreaker between same-forty receivers, worth about a quarter-yard. The outcome is speed; separation is null. |
| Data Science (30%) | 7.0 | 6.75 | Both: test locked first, pick-plus-NGS baseline, 13-test adjustment. Both: the method is a correlation. B also headlines the 72%, which rests on one assumption with no sensitivity check. Both use two numerators, 7,803 of all routes and 7,815 of thrown routes. |
| Writeup (20%) | 7.75 | 7.5 | A has one spine. B's title caps its own finding, and its abstract's yards sentence doesn't parse. |
| Visualization (20%) | 7.5 | 7.25 | F3, F4 and F5 are clean. The hero ends as a dot-and-whisker with empty space below it, and the slope's 0.13 is not marked. F7's pacer steps at 10 and 23 yd. Footers name JSON files. In B, the title's finding is the static F2, not the hero. |
| **Weighted** | 0.3×7.0 + 0.3×7.0 + 0.2×7.75 + 0.2×7.5 = 2.10 + 2.10 + 1.55 + 1.50 = **7.25** | 0.3×7.0 + 0.3×6.75 + 0.2×7.5 + 0.2×7.25 = 2.10 + 2.025 + 1.50 + 1.45 = **7.08** | |

| Year | What finalists did | Where we match or beat it | Where we fall short |
|---|---|---|---|
| 2024 (tackling) | Tackle-probability metrics: missed tackle opportunities (checked on film) and momentum-shared tackles. Edge setting tied to outcomes on zone runs. | More formal validation than most: a locked test, a baseline, every null disclosed. Speed Carry gets a named gut check. | Their metrics score a football result (a tackle, run yards). Ours scores speed. The pacer is film-checked on one rep, chosen after seeing results. |
| 2025 (pre-snap) | A transformer predicting coverage, safety entropy, disguise prediction. An interactive whiteboard. | Yurko's criteria were base rates, simpler baselines and uncertainty. We report all three. | Their downstream use changes a call every week. Ours is a draft-day tiebreaker plus a prototype that repeats only 0.62. |
| 2026 (ball in air) | Ghost defenders, CPAA, reachable regions with interception odds. Counterfactuals drawn on the field, often animated. | A harder data unit (79 players, not frames), handled with honest intervals. The hero is picked by a rule. | No counterfactual and no field view of what the speed buys. The edge is stated in text, not drawn. |

The task differs from past years, and a player-level correlation fits 79 players. That is credited under correctness. It still scores low on "innovative".

**Placement estimate:**
- A, 2024: semi-finalist. Its rigour stands out in a field with light validation, but the outcome isn't a football result.
- A, 2025: honorable mention. A deeper field, and finalists' tools act weekly.
- A, 2026: honorable mention. The counterfactual-on-field entries clearly outclass it on method and visuals.
- B, 2024: honorable mention. A headline count with no sensitivity check costs Data Science.
- B, 2025: honorable mention. As A, but weaker framing.
- B, 2026: below. The title's finding is a static histogram in a field of animated counterfactuals.

**Recommendation: A.** Keep the 72% as setup. In both versions, use one numerator or explain the 12 extra reps.

**Three changes most likely to reach finalist range:**
1. **Link speed to a football result** (new analysis; write the rule first; post-lock and exploratory). On the 1,721 late-throw reps:
   - run the carry;
   - test whether ground gained goes with completion or air yards on targeted reps, guarding against coverage confounding;
   - check how the 72% moves with a 0.2–0.5 s reaction time.

   This is the only change that moves Football past about 7.5. It may come back null; report it either way.
2. **A ghost-receiver hero** (new figure computation, no new test). On one rule-picked late-throw rep, run a ghost at Thrash's Combine-implied speed beside McMillan, and mark the ground gap at the catch.
3. **A same-forty, different-clip board** (new computation on Combine data only, no new test). Rank every tracked WR's clip-minus-forty residual, including players too thin on Sunday data to score.

**Expected result:** even with all three, about 7.7–8.0 on this scale, on the semi-finalist/finalist border. Reaching finalist range depends on change 1 coming back positive.

## Judge read — round 5, against 2024–26 finalists (2026-11-24, Opus; Fable needed paid credits)

This uses the same scale as Part A, which runs about 0.35 below the in-house reads. It read the writeup (1,968 words, 6 figures, 2 tables), the seven PNGs, `docs/research/2026-11-23-finalists-2024-2026.md` and the last read.

| Criterion | Previous (Part A, 7.25 on this scale) | Now | Why |
|---|---|---|---|
| Football (30%) | 7.0 | 7.25 | Table 2 is the first thing a scout can use on draft day, and it covers 36 receivers with no Sunday data. The outcome is still speed: separation and completion are both null. |
| Data Science (30%) | 7.0 | 7.25 | The 72% now has a range (69–75%), and the completion check names its own depth confound. But the board ranks 94 residuals with no interval or reliability. The ghost is the slope times 2.9 s drawn as a path, not a model. |
| Writeup (20%) | 7.75 | 7.5 | Finding, size and tool now form one arc. But only 32 words of headroom are left, §4 and Figure 1's caption are the densest text in the piece, and two "week 8 go route, ball elsewhere" reps (plays 2655 and 3539) read as one. |
| Visualization (20%) | 7.5 | 7.75 | The ghost gives the hero a field-view ending, and the zoom is honest about scale. But the full-length panel shows nothing, and the ghost rep wasn't thrown to him. The slope's 0.13 still isn't marked on the Sunday frame. F7 still steps at 10 and 23 yd, and the footers still name JSON files. |

**Weighted:** 0.3×7.25 + 0.3×7.25 + 0.2×7.5 + 0.2×7.75 = 2.175 + 2.175 + 1.50 + 1.55 = **7.40** (+0.15).

**Placement:**
- **2024:** semi-finalist, with an outside chance of finalist. The board and the validation stand out in a field that validated lightly.
- **2025:** honorable mention to semi-finalist. The finalists' tools act every week.
- **2026:** honorable mention. The ghost invites a direct comparison with Ghostbusters, and a one-foot gap on a rep not thrown to him loses it.

**The completion null helps, slightly.** It answers a judge's first question, reports its interval and names the depth confound. It can't lift Football, though. It tests game speed, not Combine speed, and depth confounds it, so a judge may read it as uninformative rather than as a clean null. Keep it to one paragraph.

**Top 2 remaining changes:**
1. **Give the board uncertainty and test its rival explanation** (about DS +0.25, Football +0.1). Add a reliability or a per-player range for the residual. Then recompute it from the official attempt's clip alone: averaging all clips against the best attempt's time could inflate the residuals, and Thrash's 5.03 s clip is the warning. This uses Combine data only, but write the rule first.
2. **Put the ghost on a rep thrown to him, late enough for top speed to matter, and animate the gap opening** (about Viz +0.25, Football +0.1). The new pick needs a rule. Also mark 0.13 on the Sunday frame, and drop the full-length panel and the JSON footers.

## Judge read — round 6, against 2024–26 finalists (2026-11-24, Opus; Fable needed paid credits)

Same scale as Part A and round 5 (about 0.35 below the in-house reads). It read the writeup (1,982 words, 6 figures and 2 tables), the seven PNGs (F1 and F7 as final frames), the finalist reference and the round-5 read.

| Criterion | Previous (7.40) | Now | Why |
|---|---|---|---|
| Football (30%) | 7.25 | 7.25 | The board is now something a scout can trust, and the ghost is on a rep thrown to him. But the outcome is still speed, and separation and completion are still null. This criterion can't pass about 7.5 without a result link. |
| Data Science (30%) | 7.25 | 7.5 | Round 5's main gap is closed: the board has per-player ranges, a reliability of 0.82 (0.70 to 0.90) and a rank correlation of 0.91 on the faster clip alone, and Rice is flagged. Two gaps remain. The check rebuilds from the faster clip, not the official attempt. The ghost is still the slope times the time, now with an interval. |
| Writeup (20%) | 7.5 | 7.5 | §4 is shorter, and the week-16 ghost no longer collides with the week-8 log rep. Headroom is down to 18 words. Figure 1's caption still carries three numbers with intervals. §6 spends about 150 words on a prototype that repeats only 0.62. |
| Visualization (20%) | 7.75 | 8.0 | The Sunday frame now marks the 0.13, and the ghost is a zoom on a targeted rep. The ghost frame is abstract: no field, an unlabelled vertical axis, and the pass result isn't shown. F7 still steps at 10 and 23 yd. Every footer still names JSON files. |

**Weighted:** 0.3×7.25 + 0.3×7.5 + 0.2×7.5 + 0.2×8.0 = 2.175 + 2.25 + 1.50 + 1.60 = **7.53** (+0.13).

**Placement:**
- **2024:** semi-finalist, with an outside finalist chance. The validated board stands out in a field that validated lightly.
- **2025:** semi-finalist at the margin. The finalists' tools act every week; this one acts once a year.
- **2026:** honorable mention. The ghost comparison is now fair, but it is still one foot of ground with no defender, against counterfactual defenders.

**Top 2 remaining changes:**
1. **Link the board to a football result. This needs new analysis:** write the rule and power gate first; it is post-lock and exploratory. Test whether the Combine-only clip-minus-forty residual goes with deep-target share or air yards per vertical, between players. This is the only path past Football 7.5. It may come back null; report it either way.
2. **Polish the figures and cut words. No new analysis:**
   - drop the JSON footers from all six figures;
   - give the ghost frame a field reference, an axis label and the pass result;
   - smooth or label F7's steps;
   - cut §6 to about 80 words so Figure 1's caption can breathe.

   About Viz +0.25 and Writeup +0.1.
