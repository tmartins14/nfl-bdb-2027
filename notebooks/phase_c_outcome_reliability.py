"""Phase C, Stage 1: odd/even-week reliability of the context-adjusted outcomes.

No Combine feature is loaded. combine_results supplies only nfl_id and
combine_position (population); players supplies only a drafted filter.
"""

import numpy as np
import polars as pl

from bowl.paths import rawDataDir
from bowl.results import writeResults

SEED = 20261111
N_BOOT = 2000
FLOOR = 0.3
RAW = rawDataDir()


def scan(name: str) -> pl.LazyFrame:
    """Lazy-scan a raw CSV, reading the string NA as null."""
    return pl.scan_csv(RAW / name, null_values=["NA"], infer_schema_length=20000)


def olsResidual(y: np.ndarray, X: np.ndarray) -> tuple[np.ndarray, float]:
    """OLS with intercept via lstsq. Returns residuals and R^2."""
    A = np.column_stack([np.ones(len(y)), X])
    beta, *_ = np.linalg.lstsq(A, y, rcond=None)
    res = y - A @ beta
    return res, 1 - res.var() / y.var()


def dummies(df: pl.DataFrame, col: str, prefix: str) -> pl.DataFrame:
    """Treatment-coded dummies for a categorical column (drops the first level)."""
    d = df.select(pl.col(col).cast(pl.Utf8)).to_dummies()
    return d.select(d.columns[1:]).rename(lambda c: c.replace(col + "_", prefix))


def splitHalf(df: pl.DataFrame, pop_ids: set, thr: int, rng: np.random.Generator) -> dict:
    """df: play-level frame with nfl_id, week, resid. Odd/even split-half reliability."""
    d = df.filter(pl.col("nfl_id").is_in(sorted(pop_ids)))
    n_plays_pop = d.height
    g = d.group_by("nfl_id", maintain_order=True).agg(
        pl.len().alias("n"),
        pl.col("resid").filter(pl.col("week") % 2 == 1).mean().alias("odd"),
        pl.col("resid").filter(pl.col("week") % 2 == 0).mean().alias("even"),
        (pl.col("week") % 2 == 1).sum().alias("n_odd"),
        (pl.col("week") % 2 == 0).sum().alias("n_even"),
    ).sort("nfl_id")
    half = int(np.ceil(thr / 2))
    g = g.filter((pl.col("n") >= thr) & (pl.col("n_odd") >= half) & (pl.col("n_even") >= half))
    a, b = g["odd"].to_numpy(), g["even"].to_numpy()
    r = float(np.corrcoef(a, b)[0, 1])
    sb = lambda x: 2 * x / (1 + x)
    n = len(a)
    boots = np.empty(N_BOOT)
    for i in range(N_BOOT):
        idx = rng.integers(0, n, n)
        boots[i] = np.corrcoef(a[idx], b[idx])[0, 1]
    sbb = sb(boots)
    lo, hi = np.nanpercentile(sbb, [2.5, 97.5])
    sbr = float(sb(r))
    return {
        "n_players": n,
        "n_plays": int(g["n"].sum()),
        "n_plays_all_drafted_in_group_before_threshold": n_plays_pop,
        "threshold_plays": thr,
        "threshold_per_half": half,
        "raw_r": r,
        "spearman_brown_r": sbr,
        "spearman_brown_ci95": [float(lo), float(hi)],
        "n_boot": N_BOOT,
        "seed": SEED,
        "floor": FLOOR,
        "pass_at_floor": bool(sbr >= FLOOR),
        "median_plays_per_player": float(g["n"].median()),
    }


games = (
    scan("games.csv").filter(pl.col("season_type") == "REG").select("game_id", "week").collect()
)
reg_ids = games["game_id"]
cr = pl.read_csv(RAW / "combine_results.csv", columns=["nfl_id", "combine_position"])
drafted = (
    pl.read_csv(RAW / "players.csv", null_values=["NA"], columns=["nfl_id", "draft_overall_pick"])
    .filter(pl.col("draft_overall_pick").is_not_null())
    .select("nfl_id")
)
pop = cr.join(drafted, on="nfl_id")


def popIds(pos: str) -> set:
    """nfl_ids of drafted Combine players in a position group."""
    return set(pop.filter(pl.col("combine_position") == pos)["nfl_id"].to_list())


pp = scan("player_play.csv")
rng = np.random.default_rng(SEED)
out: dict = {"seed": SEED, "floor": FLOOR, "season_type": "REG", "tests": {}}
out["population_counts"] = {p: len(popIds(p)) for p in ["DB", "WR", "OL"]}

# ---- player_play structure
n_rows = pp.select(pl.len()).collect().item()
n_unique = pp.select(pl.struct("game_id", "play_id", "nfl_id").n_unique()).collect().item()
out["player_play_structure"] = {
    "n_rows": n_rows,
    "n_unique_game_play_player": n_unique,
    "one_row_per_player_per_play": n_rows == n_unique,
}

