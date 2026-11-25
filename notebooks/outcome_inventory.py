"""Step 1 outcome inventory (docs/strategy/2026-11-24-outcome-strategy.md, section 6). OUTCOME-BLIND; NO COMBINE DATA.

Question (Tyler, 2026-11-24, written before it ran): for each of the five candidate outcome ideas, raw and "over expected",
how reliable is the player-level outcome, how many players have enough plays, and what true correlation would a later
Combine test need for 80% power at that n and reliability?

HARD RULE: no Combine feature is read or joined. The two player sets are ID lists only:
- board_wr_94: results/same-forty-board.json players with position "WR" (only nfl_id and position are taken).
- carry_79: the Speed Carry #11 primary set = board players with in_sunday_sample true (only nfl_id, position and the flag
  are taken); the sorted id list must hash to results/speed-carry.json carry_idset_sha256 (checked, else exit).
No Combine file (combine_results.csv, combine_tracking.csv) is opened here.

ROWS: player_play, REG games (games.csv), play_nullified_by_penalty != "Y", offense rows (team_abbr == possession_team)
with route_ran non-null ("route rows"; every route runner in the data, all positions). Targets = route rows with target.
Events (ball_snap, pass_forward, pass_arrived) are the first time of each event per play in game_tracking_<season>.csv.
throw time t_forward = pass_forward - ball_snap (s).

EXPECTATION MODELS ("over expected"): OLS (linear probability for 0/1) fit on ALL route runners' rows of that unit, context
only: never player identity, his speed or any Combine feature. Categorical columns get dummies (null is its own level);
numeric columns enter linearly, plus a square where listed. The player-level derived outcome is his mean residual.

RELIABILITY: per player, the mean of the unit values in odd weeks and in even weeks (all seasons 2023-25 pooled; the
"full season" target of Spearman-Brown is the player's full-sample mean). Players need >= MIN_HALF units in each half.
In carry_79 (WR + TE) each half-mean is centred on its position mean (position FE); board_wr_94 is all WR. Pearson r of
the half-means, Spearman-Brown 2r/(1+r), 95% percentile player bootstrap (N_BOOT draws, position-centring redone in each).

POWER: observed partial r needed for 80% power at two-sided alpha (Fisher z, df n - 3 - K_COVARIATES, K = 4 as in the
section-1 table): r_obs = tanh((z_a + z_b) / sqrt(n - 3 - K)); true rho needed = r_obs / sqrt(reliability) (outcome-side
attenuation only). Also reported at alpha 0.025 (two primaries). Pass bar: reliability (point) >= 0.7 and n >= 60.

Run: BDB_DATA_DIR=<raw> PYTHONPATH=src:notebooks python notebooks/outcome_inventory.py
"""

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from bowl.paths import rawDataDir, resultsDir
from bowl.results import writeResults

LABEL = "outcome-blind inventory; no Combine data"
OUT_NAME = "outcome-inventory"
SEED = 20261124
N_BOOT = 1000
MIN_HALF = 3
MIN_HALF_SENS = 1
REL_BAR = 0.7
N_BAR = 60
K_COVARIATES = 4
Z_POWER = 0.8416212335729143
Z_ALPHA = {"0.05": 1.959963984540054, "0.025": 2.241402727604947}
SEASONS = (2023, 2024, 2025)
KEY = ["game_id", "play_id", "nfl_id"]
PKEY = ["game_id", "play_id"]
TIME_FMT = "%Y-%m-%dT%H:%M:%S%.f"
VERTICAL = ["GO", "POST", "CORNER", "WHEEL"]
DEEP_YD = 20
UT_WINDOW_MS = 500
UT_DROP_YPS = 1.5
UT_TURN_DEG = 90.0
UT_MIN_FRAMES = 4
UT_ARRIVAL_TOL_MS = 50
ARRIVAL_FALLBACK = ["pass_outcome_caught", "pass_outcome_incomplete", "pass_outcome_interception", "pass_outcome_touchdown",
                    "dropped_pass"]
EVENTS = ["ball_snap", "pass_forward", "pass_arrived", *ARRIVAL_FALLBACK]
UNDERTHROW_DEFINITION = (
    f"Unit: a deep target (targeted route row, pass_length >= {DEEP_YD}). Arrival time t_arrived = the play's pass_arrived "
    f"event; when a play has none (mostly incompletions), the earliest of {ARRIVAL_FALLBACK} instead (arrival_source "
    "'fallback'; that event can trail the true arrival, so base rates are reported by source). Window: his tracking "
    f"frames with time in [t_arrived - {UT_WINDOW_MS} ms, t_arrived]; the last frame must be within {UT_ARRIVAL_TOL_MS} ms "
    f"of t_arrived and the window must hold >= {UT_MIN_FRAMES} frames, else the rep is dropped. Flag = 1 if "
    f"(max s in window - s at the last frame) >= {UT_DROP_YPS} yd/s (sharp deceleration into the catch point) OR the "
    f"absolute change in 'dir' (direction of motion) between the first and last frames of the window > {UT_TURN_DEG} deg "
    "(turned back for the ball). Receiver tracking only: there is no ball tracking, so this is a proxy for an under-thrown "
    "ball, not a measure of it; it needs the section-3 film gate before any use.")
