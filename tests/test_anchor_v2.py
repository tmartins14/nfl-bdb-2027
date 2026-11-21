"""Tests for the pure helpers in notebooks/anchor_v2.py (no data)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
import anchor_v2 as a2


def test_sortKeyOrder() -> None:
    base = {"recYards": 50, "margin": 1.0, "speedCarry": 0.5, "season": 2024, "week": 5, "gameId": 10, "playId": 10}
    rows = [("yards", {**base, "recYards": 60}), ("margin", {**base, "margin": 1.5}), ("carry", {**base, "speedCarry": 0.6}), ("season", {**base, "season": 2023}),
            ("week", {**base, "week": 4}), ("game", {**base, "gameId": 9}), ("play", {**base, "playId": 9}), ("base", base)]
    keys = [a2.sortKey(**kw) for _, kw in rows]
    assert [n for _, n in sorted(zip(keys, (n for n, _ in rows), strict=True))] == [n for n, _ in rows]


def test_sortKeyMarginFloatNoise() -> None:
    assert a2.sortKey(40, 0.7000000001, 0.5, 2024, 3, 1, 1) == a2.sortKey(40, 0.7, 0.5, 2024, 3, 1, 1)


def test_poolFilter() -> None:
    top = [{"name": "a", "speed_carry_ci95_game_bootstrap": [0.1, 0.5]}, {"name": "b", "speed_carry_ci95_game_bootstrap": [-0.03, 0.8]},
           {"name": "c", "speed_carry_ci95_game_bootstrap": [-0.5, -0.1]}, {"name": "d", "speed_carry_ci95_game_bootstrap": [0.2, 0.4]}]
    assert [r["name"] for r in a2.poolFromTable(top, 3)] == ["a", "c"]
    assert [r["name"] for r in a2.poolFromTable(top, 4)] == ["a", "c", "d"]