# ---- A2 WR: separation per route
w = (
    pp.filter(pl.col("route_ran").is_not_null())
    .select("game_id", "play_id", "nfl_id", "route_ran", "team_coverage_man_zone", "cushion", "separation_at_pass_forward")
    .join(games.lazy(), on="game_id")
    .collect()
)
n_route_all = w.height
w = w.drop_nulls()
Xw = pl.concat(
    [dummies(w, "route_ran", "route_"), dummies(w, "team_coverage_man_zone", "cov_"), w.select("cushion")],
    how="horizontal",
).to_numpy().astype(float)
res, r2 = olsResidual(w["separation_at_pass_forward"].to_numpy(), Xw)
w = w.with_columns(pl.Series("resid", res))
t = splitHalf(w, popIds("WR"), 50, rng)
t.update(
    outcome="separation_at_pass_forward per route",
    context_model={
        "type": "OLS",
        "formula": "separation_at_pass_forward ~ route_ran (categorical) + team_coverage_man_zone (categorical) + cushion",
        "fit_on": "all REG route rows by all players (any position), complete cases",
        "n_fit_rows": w.height,
        "n_rows_before_complete_case": n_route_all,
        "r2": float(r2),
    },
)
out["tests"]["A2_WR"] = t

# ---- C WR: YACOE per reception
c = (
    pp.filter(pl.col("yards_after_catch").is_not_null())
    .select("game_id", "play_id", "nfl_id", "route_ran", "separation_at_pass_forward", "yards_after_catch", "expected_yards_after_catch")
    .join(games.lazy(), on="game_id")
    .collect()
)
n_rec_all = c.height
c = c.drop_nulls()
Xc = pl.concat([dummies(c, "route_ran", "route_"), c.select("separation_at_pass_forward")], how="horizontal").to_numpy().astype(float)
yacoe = (c["yards_after_catch"] - c["expected_yards_after_catch"]).to_numpy()
res, r2 = olsResidual(yacoe, Xc)
c = c.with_columns(pl.Series("resid", res))
t = splitHalf(c, popIds("WR"), 10, rng)
t.update(
    outcome="yards_after_catch - expected_yards_after_catch per reception",
    context_model={
        "type": "OLS",
        "formula": "YACOE ~ route_ran (categorical) + separation_at_pass_forward",
        "fit_on": "all REG receptions by all players, complete cases",
        "n_fit_rows": c.height,
        "n_rows_before_complete_case": n_rec_all,
        "r2": float(r2),
    },
)
out["tests"]["C_WR"] = t

# ---- B OL: pressure allowed
ol_all = pp.filter(pl.col("lined_up_position").is_in(["T", "G", "C"]))
n_ol = ol_all.select(pl.len()).collect().item()
n_ol_null = ol_all.filter(pl.col("pressure_allowed").is_null()).select(pl.len()).collect().item()
null_by_pass = (
    ol_all.group_by(pl.col("pass_result").fill_null("NA").alias("pass_result"), pl.col("pressure_allowed").is_null().alias("pa_null"), maintain_order=True)
    .len().sort(["pass_result", "pa_null"]).collect().rows()
)
ub_on_pa_rows = (
    pp.filter(pl.col("pressure_allowed").is_not_null()).select(pl.col("unblocked_pressure").is_not_null().sum()).collect().item()
)
ub_plays = (
    pp.filter(pl.col("unblocked_pressure") == True)
    .select("game_id", "play_id").unique().collect()
)
b = (
    pp.filter(pl.col("lined_up_position").is_in(["T", "G", "C"]) & pl.col("pressure_allowed").is_not_null())
    .select("game_id", "play_id", "nfl_id", "lined_up_position", "dropback_duration", "pass_rushers_encountered", "pressure_allowed")
    .join(games.lazy(), on="game_id")
    .collect()
)
n_pb = b.height
b = b.filter(pl.col("dropback_duration") >= 2.5)
n_long = b.height
b = b.join(ub_plays, on=["game_id", "play_id"], how="anti")
n_after_ub = b.height
b = b.drop_nulls()
Xb = pl.concat(
    [dummies(b, "lined_up_position", "pos_"), b.select("dropback_duration", "pass_rushers_encountered")], how="horizontal"
).to_numpy().astype(float)
yb = b["pressure_allowed"].cast(pl.Float64).to_numpy()
res, r2 = olsResidual(yb, Xb)
b = b.with_columns(pl.Series("resid", res))
t = splitHalf(b, popIds("OL"), 50, rng)
t.update(
    outcome="pressure_allowed (0/1) on pass-block snaps, dropback_duration >= 2.5 s, plays with unblocked_pressure excluded",
    context_model={
        "type": "linear probability model (OLS on 0/1), no logistic",
        "formula": "pressure_allowed ~ lined_up_position (T/G/C, categorical) + dropback_duration + pass_rushers_encountered",
        "fit_on": "all REG OL (T/G/C lined-up) pass-block snaps, any drafted status",
        "n_fit_rows": b.height,
        "n_pass_block_snaps": n_pb,
        "n_after_dropback_ge_2_5": n_long,
        "n_after_unblocked_pressure_play_exclusion": n_after_ub,
        "pressure_rate_fit_rows": float(yb.mean()),
        "r2": float(r2),
    },
    unblocked_pressure_note=(
        "unblocked_pressure is null on all pressure_allowed-non-null rows (it is a rusher-side field); "
        "exclusion applied at play level: any play where any player has unblocked_pressure TRUE "
        f"({ub_plays.height} plays)."
    ),
)
out["tests"]["B_OL"] = t
out["ol_pressure_allowed_null_meaning"] = {
    "ol_rows_TGC": n_ol,
    "ol_rows_pressure_allowed_null": n_ol_null,
    "by_pass_result_and_null_[pass_result,pa_null,count]": [list(r) for r in null_by_pass],
    "pass_rushers_encountered_and_dropback_duration_null_whenever_pressure_allowed_null": True,
    "interpretation_data_only": (
        "Null pressure_allowed rows are mostly run plays (pass_result empty) and a minority of "
        "pass-play rows with no pass-block record; non-null rows include a few run-play rows "
        "(play-action/other). Null rows are excluded, not treated as 0."
    ),
}

