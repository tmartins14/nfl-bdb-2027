---
title: Scout and design statistician roles
status: done
started: 2026-11-18
completed: 2026-11-18
repo: nfl-bdb-2027
area: .claude/agents, docs
related_prs: []
related_docs: [docs/WORKFLOW.md, docs/task-history/2026-11-12-viability-map.md, docs/angles.md]
tags: [crew, agents, workflow]
---

# Scout and design statistician roles

## Summary

Adds two crew roles and a hiring rule after a review of Phase C. Ten pre-registered tests found nothing, and all of them had the same shape: a player-level partial r of one Combine feature beyond draft pick plus NGS. At 50–110 players that shape needs a true r of about 0.43–0.6, against 0.15–0.30 in the literature. The crew had no role that owned football framing, and no role whose job was to redesign a study to fit the sample. The **scout** (Opus, read-only) and the **design-statistician** (Opus, outcome-blind) fill those two gaps. WORKFLOW gains a "Hiring a new role" rule, so future gaps reach Tyler as a `needs-ceo` proposal instead of another lap of the same design.

## Context

- Phase B already expected mostly nulls (`docs/angles.md`, power section).
- The viability map (`results/viability-map.json`) found one marginal strip: Combine forty top speed against in-game speed. It has never been joined to game data.
- The ideator's and critic's instructions hard-code the draft-pick-plus-NGS frame. The critic may not propose angles. So no role was able to question the frame.
- Phase A found that past winners built a play-level probability, a named metric and an animation, and few showed outcome validation.

## What was done

### 2026-11-18 — Roles and hiring rule
- `.claude/agents/scout.md`: frames each question as a club decision (who, when, what changes), checks outcome validity, writes film selection rules, gives the football read. No code, no numbers of its own.
- `.claude/agents/design-statistician.md`: estimand, unit of analysis and model; effective n; outcome-blind power simulations before any lock. Never joins a Combine feature to a game outcome.
- `docs/WORKFLOW.md`: two crew rows and the "Hiring a new role" section.

## Key decisions

- **Two roles, not a restart.** WORKFLOW already runs as an orchestrator with subagents. The missing piece was the hiring step, so a restart would rebuild what exists.
- **No third role.** Writing, visuals, mechanical work and research are covered. If a play-level pipeline strains the analyst, raise its effort or turn cap rather than add a data-engineering role.
- **The design statistician runs code but stays outcome-blind,** so redesigning a study can't become a search over seen outcomes.

## Outcome

Proposed in a `needs-ceo` PR. Open follow-ups: add `scout` and `design-statistician` to the role list in `docs/BOARD.md`. Reword the ideator's and critic's frame rules once the reframe settles the new question.

## Where to look for more

- `docs/WORKFLOW.md`, crew table and "Hiring a new role"
- `docs/task-history/2026-11-12-viability-map.md`
- `docs/research/2026-11-phase-a.md`, winners' patterns
