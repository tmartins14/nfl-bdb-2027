"""Table 2: the Speed Carry leaderboard, gate first, names last. POST-LOCK, EXPLORATORY, DESCRIPTIVE.

Implements "Leaderboard (results/leaderboard.json, Table 2): gate first, names last" in docs/task-history/2026-11-20-phase-e-build.md (v2, approved by Tyler 2026-11-20).
Metric: Speed Carry per player (speed_carry_stage2.speedCarry): his mean vertical-peak z minus what position, class and his Combine speed predict; the fitted part is held fixed.
  1  GATE, computed from nfl_ids only (no names are read before it is fixed):
       a. Speed Carry's odd/even-week reliability (Spearman-Brown, fitted part fixed, 95% game-block bootstrap);
       b. each player's P(top 10) and P(bottom 10) from the game-block bootstrap (2,000 draws, seed fq.SEED).
     If reliability < 0.7, or fewer than half of the top 10 have P(top 10) >= 0.5: no ranked table. It becomes unranked "ends" (players whose
     95% interval excludes 0, either side), or is dropped if no player's interval excludes 0.
  2  Names (players.csv display_name) are attached only after the gate, and the table is written per the branch that fired.
Run: PYTHONPATH=<worktree>/src BDB_DATA_DIR=<raw dir> python notebooks/leaderboard.py   ->   results/leaderboard.json
Console: the gate result and n only (no names).
"""

import argparse
from typing import Any

import film_meter as fm
import film_queue as fq
import numpy as np

LABEL = "post-lock, exploratory"
OUT_NAME = "leaderboard"
RELIABILITY_BAR = 0.7
TOP_N = 10
MIN_P_TOP = 0.5
W_ENDS = "Speed Carry sorts receivers into ends, not ranks (reliability {r:.2f} [{lo:.2f}, {hi:.2f}])."
W_NOT_ADJUSTED = ("Not adjusted for draft slot, athleticism, role or targets. A low value can reflect role (decoy and quick-game routes run shorter windows), "
                  "QB timing or his Combine clip, and is not a judgement of the player.")
W_INTERVAL = "Intervals cover game-to-game noise only, not model-fit error, so they are too narrow, most for extreme forties."
NEVER_SAY = ["effort", "plays harder", "underrated", "sleeper", "undervalued", "doesn't play to his speed"]


# ---------------------------------------------------------------------------------------------
# Pure functions (ids only; nothing here knows a name)
# ---------------------------------------------------------------------------------------------
def buildBlocks(ids: np.ndarray, games: np.ndarray, z: np.ndarray, odd: np.ndarray) -> dict[str, Any]:
    """Per player (sorted by id), per game: sum of route z, route count, odd-week flag. ids, games, z, odd are aligned per route."""
    ids, games, z, odd = np.asarray(ids), np.asarray(games), np.asarray(z, dtype=float), np.asarray(odd, dtype=bool)
    players = np.unique(ids)
    sums, cnts, odds = [], [], []
    for p in players:
        m = ids == p
        g = games[m]
        ug, inv = np.unique(g, return_inverse=True)
        s, c, o = np.zeros(len(ug)), np.zeros(len(ug)), np.zeros(len(ug), dtype=bool)
        np.add.at(s, inv, z[m])
        np.add.at(c, inv, 1.0)
        o[inv] = odd[m]
        sums.append(s)
        cnts.append(c)
        odds.append(o)
    return {"ids": players, "sum": sums, "cnt": cnts, "odd": odds}


def halfStats(sums: np.ndarray, cnts: np.ndarray, odd: np.ndarray, ix: np.ndarray) -> tuple[float, float, float, float, float]:
    """(mean over all routes, mean over odd-week routes, mean over even-week routes, n odd routes, n even routes) for the games in ix; nan where a half is empty."""
    s, c, o = sums[ix], cnts[ix], odd[ix]
    so, co = float(s[o].sum()), float(c[o].sum())
    se, ce = float(s[~o].sum()), float(c[~o].sum())
    return (so + se) / (co + ce), (so / co if co else float("nan")), (se / ce if ce else float("nan")), co, ce


