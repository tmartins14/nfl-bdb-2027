"""Rule F: what the same-forty board sorts, whether the draft priced it, and what late vertical throws are worth.

Rule written first: docs/task-history/2026-12-30-r10-why-care.md. Descriptive, asked after the board's names were seen.
No part joins a player's Combine number to a game outcome (part 3 uses one Combine-derived constant, the WR T_pos).
Run: PYTHONPATH=src:notebooks BDB_DATA_DIR=<raw dir> python notebooks/rule_f_why_care.py  ->  results/rule-f-why-care.json
"""

import json
from collections.abc import Callable
from typing import Any

import numpy as np
import polars as pl

from bowl.paths import rawDataDir, resultsDir
from bowl.results import writeResults

SEED, NBOOT, UNDRAFTED = 20261118, 2000, 260  # SEED and NBOOT as speed_carry_stage2
VERTICAL = ["GO", "POST", "CORNER", "WHEEL"]
BIG_GAIN = 20
KEY = ["game_id", "play_id", "nfl_id"]
SEASONS = (2023, 2024, 2025)
METRICS = ("completion", "yards", "epa", "gain20")


def partialR(x: np.ndarray, y: np.ndarray, z: np.ndarray) -> float:
    """Correlation of x and y after a straight-line fit of each on z."""
    F = np.column_stack([np.ones(len(z)), z])
    rx, ry = (v - F @ np.linalg.lstsq(F, v, rcond=None)[0] for v in (x, y))
    return float(np.corrcoef(rx, ry)[0, 1])


def spearman(x: np.ndarray, y: np.ndarray) -> float:
    """Rank correlation, ties at their average rank."""
    a, b = (pl.Series(v).rank("average").to_numpy() for v in (x, y))
    return float(np.corrcoef(a, b)[0, 1])


def bootCi(stat: Callable[[np.ndarray], float], n: int) -> list[float]:
    """Percentile 95% interval of stat(index array) over NBOOT resamples of n units."""
    rng = np.random.default_rng(SEED)
    return [float(v) for v in np.percentile([stat(rng.integers(0, n, n)) for _ in range(NBOOT)], [2.5, 97.5])]


def boardTable() -> pl.DataFrame:
    """The board's receivers with ten split, forty, residual and draft slot (Combine and draft only)."""
    board = json.loads((resultsDir() / "same-forty-board.json").read_text())
    rows = [{"nfl_id": p["nfl_id"], "name": p["name"], "rank": p["rank_in_position"], "residual": p["residual_ydps"]}
            for p in board["players"] if p["position"] == "WR"]
    res = pl.read_csv(rawDataDir() / "combine_results.csv", null_values=["NA"]).select("nfl_id", "forty", pl.col("ten_yd_split").alias("ten"))
    ply = pl.read_csv(rawDataDir() / "players.csv", null_values=["NA"]).select("nfl_id", pl.col("draft_overall_pick").fill_null(UNDRAFTED).alias("pick"))
    return pl.DataFrame(rows).join(res, on="nfl_id", how="left").join(ply, on="nfl_id", how="left").sort("rank")


def boardMeaning(b: pl.DataFrame) -> dict[str, Any]:
    """Part 1: residual against the ten split at the same forty, and adjusted ten splits by board third."""
    d = b.filter(pl.col("ten").is_not_null()).sort("rank")
    r, t, f = (d[c].to_numpy().astype(float) for c in ("residual", "ten", "forty"))
    slope = np.polyfit(f, t, 1)[0]
    adj = t - slope * (f - f.mean())
    k = d.height // 3
    ci = bootCi(lambda ix: partialR(r[ix], t[ix], f[ix]), d.height)
    return {"n": d.height, "n_no_ten_split": b.height - d.height, "partial_r_ten_given_forty": partialR(r, t, f), "ci95": ci,
            "prediction_met": ci[0] > 0, "adjusted_ten_s": {"top_third": float(adj[:k].mean()), "bottom_third": float(adj[-k:].mean()), "n_each": k},
            "table_1": [row for row in d.with_columns(pl.Series("ten_adjusted", adj)).iter_rows(named=True)
                        if row["rank"] <= 5 or row["rank"] > b.height - 5 or row["name"] == "Jalen McMillan"]}


def draftPrice(b: pl.DataFrame) -> dict[str, Any]:
    """Part 2: rank correlation of the residual with draft slot (positive = higher residuals went later)."""
    r, p = b["residual"].to_numpy(), b["pick"].to_numpy().astype(float)
    return {"n": b.height, "spearman_residual_pick": spearman(r, p), "ci95": bootCi(lambda ix: spearman(r[ix], p[ix]), b.height),
            "n_undrafted": int((p == UNDRAFTED).sum())}


