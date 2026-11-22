"""Tests for the pure helpers in notebooks/hero_routes.py (synthetic, no data)."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
import hero_routes as hr


def mk(route: str = "GO", yards: float | None = 40.0, season: int = 2024, week: int = 5, game: int = 10, play: int = 10, peak: float = 9.0,
       target: bool = True, result: str = "C", arrival: bool = True) -> hr.Cand:
    return hr.Cand(route, target, result, arrival, yards, season, week, game, play, peak)


def test_pickHighestYardsThenTieBreaks() -> None:
    base = mk()
    rows = [mk(yards=60), mk(yards=40, season=2023), mk(yards=40, week=4), mk(yards=40, game=9), mk(yards=40, play=9), base]
    keys = sorted(rows, key=hr.orderKey)
    assert [(c.rec_yards, c.season, c.week, c.game_id, c.play_id) for c in keys] == [(60, 2024, 5, 10, 10), (40, 2023, 5, 10, 10), (40, 2024, 4, 10, 10),
                                                                                  (40, 2024, 5, 9, 10), (40, 2024, 5, 10, 9), (40, 2024, 5, 10, 10)]
    pick, tier = hr.selectRoute(rows)
    assert pick is rows[0] and tier == "go_completed"


def test_incompleteAndNoArrivalDoNotQualify() -> None:
    rows = [mk(yards=80, result="I"), mk(yards=70, target=False), mk(yards=60, arrival=False), mk(yards=20)]
    pick, tier = hr.selectRoute(rows)
    assert pick is rows[3] and tier == "go_completed"


def test_fallbackOneVerticalWhenNoCompletedGo() -> None:
    rows = [mk(route="GO", result="I"), mk(route="POST", yards=30), mk(route="CORNER", yards=45), mk(route="SLANT", yards=99)]
    pick, tier = hr.selectRoute(rows)
    assert pick is rows[2] and tier == "vertical_completed"


def test_fallbackTwoClosestToMedianPeak() -> None:
    rows = [mk(route="GO", result="I", peak=10.0, play=1), mk(route="GO", result="I", peak=9.0, play=2, target=False),
            mk(route="POST", result="I", peak=8.0, play=3), mk(route="GO", result="I", peak=8.0, play=4, arrival=False)]
    pick, tier = hr.selectRoute(rows)  # vertical peaks 10, 9, 8, 8 -> median 8.5; the two GO reps with arrival are 10 and 9 -> 9 is closer
    assert pick is rows[1] and tier == "go_closest_to_median_peak"
    assert hr.selectRoute([mk(route="POST", result="I")])[0] is None


def test_binnedMeanSpeedCountsEachRepOnce() -> None:
    a = (np.array([0.0, 0.4, 0.9, 1.2, 1.8]), np.array([0.0, 2.0, 4.0, 6.0, 8.0]))
    b = (np.array([0.0, 0.5, 1.1]), np.array([2.0, 2.0, 10.0]))
    out = hr.binnedMeanSpeed([a, b])
    assert out["n_reps"].tolist() == [2, 2]
    assert np.allclose(out["mean_speed_ydps"], [(2.0 + 2.0) / 2, (7.0 + 10.0) / 2])
    assert out["yards_centre"] == [0.5, 1.5]


def test_gameBootBandResamplesGames() -> None:
    mat = np.array([[1.0, 2.0], [3.0, np.nan], [5.0, 6.0], [7.0, 8.0]])
    out = hr.gameBootBand(mat, np.array([1, 1, 2, 3]), seed=1, nBoot=200)
    assert out["n_reps"].tolist() == [4, 3] and np.allclose(out["mean"], [4.0, 16 / 3])
    assert (out["lo"] <= out["mean"] + 1e-9).all() and (out["hi"] >= out["mean"] - 1e-9).all()
    same = hr.gameBootBand(mat, np.array([1, 1, 2, 3]), seed=1, nBoot=200)
    assert np.allclose(same["lo"], out["lo"])


def test_repMatrixMatchesBinnedMean() -> None:
    a = (np.array([0.0, 0.4, 0.9, 1.2, 1.8]), np.array([0.0, 2.0, 4.0, 6.0, 8.0]))
    m = hr.repMatrix([a], 3)
    assert np.allclose(m[0, :2], [2.0, 7.0]) and np.isnan(m[0, 2])


def test_peakDotsMeansAndWrLine() -> None:
    import polars as pl

    zr = pl.DataFrame({"nfl_id": [1, 1, 1, 2, 2, 3], "game_id": [10, 10, 11, 20, 21, 30], "combine_position": ["WR"] * 5 + ["TE"],
                       "vmax_route": [8.0, 9.0, 7.0, 6.0, 8.0, 5.0], "z": [0.0] * 6})
    pair = {"faster_clip": {"nfl_id": 1, "name": "A"}, "slower_clip": {"nfl_id": 2, "name": "B"}}
    out = hr.peakDots(zr, pair)
    assert out["players"]["faster_clip"]["n_routes"] == 3 and out["players"]["faster_clip"]["n_games"] == 2
    assert abs(out["players"]["faster_clip"]["mean_peak_ydps"] - 8.0) < 1e-9
    assert out["wr_average_peak"]["n_routes"] == 5 and abs(out["wr_average_peak"]["mean_peak_ydps"] - 7.6) < 1e-9
    lo, hi = out["players"]["slower_clip"]["ci95_game_bootstrap"]
    assert 6.0 <= lo <= 7.0 <= hi <= 8.0