def pointStats(blocks: dict[str, Any]) -> dict[str, np.ndarray]:
    """Full-sample ybar, odd and even half means and route counts per player."""
    out = np.array([halfStats(s, c, o, np.arange(len(s))) for s, c, o in zip(blocks["sum"], blocks["cnt"], blocks["odd"], strict=True)])
    return {"ybar": out[:, 0], "y_odd": out[:, 1], "y_even": out[:, 2], "n_odd": out[:, 3], "n_even": out[:, 4]}


def gameBootstrap(blocks: dict[str, Any], nboot: int = fq.N_BOOT, seed: int = fq.SEED) -> dict[str, np.ndarray]:
    """Resample each player's GAMES with replacement (all players in the same draw index). Returns (nboot, n_players) arrays: ybar, y_odd, y_even."""
    rng = np.random.default_rng(seed)
    P = len(blocks["ids"])
    out = {k: np.empty((nboot, P)) for k in ("ybar", "y_odd", "y_even")}
    for b in range(nboot):
        for i in range(P):
            g = len(blocks["sum"][i])
            ix = rng.integers(0, g, g)
            y, yo, ye, _, _ = halfStats(blocks["sum"][i], blocks["cnt"][i], blocks["odd"][i], ix)
            out["ybar"][b, i], out["y_odd"][b, i], out["y_even"][b, i] = y, yo, ye
    return out


def halfReliability(yOdd: np.ndarray, yEven: np.ndarray, fit: np.ndarray, eligible: np.ndarray) -> float:
    """Spearman-Brown of the correlation between (odd-week mean - fit) and (even-week mean - fit) over eligible players with both halves finite.
    The fitted part is the same in both halves, so only the game outcomes are split."""
    m = eligible & np.isfinite(yOdd) & np.isfinite(yEven)
    if m.sum() < 3:
        return float("nan")
    a, b = yOdd[m] - fit[m], yEven[m] - fit[m]
    if np.std(a) == 0 or np.std(b) == 0:
        return float("nan")
    return fq.spearmanBrown(float(np.corrcoef(a, b)[0, 1]))


def playerBootstrapReliability(yOdd: np.ndarray, yEven: np.ndarray, fit: np.ndarray, eligible: np.ndarray,
                               nboot: int = fq.N_BOOT, seed: int = fq.SEED) -> list[float]:
    """95% interval of halfReliability from resampling eligible PLAYERS with replacement (halves kept as observed).
    Added after the critic's final read (2026-11-20): unlike the game-block bootstrap it does not add noise inside each half,
    so it is centred on the point estimate. Reported alongside; the approved gate (point estimate) is unchanged."""
    idx = np.where(eligible & np.isfinite(yOdd) & np.isfinite(yEven))[0]
    rng = np.random.default_rng(seed)
    ones = np.ones(len(idx), bool)
    draws = []
    for _ in range(nboot):
        j = idx[rng.integers(0, len(idx), len(idx))]
        draws.append(halfReliability(yOdd[j], yEven[j], fit[j], ones))
    return percentileCi(np.array(draws))


def rankDraws(sc: np.ndarray) -> np.ndarray:
    """Ranks per draw, 1 = highest Speed Carry (draws x players)."""
    return (-sc).argsort(axis=1, kind="stable").argsort(axis=1, kind="stable") + 1


def percentileCi(x: np.ndarray) -> list[float]:
    ok = x[np.isfinite(x)]
    return [float(np.percentile(ok, 2.5)), float(np.percentile(ok, 97.5))] if len(ok) else [float("nan")] * 2


