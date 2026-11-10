"""Where the competition data and results live, for every environment."""

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
KAGGLE_INPUT = Path("/kaggle/input/nfl-big-data-bowl-2027")


def rawDataDir() -> Path:
    """Return the folder holding the raw competition CSVs.

    Order: the BDB_DATA_DIR environment variable, then the Kaggle notebook
    mount, then data/raw in this repo.
    """
    override = os.environ.get("BDB_DATA_DIR")
    if override:
        return Path(override)
    if KAGGLE_INPUT.exists():
        return KAGGLE_INPUT
    return REPO_ROOT / "data" / "raw"


def resultsDir() -> Path:
    """Return the folder for small, committed analysis outputs (summaries, figures)."""
    path = REPO_ROOT / "results"
    path.mkdir(exist_ok=True)
    return path
