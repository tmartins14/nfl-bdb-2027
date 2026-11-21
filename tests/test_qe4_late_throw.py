"""Tests for the pure functions in notebooks/qe4_late_throw.py on synthetic data (no competition data needed)."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
import qe4_late_throw as q


def test_timeToFracFindsFirstFrameAt95PercentOfPeak():
    trace = np.array([0.0, 4.0, 8.0, 9.4, 9.6, 10.0, 9.8])
    assert q.timeToFrac(trace) == pytest.approx(0.4)  # peak 10, 95% = 9.5: frame 3 (9.4) misses, frame 4 (9.6) hits
    assert q.timeToFrac(np.array([0.0, 9.5, 10.0])) == pytest.approx(0.1)


def test_positionThresholdsAddsAllowanceToPerPositionMedian():
    a = np.array([0.0, 5.0, 10.0])  # 95% at frame 2 -> 0.2 s
    b = np.array([0.0, 2.0, 5.0, 10.0])  # -> 0.3 s
    th = q.positionThresholds({"WR": [a, b, b], "TE": [a]})
    assert th["WR"]["median_time_to_95_s"] == pytest.approx(0.3)
    assert th["WR"]["T_pos_s"] == pytest.approx(0.6)
    assert th["TE"]["T_pos_s"] == pytest.approx(0.5)
    assert th["WR"]["n_attempts"] == 3


def test_qualifiesNeedsAThrowAtOrAfterTposAndNoNoPass():
    assert q.qualifies(3.7, None, 3.65)
    assert q.qualifies(3.65, "play_over_elsewhere", 3.65)
    assert not q.qualifies(3.6, None, 3.65)
    assert not q.qualifies(None, None, 3.65)
    assert not q.qualifies(4.0, "no_pass", 3.65)


def test_signalVarHitsTargetMeanReliability():
    n = np.array([12.0, 20.0, 40.0])
    s2 = q.signalVar(n, 1.0, 0.6)
    assert np.mean(s2 / (s2 + 1.0 / n)) == pytest.approx(0.6, abs=1e-6)


def test_halfReliabilityRecoversKnownValueAfterPositionFe():
    rng = np.random.default_rng(0)
    n = 3000
    pos = np.where(np.arange(n) % 2 == 0, "WR", "TE")
    t = rng.standard_normal(n) + np.where(pos == "TE", 5.0, 0.0)  # position shift must be removed
    a, b = t + rng.standard_normal(n), t + rng.standard_normal(n)  # within-position half r 0.5 -> SB 2/3
    out = q.halfReliability(a, b, pos, nboot=100, seed=1)
    assert out["reliability_SB"] == pytest.approx(2 / 3, abs=0.03)
    assert out["ci95_SB"][0] < out["reliability_SB"] < out["ci95_SB"][1]


def test_latentPartialHasRequestedPartialCorrelation():
    rng = np.random.default_rng(2)
    n = 20000
    F = np.column_stack([np.ones(n), (np.arange(n) % 2).astype(float)])
    L = rng.standard_normal((n, 1)) + 3 * F[:, [1]]
    Y = q.latentPartial(F, L, 0.3, rng)
    Lr = L[:, 0] - F @ np.linalg.lstsq(F, L[:, 0], rcond=None)[0]
    assert np.corrcoef(Lr, Y[:, 0])[0, 1] == pytest.approx(0.3, abs=0.02)
