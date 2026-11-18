"""Phase B reframe, step 1: game-side structure for the redesign power simulations. GAME-ONLY.

HARD RULE: no Combine feature is loaded here. combine_results supplies only nfl_id and
combine_position; players supplies only a drafted flag. No game value computed here is ever joined
to a Combine feature (the simulation notebook reads only ids, counts, labels and scalar variance
components from this file's outputs).

What it builds (one streaming pass per season over game_tracking_<season>.csv):
1. Per tracked player-play: post-snap max speed (raw s, frames from ball_snap on; viability_game rule),
   max speed from ball_snap to pass_arrived (pass plays only), and tracked duration after the snap.
2. Positions at ball_snap and at pass_forward for every tracked player.
3. Design A counts: per player, tracked plays (>= 2 s after snap), WR/TE vertical-route plays
   (GO/POST/CORNER/WHEEL), DB plays with yards_gained >= 20 (explosive).
4. Design B pairs (rookie-vs-rookie): fixed, outcome-blind defender-identification rules using only
   alignment at ball_snap and pre-play labels (team_coverage_man_zone, coverage_assignment). No
   separation, speed or result value is used to pick the defender.
5. Game-only variance components (scalars) used to scale simulated outcomes: per-play SD and
   between-player variance of the speed outcomes and of separation, by cell.

Game speed LEVELS (means) are deliberately not written: with the Combine mean they would pre-reveal the
mean share of Combine capacity reached, which is a pre-written conclusion of design A. Only SDs,
ICCs and reliabilities are kept.

Writes results/reframe-game-structure.json (counts and scalars only) and a cache of id/label-only
tables (no outcome columns) to REFRAME_CACHE (default: <repo>/../reframe-cache) for the simulator.
"""

import os
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from bowl.paths import rawDataDir, resultsDir
from bowl.results import writeResults

RAW = rawDataDir()
SEASONS = (2023, 2024, 2025)
KEY = ["game_id", "play_id", "nfl_id"]
PKEY = ["game_id", "play_id"]
TIME_FMT = "%Y-%m-%dT%H:%M:%S%.f"
MIN_POST_S = 2.0
VERTICAL = ["GO", "POST", "CORNER", "WHEEL"]
BREAKING = ["IN", "OUT", "SLANT", "HITCH"]
EXPLOSIVE_YDS = 20
CACHE = Path(os.environ.get("REFRAME_CACHE", str(resultsDir().parent.parent / "reframe-cache")))
SEED = 20261118


