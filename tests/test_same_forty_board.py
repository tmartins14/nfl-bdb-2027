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
