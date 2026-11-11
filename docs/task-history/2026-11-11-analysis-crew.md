---
title: Analysis crew subagents
status: done
started: 2026-11-11
completed: 2026-11-11
repo: nfl-bdb-2027
area: .claude/agents
related_prs: []
related_docs: [CLAUDE.md]
tags: [agents, workflow, models]
---

# Analysis crew subagents

## Summary

Added five subagents for laptop analysis sessions, following the Project's workflow doc: `ideator` (Fable), `critic` (Opus), `analyst` and `viz` (Sonnet), and `clerk` (Haiku). The main session runs on Opus as the orchestrator. Each agent preloads only its K-Dense skills, which are installed on Tyler's laptop and recorded in hq (`decisions/2026-11-11-kdense-skills.md`). Cloud sessions don't have those skills, so these agents are meant for the laptop.

## Design
- The `ideator` and `critic` are read-only. The `critic` is separate from the `analyst`, so the work isn't grading itself.
- Every agent carries the same baseline rule: draft pick plus the NGS athleticism score.
- The `clerk` is limited to mechanical work.
