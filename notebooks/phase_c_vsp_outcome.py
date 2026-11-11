"""Phase C: outcome-reliability gate for Vertical Speed Premium (WR).

Spec: docs/task-history/2026-11-11-phase-c-feasibility.md, "Vertical Speed Premium spec".
No Combine measurement is loaded. combine_results supplies only nfl_id and
combine_position, players supplies only draft_overall_pick (population filter).
"""

import numpy as np
import polars as pl

from bowl.paths import rawDataDir
from bowl.results import writeResults

SEED = 20261111
N_BOOT = 2000
FLOOR = 0.3
MIN_FAM = 15
MIN_HALF = 7
VERT = ["GO", "POST", "CORNER", "WHEEL"]
SHORT = ["HITCH", "SLANT", "OUT", "FLAT"]
RAW = rawDataDir()


def scan(name: str) -> pl.LazyFrame:
    """Lazy-scan a raw CSV, reading the string NA as null."""
    return pl.scan_csv(RAW / name, null_values=["NA"], infer_schema_length=20000)


def r6(x):
    """Round floats (recursively) to 6 decimals."""
    if isinstance(x, float):
        return round(x, 6)
    if isinstance(x, dict):
        return {k: r6(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [r6(v) for v in x]
    return x


def sb(x):
    """Spearman-Brown step-up for a split-half correlation."""
    return 2 * x / (1 + x)


def dummies(df: pl.DataFrame, col: str) -> np.ndarray:
    """Treatment-coded dummies (first level dropped) as a float array."""
    d = df.select(pl.col(col).cast(pl.Utf8)).to_dummies()
    return d.select(d.columns[1:]).to_numpy().astype(float)


def olsResidual(y: np.ndarray, X: np.ndarray) -> tuple[np.ndarray, float]:
    """OLS with intercept via lstsq. Returns residuals and R^2."""
    A = np.column_stack([np.ones(len(y)), X])
    beta, *_ = np.linalg.lstsq(A, y, rcond=None)
    res = y - A @ beta
    return res, float(1 - res.var() / y.var())


def splitReliability(a: np.ndarray, b: np.ndarray, rng: np.random.Generator) -> dict:
    """Pearson r between halves, Spearman-Brown corrected, player-bootstrap CI."""
    n = len(a)
    r = float(np.corrcoef(a, b)[0, 1])
    boots = np.empty(N_BOOT)
    for i in range(N_BOOT):
        idx = rng.integers(0, n, n)
        boots[i] = np.corrcoef(a[idx], b[idx])[0, 1]
    lo, hi = np.nanpercentile(sb(boots), [2.5, 97.5])
    return {
        "n_players": n,
        "raw_r": r,
        "spearman_brown_r": float(sb(r)),
        "spearman_brown_ci95": [float(lo), float(hi)],
        "n_boot_nan": int(np.isnan(boots).sum()),
    }


games = scan("games.csv").filter(pl.col("season_type") == "REG").select("game_id", "week").collect()
cr = pl.read_csv(RAW / "combine_results.csv", columns=["nfl_id", "combine_position"])
drafted = (
    pl.read_csv(RAW / "players.csv", null_values=["NA"], columns=["nfl_id", "draft_overall_pick"])
    .filter(pl.col("draft_overall_pick").is_not_null())
    .select("nfl_id")
)
wr_ids = set(cr.join(drafted, on="nfl_id").filter(pl.col("combine_position") == "WR")["nfl_id"].to_list())  # used via sorted() below

# ---- route rows
rows = (
    scan("player_play.csv")
    .filter(pl.col("route_ran").is_in(VERT + SHORT))
    .select("game_id", "play_id", "nfl_id", "route_ran", "team_coverage_man_zone",
            "separation_at_pass_forward", "dropback_duration")
    .join(games.lazy(), on="game_id")
    .collect()
)
n_family_rows_start = rows.height
rows = rows.with_columns(
    pl.when(pl.col("route_ran").is_in(VERT)).then(pl.lit("vertical")).otherwise(pl.lit("short")).alias("family")
)

# ---- time to throw from the WR's own tracking rows (snap -> pass_forward)
ev = []
for s in (2023, 2024, 2025):
    ev.append(
        pl.scan_csv(RAW / f"game_tracking_{s}.csv", null_values=["NA"])
        .filter(pl.col("event").is_in(["ball_snap", "pass_forward"]))
        .select("game_id", "play_id", "nfl_id", "event",
                pl.col("time").str.to_datetime().dt.epoch("ms").alias("tms"))
        .collect()
    )
ev = pl.concat(ev)
tt = (
    ev.group_by("game_id", "play_id", "nfl_id", maintain_order=True)
    .agg(
        pl.col("tms").filter(pl.col("event") == "ball_snap").min().alias("t_snap"),
        pl.col("tms").filter(pl.col("event") == "pass_forward").min().alias("t_pf"),
    )
    .with_columns(((pl.col("t_pf") - pl.col("t_snap")) / 1000.0).alias("ttt_event"))
    .select("game_id", "play_id", "nfl_id", "ttt_event")
)
rows = rows.join(tt, on=["game_id", "play_id", "nfl_id"], how="left")
use_event = pl.col("ttt_event").is_not_null()
rows = rows.with_columns(
    pl.when(use_event).then(pl.col("ttt_event")).otherwise(pl.col("dropback_duration")).alias("ttt"),
    pl.when(use_event).then(pl.lit("event")).when(pl.col("dropback_duration").is_not_null())
    .then(pl.lit("dropback_duration")).otherwise(pl.lit("none")).alias("ttt_source"),
)
# agreement diagnostic where both exist
both = rows.filter(pl.col("ttt_event").is_not_null() & pl.col("dropback_duration").is_not_null())
agree = {
    "n_both": both.height,
    "corr": float(np.corrcoef(both["ttt_event"].to_numpy(), both["dropback_duration"].to_numpy())[0, 1]) if both.height > 2 else None,
    "median_event_minus_dropback": float((both["ttt_event"] - both["dropback_duration"]).median()) if both.height else None,
}
src_all = {r[0]: r[1] for r in rows.group_by("ttt_source", maintain_order=True).len().rows()}

# ---- complete cases
need = ["separation_at_pass_forward", "team_coverage_man_zone", "ttt"]
drop_by_col = {c: int(rows[c].is_null().sum()) for c in need}
rows = rows.drop_nulls(need)
n_cc = rows.height
src_cc = {r[0]: r[1] for r in rows.group_by("ttt_source", maintain_order=True).len().rows()}
src_cc_wr = {r[0]: r[1] for r in rows.filter(pl.col("nfl_id").is_in(sorted(wr_ids))).group_by("ttt_source", maintain_order=True).len().rows()}

# ---- per-family context model on all players' rows
ctx = {}
parts = []
for fam in ("vertical", "short"):
    f = rows.filter(pl.col("family") == fam)
    X = np.column_stack([dummies(f, "route_ran"), dummies(f, "team_coverage_man_zone"), f["ttt"].to_numpy()])
    res, r2 = olsResidual(f["separation_at_pass_forward"].to_numpy(), X)
    ctx[fam] = {"n_fit_rows": f.height, "r2": r2, "n_players": int(f["nfl_id"].n_unique())}
    parts.append(f.with_columns(pl.Series("resid", res)))
rows = pl.concat(parts)

# ---- per-player outcome (drafted Combine WRs only)
w = rows.filter(pl.col("nfl_id").is_in(sorted(wr_ids)))
n_wr_rows = w.height
w = w.with_columns((pl.col("week") % 2 == 1).alias("odd"))


def agg(fam: str) -> pl.DataFrame:
    """Per-player route counts and mean residuals for a family, overall and by half."""
    return (
        w.filter(pl.col("family") == fam)
        .group_by("nfl_id", maintain_order=True)
        .agg(
            pl.len().alias(f"n_{fam}"),
            pl.col("odd").sum().alias(f"no_{fam}"),
            (~pl.col("odd")).sum().alias(f"ne_{fam}"),
            pl.col("resid").mean().alias(f"m_{fam}"),
            pl.col("resid").filter(pl.col("odd")).mean().alias(f"o_{fam}"),
            pl.col("resid").filter(~pl.col("odd")).mean().alias(f"e_{fam}"),
        )
    )


p = agg("vertical").join(agg("short"), on="nfl_id", how="inner").sort("nfl_id")
n_wr_any_both = p.height
p15 = p.filter((pl.col("n_vertical") >= MIN_FAM) & (pl.col("n_short") >= MIN_FAM))
n_players = p15.height
ps = p15.filter(
    (pl.col("no_vertical") >= MIN_HALF) & (pl.col("ne_vertical") >= MIN_HALF)
    & (pl.col("no_short") >= MIN_HALF) & (pl.col("ne_short") >= MIN_HALF)
)
rng = np.random.default_rng(SEED)
diff_o = (ps["o_vertical"] - ps["o_short"]).to_numpy()
diff_e = (ps["e_vertical"] - ps["e_short"]).to_numpy()
main = splitReliability(diff_o, diff_e, rng)
vert = splitReliability(ps["o_vertical"].to_numpy(), ps["e_vertical"].to_numpy(), rng)
short = splitReliability(ps["o_short"].to_numpy(), ps["e_short"].to_numpy(), rng)
diff_full = (p15["m_vertical"] - p15["m_short"]).to_numpy()

main.update(
    n_players_with_ge15_each_family=n_players,
    n_routes_total_in_split_players=int(ps["n_vertical"].sum() + ps["n_short"].sum()),
    median_vertical_routes=float(ps["n_vertical"].median()),
    median_short_routes=float(ps["n_short"].median()),
    floor=FLOOR,
    pass_at_floor=bool(main["spearman_brown_r"] >= FLOOR),
    ci_lower_above_floor=bool(main["spearman_brown_ci95"][0] >= FLOOR),
)
out = {
    "seed": SEED, "n_boot": N_BOOT, "season_type": "REG",
    "spec": "Vertical Speed Premium (WR) outcome gate; vertical=GO/POST/CORNER/WHEEL, short=HITCH/SLANT/OUT/FLAT",
    "population_drafted_combine_wr": len(wr_ids),
    "rows": {
        "family_route_rows_all_players": n_family_rows_start,
        "ttt_source_all_rows_before_complete_case": src_all,
        "complete_case_dropped_null_counts_by_column_not_exclusive": drop_by_col,
        "complete_case_rows": n_cc,
        "complete_case_dropped_total": n_family_rows_start - n_cc,
        "ttt_source_complete_case_all_players": src_cc,
        "ttt_source_complete_case_drafted_wr_rows": src_cc_wr,
        "drafted_wr_complete_case_rows": n_wr_rows,
        "event_vs_dropback_duration_agreement": agree,
    },
    "context_model": {
        "formula": "separation_at_pass_forward ~ route_ran + team_coverage_man_zone + ttt (OLS, per family, all players)",
        **ctx,
    },
    "players": {
        "wr_with_rows_in_both_families": n_wr_any_both,
        "wr_ge15_each_family": n_players,
        "wr_in_split_ge7_per_family_per_half": main["n_players"],
    },
    "difference_premium": {
        "full_sample_mean": float(diff_full.mean()), "full_sample_sd": float(diff_full.std(ddof=1)),
        "split_reliability": main,
    },
    "descriptive_same_split_players": {"vertical_only": vert, "short_only": short},
}
path = writeResults("phase-c-vsp-outcome-reliability", r6(out))
print("wrote", path)
print("rows", n_family_rows_start, "-> cc", n_cc, "| ttt src (cc, all)", src_cc, "| WR rows", src_cc_wr)
print("n >=15/fam:", n_players, "| in split:", main["n_players"], "| ttt event vs dropback corr", agree["corr"])
for k, v in (("diff", main), ("vert", vert), ("short", short)):
    print(k, f"raw={v['raw_r']:.3f} SB={v['spearman_brown_r']:.3f} CI={v['spearman_brown_ci95'][0]:.3f},{v['spearman_brown_ci95'][1]:.3f}")
print("pass_at_floor", main["pass_at_floor"])
