"""Tests for notebooks/forty_vs_clip.py (synthetic, no data)."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
import forty_vs_clip as fvc


def testFitStatsRecoversLineAndResidualSd() -> None:
    forty = np.array([4.3, 4.4, 4.5, 4.6])
    top = 30.0 - 4.0 * forty + np.array([0.1, -0.1, -0.1, 0.1])
    s = fvc.fitStats(forty, top)
    assert s["n"] == 4 and s["r"] < -0.9
    assert abs(s["slope_ydps_per_s"] + 4.0) < 1e-9
    assert abs(s["residual_sd_ydps"] - np.sqrt(0.04 / 2)) < 1e-9


def testPairGapsUseTheSameFortyRule() -> None:
    def pl(pid: int, forty: float, top: float) -> dict:
        return {"nfl_id": pid, "name": f"P{pid}", "position": "WR", "draft_year": 2024, "forty": forty,
                "draft_overall_pick": None, "attempts": [{"idx": 0, "event_id": "e", "attempt": 1, "status": "ok", "top": top}]}
    gaps = fvc.pairGaps([pl(1, 4.40, 11.0), pl(2, 4.42, 11.4), pl(3, 4.45, 12.0)])
    assert len(gaps) == 1 and abs(gaps[0] - 0.4) < 1e-9
