"""Viability map, game half: which per-player NFL game metrics repeat week to week.

Outcome-blind. combine_results.csv is read only for nfl_id and combine_position; players.csv only
for a drafted flag (draft_overall_pick is turned into is-not-null at load and never kept). No
Combine drill result, Combine tracking, NGS score or pick value is read, and no game metric is
joined to any Combine feature. The only Combine-side variable is the position group.

Method (same as Phase C / VSRP Stage 1): REG season, play not nullified by penalty. Each metric is
a play-level residual from an OLS on context, fit on all rows of all players (the files hold
Combine players only). A player's value is the mean residual; reliability is odd/even-week
split-half Pearson, Spearman-Brown corrected, with a 2,000-draw player bootstrap interval.

Thresholds (min opportunities per player, min per half) are constants below and were fixed before
any metric value was computed. Output: results/viability-game.json.
"""

import math
from typing import Any

import numpy as np
import polars as pl

from bowl.paths import rawDataDir
from bowl.results import writeResults

SEED = 20261111
N_BOOT = 2000
REPEATS, STRONG = 0.3, 0.6
MIN_CELL = 15  # fewest players for which a cell is tested
RAW = rawDataDir()
SEASONS = (2023, 2024, 2025)
GROUPS = ("DB", "OL", "DL", "WR", "TE")
POOLED = {"WR+TE": ("WR", "TE"), "WR+DB": ("WR", "DB"), "DL+OL": ("DL", "OL")}
POPULATIONS = ("drafted", "all")

# Tracking-metric rules, fixed before computing.
SNAP_WINDOW_S = 1.5  # peak acceleration window after ball_snap
MIN_POST_S = 2.0  # a play counts only if tracked at least this long after ball_snap
MIN_MOVE_SPEED = 3.0  # yd/s: time-to-90% is defined only on plays whose max speed reaches this
SPEED_FRAC = 0.9
CEILING_Q = 0.95
TIME_FMT = "%Y-%m-%dT%H:%M:%S%.f"

ROUTE_G = ["WR", "TE"]
# name -> (family, groups it is defined for, min opportunities, min per half, opportunity)
METRICS: dict[str, dict[str, Any]] = {
    "sep_at_pass_forward": {"groups": ROUTE_G, "n": 50, "half": 25, "opp": "route"},
    "cushion": {"groups": ROUTE_G, "n": 50, "half": 20, "opp": "route (WR/SLOT_WR alignments)"},
    "yacoe": {"groups": ROUTE_G, "n": 10, "half": 5, "opp": "reception"},
    "target_rate": {"groups": ROUTE_G, "n": 100, "half": 50, "opp": "route"},
    "player_get_off": {
        "groups": ["DL"],
        "n": 50,
        "half": 25,
        "opp": "rush snap with get-off recorded",
    },
    "pressure_rate": {"groups": ["DL"], "n": 100, "half": 50, "opp": "rush snap"},
    "quick_pressure": {
        "groups": ["DL"],
        "n": 20,
        "half": 10,
        "opp": "pressure (quick_pressure defined)",
    },
    "pressure_allowed": {"groups": ["OL"], "n": 50, "half": 25, "opp": "pass-block snap"},
    "peak_pressure_prob_allowed": {"groups": ["OL"], "n": 50, "half": 25, "opp": "pass-block snap"},
    "play_max_speed": {"groups": list(GROUPS), "n": 100, "half": 50, "opp": "tracked play"},
    "peak_accel_1p5s": {"groups": list(GROUPS), "n": 100, "half": 50, "opp": "tracked play"},
    "time_to_90pct_max_speed": {
        "groups": list(GROUPS),
        "n": 100,
        "half": 50,
        "opp": "tracked play, max >= 3 yd/s",
    },
    "season_ceiling_p95_speed": {
        "groups": list(GROUPS),
        "n": 100,
        "half": 50,
        "opp": "tracked play (no context)",
    },
}