def throwTimes(plays: pl.DataFrame) -> pl.DataFrame:
    """Seconds from ball_snap to pass_forward in each targeted receiver's own tracking rows (absent if either event is missing)."""
    parts = []
    for season in SEASONS:
        parts.append(pl.scan_csv(rawDataDir() / f"game_tracking_{season}.csv", null_values=["NA"], infer_schema_length=20000)
                     .select(*KEY, "event", "time").filter(pl.col("event").is_in(["ball_snap", "pass_forward"]))
                     .join(plays.lazy().select(KEY), on=KEY, how="semi").collect())
    ev = pl.concat(parts).with_columns(pl.col("time").cast(pl.String).str.to_datetime(strict=False).alias("t"))
    return (ev.group_by(KEY).agg(pl.col("t").filter(pl.col("event") == "ball_snap").min().alias("snap"),
                                 pl.col("t").filter(pl.col("event") == "pass_forward").min().alias("fwd"))
            .with_columns(((pl.col("fwd") - pl.col("snap")).dt.total_milliseconds() / 1000).alias("throw_s")).select(*KEY, "throw_s"))


def verticalTargets() -> pl.DataFrame:
    """Part 3: every WR target on a vertical route, REG, not nullified, with a late flag."""
    late = json.loads((resultsDir() / "qe4-tpos.json").read_text())["thresholds"]["WR"]["T_pos_s"]
    games = pl.scan_csv(rawDataDir() / "games.csv", null_values=["NA"]).filter(pl.col("season_type") == "REG").select("game_id")
    wr = pl.scan_csv(rawDataDir() / "players.csv", null_values=["NA"]).filter(pl.col("nfl_position") == "WR").select("nfl_id")
    plays = (pl.scan_csv(rawDataDir() / "player_play.csv", null_values=["NA"], infer_schema_length=20000)
            .filter((pl.col("play_nullified_by_penalty") != "Y") & pl.col("route_ran").is_in(VERTICAL)
                    & (pl.col("target").cast(pl.String).str.to_lowercase().is_in(["true", "1"])))
            .join(games, on="game_id").join(wr, on="nfl_id")
            .select("game_id", "play_id", "nfl_id", "pass_result", "rec_yards", pl.col("expected_points_added").alias("epa"))
            .collect())
    return (plays.join(throwTimes(plays), on=KEY, how="left")
            .with_columns((pl.col("throw_s") >= late - 1e-6).alias("late"), (pl.col("pass_result") == "C").cast(pl.Float64).alias("completion"),
                          pl.col("rec_yards").fill_null(0).cast(pl.Float64).alias("yards"))
            .with_columns((pl.col("yards") >= BIG_GAIN).cast(pl.Float64).alias("gain20")))


def lateStakes(t: pl.DataFrame) -> dict[str, Any]:
    """Part 3: means for late and early throws and their difference, resampling games."""
    use = t.filter(pl.col("late").is_not_null() & pl.col("epa").is_not_null())
    g = use.group_by("game_id", "late").agg(pl.len().alias("n"), *[pl.col(m).sum() for m in METRICS])
    ids = {k: i for i, k in enumerate(sorted(use["game_id"].unique().to_list()))}
    S = np.zeros((len(ids), 2, 1 + len(METRICS)))
    for row in g.iter_rows(named=True):
        S[ids[row["game_id"]], int(row["late"])] = [row["n"], *[row[m] for m in METRICS]]

    def means(ix: np.ndarray) -> np.ndarray:
        tot = S[ix].sum(0)
        m = tot[:, 1:] / tot[:, :1]
        return np.vstack([m, m[1] - m[0]])

    rng = np.random.default_rng(SEED)
    pt = means(np.arange(len(ids)))
    lo, hi = np.percentile([means(rng.integers(0, len(ids), len(ids))) for _ in range(NBOOT)], [2.5, 97.5], axis=0)
    out: dict[str, Any] = {name: {m: {"mean": float(pt[i, j]), "ci95": [float(lo[i, j]), float(hi[i, j])]} for j, m in enumerate(METRICS)}
                           for i, name in enumerate(("early", "late", "late_minus_early"))}
    return {**out, "n_early": int(S[:, 0, 0].sum()), "n_late": int(S[:, 1, 0].sum()), "n_games": len(ids),
            "n_dropped_missing": t.height - use.height, "n_receivers": use["nfl_id"].n_unique()}


def main() -> None:
    b = boardTable()
    out = {"label": "descriptive; asked after the board's names were seen", "rule": "docs/task-history/2026-12-30-r10-why-care.md (Rule F)",
           "board_meaning": boardMeaning(b), "draft_price": draftPrice(b), "late_stakes": lateStakes(verticalTargets())}
    print("wrote", writeResults("rule-f-why-care", out).name)
    print(json.dumps({k: v for k, v in out["board_meaning"].items() if k != "table_1"}))
    for r in out["board_meaning"]["table_1"]:
        print(r["rank"], r["name"], r["forty"], r["ten"], round(r["ten_adjusted"], 3), r["pick"])
    print(json.dumps(out["draft_price"]))
    print(json.dumps(out["late_stakes"], indent=0))


if __name__ == "__main__":
    main()
