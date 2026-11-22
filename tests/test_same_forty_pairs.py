"""Tests for notebooks/same_forty_pairs.py (synthetic, no data)."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
import same_forty_pairs as sp


def player(pid: int, forty: float, top: float, pos: str = "WR", yr: int = 2024) -> dict:
    return {"nfl_id": pid, "name": f"P{pid}", "position": pos, "draft_year": yr, "forty": forty, "draft_overall_pick": None,
            "attempts": [{"idx": 0, "event_id": "e0", "attempt": 1, "status": "ok", "top": top}]}


def test_pairingAndOrientation():
    pool = [player(1, 4.40, 11.0), player(2, 4.41, 11.5), player(3, 4.43, 12.0), player(4, 4.40, 11.0, pos="TE"),
            player(5, 4.40, 11.0, yr=2023)]
    pairs, ties = sp.buildPairs(pool)
    got = {(p["faster_clip_id"], p["slower_clip_id"]) for p in pairs}
    assert got == {(2, 1), (3, 2)} and ties == 0  # 1-3 differ by 0.03, other players differ in position or class


def test_exactTiesDroppedAndCounted():
    pool = [player(1, 4.40, 11.0), player(2, 4.40, 11.0), player(3, 4.41, 11.2)]
    pairs, ties = sp.buildPairs(pool)
    assert ties == 1 and len(pairs) == 2
    assert all(p["faster_clip_id"] == 3 for p in pairs)


def test_shareAndDiff():
    pairs, _ = sp.buildPairs([player(1, 4.4, 10.0), player(2, 4.4, 11.0), player(3, 4.4, 12.0)])
    scored = sp.scorePairs(pairs, {1: 0.0, 2: 1.0, 3: 0.5})  # 2>1 win, 3>1 win, 3>2 loss
    s = sp.summarize(scored, 50, 1)
    assert s["n_pairs"] == 3 and s["wins"] == 2 and s["n_players"] == 3
    assert abs(s["share_faster_clip_wins"] - 2 / 3) < 1e-12
    assert abs(s["mean_diff_faster_minus_slower_z"] - (1.0 + 0.5 - 0.5) / 3) < 1e-12


def test_bootstrapKeepsPairOnlyWhenBothDrawn():
    fast, slow = np.array([0, 1]), np.array([1, 2])
    w = sp.pairWeights(np.array([0, 1, 1]), fast, slow, 3)  # player 2 not drawn, player 1 drawn twice
    assert list(w) == [2.0, 0.0]
    w = sp.pairWeights(np.array([0, 0, 1, 2, 2, 2]), fast, slow, 3)  # multiplicities 2,1,3
    assert list(w) == [2.0, 3.0]


def test_bootstrapIntervalIsDeterministicAndBracketsPoint():
    rng = np.random.default_rng(0)
    y = rng.normal(size=40)
    fast, slow = np.arange(0, 40, 2), np.arange(1, 40, 2)
    a = sp.bootstrapPairs(fast, slow, y, 300, 7)
    assert a == sp.bootstrapPairs(fast, slow, y, 300, 7)
    s, _ = sp.shareAndDiff(fast, slow, y, np.ones(len(fast)))
    assert a["share_ci95"][0] <= s <= a["share_ci95"][1]