def r6(x: Any) -> Any:
    """Round floats (recursively) to 6 decimals; non-finite becomes None."""
    if isinstance(x, (float, np.floating)):
        return round(float(x), 6) if math.isfinite(float(x)) else None
    if isinstance(x, dict):
        return {k: r6(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [r6(v) for v in x]
    return x


def scan(name: str) -> pl.LazyFrame:
    """Lazy-scan a raw CSV, reading the string NA as null."""
    return pl.scan_csv(RAW / name, null_values=["NA"], infer_schema_length=20000)


def sb(x: Any) -> Any:
    """Spearman-Brown step-up for a split-half correlation."""
    return 2 * x / (1 + x)


def dummies(df: pl.DataFrame, col: str) -> np.ndarray:
    """Treatment-coded dummies (first level dropped), nulls as their own level."""
    d = df.select(pl.col(col).cast(pl.Utf8).fill_null("unknown")).to_dummies()
    return d.select(d.columns[1:]).to_numpy().astype(float)


def olsResidual(y: np.ndarray, X: np.ndarray) -> tuple[np.ndarray, float]:
    """OLS with intercept via lstsq. Returns residuals and R^2."""
    A = np.column_stack([np.ones(len(y)), X])
    beta, *_ = np.linalg.lstsq(A, y, rcond=None)
    res = y - A @ beta
    return res, float(1 - res.var() / y.var())


# ---------------------------------------------------------------------------------------------
# Population, games, play-level table
# ---------------------------------------------------------------------------------------------
def loadPopulation() -> pl.DataFrame:
    """nfl_id, combine_position, drafted (bool). The only Combine/player columns used."""
    cr = pl.read_csv(
        RAW / "combine_results.csv", null_values=["NA"], columns=["nfl_id", "combine_position"]
    )
    cr = cr.filter(pl.col("combine_position").is_in(list(GROUPS)))
    pk = pl.read_csv(
        RAW / "players.csv", null_values=["NA"], columns=["nfl_id", "draft_overall_pick"]
    ).select("nfl_id", pl.col("draft_overall_pick").is_not_null().alias("drafted"))
    pop = (
        cr.join(pk, on="nfl_id", how="left")
        .with_columns(pl.col("drafted").fill_null(False))
        .sort("nfl_id")
    )
    assert pop["nfl_id"].n_unique() == pop.height
    return pop


def loadGames() -> pl.DataFrame:
    """REG-season games with season, week and teams."""
    return (
        scan("games.csv")
        .filter(pl.col("season_type") == "REG")
        .select("game_id", "season", "week", "home_team_abbr", "visitor_team_abbr")
        .collect()
    )


PP_COLS = [
    "game_id",
    "play_id",
    "nfl_id",
    "team_abbr",
    "lined_up_position",
    "quarter",
    "down",
    "yards_to_go",
    "possession_team",
    "yardline_side",
    "yardline_number",
    "pre_snap_home_score",
    "pre_snap_visitor_score",
    "route_ran",
    "separation_at_pass_forward",
    "cushion",
    "yards_after_catch",
    "expected_yards_after_catch",
    "target",
    "team_coverage_man_zone",
    "blitzing",
    "player_get_off",
    "time_to_pressure",
    "quick_pressure",
    "unblocked_pressure",
    "pressure_allowed",
    "peak_pressure_probability_allowed",
    "dropback_duration",
    "pass_rushers_encountered",
]


def loadPlayerPlay(games: pl.DataFrame) -> pl.DataFrame:
    """REG, non-nullified player-play rows (all players) with the shared context columns."""
    pp = (
        scan("player_play.csv")
        .filter(pl.col("play_nullified_by_penalty") != "Y")
        .select(PP_COLS)
        .join(games.lazy(), on="game_id")
        .collect()
        .sort("game_id", "play_id", "nfl_id")
    )
    own = pl.col("yardline_side") == pl.col("possession_team")
    yte = (
        pl.when(own)
        .then(100 - pl.col("yardline_number"))
        .when(pl.col("yardline_side").is_not_null())
        .then(pl.col("yardline_number"))
        .when(pl.col("yardline_number") == 50)
        .then(50)
        .otherwise(None)
    )
    home = pl.col("team_abbr") == pl.col("home_team_abbr")
    return pp.with_columns(
        pl.when(yte.is_null())
        .then(pl.lit("unknown"))
        .when(yte <= 10)
        .then(pl.lit("1-10"))
        .when(yte <= 20)
        .then(pl.lit("11-20"))
        .when(yte <= 50)
        .then(pl.lit("21-50"))
        .otherwise(pl.lit("51+"))
        .alias("yte_bin"),
        pl.when(home)
        .then(pl.col("pre_snap_home_score") - pl.col("pre_snap_visitor_score"))
        .otherwise(pl.col("pre_snap_visitor_score") - pl.col("pre_snap_home_score"))
        .alias("score_diff"),
        (
            pl.when(home).then(pl.col("visitor_team_abbr")).otherwise(pl.col("home_team_abbr"))
            + "_"
            + pl.col("season").cast(pl.Utf8)
        ).alias("opp_ts"),
        (pl.col("week") % 2 == 1).alias("odd"),
    )


def baseDesign(df: pl.DataFrame) -> np.ndarray:
    """Shared context: down, yards_to_go, yards-to-end-zone bin, quarter, score diff, alignment, opponent."""
    num = np.column_stack(
        [
            df["yards_to_go"].fill_null(0).to_numpy().astype(float),
            df["score_diff"].fill_null(0).to_numpy().astype(float),
        ]
    )
    cats = ["down", "yte_bin", "quarter", "lined_up_position", "opp_ts"]
    return np.column_stack([num] + [dummies(df, c) for c in cats])


def fitMetric(
    rows: pl.DataFrame, y: np.ndarray, extra: np.ndarray | None = None
) -> tuple[pl.DataFrame, float]:
    """Residualise y on the shared context (+ extra); returns (nfl_id, odd, resid) and R^2."""
    X = baseDesign(rows) if extra is None else np.column_stack([baseDesign(rows), extra])
    res, r2 = olsResidual(y.astype(float), X)
    return rows.select("nfl_id", "odd").with_columns(pl.Series("v", res)), r2


def halves(d: pl.DataFrame, q: float | None = None) -> pl.DataFrame:
    """Per-player opportunity counts and value (mean, or quantile q) in odd and even weeks."""

    def agg(e: pl.Expr) -> pl.Expr:
        return e.mean() if q is None else e.quantile(q, interpolation="linear")

    return (
        d.group_by("nfl_id", maintain_order=True)
        .agg(
            pl.len().alias("n"),
            pl.col("odd").sum().alias("n_odd"),
            (~pl.col("odd")).sum().alias("n_even"),
            agg(pl.col("v").filter(pl.col("odd"))).alias("m_odd"),
            agg(pl.col("v").filter(~pl.col("odd"))).alias("m_even"),
        )
        .sort("nfl_id")
    )


# ---------------------------------------------------------------------------------------------
# Metric tables from player_play
# ---------------------------------------------------------------------------------------------
def playerPlayMetrics(pp: pl.DataFrame) -> tuple[dict[str, pl.DataFrame], dict[str, Any]]:
    """Per-player half tables and fit info for every player_play metric."""
    tabs: dict[str, pl.DataFrame] = {}
    info: dict[str, Any] = {}

    def run(
        name: str, rows: pl.DataFrame, y: np.ndarray, extra: np.ndarray | None, ctx: str
    ) -> None:
        d, r2 = fitMetric(rows, y, extra)
        tabs[name] = halves(d)
        info[name] = {
            "n_fit_rows": rows.height,
            "n_players_in_fit": int(rows["nfl_id"].n_unique()),
            "context_r2": r2,
            "context": ctx,
        }

    base = "down, yards_to_go, yards-to-end-zone bin, quarter, score diff, lined_up_position, opponent team-season"
    route = pp.filter(pl.col("route_ran").is_not_null()).with_columns(
        pl.col("team_coverage_man_zone").fill_null("unknown").alias("cov")
    )
    s = route.filter(pl.col("separation_at_pass_forward").is_not_null())
    run(
        "sep_at_pass_forward",
        s,
        s["separation_at_pass_forward"].to_numpy(),
        np.column_stack([dummies(s, "route_ran"), dummies(s, "cov")]),
        base + " + route_ran + team_coverage_man_zone",
    )
    c = route.filter(
        pl.col("lined_up_position").is_in(["WR", "SLOT_WR"]) & pl.col("cushion").is_not_null()
    )
    run("cushion", c, c["cushion"].to_numpy(), None, base)
    run("target_rate", route, route["target"].cast(pl.Float64).to_numpy(), None, base)
    y = pp.filter(
        pl.col("yards_after_catch").is_not_null()
        & pl.col("expected_yards_after_catch").is_not_null()
        & pl.col("separation_at_pass_forward").is_not_null()
    )
    run(
        "yacoe",
        y,
        (y["yards_after_catch"] - y["expected_yards_after_catch"]).to_numpy(),
        np.column_stack([dummies(y, "route_ran"), y["separation_at_pass_forward"].to_numpy()]),
        base + " + route_ran + separation_at_pass_forward",
    )

    rush = pp.filter(pl.col("blitzing") == True)  # blitzing TRUE means rushing
    g = rush.filter(pl.col("player_get_off").is_not_null())
    run("player_get_off", g, g["player_get_off"].to_numpy(), None, base)
    run(
        "pressure_rate",
        rush,
        rush["time_to_pressure"].is_not_null().cast(pl.Float64).to_numpy(),
        None,
        base,
    )
    q = rush.filter(pl.col("quick_pressure").is_not_null())
    run("quick_pressure", q, q["quick_pressure"].cast(pl.Float64).to_numpy(), None, base)

    ub = pp.filter(pl.col("unblocked_pressure") == True).select("game_id", "play_id").unique()
    blk = pp.filter(
        pl.col("dropback_duration").is_not_null()
        & pl.col("pass_rushers_encountered").is_not_null()
        & pl.col("pressure_allowed").is_not_null()
    ).join(ub, on=["game_id", "play_id"], how="anti")
    ex = blk.select("dropback_duration", "pass_rushers_encountered").to_numpy().astype(float)
    ctx = (
        base
        + " + dropback_duration + pass_rushers_encountered; plays with any unblocked_pressure TRUE excluded"
    )
    run("pressure_allowed", blk, blk["pressure_allowed"].cast(pl.Float64).to_numpy(), ex, ctx)
    pk = blk.filter(pl.col("peak_pressure_probability_allowed").is_not_null())
    ex = pk.select("dropback_duration", "pass_rushers_encountered").to_numpy().astype(float)
    run(
        "peak_pressure_prob_allowed",
        pk,
        pk["peak_pressure_probability_allowed"].to_numpy(),
        ex,
        ctx,
    )
    info["unblocked_pressure_plays_excluded"] = ub.height
    ol_rush = pp.filter(
        pl.col("blitzing").is_not_null() & pl.col("lined_up_position").is_in(["T", "G", "C"])
    )
    info["ol_alignment_rows_with_blitzing_recorded"] = ol_rush.height
    return tabs, info


# ---------------------------------------------------------------------------------------------
# Tracking metrics
# ---------------------------------------------------------------------------------------------
def playTracking(pp: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, Any]]:
    """One row per tracked player-play: max speed, peak accel in first 1.5 s, time to 90% of max."""
    key = ["game_id", "play_id", "nfl_id"]
    keys = pp.select(*key, "lined_up_position", "down", "yards_to_go", "odd")
    parts, diag = (
        [],
        {
            "tracks_with_snap_frame": 0,
            "tracks_no_snap_frame": 0,
            "tracks_short_after_snap": 0,
            "frame_gaps_not_100ms": 0,
            "frames_checked": 0,
        },
    )
    for season in SEASONS:
        ids = keys.select("game_id").unique().sort("game_id")["game_id"]
        lf = (
            pl.scan_csv(RAW / f"game_tracking_{season}.csv", null_values=["NA"])
            .select(*key, "time", "s", "event")
            .filter(pl.col("game_id").is_in(ids.implode()))
        )
        t = lf.join(keys.lazy(), on=key, how="inner").collect().sort(*key, "time")
        t = t.with_columns(pl.col("time").str.to_datetime(TIME_FMT))
        t = t.with_columns(
            pl.col("time").filter(pl.col("event") == "ball_snap").first().over(key).alias("t_snap"),
            pl.col("s")
            .rolling_mean(window_size=5, center=True, min_samples=1)
            .over(key)
            .alias("s_sm"),
        )
        dt = (pl.col("time").shift(-1) - pl.col("time").shift(1)).over(
            key
        ).dt.total_milliseconds() / 1000.0
        t = t.with_columns(
            ((pl.col("s_sm").shift(-1) - pl.col("s_sm").shift(1)).over(key) / dt).alias("acc"),
            (pl.col("time").diff().over(key).dt.total_milliseconds()).alias("gap_ms"),
        )
        diag["frames_checked"] += t.height
        diag["frame_gaps_not_100ms"] += int(
            t.filter(pl.col("gap_ms").is_not_null() & (pl.col("gap_ms") != 100)).height
        )
        t = t.with_columns(
            ((pl.col("time") - pl.col("t_snap")).dt.total_milliseconds() / 1000.0).alias("ts")
        )
        has = t.group_by(key, maintain_order=True).agg(
            pl.col("t_snap").first().is_not_null().alias("ok")
        )
        diag["tracks_with_snap_frame"] += int(has["ok"].sum())
        diag["tracks_no_snap_frame"] += int((~has["ok"]).sum())
        p = (
            t.filter(pl.col("ts") >= 0)
            .group_by(key, maintain_order=True)
            .agg(
                pl.col("ts").max().alias("dur"),
                pl.col("s").max().alias("vmax"),
                pl.col("acc").filter(pl.col("ts") <= SNAP_WINDOW_S).max().alias("acc15"),
                pl.col("ts")
                .filter(pl.col("s") >= SPEED_FRAC * pl.col("s").max())
                .min()
                .alias("t90"),
            )
        )
        diag["tracks_short_after_snap"] += int((p["dur"] < MIN_POST_S).sum())
        parts.append(p.filter(pl.col("dur") >= MIN_POST_S).drop("dur"))
        del t
    p = pl.concat(parts).sort(key).join(keys, on=key, how="left")
    return p, diag


def trackingMetrics(pp: pl.DataFrame) -> tuple[dict[str, pl.DataFrame], dict[str, Any]]:
    """Half tables for the three context-adjusted tracking metrics and the no-context season ceiling."""
    p, diag = playTracking(pp)
    tabs: dict[str, pl.DataFrame] = {}
    info: dict[str, Any] = {"n_tracked_plays_used": p.height, **diag}
    ctx = "lined_up_position, down (categorical), yards_to_go"
    spec = {
        "play_max_speed": ("vmax", p),
        "peak_accel_1p5s": ("acc15", p),
        "time_to_90pct_max_speed": ("t90", p.filter(pl.col("vmax") >= MIN_MOVE_SPEED)),
    }
    for name, (col, rows) in spec.items():
        rows = rows.filter(pl.col(col).is_not_null())
        X = np.column_stack(
            [
                dummies(rows, "lined_up_position"),
                dummies(rows, "down"),
                rows["yards_to_go"].fill_null(0).to_numpy().astype(float),
            ]
        )
        res, r2 = olsResidual(rows[col].to_numpy().astype(float), X)
        tabs[name] = halves(rows.select("nfl_id", "odd").with_columns(pl.Series("v", res)))
        info[name] = {
            "n_fit_rows": rows.height,
            "n_players_in_fit": int(rows["nfl_id"].n_unique()),
            "context_r2": r2,
            "context": ctx,
        }
    tabs["season_ceiling_p95_speed"] = halves(
        p.select("nfl_id", "odd", pl.col("vmax").alias("v")), CEILING_Q
    )
    info["season_ceiling_p95_speed"] = {
        "n_fit_rows": p.height,
        "context": "none (raw play max speed, 95th percentile)",
    }
    return tabs, info


# ---------------------------------------------------------------------------------------------
# Reliability
# ---------------------------------------------------------------------------------------------
def reliability(a: np.ndarray, b: np.ndarray) -> dict[str, Any]:
    """Pearson r between halves, Spearman-Brown, and a player-bootstrap 95% interval."""
    n = len(a)
    r = float(np.corrcoef(a, b)[0, 1])
    idx = np.random.default_rng(SEED).integers(0, n, (N_BOOT, n))
    A, B = a[idx], b[idx]
    A, B = A - A.mean(1, keepdims=True), B - B.mean(1, keepdims=True)
    with np.errstate(all="ignore"):
        boots = (A * B).sum(1) / np.sqrt((A * A).sum(1) * (B * B).sum(1))
    lo, hi = np.nanpercentile(sb(boots), [2.5, 97.5])
    return {
        "raw_r": r,
        "sb": float(sb(r)),
        "sb_ci95": [float(lo), float(hi)],
        "n_boot_nan": int(np.isnan(boots).sum()),
    }


def cell(tab: pl.DataFrame, ids: list[int], name: str, group: str, pop: str) -> dict[str, Any]:
    """Reliability for one metric x group x population."""
    m = METRICS[name]
    t = tab.filter(pl.col("nfl_id").is_in(ids))
    n_before = t.height
    t = t.filter(
        (pl.col("n") >= m["n"])
        & (pl.col("n_odd") >= m["half"])
        & (pl.col("n_even") >= m["half"])
        & pl.col("m_odd").is_not_null()
        & pl.col("m_even").is_not_null()
    )
    out: dict[str, Any] = {
        "group": group,
        "population": pop,
        "metric": name,
        "n_players": t.height,
        "n_players_with_any_rows": n_before,
        "median_opportunities": float(t["n"].median()) if t.height else None,
        "tested": bool(t.height >= MIN_CELL),
    }
    if t.height >= MIN_CELL:
        rel = reliability(t["m_odd"].to_numpy(), t["m_even"].to_numpy())
        out.update(rel, repeats=bool(rel["sb"] >= REPEATS), strong=bool(rel["sb"] >= STRONG))
    else:
        out.update(repeats=False, strong=False)
    return out


def main() -> None:
    """Build every metric, run every cell, write results/viability-game.json."""
    pop = loadPopulation()
    games = loadGames()
    pp = loadPlayerPlay(games)
    tabs, info = playerPlayMetrics(pp)
    ttabs, tinfo = trackingMetrics(pp)
    tabs.update(ttabs)

    def ids(comp: tuple[str, ...], p: str) -> list[int]:
        d = pop.filter(pl.col("combine_position").is_in(list(comp)))
        return sorted((d.filter(pl.col("drafted")) if p == "drafted" else d)["nfl_id"].to_list())

    groups = {g: (g,) for g in GROUPS} | POOLED
    cells = []
    for name, m in METRICS.items():
        for g, comp in groups.items():
            if not all(c in m["groups"] for c in comp):
                continue
            for p in POPULATIONS:
                cells.append(cell(tabs[name], ids(comp, p), name, g, p))
    cells.sort(key=lambda c: (c["group"], c["population"], c["metric"]))
    tested = [c for c in cells if c["tested"]]
    rep = [c for c in tested if c["repeats"]]
    summary = {
        "cells_defined": len(cells),
        "cells_tested": len(tested),
        "cells_untested_n_lt_15": len(cells) - len(tested),
        "cells_repeats_sb_ge_0.3": len(rep),
        "cells_strong_sb_ge_0.6": sum(c["strong"] for c in tested),
    }
    counts = {g: {p: len(ids(c, p)) for p in POPULATIONS} for g, c in groups.items()}
    path = writeResults(
        "viability-game",
        r6(
            {
                "stage": "viability map, game half",
                "season_type": "REG",
                "seed": SEED,
                "n_boot": N_BOOT,
                "hard_rule": (
                    "combine_results read for nfl_id + combine_position only; players read for a drafted flag only; "
                    "no Combine drill, Combine tracking, NGS or pick value read; no game metric joined to a Combine feature"
                ),
                "flags": {
                    "repeats": f"SB point >= {REPEATS}",
                    "strong": f"SB point >= {STRONG}",
                    "min_players_to_test_cell": MIN_CELL,
                },
                "thresholds_fixed_before_computing": {
                    k: {
                        "groups": v["groups"],
                        "min_opportunities": v["n"],
                        "min_per_odd_even_half": v["half"],
                        "opportunity": v["opp"],
                    }
                    for k, v in METRICS.items()
                },
                "tracking_rules": {
                    "window": "frames from ball_snap to the play's last tracked frame",
                    "play_counts_if_tracked_s_after_snap": MIN_POST_S,
                    "peak_accel": f"max ds/dt of 5-frame centred mean speed within {SNAP_WINDOW_S} s of ball_snap",
                    "time_to_90pct": f"first time speed >= {SPEED_FRAC} x play max; only plays with max >= {MIN_MOVE_SPEED} yd/s",
                    "season_ceiling": f"{CEILING_Q} quantile of play max speed per half, no context",
                },
                "population_counts_before_thresholds": counts,
                "player_play_fits": info,
                "tracking": tinfo,
                "summary": summary,
                "cells": cells,
                "choices_not_fixed_by_brief": [
                    "cushion and target_rate context is the shared base only; sep adds route_ran + man/zone; yacoe adds route_ran + separation (Phase C form)",
                    "pooled groups are tested only for metrics defined in every component group (WR+TE route metrics; WR+DB and DL+OL tracking only)",
                    "OL rows never have blitzing recorded, so OL has no rush metrics; DB rush rows exist but DB is tracking-only per brief",
                    "player_get_off is analysed on rush snaps where it is non-null (selects on crossing the line); pressure rate uses all rush snaps",
                    "quick_pressure is defined only on pressure snaps, so it is a rate among pressures",
                    "OL blocking snaps need non-null dropback_duration and pass_rushers_encountered; unblocked_pressure excluded at play level",
                    "tracking plays need >= 2.0 s tracked after ball_snap; time-to-90% needs play max >= 3 yd/s; acceleration is ds/dt, not the a column",
                    "opponent team-season uses the player's team_abbr vs home/visitor; score diff is from the player's team",
                    "populations: drafted = players.csv pick non-null; all = every Combine player of that combine_position",
                ],
            }
        ),
    )
    top = sorted(rep, key=lambda c: -c["sb"])
    print(f"wrote {path.name}")
    print(
        f"cells defined {summary['cells_defined']}, tested {summary['cells_tested']}, "
        f"repeat (SB>=0.3) {summary['cells_repeats_sb_ge_0.3']}, strong {summary['cells_strong_sb_ge_0.6']}"
    )
    for c in top[:8]:
        print(
            f"  {c['group']:6s} {c['population']:7s} {c['metric']:26s} n={c['n_players']:3d} SB={c['sb']:.2f}"
        )


if __name__ == "__main__":
    main()
