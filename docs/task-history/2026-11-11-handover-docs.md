---
title: Handover and workflow docs in the repo
status: done
started: 2026-11-11
completed: 2026-11-11
repo: nfl-bdb-2027
area: docs
related_prs: []
related_docs: [docs/HANDOVER.md, docs/WORKFLOW.md]
tags: [docs, workflow]
---

# Handover and workflow docs in the repo

## Summary

Copied the handover and workflow docs from the claude.ai Project into `docs/`. Laptop Claude Code sessions can't read Project docs, and they are where the subagents, skills and data are. The kickoff prompt now points at these files and writes Phase A findings to `docs/research/`.

Also added `docs/BOARD.md`: how the orchestrator posts tasks and log lines to the live Crew Board artifact, with a fallback when a session cannot reach it.
