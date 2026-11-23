"""Tests for notebooks/clip_edge_yards.py (synthetic, no data)."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
import clip_edge_yards as cey


def testTimeAtSpeedCountsFromFirstFrameAtNinetyFivePercent() -> None:
    s = np.array([0.0, 5.0, 9.4, 9.5, 10.0, 9.0, 9.9])  # peak 10 -> threshold 9.5, first at index 3; arrival index 6
    assert abs(cey.timeAtSpeed(s) - 0.3) < 1e-9


def testTimeAtSpeedZeroWhenPeakIsArrivalFrame() -> None:
    assert cey.timeAtSpeed(np.array([1.0, 5.0, 10.0])) == 0.0


def testTimeAtSpeedEmptyIsNan() -> None:
    assert np.isnan(cey.timeAtSpeed(np.array([])))


def testGapYardsIsGapTimesT() -> None:
    y = cey.gapYards(0.5, {"q1": 1.0, "median": 2.0, "q3": 3.0})
    assert y == {"q1": 0.5, "median": 1.0, "q3": 1.5}


def testOlsSlopeRecoversSlopeWithFixedEffects() -> None:
    rng = np.random.default_rng(1)
    pos = np.array(["WR"] * 20 + ["TE"] * 20)
    cls = np.tile([2023, 2024], 20)
    x = rng.normal(10, 1, 40)
    y = 0.7 * x + (pos == "TE") * 2.0 + (cls == 2024) * 0.5
    assert abs(cey.olsSlope(pos, cls, x, y) - 0.7) < 1e-9


def testSundayYardsScalesByGapAndT() -> None:
    bb = np.array([0.2, 0.4, 0.6])
    r = cey.sundayYards(0.4, bb, 0.5, 2.0)
    assert abs(r["sunday_peak_diff_ydps"] - 0.2) < 1e-12 and abs(r["yards_at_median_T"] - 0.4) < 1e-12


def testOlsSlopeHoldsCovariateFixed() -> None:
    rng = np.random.default_rng(2)
    pos = np.array(["WR"] * 20 + ["TE"] * 20)
    cls = np.tile([2023, 2024], 20)
    cov = rng.normal(4.5, 0.1, 40)
    x = -3.0 * cov + rng.normal(0, 0.2, 40)
    y = 0.7 * x - 5.0 * cov
    assert abs(cey.olsSlope(pos, cls, x, y, cov) - 0.7) < 1e-9
