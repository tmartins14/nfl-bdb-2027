"""Figure 5 data: official forty vs tracked Combine top speed, Combine side only. POST-LOCK, DESCRIPTIVE.

Design: docs/task-history/2026-11-22-r2-same-forty-pairs.md, "Tyler: drop the pairs figure" (written before this ran).
Pool: same_forty_pair.buildPool (the 79 with an official forty and a usable clip). No Sunday value is read.
Run: PYTHONPATH=<worktree>/src:<worktree>/notebooks BDB_DATA_DIR=<raw dir> python notebooks/forty_vs_clip.py   ->   results/forty-vs-clip.json
"""

from typing import Any

import numpy as np

import same_forty_pair as sfp

LABEL = "post-lock, descriptive; Combine data only"
OUT_NAME = "forty-vs-clip"


def fitStats(forty: np.ndarray, top: np.ndarray) -> dict[str, float]:
    """Least-squares line top ~ forty, its correlation and the residual SD (n - 2)."""
    slope, icpt = np.polyfit(forty, top, 1)
    res = top - (icpt + slope * forty)
    return {"n": int(len(forty)), "r": float(np.corrcoef(forty, top)[0, 1]), "slope_ydps_per_s": float(slope),
            "intercept_ydps": float(icpt), "residual_sd_ydps": float(np.sqrt((res ** 2).sum() / (len(forty) - 2)))}


def pairGaps(pool: list[dict[str, Any]]) -> list[float]:
    """Top-speed gap (yd/s) of every same-forty pair, same rule as Figure 1 and the pairs test."""
    return [r["gap"] for r in sfp.eligiblePairs(pool)]


def run() -> None:
    import json

    from bowl.paths import resultsDir
    from bowl.results import writeResults

    pool, poolInfo = sfp.buildPool()
    pick = json.loads((resultsDir() / "same-forty-pair.json").read_text())["pick"]
    mark = {k: pick[k]["nfl_id"] for k in ("faster_clip", "slower_clip")}
    players = [{"nfl_id": p["nfl_id"], "name": p["name"], "position": p["position"], "draft_year": p["draft_year"],
                "official_forty_s": p["forty"], "mean_tracked_top_ydps": sfp.meanTop(p)} for p in pool]
    byPos = {}
    for pos in sorted({p["position"] for p in players}):
        q = [p for p in players if p["position"] == pos]
        byPos[pos] = fitStats(np.array([p["official_forty_s"] for p in q]), np.array([p["mean_tracked_top_ydps"] for p in q]))
    gaps = pairGaps(pool)
    payload = {"label": LABEL, "pool": poolInfo, "marked_pair": mark, "by_position": byPos,
               "same_forty_pairs": {"n": len(gaps), "median_gap_ydps": float(np.median(gaps)), "max_gap_ydps": float(max(gaps)),
                                    "n_gap_at_least_0p3": int(sum(g >= 0.3 for g in gaps))},
               "players": players}
    print("wrote", writeResults(OUT_NAME, sfp.r4(payload)).name)
    for pos, s in byPos.items():
        print(pos, "n", s["n"], "r", round(s["r"], 2), "resid sd", round(s["residual_sd_ydps"], 2))
    print("pairs", len(gaps), "median gap", round(float(np.median(gaps)), 2), "max", round(max(gaps), 2))


if __name__ == "__main__":
    run()
