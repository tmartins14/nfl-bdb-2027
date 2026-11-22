"""Tests for the Figure 6 rep-pick rule (notebooks/fig6_pick.py)."""

import fig6_pick as fp


def rep(bins: dict, peer: dict, game: int = 1, play: int = 1, target: bool = True, arrived: bool = True) -> dict:
    return {"bins": bins, "peer": peer, "game_id": game, "play_id": play, "target": target, "arrived": arrived}


def testWorstPhaseUsesShareAndRouteOrderOnTies() -> None:
    bins = [{"release": "behind", "finish": "on_pace"}, {"release": "on_pace", "finish": "behind"}]
    assert fp.worstPhase(bins) == "release"  # 1/2 each: route order wins
    bins.append({"release": "on_pace", "stem": "behind", "finish": "on_pace"})
    assert fp.worstPhase(bins) == "stem"  # 1/1 beats 1/3


def testPickPrefersMoreBehindThenBiggerShortfallThenEarliest() -> None:
    a = rep({"stem": "behind", "finish": "behind"}, {"stem": -1.2, "finish": -2.0}, game=5)
    b = rep({"stem": "on_pace", "finish": "behind"}, {"stem": 0.0, "finish": -5.0}, game=1)
    c = rep({"stem": "behind", "finish": "behind"}, {"stem": -1.0, "finish": -3.0}, game=9)
    d = rep({"stem": "behind", "finish": "behind"}, {"stem": -1.0, "finish": -3.0}, game=2)
    ranked = fp.choose([a, b, c, d], "finish", needTarget=True)
    assert ranked == [d, c, a, b]


def testChooseFiltersTargetAndArrival() -> None:
    noTarget = rep({"finish": "behind"}, {"finish": -2.0}, target=False)
    noArrival = rep({"finish": "behind"}, {"finish": -2.0}, arrived=False)
    assert fp.choose([noTarget, noArrival], "finish", needTarget=True) == []
    assert fp.choose([noTarget, noArrival], "finish", needTarget=False) == [noTarget]


def testRuleTextAndCaptionFollowPlayerAndSeason() -> None:
    assert fp.captionClause("Xavier Legette") == "Legette and this rep were chosen after his results were seen."
    assert fp.captionClause("Jalen McMillan").startswith("McMillan and this rep")
    t = fp.ruleText("Jalen McMillan", 2024)
    assert "Jalen McMillan's 2024 scored vertical reps" in t and "scored 2024 parts" in t
