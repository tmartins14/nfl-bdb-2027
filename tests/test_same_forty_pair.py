"""Tests for the pure functions in notebooks/same_forty_pair.py (synthetic, no data)."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
import same_forty_pair as sf


def player(pid: int, forty: float, tops: list[float], statuses: list[str] | None = None, pos: str = "WR", yr: int = 2024) -> dict:
    statuses = statuses or ["ok"] * len(tops)
    return {"nfl_id": pid, "name": f"P{pid}", "position": pos, "draft_year": yr, "forty": forty, "draft_overall_pick": None,
            "attempts": [{"idx": i, "event_id": f"e{i}", "attempt": i + 1, "status": s, "top": t} for i, (s, t) in enumerate(zip(statuses, tops, strict=True))]}


def test_eligibilityUsesWholeHundredthsPositionAndClass():
    a = player(1, 4.47, [11.0, 11.0])
    assert sf.isEligiblePair(a, player(2, 4.45, [10.0, 10.0]))
    assert not sf.isEligiblePair(a, player(2, 4.44, [10.0, 10.0]))
    assert not sf.isEligiblePair(a, player(2, 4.47, [10.0, 10.0], pos="TE"))
    assert not sf.isEligiblePair(a, player(2, 4.47, [10.0, 10.0], yr=2023))
    assert sf.fortyHundredths(4.35) == 435


def test_cleanPairNeedsAllOkAndNoOverlap():
    fast, slow = player(1, 4.4, [11.2, 11.3]), player(2, 4.4, [10.8, 10.9])
    assert sf.isCleanPair(fast, slow)
    assert not sf.isCleanPair(fast, player(2, 4.4, [10.8, 11.25]))  # overlapping attempts
    assert not sf.isCleanPair(player(1, 4.4, [11.2, 11.3], ["ok", "peak_at_end"]), slow)
    # a no_start attempt is not usable, so it does not spoil the pair
    assert sf.isCleanPair(player(1, 4.4, [11.2, 11.3, float("nan")], ["ok", "ok", "no_start"]), slow)


def test_pairRecordOrientsFastSlowAndGap():
    r = sf.pairRecord(player(1, 4.4, [10.0, 10.2]), player(2, 4.42, [11.0, 11.2]))
    assert r["fast"]["nfl_id"] == 2 and abs(r["gap"] - 1.0) < 1e-9 and r["forty_gap_hundredths"] == 2 and r["ids"] == (1, 2)


def test_rankByMedianDistanceBreaksTiesBySmallerFortyGapThenIds():
    mk = lambda gap, fg, ids: {"gap": gap, "forty_gap_hundredths": fg, "ids": ids}
    pairs = [mk(0.30, 0, (5, 6)), mk(0.10, 0, (1, 2)), mk(0.30, 2, (3, 4)), mk(0.10, 0, (0, 9)), mk(0.20, 1, (7, 8))]
    med = sf.medianGap(pairs)
    assert abs(med - 0.2) < 1e-12
    ranked = sf.rankByMedianDistance(pairs, med)
    assert ranked[0]["ids"] == (7, 8)
    assert [p["ids"] for p in ranked[1:]] == [(0, 9), (1, 2), (5, 6), (3, 4)]  # equal distance: forty gap 0 before 2, then ids


def test_eligiblePairsEnumeratesEachPairOnce():
    pool = [player(3, 4.40, [11, 11]), player(1, 4.41, [10, 10]), player(2, 4.60, [10, 10]), player(4, 4.40, [10, 10], yr=2023)]
    assert [p["ids"] for p in sf.eligiblePairs(pool)] == [(1, 3)]


def test_chooseAttemptClosestToMeanAndEarlierOnTies():
    p = player(1, 4.4, [11.06, 11.026])  # two attempts are always equidistant from their mean
    assert sf.chooseAttempt(p["attempts"])["idx"] == 0
    p = player(1, 4.4, [10.0, 10.9, 11.0, 12.0])
    assert sf.chooseAttempt(p["attempts"])["idx"] == 2  # mean 10.975
    p = player(1, 4.4, [10.0, 99.0, 12.0], ["ok", "no_start", "ok"])
    assert sf.chooseAttempt(p["attempts"])["idx"] == 0


def test_timeToFortyInterpolatesFromRunStartAndFlagsShortClips():
    dt = 0.1
    x = 10 + np.arange(0, 60) * 0.8  # 8 yd/s
    t, short = sf.timeToForty(x, 0, dt)
    assert not short and abs(t - 5.0) < 1e-9
    t, short = sf.timeToForty(x[:30], 0, dt)
    assert short and t is None
    t, short = sf.timeToForty(-x, 0, dt)  # direction does not matter
    assert not short and abs(t - 5.0) < 1e-9


def test_runStartIndexMatchesTrimConvention():
    s = np.array([0.0, 0.2, 0.4, 0.6, 1.2, 3.0])
    assert sf.runStartIndex(s) == 2  # last frame at or under 0.5 before the first frame at or over 1.0
    assert sf.runStartIndex(np.array([0.1, 0.2])) is None


def test_sha256BlockIsOrderIndependentAndSensitive():
    assert sf.sha256Block({"a": 1, "b": [1, 2]}) == sf.sha256Block({"b": [1, 2], "a": 1})
    assert sf.sha256Block({"a": 1}) != sf.sha256Block({"a": 2})


def test_wordingBranchCoversThreeCases():
    assert sf.wordingBranch(0.2, 0.01, 0.4) == "above_0"
    assert sf.wordingBranch(0.2, -0.1, 0.5) == "same_direction_spans_0"
    assert sf.wordingBranch(-0.2, -0.5, 0.1) == "other_direction"
    assert sf.wordingBranch(-0.2, -0.5, -0.1) == "other_direction"


def test_fillSentenceMatchesFixedWording():
    a = sf.fillSentence("above_0", "A", "B", 4.47, 4.46, 0.2003)
    assert a == ("Same stopwatch, different clip: A ran 4.47 and B 4.46, but A averaged 0.20 yd/s higher top speed across his "
                 "forty attempts, and on Sunday he reached higher peak speeds on vertical routes, on average.")
    assert sf.fillSentence("same_direction_spans_0", "A", "B", 4.4, 4.4, 0.2).endswith("on average, though not clearly at this many routes.")
    assert sf.fillSentence("other_direction", "A", "B", 4.4, 4.4, 0.2).endswith("yet B reached higher peak speeds on vertical routes, on average.")


def test_bootstrapGamesResamplesGameBlocks():
    z = np.array([1.0, 1.0, 3.0, 5.0])
    games = np.array([1, 1, 2, 3])
    d = sf.bootstrapGames(z, games, 500, np.random.default_rng(0))
    assert d.min() >= 1.0 and d.max() <= 5.0 and abs(d.mean() - z.mean()) < 0.5
    lo, hi = sf.percentileInterval(d)
    assert lo <= hi