def gateDecision(reliability: float, pTopOfTop10: np.ndarray, bar: float = RELIABILITY_BAR, minP: float = MIN_P_TOP) -> dict[str, Any]:
    """Ranked table only if reliability >= bar AND at least half of the point-estimate top 10 have P(top 10) >= minP."""
    nOk = int((np.asarray(pTopOfTop10) >= minP).sum())
    half = len(pTopOfTop10) / 2
    relFail = bool(not np.isfinite(reliability) or reliability < bar)
    pFail = bool(nOk < half)
    return {"reliability_fails_bar": relFail, "n_top10_with_P_top10_at_least_half": nOk, "top10_P_fails": pFail, "ranked_table_allowed": not (relFail or pFail),
            "rule": f"no ranked table if reliability < {bar} or fewer than half of the top {len(pTopOfTop10)} have P(top 10) >= {minP}"}


def endsFromIntervals(lo: np.ndarray, hi: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Indices whose 95% interval excludes 0: high end (lo > 0) and low end (hi < 0)."""
    return np.where(lo > 0)[0], np.where(hi < 0)[0]


# ---------------------------------------------------------------------------------------------
# Data side
# ---------------------------------------------------------------------------------------------
def computeGate(sc: Any, prim: Any, nboot: int = fq.N_BOOT, seed: int = fq.SEED) -> dict[str, Any]:
    """Everything that decides the branch, from nfl_ids and numbers only. Returns the gate plus the per-player id-keyed arrays the table later needs."""
    import polars as pl

    from bowl.paths import rawDataDir

    metric = sc.speedCarry(prim.join(sc.routeOutcomes(), on="nfl_id"))
    routes = sc.zRoutes().filter(pl.col("nfl_id").is_in(metric["nfl_id"].to_list()))
    games = pl.read_csv(rawDataDir() / "games.csv", null_values=["NA"], columns=["game_id", "week"])
    routes = routes.join(games, on="game_id", how="left")
    assert routes["week"].null_count() == 0
    blocks = buildBlocks(routes["nfl_id"].to_numpy(), routes["game_id"].to_numpy(), routes["z"].to_numpy(), (routes["week"].to_numpy() % 2 == 1))
    ids = blocks["ids"]
    m = metric.sort("nfl_id")
    assert np.array_equal(ids, m["nfl_id"].to_numpy())
    pt = pointStats(blocks)
    assert np.allclose(pt["ybar"], m["ybar"].to_numpy(), atol=1e-9), "per-route z does not reproduce the Stage 2 player outcome"
    scPoint = m["speed_carry"].to_numpy()
    fit = pt["ybar"] - scPoint  # fitted part, held fixed in every draw
    draws = gameBootstrap(blocks, nboot, seed)
    scDraws = draws["ybar"] - fit[None, :]
    ranks = rankDraws(scDraws)
    P = len(ids)
    pTop, pBottom = (ranks <= TOP_N).mean(0), (ranks > P - TOP_N).mean(0)
    order = np.argsort(-scPoint, kind="stable")
    top10 = order[:TOP_N]
    eligible = (pt["n_odd"] >= fq.MIN_REPS_PER_HALF) & (pt["n_even"] >= fq.MIN_REPS_PER_HALF)
    relPoint = halfReliability(pt["y_odd"], pt["y_even"], fit, eligible)
    relDraws = np.array([halfReliability(draws["y_odd"][b], draws["y_even"][b], fit, eligible) for b in range(nboot)])
    relCi = percentileCi(relDraws)
    gate = gateDecision(relPoint, pTop[top10])
    lo, hi = np.percentile(scDraws, 2.5, axis=0), np.percentile(scDraws, 97.5, axis=0)
    highEnd, lowEnd = endsFromIntervals(lo, hi)
    branch = "ranked_table" if gate["ranked_table_allowed"] else ("unranked_ends" if (len(highEnd) + len(lowEnd)) else "dropped")
    return {"ids": ids, "sc": scPoint, "fit": fit, "lo": lo, "hi": hi, "rank_lo": np.percentile(ranks, 2.5, axis=0), "rank_hi": np.percentile(ranks, 97.5, axis=0),
            "p_top10": pTop, "p_bottom10": pBottom, "n_routes": pt["n_odd"] + pt["n_even"], "top10_idx": top10, "bottom10_idx": order[-TOP_N:][::-1],
            "high_end_idx": highEnd, "low_end_idx": lowEnd, "branch": branch, "gate": gate,
            "reliability": {"odd_even_SB": relPoint, "ci95": relCi, "n_players": int(eligible.sum()), "n_boot_used": int(np.isfinite(relDraws).sum()),
                            "boot_median": float(np.nanmedian(relDraws)), "boot_mean": float(np.nanmean(relDraws)),
                            "note": "players are fixed and only their games are resampled, so every draw adds resampling noise to each half and the draws sit below the point estimate; the interval can fail to cover the point",
                            "min_routes_per_half": fq.MIN_REPS_PER_HALF,
                            "ci95_player_bootstrap": playerBootstrapReliability(pt["y_odd"], pt["y_even"], fit, eligible, nboot, seed)}}


def run() -> None:
    import polars as pl

    from bowl.paths import rawDataDir
    from bowl.results import writeResults

    _reps, prim, _ft, sc, _att = fm.buildReps()
    G = computeGate(sc, prim)  # ---- the gate is fixed here, from ids only ----
    ids, rel, gate = G["ids"], G["reliability"], G["gate"]
    print("GATE:", G["branch"], "| reliability", round(rel["odd_even_SB"], 3), [round(x, 3) for x in rel["ci95"]], "n", rel["n_players"],
          "| top-10 with P(top 10) >= 0.5:", gate["n_top10_with_P_top10_at_least_half"], "of", TOP_N, "| players", len(ids))

    # ---- names, after the gate ----
    ply = pl.read_csv(rawDataDir() / "players.csv", null_values=["NA"], columns=["nfl_id", "display_name", "draft_year", "draft_overall_pick"])
    cb = prim.select("nfl_id", "combine_position", "cbar", "draft_year").to_dicts()
    meta = {r["nfl_id"]: r for r in cb}
    pinfo = {r["nfl_id"]: r for r in ply.to_dicts()}
    mt = sc.speedCarry(prim.join(sc.routeOutcomes(), on="nfl_id"))
    zc = dict(zip(mt["nfl_id"].to_list(), mt["zc"].to_list(), strict=True))

    def row(i: int, ranked: bool) -> dict[str, Any]:
        p = int(ids[i])
        r = {"name": pinfo[p]["display_name"], "nfl_id": p, "position": meta[p]["combine_position"], "class": int(meta[p]["draft_year"]),
             "draft_slot": pinfo[p]["draft_overall_pick"], "vertical_routes": int(G["n_routes"][i]),
             "speed_carry": float(G["sc"][i]), "speed_carry_ci95_game_bootstrap": [float(G["lo"][i]), float(G["hi"][i])],
             "combine_top_speed_yps": float(meta[p]["cbar"]), "combine_top_speed_z_within_position": float(zc[p]),
             "p_top10": float(G["p_top10"][i]), "p_bottom10": float(G["p_bottom10"][i])}
        if ranked:
            r["rank_ci95"] = [float(G["rank_lo"][i]), float(G["rank_hi"][i])]
        return r

    texts = {"reliability_sentence": W_ENDS.format(r=rel["odd_even_SB"], lo=rel["ci95"][0], hi=rel["ci95"][1]), "not_adjusted": W_NOT_ADJUSTED,
             "interval_note": W_INTERVAL, "never_say": NEVER_SAY}
    table: dict[str, Any]
    if G["branch"] == "ranked_table":
        table = {"kind": "ranked top and bottom 10", "top": [dict(rank=k + 1, **row(i, True)) for k, i in enumerate(G["top10_idx"])],
                 "bottom": [dict(rank=len(ids) - TOP_N + 1 + k, **row(i, True)) for k, i in enumerate(G["bottom10_idx"][::-1])]}
    elif G["branch"] == "unranked_ends":
        key = lambda r: (r["name"], r["nfl_id"])
        table = {"kind": "unranked ends: players whose 95% game-bootstrap interval excludes 0, listed alphabetically within each end (no rank implied)",
                 "high_end_interval_above_0": sorted((row(i, False) for i in G["high_end_idx"]), key=key),
                 "low_end_interval_below_0": sorted((row(i, False) for i in G["low_end_idx"]), key=key)}
    else:
        table = {"kind": "dropped: no player's 95% interval excludes 0"}
    payload = {"label": LABEL, "question": "Table 2, the Speed Carry leaderboard (pre-written rule, 2026-11-20; nothing tuned)", "seed": fq.SEED, "nboot": fq.N_BOOT,
               "gate": {"computed_from": "nfl_ids and numbers only; names were not read until after this block was fixed", "n_players": len(ids),
                        "reliability_odd_even_SB": rel, "decision": gate, "branch_fired": G["branch"],
                        "top10_by_point_estimate": {"n_with_P_top10_at_least_half": gate["n_top10_with_P_top10_at_least_half"],
                                                    "P_top10_of_each_by_point_rank": [float(G["p_top10"][i]) for i in G["top10_idx"]]},
                        "n_with_interval_excluding_0": {"high_end": len(G["high_end_idx"]), "low_end": len(G["low_end_idx"])},
                        "players_by_nfl_id": {str(int(i)): {"speed_carry": float(G["sc"][k]), "ci95": [float(G["lo"][k]), float(G["hi"][k])], "rank_ci95": [float(G["rank_lo"][k]), float(G["rank_hi"][k])],
                                                            "p_top10": float(G["p_top10"][k]), "p_bottom10": float(G["p_bottom10"][k])} for k, i in enumerate(ids)}},
               "table": table, "required_text": texts,
               "gut_check": "left for the scout: one paragraph written after seeing the list; surprises are shown, never hidden",
               "implementation_choices": [
                   "Universe = the 79 players of results/speed-carry.json speed_carry_metric (primary population); per-route z (speed_carry_stage2.zRoutes) reproduces each player's Stage 2 mean outcome (asserted).",
                   "Speed Carry per draw = (mean z over the routes of his resampled games) - his full-sample fitted value (fitted part held fixed). A player's games are resampled with replacement; all players share the draw index.",
                   "Game = game_id; a player's routes in one game move together. Odd/even = week parity from games.csv, as Q-E1.",
                   "Reliability = Spearman-Brown of the Pearson correlation between (odd-week mean - fit) and (even-week mean - fit) over players with >= fq.MIN_REPS_PER_HALF (5) routes in each half; 95% percentile interval from the same game-block draws. The bar (< 0.7) is applied to the point estimate.",
                   "Top 10 = the ten highest full-sample Speed Carry values (ties broken by order); P(top 10) = share of draws in which he ranks 1-10 among all players; bottom 10 likewise. 'Fewer than half' = fewer than 5 of the top 10 have P(top 10) >= 0.5.",
                   "Rank 1 = highest Speed Carry. Rank intervals are 2.5-97.5 percentiles of the draw ranks.",
                   "Branch if the gate fails: unranked ends = players whose 95% game-bootstrap interval (2.5-97.5 percentile of Speed Carry draws) excludes 0 on either side; listed alphabetically by name within each end, with no rank column and no rank interval; dropped if none.",
                   "Draft slot = players.csv draft_overall_pick (null = undrafted); class = draft_year; Combine top speed = mean over usable attempts (cbar, yd/s) and its z within position (Speed Carry's zc).",
                   "Names (display_name) are attached after the gate is fixed; the console prints no names."]}
    print("wrote", writeResults(OUT_NAME, fq._round(payload)).name)


def main() -> None:
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    run()


if __name__ == "__main__":
    main()
