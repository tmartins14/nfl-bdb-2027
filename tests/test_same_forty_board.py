"""Tests for notebooks/same_forty_board.py (synthetic, no data)."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
import same_forty_board as sb


def mk(pid: int, pos: str, forty: float, tops: list[float]) -> dict:
    return {"nfl_id": pid, "name": f"P{pid}", "position": pos, "forty": forty, "tops": tops}


def test_residualsSumToZeroAndRankByResidual():
    fortys = [4.3, 4.4, 4.5, 4.6, 4.7]
    base = [11.5 - 2.0 * (f - 4.3) for f in fortys]
    bump = [0.0, 0.5, 0.0, -0.4, 0.0]
    ps = [mk(i, "WR", f, [b + d]) for i, (f, b, d) in enumerate(zip(fortys, base, bump, strict=True))]
    rows = sb.boardRows(ps)
    assert abs(sum(r["residual_ydps"] for r in rows)) < 1e-9
    assert next(r for r in rows if r["rank_in_position"] == 1)["nfl_id"] == 1
    assert next(r for r in rows if r["rank_in_position"] == 5)["nfl_id"] == 3


def test_perfectLineGivesZeroResidualsAndMeanOverAttempts():
    ps = [mk(i, "TE", 4.5 + 0.1 * i, [10.0 - 0.5 * i - 0.2, 10.0 - 0.5 * i + 0.2]) for i in range(4)]
    rows = sb.boardRows(ps)
    assert all(abs(r["residual_ydps"]) < 1e-9 for r in rows)
    assert all(r["n_usable_attempts"] == 2 for r in rows)
    assert np.isclose(rows[0]["mean_clip_top_speed_ydps"], 10.0)


def test_positionsFitSeparatelyAndTinyGroupsSkipped():
    wr = [mk(i, "WR", 4.4 + 0.05 * i, [11.0 - i * 0.3 + (0.2 if i == 2 else 0)]) for i in range(5)]
    te = [mk(10, "TE", 4.7, [9.0]), mk(11, "TE", 4.8, [8.5])]
    rows = sb.boardRows(wr + te)
    assert {r["position"] for r in rows} == {"WR"}
    assert sorted(r["rank_in_position"] for r in rows) == [1, 2, 3, 4, 5]


def att(idx: int, top: float, t40: float | None) -> dict:
    return {"idx": idx, "top": top, "t40": t40}


def test_attemptRangeIsLowToHighAndSingleMarked():
    ps = [mk(i, "WR", 4.3 + 0.1 * i, [11.0 - i * 0.5 + d for d in ds])
          for i, ds in enumerate([[0.3, -0.1], [0.0], [-0.2, 0.2], [0.1, 0.0], [0.0, 0.0]])]
    r = sb.attemptRanges(ps)
    lo, hi = r[0]["range_ydps"]
    assert lo < hi and np.isclose(hi - lo, 0.4)
    assert r[1]["range_ydps"] is None and r[1]["single_attempt"] and len(r[1]["attempt_residuals_ydps"]) == 1
    assert np.isclose(sum(np.mean(v["attempt_residuals_ydps"]) for v in r.values()), 0.0, atol=1e-9)


def test_proxyPicksFastestTimeNotFastestSpeed():
    ch, how = sb.proxyChoice([att(0, 11.0, 4.60), att(1, 10.5, 4.50)])
    assert ch["idx"] == 1 and how == "fastest"
    assert sb.proxyChoice([att(0, 10.0, 4.5), att(1, 10.0, 4.5)])[0]["idx"] == 0  # tie -> earlier


def test_proxyFallbacks():
    ch, how = sb.proxyChoice([att(0, 12.0, None), att(1, 10.0, 4.7)])
    assert ch["idx"] == 1 and how == "fallback_other"
    ch, how = sb.proxyChoice([att(0, 10.0, None), att(1, 10.4, None)])
    assert ch["idx"] == 1 and how == "fallback_higher_top"
    assert sb.proxyChoice([att(7, 10.0, None)])[1] == "single_attempt"


def test_verdictLogic():
    ok = {"top5_in_top10": 4, "bottom5_in_bottom10": 5}
    assert sb.verdict(0.8, ok) == "holds"
    assert sb.verdict(0.79, ok) == "depends on the clip"
    assert sb.verdict(0.95, {"top5_in_top10": 3, "bottom5_in_bottom10": 5}) == "depends on the clip"
    assert sb.verdict(0.95, {"top5_in_top10": 5, "bottom5_in_bottom10": 3}) == "depends on the clip"


def test_retentionCountsAndReliabilityOnNoiseFreePairs():
    mr = {i: i + 1 for i in range(20)}
    same = sb.retention(mr, dict(mr))
    assert same == {"top5_in_top10": 5, "bottom5_in_bottom10": 5}
    swapped = {**mr, 0: 15, 14: 1}
    assert sb.retention(mr, swapped)["top5_in_top10"] == 4
    base = np.linspace(-1, 1, 30)
    rel = sb.boardReliability(np.column_stack([base, base + 1e-6 * np.sin(np.arange(30))]), np.random.default_rng(1), 50)
    assert rel["reliability_k2_SB"] > 0.99
