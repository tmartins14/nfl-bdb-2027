"""Tests for the pure helpers in notebooks/rule_e_outcomes.py (synthetic data)."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
import rule_e_outcomes as re_


def synth(n: int = 60, effect: float = 0.0, seed: int = 1):
    rng = np.random.default_rng(seed)
    cls = np.repeat([2023, 2024, 2025], n // 3)
    forty = rng.normal(4.5, 0.1, n)
    clip = 20 - 5 * (forty - 4.5) + rng.normal(0, 0.5, n)
    y = effect * clip + rng.normal(0, 1, n)
    return cls, forty, clip, y


def test_verdictLogic() -> None:
    assert re_.verdictOf(0.049) == "the clip adds beyond the forty"
    assert re_.verdictOf(0.05) == "no detectable link"
    assert re_.verdictOf(0.9) == "no detectable link"


def test_clipFitRecoversSlope() -> None:
    cls, forty, clip, y = synth(300, 2.0)
    b, t = re_.clipFit(y, clip, re_.designMatrix(cls, forty))
    assert abs(b - 2.0) < 0.3 and t > 5


def test_inducedPermIsPermutationWithinBlocks() -> None:
    rng = np.random.default_rng(0)
    pi = np.arange(12)
    for ix in (np.arange(0, 6), np.arange(6, 12)):
        pi[ix] = rng.permutation(ix)
    sub = np.array([0, 2, 3, 7, 9, 11])
    sig = re_.inducedPerm(pi, sub)
    assert sorted(sig.tolist()) == list(range(6))
    assert all((s < 3) == (j < 3) for j, s in enumerate(sig))


def test_maxTNullIsUniformAndAlternativeIsSmall() -> None:
    rng = np.random.default_rng(3)
    ps = []
    for seed in range(40):
        cls, forty, clip, y = synth(45, 0.0, seed)
        _, _, _, y2 = synth(45, 0.0, seed + 500)
        Z = re_.designMatrix(cls, forty)
        sub = np.arange(45)
        r = re_.maxTFreedmanLane([y, y2], [clip, clip], [Z, Z], [sub, sub], cls, 199, rng)
        assert np.all(r["p_adjusted"] >= r["p_unadjusted"] - 1e-12)
        ps.append(r["p_adjusted"].min())
    assert np.mean(np.array(ps) < 0.05) < 0.2
    cls, forty, clip, y = synth(60, 3.0, 9)
    Z = re_.designMatrix(cls, forty)
    r = re_.maxTFreedmanLane([y], [clip], [Z], [np.arange(60)], cls, 199, rng)
    assert r["p_adjusted"][0] <= 0.02


def test_bhAdjust() -> None:
    a = re_.bhAdjust([0.01, 0.04, 0.03, 0.5])
    assert np.allclose(a, [0.04, 0.0533333, 0.0533333, 0.5], atol=1e-6)
