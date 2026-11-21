"""Pure helpers in notebooks/qeA_consequence.py."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
from qeA_consequence import fillSentence, nearestDefenderDist, verdictRow, winsorise


def testVerdictRow() -> None:
    assert verdictRow(0.05, 0.9) == "P1"
    assert verdictRow(-0.1, 0.5) == "P2"
    assert verdictRow(-0.1, 0.2) == "P3"
    assert verdictRow(-0.5, -0.1) == "P4"


def testFillSentence() -> None:
    s = fillSentence("P2", 0.054, -0.147, 0.251, 59)
    assert "59 players" in s and "r 0.05" in s


def testWinsoriseAndDistance() -> None:
    assert winsorise(np.array([0.0, 5.0, 10.0]), 1.0, 9.0).tolist() == [1.0, 5.0, 9.0]
    assert nearestDefenderDist(0, 0, np.array([3.0, 1.0]), np.array([4.0, 0.0])) == 1.0
