"""Tests for bowl.paths."""

from pathlib import Path

from bowl import paths


def test_env_override_wins(monkeypatch, tmp_path):
    """BDB_DATA_DIR takes priority over every other location."""
    monkeypatch.setenv("BDB_DATA_DIR", str(tmp_path))
    assert paths.rawDataDir() == tmp_path


def test_defaults_to_repo_data_raw(monkeypatch):
    """Without an override or a Kaggle mount, data lives in data/raw."""
    monkeypatch.delenv("BDB_DATA_DIR", raising=False)
    monkeypatch.setattr(paths, "KAGGLE_INPUT", Path("/does/not/exist"))
    assert paths.rawDataDir() == paths.REPO_ROOT / "data" / "raw"
