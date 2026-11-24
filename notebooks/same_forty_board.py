"""Change 3, the same-forty board: every Combine-tracked WR and TE ranked by clip top speed vs what his forty predicts.

Design: docs/task-history/2026-11-24-r5-ghost-board.md ("Change 3"), written before this ran. COMBINE DATA ONLY; descriptive.
Pool: WR and TE with an official forty and >= 1 usable attempt (status ok or peak_at_end, sc.USABLE), classes 2023-25.
Residual: mean usable top speed minus the within-position least-squares line on the forty (forty_vs_clip.fitStats),
fitted on the whole pool per position. Rank 1 = largest residual. The only Sunday-side read is the yes/no flag for
membership in the 79 (speed_carry_stage2 population, route COUNTS only, id-set hash checked as same_forty_pair.buildPool).
Run: PYTHONPATH=<worktree>/src:<worktree>/notebooks BDB_DATA_DIR=<raw dir> python notebooks/same_forty_board.py  ->  results/same-forty-board.json
"""

import sys
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import speed_carry_stage2 as sc
import viability_sg_check as vs
from forty_vs_clip import fitStats
from prereg_lock import readLock, requireHash

from bowl.paths import rawDataDir
from bowl.results import writeResults

POSITIONS = ["WR", "TE"]
CLASSES = [2023, 2024, 2025]
LABEL = "Combine data only; descriptive"
OUT_NAME = "same-forty-board"


def boardRows(players: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Residual and within-position rank (1 = highest residual) for each player.

    Each player dict needs nfl_id, position, forty and tops (usable top speeds); extra keys are kept.
    Positions with fewer than 3 players are skipped (the fit needs n - 2 > 0).
    """
    out: list[dict[str, Any]] = []
    for pos in sorted({p["position"] for p in players}):
        grp = sorted((p for p in players if p["position"] == pos), key=lambda p: p["nfl_id"])
        if len(grp) < 3:
            continue
        forty = np.array([p["forty"] for p in grp], dtype=float)
        top = np.array([float(np.mean(p["tops"])) for p in grp])
        fit = fitStats(forty, top)
        res = top - (fit["intercept_ydps"] + fit["slope_ydps_per_s"] * forty)
        order = sorted(range(len(grp)), key=lambda i: (-round(float(res[i]), 9), grp[i]["nfl_id"]))
        rank = {i: r + 1 for r, i in enumerate(order)}
        for i, p in enumerate(grp):
            out.append({**{k: v for k, v in p.items() if k != "tops"}, "n_usable_attempts": len(p["tops"]),
                        "mean_clip_top_speed_ydps": float(top[i]), "residual_ydps": float(res[i]), "rank_in_position": rank[i]})
    return sorted(out, key=lambda r: (r["position"], r["rank_in_position"]))


def buildPlayers() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Wide pool (all WR/TE with a forty and a usable attempt) plus the 79-membership flag."""
    meta, _, _, af = vs.loadCombine()
    names = pl.read_csv(rawDataDir() / "players.csv", null_values=["NA"]).select("nfl_id", pl.col("display_name").alias("name"))
    meta = (meta.filter(pl.col("combine_position").is_in(POSITIONS) & pl.col("draft_year").is_in(CLASSES) & pl.col("forty").is_not_null())
            .join(names, on="nfl_id", how="left"))
    use = (af.filter(pl.col("status").is_in(list(sc.USABLE)))
           .group_by("nfl_id").agg(pl.col("top").alias("tops")))
    ft = sc.featureTable()
    prim = sc.population(ft, sc.routeCounts(sc.verticalRoutes(withValues=False)))  # route COUNTS only
    requireHash(readLock(), "carry_idset_sha256", sc.idsetSha(prim["nfl_id"].to_list()))
    in79 = set(prim["nfl_id"].to_list())
    players = [{"nfl_id": int(r["nfl_id"]), "name": r["name"], "position": r["combine_position"], "class": int(r["draft_year"]),
                "official_forty_s": float(r["forty"]), "forty": float(r["forty"]), "tops": [float(t) for t in r["tops"]],
                "in_sunday_sample": int(r["nfl_id"]) in in79}
               for r in meta.join(use, on="nfl_id", how="inner").sort("nfl_id").iter_rows(named=True)]
    return players, {"primary_n": prim.height, "id_set_hash_checked": True}


def run() -> None:
    players, info = buildPlayers()
    rows = boardRows(players)
    for r in rows:
        r.pop("forty")
    fits: dict[str, Any] = {}
    counts: dict[str, Any] = {}
    for pos in POSITIONS:
        g = [p for p in players if p["position"] == pos]
        fits[pos] = fitStats(np.array([p["forty"] for p in g]), np.array([np.mean(p["tops"]) for p in g]))
        counts[pos] = {"n": len(g), "in_sunday_sample": sum(p["in_sunday_sample"] for p in g),
                       "outside_sunday_sample": sum(not p["in_sunday_sample"] for p in g)}
    payload = {"label": LABEL, "design": "docs/task-history/2026-11-24-r5-ghost-board.md",
               "residual": "mean usable top speed minus within-position OLS line on official forty, fitted on whole pool",
               "pool": {**info, "classes": CLASSES, "by_position": counts}, "fit_by_position": fits, "players": rows}
    path = writeResults(OUT_NAME, payload)
    wr = [r for r in rows if r["position"] == "WR"]
    print("wrote", path.name, {k: v["n"] for k, v in counts.items()}, "WR resid SD", round(fits["WR"]["residual_sd_ydps"], 3))
    for r in wr[:5] + wr[-5:]:
        print(r["rank_in_position"], r["name"], r["class"], r["official_forty_s"], round(r["mean_clip_top_speed_ydps"], 2),
              round(r["residual_ydps"], 2), r["in_sunday_sample"])


if __name__ == "__main__":
    run()