def r6(x: Any) -> Any:
    """Round floats recursively so float noise cannot change the file."""
    if isinstance(x, float):
        return None if not np.isfinite(x) else round(x, 6)
    if isinstance(x, (np.floating,)):
        return r6(float(x))
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, dict):
        return {str(k): r6(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [r6(v) for v in x]
    return x


def loadPopulation() -> pl.DataFrame:
    """nfl_id, combine_position, drafted. No Combine measurement columns."""
    cr = pl.read_csv(
        RAW / "combine_results.csv", null_values=["NA"], columns=["nfl_id", "combine_position"]
    )
    pk = pl.read_csv(
        RAW / "players.csv", null_values=["NA"], columns=["nfl_id", "draft_overall_pick"]
    ).select("nfl_id", pl.col("draft_overall_pick").is_not_null().alias("drafted"))
    return cr.join(pk, on="nfl_id", how="left").with_columns(pl.col("drafted").fill_null(False))


def loadPlayerPlay() -> pl.DataFrame:
    """REG, non-nullified player-play rows with the labels the designs need."""
    games = (
        pl.scan_csv(RAW / "games.csv", null_values=["NA"])
        .filter(pl.col("season_type") == "REG")
        .select("game_id", "season", "week")
    )
    return (
        pl.scan_csv(RAW / "player_play.csv", null_values=["NA"], infer_schema_length=20000)
        .filter(pl.col("play_nullified_by_penalty") != "Y")
        .select(
            *KEY,
            "team_abbr",
            "possession_team",
            "lined_up_position",
            "route_ran",
            "target",
            "team_coverage_man_zone",
            "coverage_assignment",
            "pass_result",
            "yards_gained",
            "separation_at_pass_forward",
            "cushion",
        )
        .join(games, on="game_id")
        .collect()
    )


def eventTimes(lf: pl.LazyFrame) -> pl.DataFrame:
    """First ball_snap / pass_forward / pass_arrived time per play, plus snap + 2 s as a string."""
    ev = (
        lf.filter(pl.col("event").is_in(["ball_snap", "pass_forward", "pass_arrived"]))
        .group_by(*PKEY, "event")
        .agg(pl.col("time").min())
        .collect(engine="streaming")
        .pivot(on="event", index=PKEY, values="time")
    )
    for c in ["ball_snap", "pass_forward", "pass_arrived"]:
        if c not in ev.columns:
            ev = ev.with_columns(pl.lit(None, dtype=pl.Utf8).alias(c))
    snap = pl.col("ball_snap").str.to_datetime(TIME_FMT)
    return ev.filter(pl.col("ball_snap").is_not_null()).with_columns(
        (snap + pl.duration(seconds=MIN_POST_S)).dt.strftime("%Y-%m-%dT%H:%M:%S%.3f").alias("snap2"),
        (snap + pl.duration(seconds=6)).dt.strftime("%Y-%m-%dT%H:%M:%S%.3f").alias("snap6"),
    )


def seasonTables(season: int) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """Per player-play speed table, snap positions and pass_forward positions for one season."""
    lf = pl.scan_csv(
        RAW / f"game_tracking_{season}.csv",
        null_values=["NA"],
        schema_overrides={"time": pl.Utf8, "event": pl.Utf8},
    ).select(*KEY, "time", "x", "y", "s", "event")
    ev = eventTimes(lf)
    # pass plays without pass_arrived: cap the window at snap + 6 s
    ev = ev.with_columns(
        pl.coalesce(pl.col("pass_arrived"), pl.col("snap6")).alias("t_end_route")
    )
    sp = (
        lf.join(ev.lazy().select(*PKEY, "ball_snap", "snap2", "pass_forward", "t_end_route"), on=PKEY)
        .filter(pl.col("time") >= pl.col("ball_snap"))
        .group_by(KEY)
        .agg(
            pl.col("s").max().alias("vmax"),
            pl.col("s").filter(pl.col("time") <= pl.col("t_end_route")).max().alias("vmax_route"),
            (pl.col("time").max() >= pl.col("snap2").first()).alias("long_enough"),
            pl.col("pass_forward").first().is_not_null().alias("has_fwd"),
        )
        .collect(engine="streaming")
    )
    snap = (
        lf.filter(pl.col("event") == "ball_snap")
        .group_by(KEY)
        .agg(pl.col("x").first().alias("x0"), pl.col("y").first().alias("y0"))
        .collect(engine="streaming")
    )
    fwd = (
        lf.filter(pl.col("event") == "pass_forward")
        .group_by(KEY)
        .agg(pl.col("x").first().alias("xf"), pl.col("y").first().alias("yf"))
        .collect(engine="streaming")
    )
    return sp, snap, fwd


def oneWayVc(df: pl.DataFrame, group: str, val: str) -> dict[str, Any]:
    """Method-of-moments one-way variance components (unbalanced ANOVA), on rows of df."""
    d = df.drop_nulls(val)
    g = d.group_by(group).agg(pl.col(val).mean().alias("m"), pl.len().alias("n"))
    g = g.filter(pl.col("n") >= 2)
    d = d.join(g.select(group), on=group)
    N, k = d.height, g.height
    if k < 3:
        return {"n_rows": N, "n_groups": k}
    grand = d[val].mean()
    ssb = float((g["n"] * (g["m"] - grand) ** 2).sum())
    ssw = float(
        d.join(g.select(group, "m"), on=group).select(((pl.col(val) - pl.col("m")) ** 2).sum()).item()
    )
    msb, msw = ssb / (k - 1), ssw / (N - k)
    n0 = (N - float((g["n"] ** 2).sum()) / N) / (k - 1)
    vb = max((msb - msw) / n0, 0.0)
    return {
        "n_rows": N,
        "n_groups": k,
        "sd_total": float(d[val].std()),
        "sd_within": float(np.sqrt(msw)),
        "sd_between": float(np.sqrt(vb)),
        "icc_single": float(vb / (vb + msw)),
        "median_rows_per_group": float(g["n"].median()),
    }


def residualise(df: pl.DataFrame, y: str, cats: list[str], nums: list[str]) -> pl.DataFrame:
    """Add column y_res = OLS residual of y on categorical dummies and numeric columns (game-only)."""
    d = df.drop_nulls([y, *cats, *nums])
    parts = [np.ones((d.height, 1))]
    for c in cats:
        dm = d.select(pl.col(c).cast(pl.Utf8)).to_dummies().to_numpy().astype(float)
        parts.append(dm[:, 1:])
    for c in nums:
        parts.append(d[c].to_numpy().astype(float)[:, None])
    X = np.column_stack(parts)
    yy = d[y].to_numpy().astype(float)
    b, *_ = np.linalg.lstsq(X, yy, rcond=None)
    return d.with_columns(pl.Series(f"{y}_res", yy - X @ b))


def splitHalfSb(df: pl.DataFrame, group: str, val: str, minHalf: int) -> dict[str, Any]:
    """Odd/even-week split-half reliability of player means (Spearman-Brown), game-only."""
    g = (
        df.drop_nulls(val)
        .with_columns((pl.col("week") % 2 == 1).alias("odd"))
        .group_by(group)
        .agg(
            pl.col(val).filter(pl.col("odd")).mean().alias("a"),
            pl.col(val).filter(~pl.col("odd")).mean().alias("b"),
            pl.col("odd").sum().alias("na"),
            (~pl.col("odd")).sum().alias("nb"),
        )
        .filter((pl.col("na") >= minHalf) & (pl.col("nb") >= minHalf))
    )
    if g.height < 10:
        return {"n_players": g.height}
    r = float(np.corrcoef(g["a"].to_numpy(), g["b"].to_numpy())[0, 1])
    return {"n_players": g.height, "r_half": r, "sb": 2 * r / (1 + r), "min_per_half": minHalf}


def bPairs(pp: pl.DataFrame, snap: pl.DataFrame, fwd: pl.DataFrame, pos: pl.DataFrame) -> dict[str, pl.DataFrame]:
    """Rookie-vs-rookie WR/TE route reps matched to a Combine DB by fixed alignment rules (outcome-blind)."""
    lab = pp.select(*KEY, "team_abbr", "possession_team", "route_ran", "target", "team_coverage_man_zone",
                    "coverage_assignment", "season", "week",
                    pl.col("separation_at_pass_forward").is_not_null().alias("sep_avail"))
    s = snap.join(lab, on=KEY).join(pos, on="nfl_id")
    off = s.filter(pl.col("combine_position").is_in(["WR", "TE"]) & pl.col("route_ran").is_not_null()
                   & (pl.col("team_abbr") == pl.col("possession_team")))
    de = s.filter((pl.col("combine_position") == "DB") & (pl.col("team_abbr") != pl.col("possession_team")))
    j = off.join(
        de.select(*PKEY, pl.col("nfl_id").alias("db_id"), pl.col("x0").alias("dx0"), pl.col("y0").alias("dy0"),
                  pl.col("coverage_assignment").alias("db_assign")),
        on=PKEY,
    ).with_columns(
        (pl.col("dy0") - pl.col("y0")).abs().alias("lat"),
        (pl.col("dx0") - pl.col("x0")).abs().alias("dep"),
    ).with_columns((pl.col("lat") ** 2 + pl.col("dep") ** 2).sqrt().alias("dist"))
    # nearest tracked DB to each WR at snap, and nearest tracked WR/TE to each DB at snap (mutual)
    j = j.with_columns(
        (pl.col("dist") == pl.col("dist").min().over(*PKEY, "nfl_id")).alias("db_nearest"),
        (pl.col("dist") == pl.col("dist").min().over(*PKEY, "db_id")).alias("wr_nearest"),
    )
    fw = fwd.select(*KEY, pl.lit(True).alias("trk_fwd"))
    j = j.join(fw, on=KEY, how="left").join(
        fw.rename({"nfl_id": "db_id", "trk_fwd": "db_trk_fwd"}), on=["game_id", "play_id", "db_id"], how="left"
    ).with_columns(
        (pl.col("trk_fwd").fill_null(False) & pl.col("db_trk_fwd").fill_null(False)).alias("pair_dist_avail"),
        pl.when(pl.col("route_ran").is_in(VERTICAL)).then(pl.lit("vertical"))
        .when(pl.col("route_ran").is_in(BREAKING)).then(pl.lit("breaking"))
        .otherwise(pl.lit("other")).alias("route_group"),
    )
    base = j.filter(pl.col("db_nearest") & pl.col("wr_nearest"))
    rules = {
        # R1: man coverage, DB charted MAN, mutual nearest at snap, lined up within 3 yd laterally, 12 yd deep
        "R1_man_assigned_aligned": base.filter(
            (pl.col("team_coverage_man_zone") == "MAN_COVERAGE") & (pl.col("db_assign") == "MAN")
            & (pl.col("lat") <= 3) & (pl.col("dep") <= 12)
        ),
        # R2: any coverage, mutual nearest at snap, within 2 yd laterally and 10 yd deep
        "R2_any_aligned": base.filter((pl.col("lat") <= 2) & (pl.col("dep") <= 10)),
        # R3: man coverage (team label), mutual nearest at snap within 3 yd lat / 12 yd deep, any DB label
        "R3_man_team_aligned": base.filter(
            (pl.col("team_coverage_man_zone") == "MAN_COVERAGE") & (pl.col("lat") <= 3) & (pl.col("dep") <= 12)
        ),
    }
    keep = [*KEY, "db_id", "combine_position", "route_ran", "route_group", "target", "season", "week",
            "sep_avail", "pair_dist_avail", "team_coverage_man_zone"]
    return {k: v.select(keep).unique(subset=[*KEY]) for k, v in rules.items()}


def pairSummary(t: pl.DataFrame) -> dict[str, Any]:
    """Counts for a matched-rep table: reps, players, pairs, reps per player, distinct opponents."""
    out: dict[str, Any] = {}
    cells = {
        "all_routes": t,
        "vertical": t.filter(pl.col("route_group") == "vertical"),
        "vertical_pair_dist": t.filter((pl.col("route_group") == "vertical") & pl.col("pair_dist_avail")),
        "all_pair_dist": t.filter(pl.col("pair_dist_avail")),
        "targeted": t.filter(pl.col("target")),
    }
    for name, c in cells.items():
        if c.height == 0:
            out[name] = {"reps": 0}
            continue
        wr = c.group_by("nfl_id").agg(pl.len().alias("n"), pl.col("db_id").n_unique().alias("opp"))
        db = c.group_by("db_id").agg(pl.len().alias("n"), pl.col("nfl_id").n_unique().alias("opp"))
        pr = c.group_by("nfl_id", "db_id").len()
        out[name] = {
            "reps": c.height,
            "n_off_players": wr.height,
            "n_db": db.height,
            "n_pairs": pr.height,
            "off_with_ge10_reps": int((wr["n"] >= 10).sum()),
            "db_with_ge10_reps": int((db["n"] >= 10).sum()),
            "median_reps_per_off": float(wr["n"].median()),
            "median_reps_per_db": float(db["n"].median()),
            "median_distinct_db_per_off": float(wr["opp"].median()),
            "median_distinct_off_per_db": float(db["opp"].median()),
            "median_reps_per_pair": float(pr["len"].median()),
            "max_reps_per_pair": int(pr["len"].max()),
            "sep_avail_share": float(c["sep_avail"].mean()),
        }
    return out


def main() -> None:
    pop = loadPopulation()
    pos = pop.select("nfl_id", "combine_position")
    pp = loadPlayerPlay()
    sps, snaps, fwds = [], [], []
    for season in SEASONS:
        sp, sn, fw = seasonTables(season)
        sps.append(sp)
        snaps.append(sn)
        fwds.append(fw)
        print(f"season {season}: player-plays {sp.height}, snap rows {sn.height}, fwd rows {fw.height}")
    sp, snap, fwd = pl.concat(sps), pl.concat(snaps), pl.concat(fwds)
    lab = pp.select(*KEY, "season", "week", "route_ran", "yards_gained", "lined_up_position", "pass_result")
    play = sp.join(lab, on=KEY, how="inner").join(pos, on="nfl_id").filter(pl.col("long_enough"))

    # ---------------- Design A counts (ids + counts only go to the cache) ----------------
    vert = play.filter(pl.col("route_ran").is_in(VERTICAL) & pl.col("combine_position").is_in(["WR", "TE"]))
    expl = play.filter((pl.col("combine_position") == "DB") & (pl.col("yards_gained") >= EXPLOSIVE_YDS))
    countsA = (
        play.group_by("nfl_id", "combine_position").agg(pl.len().alias("n_plays"),
                                                        (pl.col("week") % 2 == 1).sum().alias("n_odd"))
        .join(vert.group_by("nfl_id").agg(pl.len().alias("n_vertical")), on="nfl_id", how="left")
        .join(expl.group_by("nfl_id").agg(pl.len().alias("n_explosive")), on="nfl_id", how="left")
        .fill_null(0)
        .sort("nfl_id")
    )
    CACHE.mkdir(parents=True, exist_ok=True)
    countsA.write_parquet(CACHE / "countsA.parquet")

    # ---------------- Game-only variance components for A (scalars) ----------------
    vcA: dict[str, Any] = {}
    for g in ["WR", "TE", "DB", "DL", "OL"]:
        pg_ = play.filter(pl.col("combine_position") == g)
        q = countsA.filter((pl.col("combine_position") == g) & (pl.col("n_plays") >= 100))
        # season ceiling = p95 of per-play vmax per player-season, then mean over seasons (game-only)
        ceil = (
            pg_.join(q.select("nfl_id"), on="nfl_id")
            .group_by("nfl_id", "season").agg(pl.col("vmax").quantile(0.95).alias("c"), pl.len().alias("m"))
            .filter(pl.col("m") >= 20).group_by("nfl_id").agg(pl.col("c").mean())
        )
        vcA[g] = {
            "per_play_vmax": oneWayVc(pg_.join(q.select("nfl_id"), on="nfl_id"), "nfl_id", "vmax"),
            "ceiling_p95_between_player_sd": float(ceil["c"].std()) if ceil.height > 2 else None,
            "n_ceiling_players": ceil.height,
            "ceiling_split_half": splitHalfSb(pg_.join(q.select("nfl_id"), on="nfl_id"), "nfl_id", "vmax", 50),
        }
    vcA["WR_TE_vertical_vmax_route"] = {
        g: oneWayVc(vert.filter(pl.col("combine_position") == g), "nfl_id", "vmax_route") for g in ["WR", "TE"]
    }
    vcA["WR_vertical_split_half"] = splitHalfSb(vert.filter(pl.col("combine_position") == "WR"), "nfl_id", "vmax_route", 8)
    vcA["DB_explosive_vmax"] = oneWayVc(expl, "nfl_id", "vmax")
    vcA["DB_explosive_split_half"] = splitHalfSb(expl, "nfl_id", "vmax", 4)

    # ---------------- Design B pairs (outcome-blind rules) ----------------
    rules = bPairs(pp, snap, fwd, pos)
    summB = {}
    for k, t in rules.items():
        t.write_parquet(CACHE / f"pairsB_{k}.parquet")
        summB[k] = pairSummary(t)
    # game-only variance components of the two separation outcomes on R2 reps (scalars)
    r2 = rules["R2_any_aligned"]
    sepTab = r2.join(pp.select(*KEY, "separation_at_pass_forward"), on=KEY, how="left")
    pdist = (
        r2.join(fwd.select(*KEY, "xf", "yf"), on=KEY)
        .join(fwd.select(pl.col("game_id"), pl.col("play_id"), pl.col("nfl_id").alias("db_id"),
                         pl.col("xf").alias("dxf"), pl.col("yf").alias("dyf")), on=["game_id", "play_id", "db_id"])
        .with_columns((((pl.col("xf") - pl.col("dxf")) ** 2 + (pl.col("yf") - pl.col("dyf")) ** 2).sqrt()).alias("pair_dist"))
    )
    vcB: dict[str, Any] = {}
    for nm, tab, col in [("sep_at_fwd", sepTab, "separation_at_pass_forward"), ("pair_dist_at_fwd", pdist, "pair_dist")]:
        for rg in ["all", "vertical"]:
            tt = tab if rg == "all" else tab.filter(pl.col("route_group") == "vertical")
            tt = residualise(tt, col, ["route_ran"], [])
            vcB[f"{nm}_{rg}"] = {
                "by_off": oneWayVc(tt, "nfl_id", f"{col}_res"),
                "by_db": oneWayVc(tt, "db_id", f"{col}_res"),
            }

    # ---------------- Design C structure (WR/TE route reps with separation) ----------------
    wrRoutes = pp.join(pos, on="nfl_id").filter(
        pl.col("combine_position").is_in(["WR", "TE"]) & pl.col("route_ran").is_not_null()
    )
    cTab = wrRoutes.select(*KEY, "combine_position", "route_ran", "team_coverage_man_zone", "target", "season", "week",
                           pl.col("separation_at_pass_forward").is_not_null().alias("sep_avail"),
                           pl.col("cushion").is_not_null().alias("cushion_avail")).with_columns(
        pl.when(pl.col("route_ran").is_in(VERTICAL)).then(pl.lit("vertical"))
        .when(pl.col("route_ran").is_in(BREAKING)).then(pl.lit("breaking"))
        .otherwise(pl.lit("other")).alias("route_group")
    )
    cTab.write_parquet(CACHE / "repsC.parquet")
    vcC: dict[str, Any] = {}
    sepC = wrRoutes.filter(pl.col("combine_position") == "WR")
    for label, nums in [("route_cov", []), ("route_cov_cushion", ["cushion"])]:
        rr = residualise(sepC.drop_nulls("team_coverage_man_zone"), "separation_at_pass_forward",
                         ["route_ran", "team_coverage_man_zone"], nums)
        vrg = rr.with_columns(pl.when(pl.col("route_ran").is_in(VERTICAL)).then(pl.lit("vertical"))
                              .when(pl.col("route_ran").is_in(BREAKING)).then(pl.lit("breaking"))
                              .otherwise(pl.lit("other")).alias("rg"))
        vcC[label] = {
            "all": oneWayVc(rr, "nfl_id", "separation_at_pass_forward_res"),
            "vertical": oneWayVc(vrg.filter(pl.col("rg") == "vertical"), "nfl_id", "separation_at_pass_forward_res"),
            "breaking": oneWayVc(vrg.filter(pl.col("rg") == "breaking"), "nfl_id", "separation_at_pass_forward_res"),
            "split_half_all": splitHalfSb(rr, "nfl_id", "separation_at_pass_forward_res", 50),
        }
        # between-player correlation of vertical and breaking residual means (for the difference score)
        pm = vrg.filter(pl.col("rg").is_in(["vertical", "breaking"])).group_by("nfl_id").agg(
            pl.col("separation_at_pass_forward_res").filter(pl.col("rg") == "vertical").mean().alias("v"),
            pl.col("separation_at_pass_forward_res").filter(pl.col("rg") == "breaking").mean().alias("b"),
            (pl.col("rg") == "vertical").sum().alias("nv"), (pl.col("rg") == "breaking").sum().alias("nb"),
        ).filter((pl.col("nv") >= 20) & (pl.col("nb") >= 20))
        vcC[label]["vert_break_player_means_r"] = float(np.corrcoef(pm["v"], pm["b"])[0, 1]) if pm.height > 5 else None
        vcC[label]["vert_break_n_players_ge20_each"] = pm.height

    payload = {
        "question": "Game-side structure and scalar variance components for the Phase B reframe power simulations.",
        "hard_rule": "game-only; no Combine feature loaded; cache holds ids, labels and counts only (no outcome values)",
        "method": __doc__,
        "definitions": {
            "vertical_routes": VERTICAL,
            "breaking_routes": BREAKING,
            "explosive_yards": EXPLOSIVE_YDS,
            "vmax": "max raw s from ball_snap on (viability_game rule)",
            "vmax_route": "max raw s from ball_snap to pass_arrived (or snap + 6 s if none)",
            "min_post_snap_s": MIN_POST_S,
        },
        "n_player_plays_tracked_long_enough": play.height,
        "designA_counts": {
            g: {
                "players": int(c.height),
                "players_ge100_plays": int((c["n_plays"] >= 100).sum()),
                "players_ge10_vertical": int((c["n_vertical"] >= 10).sum()),
                "players_ge20_vertical": int((c["n_vertical"] >= 20).sum()),
                "players_ge5_explosive": int((c["n_explosive"] >= 5).sum()),
                "players_ge10_explosive": int((c["n_explosive"] >= 10).sum()),
                "median_plays": float(c["n_plays"].median()),
                "median_vertical": float(c["n_vertical"].median()),
                "median_explosive": float(c["n_explosive"].median()),
            }
            for (g,), c in countsA.partition_by("combine_position", as_dict=True, include_key=True).items()
        },
        "designA_game_variance_components": vcA,
        "designB_pairs": summB,
        "designB_rules": {
            "common": "WR/TE route runner on offense and opposing Combine DB both tracked at ball_snap; mutual nearest "
                      "(DB is the nearest tracked DB to the receiver and the receiver the nearest tracked WR/TE to the DB)",
            "R1_man_assigned_aligned": "team MAN_COVERAGE, DB coverage_assignment == MAN, lateral <= 3 yd, depth <= 12 yd",
            "R2_any_aligned": "any coverage, lateral <= 2 yd, depth <= 10 yd",
            "R3_man_team_aligned": "team MAN_COVERAGE, lateral <= 3 yd, depth <= 12 yd",
        },
        "designB_game_variance_components": vcB,
        "designC_counts": {
            "wr_route_reps": int(cTab.filter(pl.col("combine_position") == "WR").height),
            "wr_route_reps_sep": int(cTab.filter((pl.col("combine_position") == "WR") & pl.col("sep_avail")).height),
            "wr_players": int(cTab.filter(pl.col("combine_position") == "WR")["nfl_id"].n_unique()),
            "te_players": int(cTab.filter(pl.col("combine_position") == "TE")["nfl_id"].n_unique()),
        },
        "designC_game_variance_components": vcC,
    }
    path = writeResults("reframe-game-structure", r6(payload))
    print(f"wrote {path.name}; cache {CACHE}")
    for k, v in summB.items():
        a = v["all_routes"]
        print(k, "reps", a.get("reps"), "WR/TE", a.get("n_off_players"), "DB", a.get("n_db"), "pairs", a.get("n_pairs"),
              "| vertical reps", v["vertical"].get("reps"))


if __name__ == "__main__":
    main()
