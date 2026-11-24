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


def tc(game: int, play: int, peak: float, arrival: bool = True, after: bool = True) -> hr.TCand:
    return hr.TCand(game, play, peak, arrival, after)


def test_selectTypicalClosestToMedianThenIds() -> None:
    rows = [tc(5, 1, 9.0), tc(3, 2, 7.5), tc(3, 1, 7.5), tc(4, 1, 8.0), tc(1, 1, 7.5, after=False), tc(2, 1, 7.5, arrival=False)]
    pick, fb = hr.selectTypical(rows, 7.55)
    assert (pick.game_id, pick.play_id) == (3, 1) and not fb  # 7.5 ties go to the earliest game_id then play_id; the early-throw and no-arrival reps are out


def test_selectTypicalFallbackDropsThrowTiming() -> None:
    rows = [tc(5, 1, 9.0, after=False), tc(3, 2, 7.6, after=False), tc(4, 1, 7.5, arrival=False, after=False)]
    pick, fb = hr.selectTypical(rows, 7.5)
    assert (pick.game_id, pick.play_id) == (3, 2) and fb
    assert hr.selectTypical([tc(1, 1, 7.0, arrival=False)], 7.0) == (None, True)


def test_selectTypicalWithoutThrowTiming() -> None:
    rows = [tc(5, 1, 9.0), tc(3, 2, 7.5, after=False), tc(2, 1, 7.5, after=False), tc(4, 1, 7.6, arrival=False, after=True)]
    pick, fb = hr.selectTypical(rows, 7.5, requireThrowTiming=False)
    assert (pick.game_id, pick.play_id) == (2, 1) and not fb  # early throws allowed; no-arrival still out; ties to the earliest game_id
    pick2, fb2 = hr.selectTypical(rows, 7.5)  # the timed rule is unchanged
    assert (pick2.game_id, pick2.play_id) == (5, 1) and not fb2
    assert hr.selectTypical([tc(1, 1, 7.0, arrival=False)], 7.0, requireThrowTiming=False) == (None, False)


def test_selectTypicalStandingStart() -> None:
    rows = [hr.TCand(1, 1, 7.5, True, False, snap_speed=5.0), hr.TCand(2, 1, 7.9, True, False, snap_speed=0.4), hr.TCand(3, 1, 7.6, True, False, snap_speed=0.99),
            hr.TCand(4, 1, 7.5, False, False, snap_speed=0.1), hr.TCand(5, 1, 7.5, True, False, snap_speed=1.0)]
    pick, fb = hr.selectTypical(rows, 7.5, requireThrowTiming=False, standingMax=1.0)
    assert (pick.game_id, pick.play_id) == (3, 1) and not fb  # nearest peak among arrival reps with snap speed < 1 (1.0 is not under 1)
    pick2, fb2 = hr.selectTypical([hr.TCand(1, 1, 7.5, True, False, snap_speed=3.0), hr.TCand(2, 1, 7.6, True, False, snap_speed=2.0)], 7.5, False, 1.0)
    assert (pick2.game_id, pick2.play_id) == (1, 1) and fb2  # no standing-start rep: drop the condition and flag it


def lc(game: int, play: int, peak: float, target: bool = False, a: bool = True, b: bool = True, c: bool = True) -> hr.LCand:
    return hr.LCand(game, play, peak, target, a, b, c)


def test_selectLateNearestMedianNoFallback() -> None:
    mc = [lc(1, 1, 7.0), lc(2, 1, 8.0), lc(3, 1, 9.0), lc(4, 1, 7.9, b=False), lc(5, 1, 8.0, a=False), lc(6, 1, 8.0, c=False)]
    th = [lc(1, 1, 7.0), lc(2, 1, 7.4)]
    picks, level, meds = hr.selectLate({"m": mc, "t": th})
    assert level == 0 and meds["m"] == 8.0 and (picks["m"].game_id, picks["m"].play_id) == (2, 1)  # failing reps are out of pool and median
    assert meds["t"] == 7.2 and (picks["t"].game_id) == 1  # tie 0.2 vs 0.2 -> earliest game


def test_selectLateTargetedWinsOnlyWithinBand() -> None:
    pool = [lc(1, 1, 7.0), lc(2, 1, 8.0), lc(3, 1, 9.0), lc(4, 1, 8.08, target=True), lc(5, 1, 8.30, target=True)]
    picks, _level, meds = hr.selectLate({"m": pool, "t": [lc(9, 9, 7.0)]})
    assert meds["m"] == 8.08 and picks["m"].game_id == 4
    pool2 = [lc(1, 1, 7.0), lc(2, 1, 8.0), lc(3, 1, 9.0), lc(4, 1, 8.5, target=True)]  # median 8.25: targeted 8.5 is 0.25 away -> out of the band
    picks2, _, meds2 = hr.selectLate({"m": pool2, "t": [lc(9, 9, 7.0)]})
    assert meds2["m"] == 8.25 and picks2["m"].game_id == 2  # no targeted rep in the band: nearest the median, tie 8.0 vs 8.5 -> earliest game
    pool3 = [lc(1, 1, 8.0), lc(2, 1, 8.05, target=True), lc(3, 1, 8.0, target=True), lc(4, 1, 8.1)]
    p3, _, m3 = hr.selectLate({"m": pool3, "t": [lc(9, 9, 7.0)]})
    assert m3["m"] == 8.025 and p3["m"].game_id == 2  # both targeted reps are in the band, each 0.025 from the median -> earliest game