REUSES = [
    "same-forty-board (#R6 board): the 94 WR ids and the in_sunday_sample flag (ids only)",
    "speed-carry (#11): the 79-player id set (hash check only) and the vertical-route definition GO/POST/CORNER/WHEEL",
    ("phase-c-outcome-reliability (Phase C stage 1): separation_at_pass_forward per route and YAC over expected, odd/even "
     "reliability on a different population and model"),
    ("football-consequence-gates (qeA) and qeA_consequence (Item A Option 1, the r 0.05 test): EPA per route, catch and "
     "separation_at_pass_forward on runway verticals; the separation and EPA targets here include those reps"),
    "qe4_late_throw (Q-E4): separation on late-throw verticals (subset of the targets here)",
    "film_queue / film_meter: cushion and team_coverage_man_zone as context chips on vertical reps (no test on cushion)",
]


def cacheDir() -> Path:
    d = Path(os.environ.get("OUTCOME_INV_CACHE", tempfile.gettempdir())) / "outcome_inventory_cache"
    d.mkdir(parents=True, exist_ok=True)
    return d


def r6(x: Any) -> Any:
    """Round floats recursively; non-finite -> None."""
    if isinstance(x, (float, np.floating)):
        return None if not np.isfinite(x) else round(float(x), 6)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, dict):
        return {str(k): r6(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [r6(v) for v in x]
    return x


# ---------------------------------------------------------------------------------------------
# ID lists (no Combine values kept)
# ---------------------------------------------------------------------------------------------
def loadIdSets() -> dict[str, dict[int, str]]:
    """board_wr_94 and carry_79 as {nfl_id: position}. Only id, position and the 79 flag are read from the board JSON."""
    board = json.loads((resultsDir() / "same-forty-board.json").read_text())
    rows = [(int(p["nfl_id"]), str(p["position"]), bool(p["in_sunday_sample"])) for p in board["players"]]
    del board
    wr = {i: pos for i, pos, _ in rows if pos == "WR"}
    s79 = {i: pos for i, pos, flag in rows if flag}
    sha = hashlib.sha256(",".join(str(i) for i in sorted(s79)).encode()).hexdigest()
    lock = json.loads((resultsDir() / "speed-carry.json").read_text())["carry_idset_sha256"]
    if sha != lock or len(s79) != 79 or len(wr) != 94:
        raise SystemExit(f"id sets do not match: 79-set hash ok={sha == lock}, n79={len(s79)}, nWR={len(wr)}")
    return {"board_wr_94": wr, "carry_79": s79}


# ---------------------------------------------------------------------------------------------
# Game data
# ---------------------------------------------------------------------------------------------
def loadGames() -> pl.DataFrame:
    return (pl.read_csv(rawDataDir() / "games.csv", null_values=["NA"])
            .filter(pl.col("season_type") == "REG")
            .select("game_id", "season", "week", "home_team_abbr", "visitor_team_abbr"))


def loadPlayerPlay() -> pl.DataFrame:
    """All REG, non-nullified player_play rows with the columns used (offense and defense)."""
    cols = [*KEY, "team_abbr", "possession_team", "lined_up_position", "route_ran", "target", "pass_result",
            "pass_length", "expected_points_added", "yards_after_catch", "expected_yards_after_catch",
            "separation_at_pass_forward", "cushion", "team_coverage_man_zone", "team_coverage_type", "down",
            "yards_to_go", "yardline_side", "yardline_number", "receiver_alignment", "coverage_assignment"]
    g = loadGames()
    return (pl.scan_csv(rawDataDir() / "player_play.csv", null_values=["NA"], infer_schema_length=50000)
            .filter(pl.col("play_nullified_by_penalty") != "Y")
            .select(cols).collect()
            .join(g, on="game_id", how="inner")
            .with_columns(
                (pl.col("team_abbr") == pl.col("possession_team")).alias("offense"),
                pl.when(pl.col("possession_team") == pl.col("home_team_abbr")).then(pl.col("visitor_team_abbr"))
                .otherwise(pl.col("home_team_abbr")).alias("def_team"),
                pl.when(pl.col("yardline_side").is_null()).then(pl.lit(50))
                .when(pl.col("yardline_side") == pl.col("possession_team")).then(100 - pl.col("yardline_number"))
                .otherwise(pl.col("yardline_number")).cast(pl.Float64).alias("yards_to_goal"),
                pl.col("target").fill_null(False)))


def trackingPass(season: int, deepKeys: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """Per play event times (ms), ball_snap positions of every tracked player, and frames for the deep-target keys."""
    c = cacheDir()
    paths = [c / f"{n}_{season}.parquet" for n in ("events", "snap", "frames")]
    if all(p.exists() for p in paths):
        return tuple(pl.read_parquet(p) for p in paths)  # type: ignore[return-value]
    lf = (pl.scan_csv(rawDataDir() / f"game_tracking_{season}.csv", null_values=["NA"],
                      schema_overrides={"time": pl.Utf8, "event": pl.Utf8})
          .select(*KEY, "time", "x", "y", "s", "dir", "event"))
    evRows = (lf.filter(pl.col("event").is_in(EVENTS))
              .select(*KEY, "time", "x", "y", "event").collect(engine="streaming")
              .with_columns(pl.col("time").str.to_datetime(TIME_FMT).dt.epoch("ms").alias("ms")))
    ev = evRows.group_by(*PKEY, "event").agg(pl.col("ms").min()).pivot(on="event", index=PKEY, values="ms")
    for e in EVENTS:
        if e not in ev.columns:
            ev = ev.with_columns(pl.lit(None, dtype=pl.Int64).alias(e))
    ev = ev.with_columns(
        pl.min_horizontal([pl.when(pl.col(e) >= pl.col("pass_forward")).then(pl.col(e)) for e in ARRIVAL_FALLBACK]).alias("fallback"))
    ev = ev.with_columns(pl.coalesce("pass_arrived", "fallback").alias("t_arr"),
                         pl.when(pl.col("pass_arrived").is_not_null()).then(pl.lit("pass_arrived"))
                         .when(pl.col("fallback").is_not_null()).then(pl.lit("fallback")).otherwise(None).alias("arrival_source"))
    snap = (evRows.filter(pl.col("event") == "ball_snap").sort("ms").group_by(KEY)
            .agg(pl.col("x").first().alias("x0"), pl.col("y").first().alias("y0")))
    frames = (lf.join(deepKeys.select(KEY).lazy(), on=KEY, how="semi").select(*KEY, "time", "s", "dir")
              .collect(engine="streaming")
              .with_columns(pl.col("time").str.to_datetime(TIME_FMT).dt.epoch("ms").alias("ms")).drop("time"))
    for p, d in zip(paths, (ev, snap, frames), strict=True):
        d.write_parquet(p)
    return ev, snap, frames


# ---------------------------------------------------------------------------------------------
# Expectation model
# ---------------------------------------------------------------------------------------------
def olsResidual(df: pl.DataFrame, y: str, cats: list[str], nums: list[str], squares: list[str],
                name: str) -> tuple[pl.DataFrame, dict[str, Any]]:
    """Fit y ~ cats (dummies, null a level) + nums (+ squares) on df; return KEY + '<name>' residual and model info."""
    d = df.drop_nulls([y, *nums])
    parts = [np.ones((d.height, 1))]
    nLevels = {}
    for c in cats:
        dm = d.select(pl.col(c).cast(pl.Utf8).fill_null("NA").alias(c)).to_dummies().to_numpy().astype(float)
        nLevels[c] = dm.shape[1]
        parts.append(dm[:, 1:])
    for c in nums:
        v = d[c].cast(pl.Float64).to_numpy()
        parts.append(((v - v.mean()) / (v.std() or 1.0))[:, None])
        if c in squares:
            z = (v - v.mean()) / (v.std() or 1.0)
            parts.append((z ** 2)[:, None])
    X = np.hstack(parts)
    yy = d[y].cast(pl.Float64).to_numpy()
    beta, *_ = np.linalg.lstsq(X, yy, rcond=None)
    res = yy - X @ beta
    info = {"formula": f"{y} ~ " + " + ".join([f"C({c})" for c in cats] + nums + [f"{c}^2" for c in squares]),
            "fit_on": "all route runners' rows of this unit (every nfl_id in player_play)", "n_rows": d.height,
            "n_dropped_for_null_numeric": df.height - d.height, "n_columns": X.shape[1], "levels": nLevels,
            "r2": float(1 - res.var() / yy.var())}
    return d.select(KEY).with_columns(pl.Series(name, res)), info


# ---------------------------------------------------------------------------------------------
# Reliability and power
# ---------------------------------------------------------------------------------------------
def centre(v: np.ndarray, pos: np.ndarray) -> np.ndarray:
    out = v.copy()
    for p in np.unique(pos):
        m = pos == p
        out[m] = v[m] - v[m].mean()
    return out


def sbOf(yo: np.ndarray, ye: np.ndarray, pos: np.ndarray) -> float:
    a, b = centre(yo, pos), centre(ye, pos)
    if a.std() == 0 or b.std() == 0:
        return float("nan")
    r = float(np.corrcoef(a, b)[0, 1])
    return 2 * r / (1 + r)


def rhoNeeded(n: int, rel: float | None) -> dict[str, Any]:
    """Observed r and true rho needed for 80% power (Fisher z, df n - 3 - K) at each alpha."""
    out: dict[str, Any] = {}
    df = n - 3 - K_COVARIATES
    for a, za in Z_ALPHA.items():
        if df <= 0:
            out[a] = {"r_obs_needed": None, "rho_needed": None}
            continue
        rObs = float(np.tanh((za + Z_POWER) / np.sqrt(df)))
        rho = rObs / np.sqrt(rel) if rel is not None and np.isfinite(rel) and rel > 0 else float("nan")
        out[a] = {"r_obs_needed": rObs, "rho_needed": rho, "reachable": bool(np.isfinite(rho) and rho < 1)}
    return out


def reliabilityBlock(units: pl.DataFrame, ids: dict[int, str], minHalf: int, rng: np.random.Generator) -> dict[str, Any]:
    """units: nfl_id, week, y (one row per unit). GAME-ONLY."""
    d = units.filter(pl.col("nfl_id").is_in(list(ids)))
    h = (d.with_columns((pl.col("week") % 2 == 1).alias("odd")).group_by("nfl_id").agg(
        pl.col("y").filter(pl.col("odd")).mean().alias("yo"), pl.col("odd").sum().alias("no"),
        pl.col("y").filter(~pl.col("odd")).mean().alias("ye"), (~pl.col("odd")).sum().alias("ne"),
        pl.len().alias("n"), pl.col("y").mean().alias("ybar"))
         .filter((pl.col("no") >= minHalf) & (pl.col("ne") >= minHalf)).sort("nfl_id"))
    out: dict[str, Any] = {"n_players_in_set_with_any_unit": d["nfl_id"].n_unique(), "n_units_in_set": d.height,
                           "unit_mean": d["y"].mean(), "unit_sd": d["y"].std(), "min_units_per_half": minHalf,
                           "n_players": h.height}
    if h.height < 10:
        out.update({"reliability_SB": None, "ci95_SB": [None, None], "pass": False})
        out["power_80"] = rhoNeeded(h.height, None)
        return out
    yo, ye = h["yo"].to_numpy(), h["ye"].to_numpy()
    pos = np.array([ids[i] for i in h["nfl_id"].to_list()])
    point = sbOf(yo, ye, pos)
    n = h.height
    draws = np.array([sbOf(yo[ix], ye[ix], pos[ix]) for ix in (rng.integers(0, n, n) for _ in range(N_BOOT))])
    ok = draws[np.isfinite(draws)]
    lo, hi = (float(np.percentile(ok, 2.5)), float(np.percentile(ok, 97.5))) if ok.size else (float("nan"),) * 2
    out.update({
        "units_per_player_median": float(h["n"].median()), "units_per_player_p10_p90": [float(h["n"].quantile(0.1)), float(h["n"].quantile(0.9))],
        "player_mean_of_means": float(h["ybar"].mean()), "player_sd_of_means": float(h["ybar"].std()),
        "r_half": point / (2 - point) if np.isfinite(point) else None,
        "reliability_SB": point, "ci95_SB": [lo, hi], "position_fe": len(set(pos)) > 1,
        "pass": bool(np.isfinite(point) and point >= REL_BAR and n >= N_BAR),
        "power_80": rhoNeeded(n, point),
        "power_80_at_ci_lower": rhoNeeded(n, lo), "power_80_at_ci_upper": rhoNeeded(n, hi)})
    return out


# ---------------------------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------------------------
def cushionCheck(pp: pl.DataFrame, snap: pl.DataFrame) -> dict[str, Any]:
    """What 'cushion' is: offense vs defense rows, and geometry at ball_snap for pairs whose cushion values coincide."""
    off = pp.filter(pl.col("offense") & pl.col("cushion").is_not_null())
    dfn = pp.filter(~pl.col("offense") & pl.col("cushion").is_not_null())
    byRole = {
        "offense_rows_with_cushion": off.height, "offense_route_rows_with_cushion": off.filter(pl.col("route_ran").is_not_null()).height,
        "offense_rows_with_cushion_by_lined_up_position": dict(off.group_by("lined_up_position").len().sort("len", descending=True).rows()),
        "defense_rows_with_cushion": dfn.height,
        "defense_rows_with_cushion_by_lined_up_position": dict(dfn.group_by("lined_up_position").len().sort("len", descending=True).head(6).rows()),
        "route_rows_cushion_null_share": pp.filter(pl.col("offense") & pl.col("route_ran").is_not_null())["cushion"].is_null().mean(),
        "offense_cushion_mean_sd_median": [off["cushion"].mean(), off["cushion"].std(), off["cushion"].median()],
        "defense_cushion_mean_sd_median": [dfn["cushion"].mean(), dfn["cushion"].std(), dfn["cushion"].median()]}
    pairs = (off.select(*PKEY, pl.col("nfl_id").alias("off_id"), pl.col("cushion").alias("c_off"))
             .join(dfn.select(*PKEY, pl.col("nfl_id").alias("def_id"), pl.col("cushion").alias("c_def"), pl.col("lined_up_position").alias("def_pos")), on=PKEY)
             .filter((pl.col("c_off") - pl.col("c_def")).abs() < 0.005))
    s = snap.select(*PKEY, "nfl_id", "x0", "y0")
    g = (pairs.join(s.rename({"nfl_id": "off_id", "x0": "xo", "y0": "yo"}), on=[*PKEY, "off_id"])
         .join(s.rename({"nfl_id": "def_id", "x0": "xd", "y0": "yd"}), on=[*PKEY, "def_id"])
         .with_columns(((pl.col("xo") - pl.col("xd")) ** 2 + (pl.col("yo") - pl.col("yd")) ** 2).sqrt().alias("euclid"),
                       (pl.col("xo") - pl.col("xd")).abs().alias("depth"), (pl.col("yo") - pl.col("yd")).abs().alias("lateral")))
    offWithTrackedDef = off.join(dfn.select(PKEY).unique(), on=PKEY, how="semi").height
    geom = {"pairs_with_equal_cushion": pairs.height, "pairs_with_both_snap_positions": g.height,
            "offense_rows_on_plays_with_a_tracked_defender_with_cushion": offWithTrackedDef,
            "share_of_those_with_an_equal_cushion_defender": pairs.select(*PKEY, "off_id").n_unique() / max(offWithTrackedDef, 1)}
    if g.height:
        geom.update({
            "median_abs_cushion_minus_euclid_at_snap": float((g["c_off"] - g["euclid"]).abs().median()),
            "share_within_0p1yd_of_euclid": float(((g["c_off"] - g["euclid"]).abs() < 0.1).mean()),
            "median_abs_cushion_minus_depth_at_snap": float((g["c_off"] - g["depth"]).abs().median()),
            "share_within_0p1yd_of_depth": float(((g["c_off"] - g["depth"]).abs() < 0.1).mean()),
            "matched_defender_position": dict(g.group_by("def_pos").len().sort("len", descending=True).head(5).rows())})
    return {"by_role": byRole, "geometry_check": geom}


def underthrowFlags(frames: pl.DataFrame, ev: pl.DataFrame) -> pl.DataFrame:
    """Per deep-target key: drop, turn and flag (null when the window fails the frame rules)."""
    w = (frames.join(ev.select(*PKEY, "t_arr"), on=PKEY, how="inner")
         .filter(pl.col("t_arr").is_not_null() & (pl.col("ms") >= pl.col("t_arr") - UT_WINDOW_MS)
                 & (pl.col("ms") <= pl.col("t_arr") + UT_ARRIVAL_TOL_MS))
         .sort([*KEY, "ms"]))
    a = (w.group_by(KEY).agg(pl.len().alias("nf"), pl.col("s").max().alias("smax"), pl.col("s").last().alias("sarr"),
                             pl.col("dir").first().alias("d0"), pl.col("dir").last().alias("d1"),
                             (pl.col("ms").last() - pl.col("t_arr").first()).abs().alias("lag")))
    turn = (pl.col("d1") - pl.col("d0")).abs()
    a = a.with_columns(pl.when(turn > 180).then(360 - turn).otherwise(turn).alias("turn"),
                       (pl.col("smax") - pl.col("sarr")).alias("drop"))
    okRow = (pl.col("nf") >= UT_MIN_FRAMES) & (pl.col("lag") <= UT_ARRIVAL_TOL_MS) & pl.col("turn").is_not_null() & pl.col("drop").is_not_null()
    return a.with_columns(
        pl.when(okRow).then(((pl.col("drop") >= UT_DROP_YPS) | (pl.col("turn") > UT_TURN_DEG)).cast(pl.Float64)).alias("ut"),
        pl.when(okRow).then((pl.col("drop") >= UT_DROP_YPS).cast(pl.Float64)).alias("ut_drop"),
        pl.when(okRow).then((pl.col("turn") > UT_TURN_DEG).cast(pl.Float64)).alias("ut_turn"))


def buildOutcomes() -> tuple[dict[str, pl.DataFrame], dict[str, Any], dict[str, Any], dict[str, Any]]:
    pp = loadPlayerPlay()
    routes = pp.filter(pl.col("offense") & pl.col("route_ran").is_not_null())
    tgt = routes.filter(pl.col("target"))
    deepKeys = tgt.filter(pl.col("pass_length") >= DEEP_YD).select(KEY)
    evs, snaps, frs = [], [], []
    for s in SEASONS:
        gids = pp.filter(pl.col("season") == s).select("game_id").unique()
        e, sn, f = trackingPass(s, deepKeys.join(gids, on="game_id", how="semi"))
        evs.append(e)
        snaps.append(sn)
        frs.append(f)
    ev = pl.concat(evs, how="diagonal_relaxed").with_columns(
        ((pl.col("pass_forward") - pl.col("ball_snap")) / 1000).alias("t_forward"))
    snap = pl.concat(snaps)
    frames = pl.concat(frs)
    routes = routes.join(ev.select(*PKEY, "t_forward"), on=PKEY, how="left")
    tgt = routes.filter(pl.col("target"))
    models: dict[str, Any] = {}
    units: dict[str, pl.DataFrame] = {}

    def keep(df: pl.DataFrame, col: str, name: str) -> None:
        units[name] = (df.select(KEY).join(routes.select(*KEY, "week"), on=KEY).join(df.select(*KEY, pl.col(col).alias("y")), on=KEY)
                       .drop_nulls("y").filter(pl.col("y").is_not_nan()).select("nfl_id", "week", "y"))

    # 1. EPA family
    keep(tgt, "expected_points_added", "epa_per_target")
    r, models["epa_oe"] = olsResidual(tgt, "expected_points_added", ["down", "team_coverage_man_zone", "route_ran"],
                                      ["pass_length", "yards_to_go", "yards_to_goal"], ["pass_length"], "res")
    keep(r, "res", "epa_oe")
    rec = tgt.filter(pl.col("yards_after_catch").is_not_null() & pl.col("expected_yards_after_catch").is_not_null()).with_columns(
        (pl.col("yards_after_catch") - pl.col("expected_yards_after_catch")).alias("yacoe"))
    keep(rec, "yacoe", "yac_oe")
    tgtC = tgt.with_columns((pl.col("pass_result") == "C").cast(pl.Float64).alias("comp"))
    keep(tgtC, "comp", "completion_per_target")
    r, models["cpoe"] = olsResidual(tgtC, "comp", ["team_coverage_man_zone", "route_ran"], ["pass_length", "t_forward"],
                                    ["pass_length"], "res")
    keep(r, "res", "cpoe")
    # 2. Separation
    keep(tgt, "separation_at_pass_forward", "separation_targets")
    r, models["separation_oe"] = olsResidual(tgt.drop_nulls("separation_at_pass_forward"), "separation_at_pass_forward",
                                             ["route_ran", "team_coverage_man_zone", "lined_up_position"],
                                             ["pass_length", "t_forward"], ["pass_length"], "res")
    keep(r, "res", "separation_oe")
    keep(routes, "separation_at_pass_forward", "separation_all_routes_extra")
    # 3. Deep targets per vertical route run
    teamTs = tgt.group_by("possession_team", "season").agg(pl.len().alias("T"), (pl.col("pass_length") >= DEEP_YD).sum().alias("D"))
    plTs = tgt.group_by("nfl_id", "possession_team", "season").agg(pl.len().alias("Tp"), (pl.col("pass_length") >= DEEP_YD).sum().alias("Dp"))
    vert = (routes.filter(pl.col("route_ran").is_in(VERTICAL))
            .with_columns((pl.col("target") & (pl.col("pass_length").fill_null(0) >= DEEP_YD)).cast(pl.Float64).alias("deep"))
            .join(teamTs, on=["possession_team", "season"], how="left").join(plTs, on=["nfl_id", "possession_team", "season"], how="left")
            .with_columns(pl.col("Tp").fill_null(0), pl.col("Dp").fill_null(0))
            .with_columns(pl.when(pl.col("T") - pl.col("Tp") > 0).then((pl.col("D") - pl.col("Dp")) / (pl.col("T") - pl.col("Tp")))
                          .otherwise(None).alias("team_deep_share_lpo")))
    # no other targeted teammate in that team-season: league share, with a missing-indicator level
    league = float((tgt["pass_length"] >= DEEP_YD).mean())
    vert = vert.with_columns(pl.col("team_deep_share_lpo").is_null().alias("team_share_missing"),
                             pl.col("team_deep_share_lpo").fill_null(league))
    keep(vert, "deep", "deep_per_vertical")
    r, models["deep_per_vertical_oe"] = olsResidual(vert, "deep", ["route_ran", "down", "team_share_missing"],
                                                    ["team_deep_share_lpo", "yards_to_go"], [], "res")
    keep(r, "res", "deep_per_vertical_oe")
    # 4. Under-throw proxy
    flags = underthrowFlags(frames, ev)
    deep = (tgt.filter(pl.col("pass_length") >= DEEP_YD).join(flags.select(*KEY, "ut", "ut_drop", "ut_turn", "drop", "turn"), on=KEY, how="left")
            .join(ev.select(*PKEY, "arrival_source"), on=PKEY, how="left"))
    keep(deep, "ut", "underthrow")
    r, models["underthrow_oe"] = olsResidual(deep.drop_nulls("ut"), "ut", ["team_coverage_type"], ["pass_length", "t_forward"],
                                             ["pass_length"], "res")
    keep(r, "res", "underthrow_oe")
    dd = deep.drop_nulls("ut")
    utInfo = {"definition": UNDERTHROW_DEFINITION, "deep_targets_all_receivers": deep.height,
              "deep_targets_with_valid_window": dd.height, "base_rate_all_receivers": dd["ut"].mean(),
              "base_rate_drop_component": dd["ut_drop"].mean(), "base_rate_turn_component": dd["ut_turn"].mean(),
              "drop_yps_median_p90": [dd["drop"].median(), dd["drop"].quantile(0.9)],
              "turn_deg_median_p90_max": [dd["turn"].median(), dd["turn"].quantile(0.9), dd["turn"].max()],
              "n_and_base_rate_by_arrival_source": {k: [n, m] for k, n, m in dd.group_by("arrival_source").agg(pl.len(), pl.col("ut").mean()).sort("arrival_source").rows()},
              "base_rate_by_pass_result": dict(dd.group_by("pass_result").agg(pl.col("ut").mean()).sort("pass_result").rows())}
    # 5. Cushion
    cush = routes.drop_nulls("cushion").with_columns(pl.concat_str([pl.col("def_team"), pl.col("season").cast(pl.Utf8)], separator="_").alias("def_team_season"))
    keep(cush, "cushion", "cushion")
    r, models["cushion_oe"] = olsResidual(cush, "cushion", ["lined_up_position", "receiver_alignment", "team_coverage_man_zone", "down",
                                                            "def_team_season"], ["yards_to_go", "yards_to_goal"],
                                          ["yards_to_go", "yards_to_goal"], "res")
    keep(r, "res", "cushion_oe")
    tm = (cush.with_columns(pl.col("cushion").sum().over(PKEY).alias("csum"), pl.len().over(PKEY).alias("cn"))
          .filter(pl.col("cn") >= 2).with_columns((pl.col("cushion") - (pl.col("csum") - pl.col("cushion")) / (pl.col("cn") - 1)).alias("tmrel")))
    keep(tm, "tmrel", "cushion_teammate_rel")
    cInfo = cushionCheck(pp, snap)
    cInfo["teammate_rel_rows"] = tm.height
    cInfo["teammate_rel_share_of_cushion_rows"] = tm.height / max(cush.height, 1)
    cInfo["teammate_rel_definition"] = ("his cushion minus the mean cushion of the other offensive route runners with a cushion on the "
                                        "same play; rows where he is the only tracked route runner with a cushion are dropped")
    return units, models, utInfo, cInfo


OUTCOMES: dict[str, dict[str, str]] = {
    "epa_per_target": {"idea": "1 EPA", "kind": "raw", "unit": "target", "def": "expected_points_added on targets"},
    "epa_oe": {"idea": "1 EPA", "kind": "derived", "unit": "target", "def": "EPA minus model (air yards + air^2, down, distance, yards to goal, man/zone, route)"},
    "yac_oe": {"idea": "1 EPA", "kind": "derived", "unit": "reception", "def": "yards_after_catch - expected_yards_after_catch (provided column)"},
    "completion_per_target": {"idea": "1 EPA", "kind": "raw", "unit": "target", "def": "pass_result == C on targets (raw for CPOE)"},
    "cpoe": {"idea": "1 EPA", "kind": "derived", "unit": "target", "def": "completion minus LPM (air yards + air^2, man/zone, route, throw time)"},
    "separation_targets": {"idea": "2 separation", "kind": "raw", "unit": "target", "def": "separation_at_pass_forward on targets"},
    "separation_oe": {"idea": "2 separation", "kind": "derived", "unit": "target", "def": "separation minus model (route, man/zone, alignment = lined_up_position, air yards + air^2, throw time)"},
    "separation_all_routes_extra": {"idea": "2 separation", "kind": "raw (extra, not in the section-6 table)", "unit": "route with a value", "def": "separation_at_pass_forward on every route row with a value"},
    "deep_per_vertical": {"idea": "3 deep targets", "kind": "raw", "unit": "vertical route run (GO/POST/CORNER/WHEEL)", "def": "targeted with pass_length >= 20"},
    "deep_per_vertical_oe": {"idea": "3 deep targets", "kind": "derived", "unit": "vertical route run", "def": "deep minus LPM (route, down, distance, team-season deep share of targets leaving him out; league share plus a missing indicator when he is the team-season's only targeted tracked receiver)"},
    "underthrow": {"idea": "4 under-throws", "kind": "raw", "unit": "deep target with a valid arrival window", "def": "see underthrow_proxy.definition"},
    "underthrow_oe": {"idea": "4 under-throws", "kind": "derived", "unit": "deep target with a valid arrival window", "def": "flag minus LPM (air yards + air^2, throw time, team_coverage_type)"},
    "cushion": {"idea": "5 cushion", "kind": "raw", "unit": "route with a cushion", "def": "pre-snap cushion on his own (offense) row"},
    "cushion_oe": {"idea": "5 cushion", "kind": "derived", "unit": "route with a cushion", "def": "cushion minus model (lined_up_position, receiver_alignment, man/zone, down, distance + ^2, yards to goal + ^2, opponent team-season)"},
    "cushion_teammate_rel": {"idea": "5 cushion", "kind": "derived", "unit": "route with a cushion and >= 1 tracked teammate with one", "def": "his cushion minus his teammates' mean on the same play"},
}


def main() -> None:
    ids = loadIdSets()
    units, models, utInfo, cInfo = buildOutcomes()
    rng = np.random.default_rng(SEED)
    out: dict[str, Any] = {}
    table = []
    for name, meta in OUTCOMES.items():
        u = units[name]
        block: dict[str, Any] = {**meta, "all_receivers_units": u.height, "all_receivers_unit_mean": u["y"].mean(),
                                 "all_receivers_unit_sd": u["y"].std(), "by_set": {}, "sensitivity_min_half_1": {}}
        for sname, sid in ids.items():
            b = reliabilityBlock(u, sid, MIN_HALF, rng)
            block["by_set"][sname] = b
            s1 = reliabilityBlock(u, sid, MIN_HALF_SENS, rng)
            block["sensitivity_min_half_1"][sname] = {k: s1.get(k) for k in ("n_players", "units_per_player_median", "reliability_SB", "ci95_SB", "pass")}
            table.append({"outcome": name, "set": sname, "n": b["n_players"], "units_median": b.get("units_per_player_median"),
                          "reliability_SB": b["reliability_SB"], "ci95": b["ci95_SB"], "pass": b["pass"],
                          "rho_needed_a05": b["power_80"]["0.05"]["rho_needed"]})
        out[name] = block
    payload = {
        "label": LABEL, "question": "Section-6 step 1: per-player reliability, n and base rates for the five outcome ideas, raw and over expected.",
        "hard_rule": "no Combine feature is read or joined; the 94 board WRs and the 79 are id lists only",
        "method": __doc__, "seed": SEED, "n_boot": N_BOOT,
        "bar": {"reliability_SB_min": REL_BAR, "n_players_min": N_BAR, "min_units_per_half": MIN_HALF, "power": 0.8,
                "alpha": "0.05 two-sided (also 0.025 for two primaries)", "k_covariates_in_df": K_COVARIATES},
        "id_sets": {k: {"n": len(v), "by_position": {p: sum(1 for x in v.values() if x == p) for p in sorted(set(v.values()))}} for k, v in ids.items()},
        "id_set_79_hash_matches_speed_carry": True,
        "cushion_what_it_is": cInfo, "underthrow_proxy": utInfo, "expectation_models": models,
        "outcomes": out, "summary_table": table, "reuses_data_from": REUSES,
        "not_done": ["any Combine join or test of a Combine link", "the clip-forty correlation (section 3 step 1; Combine-only, out of scope here)",
                     "simulated power at the scout's smallest meaningful effect (section 3 bar; needs the effect from the scout)",
                     "the section-3 film gate for the under-throw proxy"]}
    path = writeResults(OUT_NAME, r6(payload))
    for row in table:
        if row["set"] == "board_wr_94":
            rel = row["reliability_SB"]
            print(f"{row['outcome']:30s} n={row['n']:3d} rel={'NA' if rel is None else round(rel, 2)} pass={row['pass']}")
    print("wrote", path.name)


if __name__ == "__main__":
    main()
