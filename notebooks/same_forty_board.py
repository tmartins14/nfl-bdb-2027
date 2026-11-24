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
import same_forty_pair as sp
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
RULE_C_DOC = "docs/task-history/2026-11-24-r6-board-ghost.md"
RHO_MIN, KEEP_MIN, TOP_N, WIDE_N = 0.8, 4, 5, 10
NAMED = ["Thrash", "Bond"]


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


# ---------------------------------------------------------------------------------------------
# Rule C (docs/task-history/2026-11-24-r6-board-ghost.md): board uncertainty and the official-clip check. Combine data only.
# ---------------------------------------------------------------------------------------------
def positionLine(grp: list[dict[str, Any]]) -> dict[str, float]:
    """The board's own line: mean usable top on the forty, OLS, fitted on the whole position pool."""
    return fitStats(np.array([p["forty"] for p in grp], dtype=float), np.array([float(np.mean(p["tops"])) for p in grp]))


def attemptRanges(grp: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    """Per-player attempt residuals (attempt top minus the position line) and, for >= 2 usable attempts, the low-to-high range."""
    fit = positionLine(grp)
    out: dict[int, dict[str, Any]] = {}
    for p in grp:
        res = [float(t - (fit["intercept_ydps"] + fit["slope_ydps_per_s"] * p["forty"])) for t in p["tops"]]
        multi = len(res) >= 2
        out[p["nfl_id"]] = {"attempt_residuals_ydps": res, "range_ydps": [min(res), max(res)] if multi else None,
                            "single_attempt": not multi}
    return out


def boardReliability(pairs: np.ndarray, rng: np.random.Generator, nboot: int) -> dict[str, Any]:
    """Single-attempt ICC of the residual among 2-attempt players, stepped up to the mean of 2 (Spearman-Brown).

    Same moments as speed_carry_stage2.featureReliability with k = 2: within variance = mean half squared difference,
    between variance = var(player mean) - within / 2. `pairs` is (n, 2). Player bootstrap.
    """
    def stat(ix: np.ndarray) -> tuple[float, float]:
        a = pairs[ix]
        sig2 = float(np.mean((a[:, 0] - a[:, 1]) ** 2) / 2)
        tau2 = float(a.mean(axis=1).var(ddof=1) - sig2 / 2)
        icc = tau2 / (tau2 + sig2)
        return icc, 2 * icc / (1 + icc)

    icc, sb = stat(np.arange(len(pairs)))
    bs = np.array([stat(rng.integers(0, len(pairs), len(pairs))) for _ in range(nboot)])
    return {"n_players": int(len(pairs)), "icc_single_attempt": icc, "icc_ci95": np.percentile(bs[:, 0], [2.5, 97.5]).tolist(),
            "reliability_k2_SB": sb, "reliability_k2_ci95": np.percentile(bs[:, 1], [2.5, 97.5]).tolist()}


def proxyChoice(attempts: list[dict[str, Any]]) -> tuple[dict[str, Any], str]:
    """Official-clip proxy among usable attempts (dicts with idx, top, t40 = seconds to 40 yd or None if the clip ends short).

    Fastest t40; if the fastest clip ends short, the other attempt (one reaches 40 yd: that one); both short: higher top speed.
    Returns (attempt, how) with how in {"fastest", "fallback_other", "fallback_higher_top", "single_attempt"}.
    Ties on t40 or top go to the earlier attempt (lower idx).
    """
    if len(attempts) == 1:
        return attempts[0], "single_attempt"
    reached = [a for a in attempts if a["t40"] is not None]
    if len(reached) == len(attempts):
        return sorted(reached, key=lambda a: (round(a["t40"], 9), a["idx"]))[0], "fastest"
    if reached:
        return sorted(reached, key=lambda a: (round(a["t40"], 9), a["idx"]))[0], "fallback_other"
    return sorted(attempts, key=lambda a: (-round(a["top"], 9), a["idx"]))[0], "fallback_higher_top"


def retention(meanRank: dict[int, int], proxyRank: dict[int, int]) -> dict[str, int]:
    """How many of the mean board's top 5 stay in the proxy top 10, and bottom 5 in the proxy bottom 10."""
    n = len(meanRank)
    top = [i for i, r in meanRank.items() if r <= TOP_N]
    bot = [i for i, r in meanRank.items() if r > n - TOP_N]
    return {"top5_in_top10": sum(proxyRank[i] <= WIDE_N for i in top), "bottom5_in_bottom10": sum(proxyRank[i] > n - WIDE_N for i in bot)}


def verdict(rho: float, kept: dict[str, int]) -> str:
    """Pre-set reading: holds iff rho >= 0.8 and at least 4 of each 5 stay."""
    ok = rho >= RHO_MIN and kept["top5_in_top10"] >= KEEP_MIN and kept["bottom5_in_bottom10"] >= KEEP_MIN
    return "holds" if ok else "depends on the clip"


def attemptTimes(players: list[dict[str, Any]]) -> dict[int, list[dict[str, Any]]]:
    """Usable attempts per player with idx, top, tracked time to 40 yd (None if the clip never gets there or never starts a run)."""
    _, _, _, af = vs.loadCombine()
    ids = [p["nfl_id"] for p in players]
    af = (af.filter(pl.col("nfl_id").is_in(ids) & pl.col("status").is_in(list(sc.USABLE)))
          .sort(["nfl_id", "t0", "attempt", "event_id"]).with_columns(pl.int_range(pl.len()).over("nfl_id").alias("idx")))
    trk = (pl.read_csv(rawDataDir() / "combine_tracking.csv", null_values=["NA"],
                       columns=["nfl_id", "entity_type", "event_id", "attempt", "time", "s", "x"])
           .filter((pl.col("entity_type") == "PLAYER") & pl.col("nfl_id").is_in(ids)))
    out: dict[int, list[dict[str, Any]]] = {i: [] for i in ids}
    for a in af.iter_rows(named=True):
        g = trk.filter((pl.col("nfl_id") == a["nfl_id"]) & (pl.col("event_id") == a["event_id"])
                       & (pl.col("attempt") == a["attempt"])).sort("time")
        s, x = g["s"].to_numpy(), g["x"].to_numpy()
        i0 = sp.runStartIndex(s)
        t40 = None if i0 is None else sp.timeToForty(x, i0)[0]
        out[int(a["nfl_id"])].append({"idx": int(a["idx"]), "top": float(a["top"]), "t40": t40})
    return out


def ruleCPosition(grp: list[dict[str, Any]], times: dict[int, list[dict[str, Any]]], rng: np.random.Generator) -> dict[str, Any]:
    """Rule C for one position: ranges, reliability, proxy board, rank agreement, retention, named ranks, verdict."""
    ranges = attemptRanges(grp)
    mean_rows = {r["nfl_id"]: r for r in boardRows(grp)}
    hows: dict[int, str] = {}
    proxyPlayers = []
    for p in grp:
        att = times[p["nfl_id"]]
        assert len(att) == len(p["tops"]) and all(abs(a["top"] - t) < 1e-9 for a, t in zip(att, p["tops"], strict=True))
        ch, how = proxyChoice(att)
        hows[p["nfl_id"]] = how
        proxyPlayers.append({**p, "tops": [ch["top"]]})
    proxy_rows = {r["nfl_id"]: r for r in boardRows(proxyPlayers)}
    ids = sorted(mean_rows)
    mr = {i: mean_rows[i]["rank_in_position"] for i in ids}
    pr = {i: proxy_rows[i]["rank_in_position"] for i in ids}
    rho = float(np.corrcoef([mr[i] for i in ids], [pr[i] for i in ids])[0, 1])  # untied ranks: Pearson on ranks = Spearman
    kept = retention(mr, pr)
    pairs = np.array([ranges[p["nfl_id"]]["attempt_residuals_ydps"] for p in grp if len(p["tops"]) == 2])
    named = {n: [i for i in ids if n in str(mean_rows[i]["name"])] for n in NAMED}
    return {"n": len(grp), "n_two_attempt": int(len(pairs)),
            "proxy_line": positionLine(proxyPlayers), "reliability": boardReliability(pairs, rng, sc.NBOOT),
            "spearman_rho": rho, "retained": kept, "verdict": verdict(rho, kept),
            "proxy_choice_counts": {h: sum(v == h for v in hows.values()) for h in
                                    ["fastest", "fallback_other", "fallback_higher_top", "single_attempt"]},
            "named_ranks": {n: [{"name": mean_rows[i]["name"], "mean_board_rank": mr[i], "proxy_board_rank": pr[i]} for i in ii]
                            for n, ii in named.items()},
            "players": [{"nfl_id": i, "name": mean_rows[i]["name"], **ranges[i], "mean_board_rank": mr[i], "proxy_board_rank": pr[i],
                         "proxy_residual_ydps": proxy_rows[i]["residual_ydps"], "proxy_choice": hows[i]} for i in ids]}


def ruleC(players: list[dict[str, Any]]) -> dict[str, Any]:
    times = attemptTimes(players)
    rng = np.random.default_rng(sc.SEED)
    return {"design": RULE_C_DOC, "label": LABEL,
            "verdict_rule": f"holds iff spearman rho >= {RHO_MIN} and >= {KEEP_MIN} of top {TOP_N} stay in top {WIDE_N} and of bottom {TOP_N} in bottom {WIDE_N}",
            "by_position": {pos: ruleCPosition([p for p in players if p["position"] == pos], times, rng) for pos in POSITIONS}}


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
               "pool": {**info, "classes": CLASSES, "by_position": counts}, "fit_by_position": fits, "players": rows, "rule_c": ruleC(players)}
    path = writeResults(OUT_NAME, payload)
    wr = [r for r in rows if r["position"] == "WR"]
    print("wrote", path.name, {k: v["n"] for k, v in counts.items()}, "WR resid SD", round(fits["WR"]["residual_sd_ydps"], 3))
    rc = payload["rule_c"]["by_position"]["WR"]
    print("ruleC WR", {k: rc[k] for k in ["spearman_rho", "retained", "verdict", "proxy_choice_counts", "named_ranks"]}, rc["reliability"])
    for r in wr[:5] + wr[-5:]:
        print(r["rank_in_position"], r["name"], r["class"], r["official_forty_s"], round(r["mean_clip_top_speed_ydps"], 2),
              round(r["residual_ydps"], 2), r["in_sunday_sample"])


if __name__ == "__main__":
    run()