def test_selectLateFallbackIsJointAndOrdered() -> None:
    mc = [lc(1, 1, 8.0), lc(2, 1, 8.2, b=False)]
    th = [lc(1, 1, 7.0, b=False), lc(2, 1, 7.4, b=False, c=False)]  # Thrash has no (a,b,c) rep: level drops for BOTH
    picks, level, _ = hr.selectLate({"m": mc, "t": th})
    assert level == 1 and picks["m"].game_id in (1, 2) and picks["t"].game_id == 1  # (a,c): McMillan keeps both reps, Thrash's only (a,c) rep is game 1
    th2 = [lc(1, 1, 7.0, b=False, c=False), lc(2, 1, 7.4, b=False, c=False, a=True)]
    _, level2, _ = hr.selectLate({"m": mc, "t": th2})
    assert level2 == 2


def test_selectLateRaisesWhenEmptyEvenUnderA() -> None:
    import pytest

    with pytest.raises(ValueError):
        hr.selectLate({"m": [lc(1, 1, 8.0)], "t": [lc(1, 1, 7.0, a=False)]})


def test_ghostDeficitIntegratesFromFirstFrameAtShare() -> None:
    s = np.array([0.0, 4.0, 8.0, 9.4, 10.0, 10.0, 10.0])   # 95% of 10 is 9.5, first reached at index 4
    g = hr.ghostDeficit(s, d=0.5, dt=0.1)
    assert g["k95"] == 4
    assert abs(g["T_s"] - 0.2) < 1e-9
    assert np.allclose(g["deficit_yd"], [0, 0, 0, 0, 0, 0.05, 0.10])


def test_ghostPathShortensAlongStraightPath() -> None:
    x = np.arange(0.0, 7.0)
    y = np.zeros(7)
    gx, gy = hr.ghostPath(x, y, np.array([0, 0, 0, 0, 0.5, 1.0, 1.5]))
    assert np.allclose(gx, [0, 1, 2, 3, 3.5, 4.0, 4.5]) and np.allclose(gy, 0)


def dc(game: int, play: int, peak: float, target: bool = True, own: bool = True, a: bool = True, c: bool = True) -> hr.DCand:
    return hr.DCand(game, play, peak, target, own, a, c)


def test_selectTargetedNearestMedianOfStepOnePool() -> None:
    cs = [dc(1, 1, 7.0), dc(2, 1, 8.0), dc(3, 1, 9.0), dc(4, 1, 8.1, target=False), dc(5, 1, 8.0, c=False)]  # untargeted / below-95% reps are out of the pool and the median
    pick, level, med = hr.selectTargeted(cs)
    assert level == 0 and med == 8.0 and (pick.game_id, pick.play_id) == (2, 1)


def test_selectTargetedTieGoesToEarliestGameThenPlay() -> None:
    pick, _level, med = hr.selectTargeted([dc(5, 2, 8.0), dc(3, 9, 9.0), dc(3, 4, 7.0)])  # median 8.0 is a rep: unique nearest
    assert med == 8.0 and pick.game_id == 5
    pick2, _, med2 = hr.selectTargeted([dc(7, 1, 7.0), dc(4, 2, 9.0), dc(4, 1, 9.0), dc(7, 2, 7.0)])  # median 8.0, all 1.0 away
    assert med2 == 8.0 and (pick2.game_id, pick2.play_id) == (4, 1)


def test_selectTargetedFallbackOrder() -> None:
    cs = [dc(1, 1, 8.0, c=False), dc(2, 1, 9.0, c=False)]  # none at 95%: drop that condition first, own_curve stays
    _, level, _ = hr.selectTargeted(cs)
    assert level == 1
    cs2 = [dc(1, 1, 8.0, own=False, c=False), dc(2, 1, 9.0, target=False)]  # none own_curve: drop own_curve, keep targeted
    pick, level2, _ = hr.selectTargeted(cs2)
    assert level2 == 2 and pick.game_id == 1
    import pytest

    with pytest.raises(ValueError):
        hr.selectTargeted([dc(1, 1, 8.0, target=False)])


def test_ghostBlockAcceptsAPickAndTargetedResultIsStored() -> None:
    import json

    from bowl.paths import resultsDir

    o = json.loads((resultsDir() / "hero-routes.json").read_text())
    g, f6 = o["ghost_targeted"], json.loads((resultsDir() / "mcmillan-pick.json").read_text())["pick"]
    assert "superseded" in o["ghost"].get("superseded", "").lower()
    assert (g["pick"]["game_id"], g["pick"]["play_id"]) != (f6["game_id"], f6["play_id"]) and g["same_play_as_figure_6"] is False
    assert g["pick"]["targeted"] and abs(g["gap_at_arrival_yd"] - g["d_ydps"] * g["T_s"]) < 1e-3
