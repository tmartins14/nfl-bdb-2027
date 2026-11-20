"""Tests for notebooks/film_queue.py on synthetic traces only (no data, no Combine-to-game join)."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
import film_queue as fq
import prereg_lock

PEAK = 9.0


def ramp(peak: float = PEAK, tau: float = 0.8, seconds: float = 6.0, cap: float | None = None) -> np.ndarray:
    """Speed (yd/s) at 10 Hz rising to `peak` with time constant tau; optional hard cap."""
    t = np.arange(0, int(seconds * 10)) * 0.1
    s = peak * (1 - np.exp(-t / tau))
    return np.minimum(s, cap) if cap is not None else s


def rep(game: np.ndarray | None = None, **kw) -> fq.Rep:
    """A clean targeted deep ball by default: game = ghost, ball out at 3.5 s, arrives at the end of a 4.4 s trace."""
    g = ramp()[:45] if game is None else game
    base = {"game_speed": g, "ghost_speed": ramp(), "target": True, "pass_length": 30.0, "sideline_yd": 15.0,
            "t_forward": 3.5, "t_arrived": (len(g) - 1) * 0.1, "pass_result": "C", "dropback_s": 2.5}
    base.update(kw)
    return fq.Rep(**base)


def test_alignOnDistance():
    """Aligned traces share a distance grid; a slower game start shows as a positive gap and a later time at the same distance."""
    al = fq.alignTraces(ramp(tau=1.6)[:50], ramp())
    assert al["dist"][0] == 0 and np.all(np.diff(al["dist"]) > 0)
    assert al["gap"][10] > 0 and al["game_t"][10] > al["ghost_t"][10]
    same = fq.alignTraces(ramp(), ramp())
    assert np.allclose(same["gap"], 0)
    assert len(fq.alignTraces(np.zeros(5), ramp())["dist"]) == 0


def test_clean_rep_is_neither_excused_nor_flagged():
    r = rep()
    assert fq.excuseReason(r) is None
    assert fq.causeTag(r) is None


def test_excuse_no_pass():
    assert fq.excuseReason(rep(t_forward=None, t_arrived=None)) == "no_pass"
    assert fq.excuseReason(rep(pass_result="S")) == "no_pass"
    assert fq.excuseReason(rep(pass_result="R")) == "no_pass"
    assert fq.excuseReason(rep(target=False, dropback_s=fq.LONG_DROPBACK_S + 0.1)) == "no_pass"
    assert fq.excuseReason(rep(target=True, dropback_s=fq.LONG_DROPBACK_S + 0.1)) is None


def test_excuse_ball_out_before_runway():
    t95 = fq.ghostTimeToTop(ramp())
    assert fq.excuseReason(rep(t_forward=t95 + fq.STANCE_ALLOW_S - 0.05)) == "ball_out_before_runway"
    assert fq.excuseReason(rep(t_forward=t95 + fq.STANCE_ALLOW_S + 0.05)) is None


def test_excuse_play_over_elsewhere():
    """Not the target and the ball left before his own peak."""
    assert fq.excuseReason(rep(target=False, t_forward=3.5)) == "play_over_elsewhere"  # peak is at the end (4.4 s)
    assert fq.excuseReason(rep(target=False, t_forward=3.5, game=ramp(seconds=3.6))) is None  # peak at 3.5 s, ball not before it


def test_excuse_back_shoulder_timing():
    assert fq.excuseReason(rep(pass_length=fq.SHORT_GO_PASS_LENGTH_YD - 1)) == "back_shoulder_timing"
    assert fq.excuseReason(rep(pass_length=fq.SHORT_GO_PASS_LENGTH_YD - 1, route="POST")) is None  # short-GO rule is GO only
    assert fq.excuseReason(rep(sideline_yd=fq.SIDELINE_YD)) == "back_shoulder_timing"
    slow = ramp()[:45].copy()
    slow[-5:] = 0.7 * slow.max()
    assert fq.excuseReason(rep(game=slow)) == "back_shoulder_timing"
    assert fq.excuseReason(rep(target=False, pass_length=5.0, sideline_yd=1.0, t_forward=4.4)) is None  # needs the target


def test_excuse_te_chip_release():
    held = np.concatenate([np.full(10, 1.0), ramp()[:40]])
    assert fq.excuseReason(rep(game=held, position="TE", t_forward=4.0)) == "te_chip_release"
    assert fq.excuseReason(rep(game=held, position="WR", t_forward=4.0)) is None
    assert fq.excuseReason(rep(position="TE")) is None


def test_cause_late_to_speed():
    r = rep(game=ramp(tau=1.6)[:50])
    al = fq.alignTraces(r.game_speed, r.ghost_speed)
    assert fq.gapOpenDist(al) <= fq.LATE_GAP_DIST_YD
    assert fq.causeTag(r) == fq.LATE


def test_cause_dropped_before_ball():
    g = ramp()[:45].copy()
    g[25:36] = np.linspace(g[25], 0.7 * g[25], 11)
    g[36:] = 0.7 * g[25]
    r = rep(game=g, target=False, t_forward=3.5)
    assert fq.excuseReason(r) is None
    assert fq.causeTag(r) == fq.DROPPED


def test_cause_never_reached():
    r = rep(game=ramp(cap=8.0)[:45], target=True)
    assert fq.excuseReason(r) is None
    assert fq.causeTag(r) == fq.NEVER


def test_stance_allowance_hides_early_gap():
    """A gap that exists only inside the stance allowance distance is not read."""
    al = {"dist": np.arange(0, 12, fq.GRID_YD), "gap": np.zeros(24)}
    al["gap"][:3] = 5.0
    assert fq.gapOpenDist(al) is None
    al["gap"][8:12] = 2.0  # opens at 4 yd and persists
    assert fq.gapOpenDist(al) == 4.0


def test_queue_ordering_and_caps():
    # six late-to-speed reps with different peaks, a mix of routes, one clean best rep, two excused reps
    reps = []
    for i, p in enumerate([8.4, 8.0, 8.8, 7.6, 8.2, 8.6]):
        reps.append(rep(game=ramp(peak=p, tau=1.6)[:50], play=(1, i), median_peak=9.0, route="GO"))
    reps.append(rep(play=(2, 0), median_peak=9.0))  # clean
    reps.append(rep(play=(3, 0), pass_result="S", median_peak=9.0))  # excused
    reps.append(rep(game=ramp(peak=7.0)[:45], play=(3, 1), t_forward=None, t_arrived=None, median_peak=9.0))  # excused, lowest peak
    q = fq.buildQueue(reps)
    kinds = [e["kind"] for e in q]
    assert kinds == ["flagged"] * fq.MAX_FLAGGED + ["best", "excused"]
    flagged = [e["play"][1] for e in q if e["kind"] == "flagged"]
    assert flagged == [3, 1, 4, 0]  # peaks 7.6, 8.0, 8.2, 8.4: lowest vs own median first, capped at 4
    assert next(e for e in q if e["kind"] == "best")["play"] == [2, 0]
    assert next(e for e in q if e["kind"] == "excused")["play"] == [3, 1]
    assert all(e["cause"] == fq.LATE for e in q if e["kind"] == "flagged")


def test_queue_tiebreaks_go_then_target_then_third_down():
    mk = lambda i, **kw: rep(game=ramp(tau=1.6)[:50], play=(1, i), median_peak=9.0, **kw)
    reps = [mk(0, route="POST", target=True), mk(1, route="GO", target=False, t_forward=4.9, t_arrived=4.9),
            mk(2, route="POST", target=True, down=3), mk(3, route="POST", target=False, t_forward=4.9, t_arrived=4.9, down=3)]
    order = [e["play"][1] for e in fq.buildQueue(reps) if e["kind"] == "flagged"]
    assert order == [1, 2, 0, 3] or order[0] == 1  # GO first
    assert order.index(2) < order.index(0)  # same route class: 3rd down breaks the tie among targeted
    assert order.index(0) < order.index(3)  # targeted before untargeted


def test_queue_small_and_empty():
    assert fq.buildQueue([]) == []
    q = fq.buildQueue([rep(play=(1, 1))])
    assert [e["kind"] for e in q] == ["best"]


def test_rolling_window():
    by = {(2024, 5): [rep()], (2024, 4): [rep()], (2024, 3): [rep()], (2024, 2): [rep()]}
    got, rolling = fq.rollingReps(by, 2024, 5)
    assert rolling and len(got) == 3  # weeks 3-5
    by[(2024, 5)] = [rep(), rep(), rep()]
    got, rolling = fq.rollingReps(by, 2024, 5)
    assert not rolling and len(got) == 3


def _rows(rng: np.random.Generator, props: np.ndarray, per_half: int = 20) -> list[tuple[int, int, str | None]]:
    rows = []
    for pid, p in enumerate(props):
        for wk in range(1, 2 * per_half + 1):
            rows.append((pid, wk, fq.LATE if rng.random() < p else None))
    return rows


def test_repeatability_repeats_branch():
    rng = np.random.default_rng(1)
    out = fq.repeatability(_rows(rng, np.linspace(0.05, 0.95, 40)), nboot=300)
    assert out["n_players"] == 40
    assert out["reliability_SB"] >= fq.REPEAT_STRONG and out["ci95_SB"][0] > 0
    assert out["wording"] == fq.WORDING_REPEAT


def test_repeatability_does_not_repeat_branch():
    rng = np.random.default_rng(2)
    out = fq.repeatability(_rows(rng, np.full(40, 0.5), per_half=6), nboot=300)
    assert out["wording"] == fq.WORDING_NOT_REPEAT


def test_repeat_wording_rule_edges():
    assert fq.repeatWording(0.3, 0.01) == fq.WORDING_REPEAT
    assert fq.repeatWording(0.29, 0.2) == fq.WORDING_NOT_REPEAT
    assert fq.repeatWording(0.8, 0.0) == fq.WORDING_NOT_REPEAT
    assert fq.repeatWording(float("nan"), float("nan")) == fq.WORDING_NOT_REPEAT


def test_repeatability_min_reps_per_half_and_splits():
    rows = [(1, w, None) for w in range(1, 8)]  # 4 odd, 3 even: below 5 per half
    assert fq.repeatability(rows, nboot=10)["n_players"] == 0
    rng = np.random.default_rng(3)
    early = fq.repeatability(_rows(rng, np.linspace(0.1, 0.9, 12), per_half=10), "earlyLate", nboot=50)
    assert early["n_players"] == 12 and early["split"] == "earlyLate"


def _medianRep(peak: float, week: int, **kw) -> fq.Rep:
    """Rep whose ghost equals its own game trace, so only the median queue can flag it."""
    g = ramp(peak=peak)[:45]
    return fq.Rep(game_speed=g, ghost_speed=g.copy(), target=True, pass_length=30.0, sideline_yd=15.0, t_forward=3.5,
                  t_arrived=4.4, pass_result="C", dropback_s=2.5, week=week, play=(week, kw.pop("i", 0)), **kw)


def test_ghostVsMedian_uses_prior_weeks_only():
    prior = [_medianRep(9.0, w) for w in (1, 2, 3)]
    low = _medianRep(7.5, 5)
    future = [_medianRep(3.0, w, i=j) for w in (6, 7, 8) for j in (0,)]
    for f in future:
        f.t_forward = None  # excused (no pass), so only the week-5 rep can be flagged
        f.t_arrived = None
    out = fq.ghostVsMedian(prior + [low] + future)
    assert out["overall"]["n_median_only"] == 1 and out["overall"]["n_ghost_only"] == 0
    assert out["overall"]["share_differ"] == 1.0
    # direct check of the reference: the future reps never enter a prior-only median
    assert fq.ownRouteMedian(low, prior + [low] + future, priorOnly=True) == (pytest.approx(fq.gamePeak(prior[0])), 3)
    # and with a pure-future change nothing about week 5 moves
    for f in future:
        f.game_speed = ramp(peak=20.0)[:45]
    assert fq.ownRouteMedian(low, prior + [low] + future, priorOnly=True) == (pytest.approx(fq.gamePeak(prior[0])), 3)


def test_ghostVsMedian_needs_min_prior_reps_and_counts_rookie_weeks():
    reps = [_medianRep(9.0, 1, rookie=True), _medianRep(9.0, 2, rookie=True), _medianRep(7.0, 3, rookie=True),
            _medianRep(7.0, 6, rookie=True)]
    out = fq.ghostVsMedian(reps)
    assert out["overall"]["n_median_only"] == 1  # only week 6 is flagged; week 3 has 2 prior reps, so no reference and no flag
    assert out["rookie_player_weeks"] == 4
    assert out["rookie_player_weeks_no_reference"] == 3  # weeks 1, 2, 3 have < 3 prior reps; week 6 has 3
    assert out["rookie_player_weeks_no_reference_weeks_1_to_4"] == 3
    assert out["rookie_player_weeks_weeks_1_to_4"] == 3
    assert out["rookie_weeks_1_to_4"]["n_reps"] == 3


def test_ghostVsMedian_empty_share_is_none():
    assert fq.ghostVsMedian([])["overall"]["share_differ"] is None


def test_main_refuses_without_env(monkeypatch):
    monkeypatch.delenv(prereg_lock.LOCK_ENV, raising=False)
    monkeypatch.setattr(sys, "argv", ["film_queue.py"])
    with pytest.raises(SystemExit, match="not set"):
        fq.main()


def test_refuses_when_marker_missing(monkeypatch, tmp_path):
    """Env set but no lock marker: both main and runPostLock refuse before touching any data."""
    monkeypatch.setenv(prereg_lock.LOCK_ENV, "1")
    monkeypatch.setattr(prereg_lock, "LOCK_FILE", tmp_path / "missing.lock")
    monkeypatch.setattr(sys, "argv", ["film_queue.py"])
    with pytest.raises(SystemExit, match="does not exist"):
        fq.main()
    with pytest.raises(SystemExit, match="does not exist"):
        fq.runPostLock()


def test_runPostLock_refuses_without_env(monkeypatch):
    monkeypatch.delenv(prereg_lock.LOCK_ENV, raising=False)
    with pytest.raises(SystemExit, match="not set"):
        fq.runPostLock()


def test_meanGhost_is_the_mean_not_the_fastest():
    fast, slow = ramp(peak=9.0), ramp(peak=8.0)
    g = fq.meanGhost([fast, slow])
    assert 8.3 < g.max() < 8.7  # between the two attempts' peaks, not the faster one
    assert np.allclose(fq.meanGhost([fast, fast])[10:40], fast[10:40], atol=0.1)


def test_noise_floor_and_threshold_rule():
    a, b = ramp(peak=9.0, seconds=6.0), ramp(peak=9.0, seconds=6.0) + 0.2
    out = fq.attemptSdAtDistance({1: [a, b], 2: [a, b], 3: [a]})
    assert out["n_players"] == 2  # one-attempt player is skipped
    assert 0.1 < out["floor"] < 0.2
    assert fq.gapThresholdFromFloor(0.063) == 1.0  # minimum binds
    assert fq.gapThresholdFromFloor(0.8) == 1.6


def test_band_orders_around_mean():
    att = [ramp(peak=8.0), ramp(peak=9.0, tau=0.9), ramp(peak=8.5, tau=0.7)]
    b = fq.ghostBand(att)
    assert np.all(b["lo"] <= b["mean"] + 1e-9) and np.all(b["mean"] <= b["hi"] + 1e-9)
    assert np.all(b["lo"][5:] < b["hi"][5:])
    assert b["dist"][0] == 0


def test_above_ceiling_chip_margin():
    top = fq.gamePeak(rep())
    assert not fq.aboveCeiling(rep())  # no ceiling known
    assert fq.aboveCeiling(rep(ceiling_yps=top - fq.CEILING_MARGIN_YPS))
    assert not fq.aboveCeiling(rep(ceiling_yps=top - fq.CEILING_MARGIN_YPS + 0.01))
    assert "above Combine best" in fq.contextChips(rep(ceiling_yps=top - 1.0))


def test_chip_never_changes_flags_or_excuses():
    for kw in ({}, {"game": ramp(tau=1.6)[:50]}, {"pass_result": "S"}):
        a = fq.assess(rep(**kw))
        b = fq.assess(rep(ceiling_yps=0.0, **kw))
        assert a == b


def test_best_slot_prefers_above_ceiling():
    low_ceiling = rep(game=ramp(peak=8.0)[:45], ghost_speed=ramp(peak=8.0), play=(1, 1), median_peak=8.0, ceiling_yps=7.0)  # above ceiling, modest vs norm
    high_vs_norm = rep(play=(1, 2), median_peak=5.0, ceiling_yps=20.0)  # best vs own norm, not above ceiling
    q = fq.buildQueue([high_vs_norm, low_ceiling])
    assert next(e for e in q if e["kind"] == "best")["play"] == [1, 1]
    # flags are unaffected by the chip
    assert [e["kind"] for e in q] == ["best"]


def test_above_ceiling_summary_and_calibration_read():
    reps = [rep(nfl_id=i, ceiling_yps=1.0 if i < 3 else 50.0, season=2024) for i in range(4)]
    out = fq.aboveCeilingSummary(reps)
    assert out["overall"]["share_players"] == 0.75 and out["read_chip_as_calibration"] is True
    assert out["by_position"]["WR"]["n_reps"] == 4 and "2024" in out["by_season"]
    assert out["caveat"] == fq.CALIBRATION_CAVEAT
