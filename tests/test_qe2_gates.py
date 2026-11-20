"""Tests for the pure functions in notebooks/qe2_gates.py on synthetic data (no competition data needed)."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
import qe2_gates as q


def test_spearmanBrownStepsUpAndHandlesEdges():
    assert q.spearmanBrown(0.5) == pytest.approx(2 / 3)
    assert q.spearmanBrown(0.0) == 0.0
    assert np.isnan(q.spearmanBrown(-1.0))


def test_outcomeRatiosKeepsNegativesAndNanWithoutTargets():
    o = q.outcomeRatios(np.array([30.0, -2.0, 0.0]), np.array([2, 1, 0]), np.array([10, 4, 5]))
    assert o["vyprr"] == pytest.approx([3.0, -0.5, 0.0])
    assert o["tgt_rate"] == pytest.approx([0.2, 0.25, 0.0])
    assert o["ypt"][:2] == pytest.approx([15.0, -2.0]) and np.isnan(o["ypt"][2])


def test_splitHalfReliabilityRecoversKnownCorrelation():
    rng = np.random.default_rng(0)
    t = rng.standard_normal(4000)
    a, b = t + rng.standard_normal(4000), t + rng.standard_normal(4000)  # half r = 0.5 -> SB 2/3
    out = q.splitHalfReliability(a, b, nboot=200)
    assert out["r_half"] == pytest.approx(0.5, abs=0.04)
    assert out["reliability_SB"] == pytest.approx(2 / 3, abs=0.04)
    assert out["ci95_SB"][0] < out["reliability_SB"] < out["ci95_SB"][1]


def test_partialRIgnoresDesignShiftsAndMatchesPlainCorrelation():
    rng = np.random.default_rng(1)
    n = 200
    g = rng.standard_normal(n)
    F = np.column_stack([np.ones(n), g])
    x, y = rng.standard_normal(n), rng.standard_normal(n)
    base = q.partialR(F, x, y)
    assert q.partialR(F, x, y + 5 * g) == pytest.approx(base)  # adding a design column to y changes nothing
    F1 = np.ones((n, 1))
    assert q.partialR(F1, x, y)[0] == pytest.approx(np.corrcoef(x, y)[0, 1])


def test_crossFitRAveragesTheTwoDirections():
    rng = np.random.default_rng(2)
    n = 100
    F = np.ones((n, 1))
    xo, xe, yo, ye = (rng.standard_normal(n) for _ in range(4))
    want = (np.corrcoef(xo, ye)[0, 1] + np.corrcoef(xe, yo)[0, 1]) / 2
    assert q.crossFitR(F, xo, xe, yo, ye)[0] == pytest.approx(want)


def test_leaveOwnOutRemovesHisTargetsAndGuardsEmptyDenominator():
    out = q.leaveOwnOut(np.array([600.0, 10.0]), np.array([100, 2]), np.array([100.0, 10.0]), np.array([10, 2]))
    assert out[0] == pytest.approx(500 / 90)
    assert np.isnan(out[1])


def test_e2aRowIsExhaustiveAndOrdered():
    lo = np.array([0.05, -0.1, -0.1, -0.4])
    hi = np.array([0.5, 0.35, 0.2, -0.01])
    assert q.e2aRow(lo, hi).tolist() == [0, 1, 2, 3]


def test_halfMeansAveragesEachPlayersDraws():
    pool = np.array([1.0, 1.0, 1.0])
    m = q.halfMeans(np.array([2, 5, 1]), pool, 4, np.random.default_rng(3))
    assert m.shape == (3, 4) and np.allclose(m, 1.0)
    pool2 = np.arange(10.0)
    m2 = q.halfMeans(np.array([3, 7]), pool2, 2000, np.random.default_rng(4))
    assert m2[1].mean() == pytest.approx(4.5, abs=0.1)
    assert m2[0].var() == pytest.approx(pool2.var() / 3, rel=0.1)


def test_signalVarForReliabilityHitsTarget():
    s2 = q.signalVarForReliability(2.0, 3.0, 0.2)
    assert s2 / np.sqrt((s2 + 2.0) * (s2 + 3.0)) == pytest.approx(0.2, abs=1e-9)
    with pytest.raises(ValueError):
        q.signalVarForReliability(1.0, 1.0, 1.2)


def test_calibrateSignalVarMatchesClosedFormForNormalNoise():
    rng = np.random.default_rng(5)
    pool = rng.standard_normal(20000)
    no, ne = np.full(60, 20), np.full(60, 25)
    s2, s0 = q.calibrateSignalVar(no, ne, pool, 0.3, np.random.default_rng(6), npilot=2000)
    assert s2 == pytest.approx(s0, rel=0.15)


def test_latentPartialHasTargetPartialCorrelation():
    rng = np.random.default_rng(7)
    n = 5000
    g = rng.standard_normal(n)
    F = np.column_stack([np.ones(n), g])
    L = (g + rng.standard_normal(n))[:, None]
    P = q.latentPartial(F, L, 0.45, rng)
    assert q.partialR(F, L[:, 0], P)[0] == pytest.approx(0.45, abs=0.03)


def test_qe2DecisionCodesTheRule():
    d = q.qe2Decision({"vyprr": 0.27, "tgt_rate": 0.45, "ypt": 0.19}, 0.2)
    assert d["primary_decision"].startswith("not run") and d["too_noisy_to_test"] == ["vyprr", "ypt"]
    assert d["power_trigger_lt_0p5"]
    assert q.qe2Decision({"vyprr": 0.4, "tgt_rate": 0.5, "ypt": 0.3}, 0.3)["primary_decision"] == "Tyler decides"
    assert q.qe2Decision({"vyprr": 0.4, "tgt_rate": 0.5, "ypt": 0.3}, 0.6)["primary_decision"].startswith("run Step 2")
