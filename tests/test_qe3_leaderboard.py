"""Tests for the pure functions in notebooks/qe3_disagreement.py, anchor.py, leaderboard.py and queue_validity.versionBins (synthetic, no data)."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
import anchor
import film_meter as fm
import film_queue as fq
import leaderboard as lb
import qe3_disagreement as q3
import queue_validity as qv


def ramp(peak: float = 9.0, tau: float = 0.8, seconds: float = 6.0) -> np.ndarray:
    t = np.arange(0, int(seconds * 10)) * 0.1
    return peak * (1 - np.exp(-t / tau))


def rep(game: np.ndarray, **kw) -> fq.Rep:
    base = {"game_speed": game, "ghost_speed": ramp(), "t_forward": 3.5, "t_arrived": (len(game) - 1) * 0.1}
    base.update(kw)
    return fq.Rep(**base)


def test_versionBinsGMatchesPhaseGameSpeedsAndCMatchesPhaseGaps():
    reps = [rep(np.full(60, 6.0 + k)) for k in range(5)]
    vals, ref, bins = qv.versionBins(reps, "G")
    assert vals[2] == qv.phaseGameSpeeds(reps[2]) and ref["WR|release"]["n"] == 5 and set(bins[0]) == {"release", "stem", "finish"}
    valsC, _, binsC = qv.versionBins(reps, "C")
    assert valsC[1] == fm.phaseGaps(reps[1])
    assert binsC[2]["release"] == fm.ON_PACE  # the median rep sits at its own reference
    with pytest.raises(ValueError):
        qv.versionBins(reps, "X")


def meta(i: int, nfl: int, route: str = "GO", week: int = 1) -> dict:
    return {"key": f"1-{i}-{nfl}", "nfl_id": nfl, "route": route, "position": "WR", "season": 2024, "week": week, "game": 1, "play": i}


def test_cellRowsConfusionAndRates():
    bc = [{"release": "behind", "stem": "on_pace", "finish": "ahead"}, {"release": "on_pace", "stem": None, "finish": "on_pace"}]
    bg = [{"release": "behind", "stem": "behind", "finish": "on_pace"}, {"release": "on_pace", "stem": None, "finish": "on_pace"}]
    rows = q3.cellRows([meta(0, 1), meta(1, 2)], bc, bg)
    assert len(rows) == 5 and sum(r["differs"] for r in rows) == 2
    t = q3.confusion(rows)
    assert t["counts"]["on_pace"]["behind"] == 1 and t["counts"]["ahead"]["on_pace"] == 1 and t["n_cells"] == 5
    counts = q3.playerGroupCounts(rows, [1, 2])
    assert counts[:, 0].tolist() == [3, 2] and counts[:, 5].tolist() == [2, 0]
    assert counts[0, 2] == 1 and counts[0, 7] == 1 and counts[:, 4].tolist() == [2, 2]  # stem excluded from release+finish
    with pytest.raises(ValueError):
        q3.cellRows([meta(0, 1)], [{"release": "behind"}], [{"release": None}])


def test_bootRatesPoint_and_interval_contains_it():
    counts = np.zeros((20, 10))
    counts[:, 0] = 10
    counts[:, 5] = np.arange(20) % 4
    out = q3.bootRates(counts, seed=1, nboot=200)
    assert out["all_cells"]["rate"] == pytest.approx(counts[:, 5].sum() / 200)
    lo, hi = out["all_cells"]["ci95"]
    assert lo <= out["all_cells"]["rate"] <= hi and out["all_cells"]["n_cells"] == 200


def test_disagreementTypesTieGoesToFinishThenStem_and_cardPick():
    def cell(i, nfl, ph, g, c, week=1, route="GO"):
        return {**meta(i, nfl, route, week), "rep": i, "phase": ph, "g": g, "c": c, "differs": g != c, "bins_c": {ph: c}, "bins_g": {ph: g}}

    rows = [cell(1, 10, "stem", "behind", "on_pace"), cell(2, 11, "finish", "on_pace", "ahead"), cell(3, 12, "release", "on_pace", "behind"),
            cell(4, 12, "release", "on_pace", "on_pace"), cell(5, 99, "finish", "on_pace", "ahead", route="POST")]
    ty = q3.disagreementTypes(rows)
    assert ty[0]["phase"] == "finish" and ty[0]["n_cells"] == 1 and [t["phase"] for t in ty] == ["finish", "stem", "release"]  # POST cells are not GO cells
    rows += [cell(6, 13, "finish", "on_pace", "ahead", week=5), cell(7, 13, "finish", "on_pace", "ahead", week=2), cell(8, 14, "finish", "on_pace", "ahead")]
    top = q3.disagreementTypes(rows)[0]
    assert (top["phase"], top["n_cells"]) == ("finish", 4)
    absZ = {11: 0.2, 13: 1.0, 14: 3.0, 10: 0, 12: 0}
    pick = q3.cardPicks(rows, absZ, top)
    assert pick["median_abs_z_of_those_players"] == pytest.approx(1.0)
    assert pick["pick"]["nfl_id"] == 13 and pick["pick"]["rep_key"] == "1-7-13"  # closest to the median |z|; his week-2 rep is the earliest
    assert pick["next_five"][0]["rep_key"] == "1-6-13" and [p["nfl_id"] for p in pick["next_five_other_players_earliest_rep"]] == [11, 14]


def test_scaledBandsReleaseStaysAtBaseAndScalesByMad():
    cells = [("WR", "release", x) for x in (-1.0, -0.5, 0, 0.5, 1.0)] + [("WR", "finish", x) for x in (-4.0, -2.0, 0, 2.0, 4.0)]
    b = q3.scaledBands(cells)
    assert b["WR|release"]["band"] == pytest.approx(1.0) and b["WR|finish"]["band"] == pytest.approx(4.0) and b["WR|finish"]["n"] == 5
    assert q3.scaledBinCells("WR", {"release": -1.0, "finish": -3.9}, b) == {"release": fm.BEHIND, "finish": fm.ON_PACE}
    assert q3.mad(np.array([1, 2, 3, 4, 100])) == 1.0


def test_qe3WordingBranch():
    hi = q3.qe3Wording(0.16, [0.12, 0.2], 0.4, [0.1, 0.6])
    lo = q3.qe3Wording(0.149, [0.1, 0.2], 0.4, [0.1, 0.6])
    assert hi["branch"] == "disagreement_at_least_15pct" and "16% [12%, 20%]" in hi["final_wording"] and "rho 0.40" in hi["final_wording"]
    assert lo["branch"] == "disagreement_below_15pct" and lo["final_wording"].startswith("The pacer and the room rarely disagree (15% [10%, 20%])")
    assert q3.qe3Wording(0.15, [0.1, 0.2], 0, [0, 0])["branch"] == "disagreement_at_least_15pct"


def test_anchorClosestToMeanTieGoesToEarlier():
    assert anchor.closestToMean([10.8, 10.9]) == 0
    assert anchor.closestToMean([10.0, 10.9, 10.1]) == 2  # mean 10.33; 10.1 is closest
    assert anchor.closestToMean([9.0, 10.0, 11.0]) == 1


def synthBlocks(rng: np.random.Generator, nPlayers: int = 30, gamesEach: int = 12):
    ids, games, z, odd = [], [], [], []
    truth = rng.normal(0, 0.5, nPlayers)
    for p in range(nPlayers):
        for g in range(gamesEach):
            for _ in range(3):
                ids.append(100 + p)
                games.append(1000 * p + g)
                z.append(truth[p] + rng.normal(0, 0.3))
                odd.append(g % 2 == 1)
    return lb.buildBlocks(np.array(ids), np.array(games), np.array(z), np.array(odd)), truth


def test_buildBlocksPointStatsAndBootstrapShapes():
    blocks, _ = synthBlocks(np.random.default_rng(0), 5, 6)
    pt = lb.pointStats(blocks)
    assert len(blocks["ids"]) == 5 and (pt["n_odd"] + pt["n_even"] == 18).all()
    d = lb.gameBootstrap(blocks, nboot=20, seed=3)
    assert d["ybar"].shape == (20, 5) and np.isfinite(d["ybar"]).all()
    assert np.allclose(d["ybar"].mean(0), pt["ybar"], atol=0.3)
    d2 = lb.gameBootstrap(blocks, nboot=20, seed=3)
    assert np.array_equal(d["ybar"], d2["ybar"])


def test_reliabilityHighWhenPlayersDifferAndNaWhenConstant():
    blocks, _ = synthBlocks(np.random.default_rng(1))
    pt = lb.pointStats(blocks)
    fit = np.zeros(len(pt["ybar"]))
    elig = (pt["n_odd"] >= 5) & (pt["n_even"] >= 5)
    assert lb.halfReliability(pt["y_odd"], pt["y_even"], fit, elig) > 0.8
    assert np.isnan(lb.halfReliability(np.ones(10), np.arange(10.0), np.zeros(10), np.ones(10, dtype=bool)))


def test_ranksAndGateAndEnds():
    sc = np.array([[3.0, 2.0, 1.0], [1.0, 2.0, 3.0]])
    assert lb.rankDraws(sc).tolist() == [[1, 2, 3], [3, 2, 1]]
    ok = lb.gateDecision(0.75, np.array([0.9] * 6 + [0.1] * 4))
    assert ok["ranked_table_allowed"] and ok["n_top10_with_P_top10_at_least_half"] == 6
    assert not lb.gateDecision(0.69, np.full(10, 0.9))["ranked_table_allowed"]
    assert not lb.gateDecision(0.9, np.array([0.9] * 4 + [0.1] * 6))["ranked_table_allowed"]
    assert not lb.gateDecision(float("nan"), np.full(10, 0.9))["ranked_table_allowed"]
    hi, lo = lb.endsFromIntervals(np.array([0.1, -0.2, -0.5]), np.array([0.5, 0.3, -0.1]))
    assert hi.tolist() == [0] and lo.tolist() == [2]
