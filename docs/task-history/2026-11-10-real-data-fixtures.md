---
title: Real-data sample fixtures
status: done
started: 2026-11-10
completed: 2026-11-10
repo: nfl-bdb-2027
area: tests/fixtures/sample
related_prs: []
related_docs: [tests/fixtures/sample/README.md]
tags: [data, fixtures, tests]
---

# Real-data sample fixtures

## Summary

Committed a 470 KB cut of the real competition data to `tests/fixtures/sample/`: 10 players (two per position group), their Combine tracking for one forty and one position drill, and 30 game plays with tracking frames. Cloud agents and CI can now build against real columns and edge cases (`NA` values, quoting) without the 2.2 GB download or a Kaggle token. The competition rules allow sharing the data outside Kaggle.

## How
`scripts/make_fixtures.py` (standard library only) reads `data/raw` and writes the sample. Generated on Tyler's laptop in 46 seconds. `tests/test_fixtures.py` checks every file loads, all five position groups are present, and the tracked players and plays are consistent across files.
