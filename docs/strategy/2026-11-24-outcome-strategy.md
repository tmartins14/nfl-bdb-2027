# Strategy: finding the football outcome, and rethinking the hero

Draft, 2026-11-24. This is for Tyler to decide on; nothing below has run.

## Why this

Two things are open:
- **The entry has no football outcome yet.** It shows that Combine clip speed carries to Sunday speed (r 0.42), but not that it changes what happens on a play. Every finalist from 2024 to 2026 scored a football result, and the judge caps our Football score at about 7.5 without one.
- **The hero is hard to read.** Figure 1's second and third beats (the Sunday dot frame and the ghost) take effort to follow before the GIF loops.

## 1. What we have tested so far

| Link | Sample | Result | Why it's limited |
|---|---|---|---|
| Combine top speed → Sunday peak speed | 79 players, all verticals | r 0.42 (0.24 to 0.57) | It's speed, not an outcome |
| Combine top speed → separation at the throw | late deep throws, 59 players | r 0.05 (−0.15 to 0.25) | Late throws only; few players |
| Game speed → completion, within player | 1,154 targeted verticals | −2.7 pp per yd/s (−5.6 to +0.3) | Faster reps were also deeper throws; tests game speed, not Combine |
| Yards per vertical route | 79 players | Not testable (repeats at 0.27) | Too noisy between players |
| Target rate; catch rate and air yards on late throws | — | Failed the reliability gate, or too few players | Usage, or too thin |

**The lesson:**
- **Combine questions are between players.** They can only ask whether faster-clip receivers do X. That caps n at about 79 players (or 94 on the board), so the outcome must repeat reliably within a player to be testable.
- **Within-player tests have far more reps**, but they test game speed, not Combine speed.
- Both kinds can be useful, but they answer different questions.

## 2. Candidate outcomes

Every field below is in `player_play`. Counts are across all players; no Combine number is joined.

| # | Outcome | What it measures | Football reading | Expected issues |
|---|---|---|---|---|
| A | **Cushion**: the defender's pre-snap distance (`cushion`, about 104k rows) | How the defense respects him before the snap | "Corners play off fast receivers." The defense decides it, not the QB. All routes, a large sample. | Scheme and coverage drive it; control for man/zone and alignment |
| B | **Depth of targets**: aDOT and the share of targets 20+ air yards (`pass_length`) | How deep the QB throws to him | Tyler's "QBs throw farther to faster players" | Usage, not performance; route mix drives it |
| C | **Under-throw proxy**: at arrival, did he decelerate or turn back? (receiver tracking; there is no ball tracking) | Whether the ball made him wait | "The QB under-throws the fast guy" | A proxy only; needs validating on film first |
| D | **Separation on all throws** (`separation_at_pass_forward`, about 47k rows) | Open at the throw | The coordinator's question | It was null on late throws; all throws adds n but mixes early throws |
| E | **EPA, yards per target, YAC over expected** (`expected_points_added`, `expected_yards_after_catch`) | Value | The judges' language | Very noisy per player; likely fails reliability |
| F | **Career**: games started, offensive snaps (`player_career_successes`) | Did the team keep playing him | A GM's outcome | Draft slot drives it; it must beat pick + NGS |

## 3. Samples to consider

- **All routes** (A, B): the largest sample, and best for between-player reliability.
- **All targeted throws** (B, C, D, E): about 9,800 targets overall. We would use our players' share.
- **Subsets where speed should matter most:**
  - man coverage against zone;
  - outside alignment;
  - throws after his top-speed time against before.

  A subset is a *prediction*, written down before running (e.g. "the cushion effect is larger against man"). It is not a search.

## 4. Guardrails

Tyler's "see what correlations we can find" is useful, but done loosely it finds noise: about 6 outcomes × 4 samples is 24 tries at 79 players. So:
1. **Measure first, outcome-blind.** For each candidate, compute game-only reliability (odd vs even weeks), the n of players, and base rates. No Combine join. Drop anything that can't repeat (gate ≥ 0.3, as before).
2. **Scout ranks the survivors** by football meaning (performance vs usage) and by the decision each serves.
3. **Tyler picks 1–2 primaries plus a short list of secondaries.** Each gets a rule and a power simulation before it runs. The families stay disclosed (BH, test 15 onward).
4. **For the Combine link:** between players, with the official forty in the model, so it means "beyond the stopwatch". Within-player versions can follow as the mechanism.
5. **An exploratory screen**, if wanted, is labelled as such. Anything it finds is confirmed on held-out data before the writeup leans on it. Options: 2023–24 classes to discover, the 2025 class to confirm, or odd and even weeks.

## 5. Proposed order

1. Outcome inventory and reliability, outcome-blind (design-statistician). About one session.
2. Scout read of the survivors.
3. Tyler picks; rules and power simulations; approval.
4. Run once; critic read.
5. Rethink the hero around whatever the outcome shows.

## 6. Hero rethink (decide after step 4)

**The problem:** three beats with three different units (the clip race, Sunday averages, a ghost in yards) in one looping GIF.

**Options:**
- **(a) Hero = the Combine race only.** Short, with one message. The Sunday gap and the ghost become a small static figure in §3.
- **(b) A static two-panel hero:** Combine top speeds on the left, Sunday peaks on the right, with the same two players. It needs no animation to read, and the GIF moves to the notebook.
- **(c) Keep the GIF, but slow it:** hold each beat about 4 s, with one headline sentence per beat, and pause on the final frame.

If step 4 finds an outcome (for example, corners give him more cushion), the hero should end on that, not on the ghost.

## Leading candidates, before any data

- **Cushion (A):** a defense-decided outcome, with a large sample and a clean football story.
- **Depth of targets (B):** Tyler's hypothesis.
- **The under-throw proxy (C):** worth an outcome-blind feasibility check.
- **EPA (E):** likely too noisy between players, but cheap to check in step 1.
