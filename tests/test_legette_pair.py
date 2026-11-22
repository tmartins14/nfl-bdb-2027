"""Tests for the partner filter and pick ordering in notebooks/legette_pair.py (synthetic, no data)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
import legette_pair as lp


def player(pid: int, forty: float, tops: list[float], statuses: list[str] | None = None, pos: str = "WR", yr: int = 2024) -> dict:
    statuses = statuses or ["ok"] * len(tops)
    return {"nfl_id": pid, "name": f"P{pid}", "position": pos, "draft_year": yr, "forty": forty, "draft_overall_pick": None,
            "attempts": [{"idx": i, "event_id": f"e{i}", "attempt": i + 1, "status": s, "top": t} for i, (s, t) in enumerate(zip(statuses, tops, strict=True))]}


LG = lambda: player(lp.LEGETTE_ID, 4.39, [11.4, 11.5])


def test_partnerFilterUsesTwoHundredthsPositionAndClass():
    pool = [LG(), player(1, 4.37, [10, 10]), player(2, 4.41, [10, 10]), player(3, 4.36, [10, 10]), player(4, 4.42, [10, 10]),
            player(5, 4.39, [10, 10], pos="TE"), player(6, 4.39, [10, 10], yr=2023)]
    assert [p["nfl_id"] for p in lp.legettePartners(pool)] == [1, 2]  # 4.37 and 4.41 in; 4.36, 4.42, other position/class out


def test_cleanNeedsLegetteSlowestAbovePartnerFastestAndAllOk():
    assert lp.isLegetteClean(LG(), player(1, 4.39, [10.8, 10.9]))
    assert not lp.isLegetteClean(LG(), player(1, 4.39, [10.8, 11.45]))  # overlap
    assert not lp.isLegetteClean(LG(), player(1, 4.39, [10.8, 10.9], ["ok", "peak_at_end"]))
    assert not lp.isLegetteClean(LG(), player(1, 4.39, [11.8, 11.9]))  # partner faster: not the rule's orientation


def test_pickTakesLargestMeanTopGapAmongCleanPairs():
    pool = [LG(), player(1, 4.39, [11.0, 11.1]), player(2, 4.39, [10.4, 10.5]), player(3, 4.39, [9.0, 9.1], ["ok", "peak_at_end"])]
    row, fallback = lp.pickPartner(pool)
    assert row["partner"]["nfl_id"] == 2 and not fallback  # 3 has the biggest gap but is not clean


def test_tiesGoToSmallerFortyGapThenLowerId():
    pool = [LG(), player(7, 4.39, [10.4, 10.5]), player(5, 4.41, [10.4, 10.5]), player(6, 4.39, [10.4, 10.5])]
    ranked = lp.pickOrder(lp.candidateRows(pool))
    assert [r["partner"]["nfl_id"] for r in ranked] == [6, 7, 5]  # equal gap: forty gap 0 before 2, then lower id


def test_fallbackDropsCleanConditionWhenNoCleanPair():
    pool = [LG(), player(1, 4.39, [10.0, 10.1], ["ok", "peak_at_end"]), player(2, 4.40, [11.3, 11.6])]  # 2 overlaps
    row, fallback = lp.pickPartner(pool)
    assert fallback and row["partner"]["nfl_id"] == 1
    assert lp.pickPartner([LG()])[0] is None
