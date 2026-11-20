"""Tests for the pure functions in notebooks/queue_validity.py and notebooks/writeup_numbers.py on synthetic traces (no data)."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
import film_meter as fm
import film_queue as fq
import queue_validity as qv
import writeup_numbers as wn


def ramp(peak: float = 9.0, tau: float = 0.8, seconds: float = 6.0) -> np.ndarray:
    t = np.arange(0, int(seconds * 10)) * 0.1
    return peak * (1 - np.exp(-t / tau))


def rep(game: np.ndarray, **kw) -> fq.Rep:
    base = {"game_speed": game, "ghost_speed": ramp(), "t_forward": 3.5, "t_arrived": (len(game) - 1) * 0.1}
    base.update(kw)
    return fq.Rep(**base)


def test_phaseGameSpeedsSameCellsAsGapsAndRecoversGameMean():
    g = np.full(60, 6.0)
    r = rep(g)
    gs, gp = qv.phaseGameSpeeds(r), fm.phaseGaps(r)
    assert set(gs) == set(gp) == {"release", "stem", "finish"}
    assert all(abs(v - 6.0) < 1e-9 for v in gs.values())
    assert qv.phaseGameSpeeds(rep(g, route="WHEEL")) == {}


def test_trimToRunStartsAtFirstFrameAtOrAboveOneAndShiftsThrow():
    g = np.concatenate([np.full(5, 0.2), np.full(50, 6.0)])
    t = qv.trimToRun(rep(g, t_forward=3.5))
    assert t is not None and t.game_speed[0] == 6.0 and len(t.game_speed) == 50
    assert abs(t.t_forward - 3.0) < 1e-9 and t.ghost_speed[0] >= 1.0
    assert qv.trimToRun(rep(np.full(40, 0.3))) is None


def test_scoredCountsUsesReleaseAndFinishOnly():
    assert qv.scoredCounts({"release": "behind", "stem": "behind", "finish": "on_pace"}) == (1, 2)
    assert qv.scoredCounts({"release": None, "stem": "behind", "finish": None}) == (0, 0)


def test_halfSharesNeedsFiveScoredRepsPerHalfAndPoolsCells():
    ids = np.array([1] * 12 + [2] * 4)
    weeks = np.array([1, 2] * 6 + [1, 2, 3, 4])
    hit, base = np.ones(16), np.full(16, 2.0)
    hit[:6] = 0
    out = qv.halfShares(ids, weeks, hit, base)
    assert set(out) == {1}  # player 2 has only 2 reps per half
    assert abs(out[1][0] - hit[[0, 2, 4, 6, 8, 10]].sum() / 12) < 1e-9  # odd weeks: 6 reps, 12 cells, 0 behind in the first 6 reps pooled


def test_pairedReliabilityRecoversHighAndZeroAndDifference():
    rng = np.random.default_rng(1)
    a = rng.normal(size=40)
    halves = {"G": (a, a + rng.normal(scale=0.2, size=40)), "C": (a, rng.normal(size=40))}
    res = qv.pairedReliability(halves, nboot=300)
    assert res["n_players"] == 40 and res["G"]["reliability_SB"] > 0.9 and abs(res["C"]["reliability_SB"]) < 0.6
    assert res["C_minus_G"]["diff"] < 0 and res["G"]["ci95_SB"][0] <= res["G"]["reliability_SB"] <= res["G"]["ci95_SB"][1]


def test_queueWordingBranchesAndAppendedSentences():
    ok = (0.6, 0.1, 0.8)
    w = qv.queueWording(ok, ok, 35, 0.1, [-0.2, 0.3])
    assert w["branch"] == "G_and_C_pass" and "stable from week to week" in w["final_wording"] and "Combine clip" not in w["final_wording"]
    w = qv.queueWording((0.6, -0.1, 0.8), ok, 35, 0.4, [0.1, 0.6])
    assert w["branch"] == "C_passes_G_fails" and "Combine curve" in w["final_wording"] and "Combine clip started" in w["final_wording"]
    w = qv.queueWording((0.6, 0.02, 0.8), (0.62, -0.06, 0.8), 35, 0.09, [-0.15, 0.32])
    assert w["branch"] == "otherwise" and w["final_wording"].startswith(qv.W_AID) and w["cut_describes_the_player_sentences"]
    assert qv.queueWording((0.2, 0.1, 0.8), (0.2, 0.1, 0.8), 35, 0.0, [-0.1, 0.1])["branch"] == "otherwise"


def test_runwayMarginsTimeSignMatchesExcusedTest():
    ghost = ramp()
    tTop = fq.ghostTimeToTop(ghost)
    early = wn.runwayMargins(ghost, ghost, tTop + 0.1)
    late = wn.runwayMargins(ghost, ghost, tTop + 1.0)
    assert early["time_margin_s"] < 0 < late["time_margin_s"]
    assert (fq.excuseReason(rep(ghost, t_forward=tTop + 0.1)) == "ball_out_before_runway") and fq.excuseReason(rep(ghost, t_forward=tTop + 1.0)) != "ball_out_before_runway"
    assert wn.runwayMargins(ghost, ghost, None)["yards_margin"] is None
    assert wn.histogram1yd(np.array([-0.5, 0.2, 0.9, 2.1]))["count"] == [1, 2, 0, 1]


def test_pacerTraceUsesPhaseMedianAndArrivalMargin():
    ref = {f"WR|{p}": {"median": -1.0, "n": 10} for p in ("release", "stem", "finish")}
    r = rep(ramp()[:45], position="WR")
    tr = wn.pacerTrace(r, ref)
    assert np.all(np.diff(tr["pacer_t"]) > 0) and np.all(tr["pace"] >= wn.PACE_FLOOR_YPS)
    far = tr["dist"] > 12
    assert np.allclose(tr["pace"][far], np.maximum(fq._onGrid(ramp(), tr["dist"], fq.DT_S)[0][far] - 1.0, wn.PACE_FLOOR_YPS))
    zero = {k: {"median": 0.0, "n": 1} for k in ref}
    m = wn.arrivalMargin(r, wn.pacerTrace(r, zero, floor=0.05))  # pacer = his own forty from the snap: game = ghost -> margin ~ 0
    assert abs(m["margin_yd"]) < 0.3 and not m["extrapolated"]


def test_selectHeroRule():
    def row(i, nfl, wk, pat, peer, rookie=True, pos="WR", route="GO"):
        return {"id": i, "nfl_id": nfl, "season": 2024, "week": wk, "game": 1, "play": wk, "rookie": rookie, "position": pos, "route": route,
                "bin": dict(zip(("release", "stem", "finish"), pat, strict=True)), "peer": dict(zip(("release", "stem", "finish"), peer, strict=True))}
    P, S = ("on_pace", "on_pace", "behind"), ("on_pace", "on_pace", "ahead")
    rows = [row(f"a{k}", 9, k, P, (0, 0, -2 + 0.1 * k)) for k in range(1, 4)] + [row(f"o{k}", 5, k, P, (0, 0, -2)) for k in range(4)]
    rows += [row(f"s{k}", 9, k, S, (0, 0, 2)) for k in range(1, 3)] + [row("v", 8, 1, P, (0, 0, -2), rookie=False)]
    rows += [row("z", 9, 1, ("on_pace",) * 3, (0, 0, 0))]
    out = wn.selectHero(rows, nNext=2)
    assert out["rookie_wr_nfl_id"] == 9 and out["pick"]["pattern"] == list(P) and not out["fell_back"]
    assert out["pick"]["id"] == "a1" and len(out["next"]) == 2  # pattern median finish is -2; his reps sit at -1.9, -1.8, -1.7
