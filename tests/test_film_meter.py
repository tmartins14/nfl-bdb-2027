"""Tests for the pure functions in notebooks/film_meter.py on synthetic traces (no data, no Combine-to-game join)."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
import film_meter as fm
import film_queue as fq


def ramp(peak: float = 9.0, tau: float = 0.8, seconds: float = 6.0) -> np.ndarray:
    t = np.arange(0, int(seconds * 10)) * 0.1
    return peak * (1 - np.exp(-t / tau))


def rep(game: np.ndarray, route: str = "GO", tf: float = 3.5) -> fq.Rep:
    return fq.Rep(game_speed=game, ghost_speed=ramp(), route=route, t_forward=tf, t_arrived=(len(game) - 1) * 0.1)


def test_phasesByRoute():
    assert fm.phasesFor("GO") == ("release", "stem", "finish")
    assert fm.phasesFor("POST") == fm.phasesFor("CORNER") == ("release", "finish")
    assert fm.phasesFor("WHEEL") == ()


def test_phaseGapsSameTraceIsZeroAndSlowStartIsBehind():
    same = fm.phaseGaps(rep(ramp()))
    assert set(same) == {"release", "stem", "finish"} and all(abs(v) < 1e-9 for v in same.values())
    slow = fm.phaseGaps(rep(ramp(tau=1.6)))
    assert slow["release"] < -1.0  # game minus ghost: negative = behind
    assert fm.phaseGaps(rep(ramp(), route="WHEEL")) == {}
    assert set(fm.phaseGaps(rep(ramp(), route="POST"))) == {"release", "finish"}


def test_phaseGapsFinishUsesPostForwardOnly():
    g = ramp().copy()
    g[40:] = g[40:] - 3.0  # slows after the ball is out at 3.5 s
    out = fm.phaseGaps(rep(g))
    assert out["finish"] < -1.0 and abs(out["release"]) < 1e-9


def test_binGap():
    assert fm.binGap(-1.0) == fm.BEHIND and fm.binGap(1.0) == fm.AHEAD and fm.binGap(0.2) == fm.ON_PACE
    assert fm.binGap(None) is None and fm.BIN_YPS == fq.GAP_THRESHOLD_YPS


def test_referenceAndPeer():
    ref = fm.referenceMedians([("WR", "release", -1.0), ("WR", "release", -3.0), ("WR", "release", -2.0), ("TE", "release", 0.5)])
    assert ref["WR|release"] == {"median": -2.0, "n": 3}
    ps = fm.peerScores("WR", {"release": -4.0, "stem": None} | {}, {**ref, "WR|stem": {"median": 0.0, "n": 1}})
    assert ps == {"release": -2.0, "stem": None}
    assert fm.focusPhase({"release": -0.5, "stem": -2.0, "finish": 1.0}) == "stem"
    assert fm.focusPhase({"release": None}) is None


def test_spearmanAndRule():
    x = np.arange(30.0)
    assert fm.spearman(x, x**3) == 1.0 and fm.spearman(x, -x) == -1.0
    assert np.isnan(fm.spearman(x, np.ones(30)))
    assert abs(fm.spearman(np.array([1, 1, 2, 2.0]), np.array([1, 2, 1, 2.0]))) < 1e-9  # ties
    b = fm.spearmanBoot(x, x + np.random.default_rng(0).normal(0, 3, 30), nboot=200)
    assert b["ci95"][0] > 0 and fm.q1Rule(b["rho"], b["ci95"])["fired"]
    assert not fm.q1Rule(0.29, [0.1, 0.5])["fired"] and not fm.q1Rule(0.5, [-0.1, 0.8])["fired"]
    assert fm.q1Rule(-0.4, [-0.6, -0.1])["fired"]


def test_clusterShareDiff():
    rng = np.random.default_rng(1)
    ids = np.repeat(np.arange(40), 10)
    flag = rng.random(400) < 0.3
    hit = rng.random(400) < np.where(flag, 0.7, 0.3)
    r = fm.clusterShareDiff(ids, flag, hit, nboot=300)
    assert r["n_flagged"] == flag.sum() and r["ci95"][0] > 0 and abs(r["diff"] - (hit[flag].mean() - hit[~flag].mean())) < 1e-9


def test_funnelCounts():
    f = fm.funnelCounts(["no_pass", None, None, "ball_out_before_runway", None], [None, "late_to_speed", None, None, "never_reached"])
    assert f["vertical_reps"] == 5 and f["excused"] == 2 and f["non_excused"] == 3 and f["flagged"] == 2
    assert f["flagged_by_cause"] == {"late_to_speed": 1, "never_reached": 1}
    assert abs(f["flagged_share_of_non_excused"] - 2 / 3) < 1e-9
