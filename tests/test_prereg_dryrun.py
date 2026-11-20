"""Tests for the shuffled-outcome dry-run helpers (notebooks/prereg_dryrun.py). Synthetic data only."""

import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
import film_queue as fq
import h2h_stage2 as h2h
import prereg_dryrun as dry
import prereg_lock
import speed_carry_stage2 as sc


@pytest.mark.parametrize("n", [2, 3, 5, 79, 2136])
@pytest.mark.parametrize("seed", [0, 1, dry.DRYRUN_SEED])
def test_derangement_has_no_fixed_points(n, seed):
    p = dry.derangement(n, np.random.default_rng(seed))
    assert sorted(p.tolist()) == list(range(n))
    assert not np.any(p == np.arange(n))


def test_derangeWithin_deranges_each_group_and_reports_singletons():
    groups = np.array(["a"] * 5 + ["b"] * 2 + ["c"])
    idx, rep = dry.derangeWithin(groups, np.random.default_rng(dry.DRYRUN_SEED))
    assert rep["units_in_singleton_groups"] == 1 and rep["fixed_points"] == 1
    assert np.all(groups[idx] == groups)  # rows only move inside their group
    assert not np.any(idx[:7] == np.arange(7))


def test_scrambleOutcomes_moves_every_row_within_position():
    ids = list(range(1, 21))
    positions = {i: ("WR" if i <= 12 else "TE") for i in ids}
    out = pl.DataFrame({"nfl_id": ids, "ybar": [float(i) for i in ids], "n": [i + 10 for i in ids]})
    s, rep = dry.scrambleOutcomes(out, positions, dry.dryRng(), "t")
    assert rep["fixed_points"] == 0 and s["nfl_id"].to_list() == ids
    assert not np.any(s["ybar"].to_numpy() == out["ybar"].to_numpy())
    assert np.all(s["n"].to_numpy() == s["ybar"].to_numpy() + 10 - 0)  # whole row travels together
    assert sorted(s["ybar"].to_list()[:12]) == sorted(out["ybar"].to_list()[:12])  # stays inside position


def test_scrambleReps_gives_every_player_another_same_position_player():
    pids = [i for i in range(1, 11) for _ in range(3)]
    positions = {i: ("WR" if i % 2 else "TE") for i in range(1, 11)}
    owner, rep = dry.scrambleReps(pids, positions, dry.dryRng(2), "t")
    assert rep["fixed_points"] == 0
    assert all(owner[i] != i and positions[owner[i]] == positions[i] for i in owner)
    assert sorted(owner.values()) == sorted(owner)


def test_dryWrite_refuses_stage2_and_unknown_names(monkeypatch):
    monkeypatch.setattr(dry, "writeResults", lambda name, data: Path(name))
    for name in ("speed-carry", "h2h-stage2", "film-queue", "film-queue-cards", "other-dry-run", "film-queue.json"):
        with pytest.raises(SystemExit, match="refusing"):
            dry.dryWrite(name, {})
    for name in dry.ALLOWED_OUTPUTS:
        assert dry.dryWrite(name, {}) == Path(name)
    assert dry.outName("film-queue-cards", True) == "film-queue-cards-dry-run"


def test_dry_and_stage2_flags_never_mix(monkeypatch):
    monkeypatch.setenv(dry.DRYRUN_ENV, "1")
    monkeypatch.setenv(dry.STAGE2_ENV, "1")
    with pytest.raises(SystemExit, match="unset"):
        dry.isDryRun()
    monkeypatch.delenv(dry.STAGE2_ENV)
    assert dry.isDryRun()


def test_normal_path_still_refuses_without_lock(monkeypatch):
    monkeypatch.delenv(dry.DRYRUN_ENV, raising=False)
    monkeypatch.delenv(prereg_lock.LOCK_ENV, raising=False)
    for call in (sc.stage2, h2h.runStage2, fq.runPostLock):
        with pytest.raises(SystemExit, match="not set"):
            call()
    with pytest.raises(SystemExit, match="not set"):
        h2h.joinOutcome(pl.DataFrame())
