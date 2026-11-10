---
title: Studio onboarding
status: done
started: 2026-11-10
completed: 2026-11-10
repo: nfl-bdb-2027
area: repo root
related_prs: []
related_docs: [CLAUDE.md, docs/ARCHITECTURE.md]
tags: [onboarding, studio, gates]
---

# Studio onboarding

## Summary

Added the studio's standard files to the new repo: `CLAUDE.md` with project and studio rules, a `uv` Python project with a `src/bowl` package, two gate scripts run by Stop hooks and CI, a gitleaks job, a data download script and the task-history template. Raw data and Kaggle credentials are gitignored.

## What changed
- `CLAUDE.md`, `docs/ARCHITECTURE.md`, `README.md`
- `pyproject.toml`, `uv.lock`, `.python-version`, `src/bowl/paths.py`, `tests/test_paths.py`
- `scripts/check_docs.sh`, `scripts/check_tests.sh`, `scripts/get_data.sh`
- `.claude/settings.json` (Stop hooks), `.github/workflows/ci.yml` (jobs `checks` and `secrets`)

## Not done here
The branch ruleset, `claude.yml`, the `CLAUDE_CODE_OAUTH_TOKEN` secret and the Reviewer routine are Tyler's steps.
