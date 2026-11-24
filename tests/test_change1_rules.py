"""Synthetic tests for Rule A (allowance count) and Rule B (verdict logic, p-value, parameterised defaults)."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
import allowance_sensitivity as a
import film_queue as fq
import speed_to_result as s
import writeup_numbers as wn


def test_verdictRowsCoversEachPreWrittenRow():
    assert s.verdictRows(0.01, 0.20) == [s.ROW_FASTER]
    assert s.verdictRows(-0.02, 0.03) == [s.ROW_SMALL]
    assert s.verdictRows(-0.02, 0.20) == [s.ROW_UNSETTLED]
    assert s.verdictRows(0.01, 0.04) == [s.ROW_FASTER, s.ROW_SMALL]  # positive and small both fire


def test_verdictRowsBoundaries():
    assert s.verdictRows(0.0, 0.10) == [s.ROW_UNSETTLED]  # low end must be strictly above 0
    assert s.verdictRows(-0.1, 0.05) == [s.ROW_UNSETTLED]  # high end must be strictly below +5 pp


def test_twoSidedPMatchesKnownT():
    assert s.twoSidedP(0.0, 1.0, 20) == pytest.approx(1.0)
    assert s.twoSidedP(2.0860, 1.0, 21) == pytest.approx(0.05, abs=1e-3)  # t(20) 97.5% quantile is 2.086
    assert s.twoSidedP(1.0, 1.0, 2) == pytest.approx(0.5, abs=1e-6)  # t(1) is Cauchy: P(|T| > 1) = 0.5
    assert s.twoSidedP(12.706, 1.0, 2) == pytest.approx(0.05, abs=1e-3)  # t(1) 97.5% quantile is 12.706


def test_allowanceCountsGrowsWithAllowanceAndSkipsNoThrow():
    t = np.array([2.0, 2.4, 2.9, np.nan, 3.6])
    ttt = np.full(5, 2.0)
    rows = a.allowanceCounts(t, ttt, (0.2, 0.5, 1.0))
    assert [r["count"] for r in rows] == [1, 2, 3]
    assert rows[1]["share_of_throws"] == pytest.approx(2 / 4)
    assert rows[1]["share_of_all_routes"] == pytest.approx(2 / 5)
    assert rows[0]["n_throws"] == 4 and rows[0]["n_routes"] == 5


def test_allowanceCountsExactTieIsNotCountedDespiteFloatNoise():
    ttt = np.array([2.2, 2.2])
    t = np.array([2.2 + 0.4, 2.2 + 0.4 - 0.1])  # 2.6000000000000005 vs 2.5: tie must not count, below must
    assert a.allowanceCounts(t, ttt, (0.4,))[0]["count"] == 1


def test_parameterisedDefaultsLeaveExistingOutputsUnchanged():
    game, ghost = np.array([0.0, 3.0, 6.0, 8.0, 9.0, 9.0, 9.0]), np.array([0.0, 4.0, 8.0, 9.5, 10.0, 10.0])
    ttt = fq.ghostTimeToTop(ghost)
    assert wn.runwayMargins(game, ghost, 0.5) == wn.runwayMargins(game, ghost, 0.5, allowS=fq.STANCE_ALLOW_S)
    assert wn.runwayMargins(game, ghost, 0.5, allowS=0.5)["time_margin_s"] == pytest.approx(0.5 - (ttt + 0.5))
    early = fq.Rep(game_speed=game, ghost_speed=ghost, t_forward=ttt + fq.STANCE_ALLOW_S - 0.05)
    assert fq.excuseReason(early) == fq.excuseReason(early, allowS=fq.STANCE_ALLOW_S) == "ball_out_before_runway"
    assert fq.excuseReason(early, allowS=0.1) != "ball_out_before_runway"


def test_bruteForceSlopeMatchesFwlOnSyntheticClusters():
    import polars as pl
    import power_change1 as pc

    rng = np.random.default_rng(1)
    n = 200
    d = pl.DataFrame({"nfl_id": rng.integers(0, 10, n), "team_season": rng.integers(0, 8, n).astype(str),
                      "peak_prethrow": rng.normal(8, 1, n), "t_forward": rng.normal(3, 0.3, n),
                      "man": rng.integers(0, 2, n).astype(bool), "route": rng.choice(["GO", "POST"], n), "season": 2024, "pos": "WR"})
    d = d.with_columns(completion=(rng.random(n) < 0.5).astype(float))
    D, cl = pc.designs(d)["D2_playerFE_controls_clusterTeamSeason"]
    f = pc.clusterSlope(d["peak_prethrow"].to_numpy(), D, d["completion"].to_numpy()[:, None], cl)
    r = s.crossCheckBruteForce(d)
    assert r["b"] == pytest.approx(float(f["b"][0]), abs=1e-8) and r["se"] == pytest.approx(float(f["se"][0]), rel=1e-6)