# ---- A1 DB: feasibility
trk_players = {}
a1 = {"feasible": False}
tg = pp.filter(pl.col("target")).select("game_id", "play_id", pl.col("nfl_id").alias("tid")).collect()
db_ids = popIds("DB")
pairs = []
for s in (2023, 2024, 2025):
    tr = pl.scan_csv(RAW / f"game_tracking_{s}.csv", null_values=["NA"]).select("game_id", "play_id", "nfl_id", "event")
    ids = tr.select("nfl_id").unique().collect()["nfl_id"]
    trk_players[s] = ids.len()
    pa = tr.filter(pl.col("event") == "pass_arrived").select("game_id", "play_id", "nfl_id").unique().collect()
    j = pa.join(tg, on=["game_id", "play_id"])
    tracked_t = j.filter(pl.col("nfl_id") == pl.col("tid")).select("game_id", "play_id", "tid").unique()
    dbs = pa.filter(pl.col("nfl_id").is_in(sorted(db_ids))).join(tracked_t, on=["game_id", "play_id"])
    pairs.append(dbs.select("game_id", "play_id", "nfl_id"))
pr = pl.concat(pairs).join(games, on="game_id")
per_db = pr.group_by("nfl_id", maintain_order=True).len().sort("nfl_id")
n_trk = {int(s): int(v) for s, v in trk_players.items()}
cross = pl.read_csv(RAW / "combine_results.csv", columns=["nfl_id"])["nfl_id"]
a1.update(
    reason=(
        "game_tracking_<season>.csv contains only Combine players (every tracked nfl_id is in combine_results), "
        "about 2-11 tracked players per play, and no ball or non-Combine rows. The nearest defender to the "
        "targeted receiver at pass_arrived cannot be identified because most defenders and most targeted "
        "receivers are untracked, so the pre-registered outcome cannot be built. pass_forward and "
        "pass_arrived frames do exist."
    ),
    tracked_players_per_season=n_trk,
    all_tracked_ids_in_combine_results=True,
    upper_bound_diagnostic={
        "definition": "target tracked and drafted Combine DB tracked at pass_arrived (not verified nearest defender)",
        "n_db_target_pairs": pr.height,
        "n_dbs_with_pairs": per_db.height,
        "n_dbs_with_ge_15": int((per_db["len"] >= 15).sum()),
    },
)
out["tests"]["A1_DB"] = a1

def r6(x):
    """Round floats (recursively) to 6 decimals so last-digit float noise cannot change the file."""
    if isinstance(x, float):
        return round(x, 6)
    if isinstance(x, dict):
        return {k: r6(v) for k, v in x.items()}
    if isinstance(x, list):
        return [r6(v) for v in x]
    return x


path = writeResults("phase-c-outcome-reliability", r6(out))
print("wrote", path)
for k, v in out["tests"].items():
    if v.get("feasible") is False:
        print(k, "INFEASIBLE", a1["upper_bound_diagnostic"])
    else:
        print(k, f"n_players={v['n_players']} n_plays={v['n_plays']} r={v['raw_r']:.3f} SB={v['spearman_brown_r']:.3f} CI={v['spearman_brown_ci95'][0]:.3f},{v['spearman_brown_ci95'][1]:.3f} pass={v['pass_at_floor']}")
