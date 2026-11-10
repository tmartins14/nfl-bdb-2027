---
title: Add six for the Kaggle CLI
status: done
started: 2026-11-10
completed: 2026-11-10
repo: nfl-bdb-2027
area: pyproject.toml
related_prs: []
related_docs: [scripts/get_data.sh]
tags: [dependencies, data]
---

# Add six for the Kaggle CLI

## Summary

`kaggle` 2.2.5 imports `six` without declaring it, so `scripts/get_data.sh` crashed with `ModuleNotFoundError: No module named 'six'`. Added `six` to the dev group and relocked. `uv run kaggle --version` now prints `Kaggle CLI 2.2.5`.

Also flattened the download: Kaggle CLI 2.x extracted the CSVs into `data/raw/nfl-big-data-bowl-2027/`, while `bowl.paths.rawDataDir()` and the Kaggle notebook mount expect them directly in the data folder. `get_data.sh` now moves them up.
