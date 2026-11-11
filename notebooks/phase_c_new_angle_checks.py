"""Phase C, outcome-blind checks for the three new angles (VSP, Kick-Slide, Get-Off).

Leakage rule: no game outcome is joined to any Combine feature.
- Part 1 (residual feature reliability) uses Combine data and combine_results only.
- Part 2 (WR selection check) joins mean Combine top speed to REG `route_ran` counts only.
- Part 3 uses player_play only (counts, plus an outcome-to-outcome audit of OL rows). Combine
  position and draft pick define the population; covariate/feature presence is used for
  complete-case counts, no Combine feature value is joined to any game column.

Run: uv run python notebooks/phase_c_new_angle_checks.py
"""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import polars as pl

from bowl.paths import rawDataDir
from bowl.results import writeResults

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("phase_c_audit_repro", HERE / "phase_c_audit_repro.py")
_audit = importlib.util.module_from_spec(_spec)
sys.modules["phase_c_audit_repro"] = _audit
_spec.loader.exec_module(_audit)
attemptFeatures, icc21 = _audit.attemptFeatures, _audit.icc21

SEED = 20261111
N_BOOT = 2000
ICC_BAR = 0.6
VERT = ["GO", "POST", "CORNER", "WHEEL"]
SHORT = ["HITCH", "SLANT", "OUT", "FLAT"]
OL_POS = ["T", "G", "C"]
KEYS = ["game_id", "play_id"]

SPECS = {
    "WR": {"angle": "VSP", "feature": "top_speed", "cov": ["ngs_athleticism_score", "forty"]},
    "OL": {"angle": "Kick-Slide", "feature": "peak_acc", "cov": ["ngs_athleticism_score", "combine_weight", "ten_yd_split"]},
    "DL": {"angle": "Get-Off", "feature": "peak_acc", "cov": ["ngs_athleticism_score", "combine_weight", "ten_yd_split"]},
}


def clean(o):
    """Recursively convert numpy types and round floats to 6 decimals."""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else round(float(o), 6)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def bootCI(stat, n: int, rng: np.random.Generator) -> list:
    """95% percentile interval of stat(index_array) over N_BOOT player resamples."""
    v = np.empty(N_BOOT)
    for i in range(N_BOOT):
        with np.errstate(all="ignore"):
            v[i] = stat(rng.integers(0, n, n))
    lo, hi = np.nanpercentile(v, [2.5, 97.5])
    return [float(lo), float(hi)]


def residualIcc(y: np.ndarray, X: np.ndarray) -> float:
    """y: (n, 2) per-attempt values; X: (n, p) player covariates. Pooled OLS across attempts, ICC(2,1) of residuals."""
    n = len(y)
    A = np.column_stack([np.ones(2 * n), np.vstack([X, X])])
    yy = np.concatenate([y[:, 0], y[:, 1]])
    beta, *_ = np.linalg.lstsq(A, yy, rcond=None)
    r = yy - A @ beta
    return icc21(r[:n], r[n:])


# ---------------------------------------------------------------- data
d = rawDataDir()
games = pl.read_csv(d / "games.csv", null_values=["NA"]).filter(pl.col("season_type") == "REG").select("game_id")
cr = pl.read_csv(d / "combine_results.csv", null_values=["NA"]).select(
    "nfl_id", "combine_position", "combine_weight", "ten_yd_split", "forty", "ngs_athleticism_score"
)
ply = pl.read_csv(d / "players.csv", null_values=["NA"]).select("nfl_id", "draft_overall_pick")
meta = cr.join(ply, on="nfl_id", how="left").filter(pl.col("draft_overall_pick").is_not_null())  # drafted Combine players

trk = pl.read_csv(d / "combine_tracking.csv", null_values=["NA"]).filter(pl.col("drill_name") == "FORTY_YARD_DASH")
rows = []
for (pid, att), g in sorted(trk.group_by(["nfl_id", "attempt"], maintain_order=True), key=lambda kv: kv[0]):
    f = attemptFeatures(g)
    if f["ok"]:
        rows.append({"nfl_id": pid, "attempt": int(att), "top_speed": f["top_speed"], "peak_acc": f["peak_acc"]})
af = pl.DataFrame(rows).join(meta, on="nfl_id", how="inner")
assert af.group_by("nfl_id", maintain_order=True).len()["len"].max() <= 2
# attempt labels are not always 1,2 (some players have 1/3, 2/3, 2/4, 1/4): pair by order, not label
af = af.with_columns(pl.col("attempt").rank("ordinal").over("nfl_id").alias("attempt"))


def groupWide(pos: str) -> pl.DataFrame:
    """One row per drafted player of this position with both attempts' feature values and covariates complete."""
    sp = SPECS[pos]
    f = sp["feature"]
    a = af.filter((pl.col("combine_position") == pos) & pl.col(f).is_not_null() & pl.col(f).is_finite())
    w1 = a.filter(pl.col("attempt") == 1).select("nfl_id", pl.col(f).alias("v1"))
    w2 = a.filter(pl.col("attempt") == 2).select("nfl_id", pl.col(f).alias("v2"))
    m = meta.filter(pl.col("combine_position") == pos)
    return m.join(w1, on="nfl_id").join(w2, on="nfl_id").drop_nulls(sp["cov"] + ["v1", "v2"])


# ---------------------------------------------------------------- Part 1
rng = np.random.default_rng(SEED)
part1, wide = {}, {}
for pos, sp in SPECS.items():
    w = groupWide(pos)
    wide[pos] = w
    y = w.select("v1", "v2").to_numpy()
    X = w.select(sp["cov"]).to_numpy().astype(float)
    n = len(w)
    rc = residualIcc(y, X)
    rci = bootCI(lambda ix, y=y, X=X: residualIcc(y[ix], X[ix]), n, rng)
    raw = icc21(y[:, 0], y[:, 1])
    rawi = bootCI(lambda ix, y=y: icc21(y[ix, 0], y[ix, 1]), n, rng)
    part1[pos] = {
        "angle": sp["angle"], "feature": sp["feature"], "covariates": sp["cov"], "n_players": n,
        "residual_icc21": rc, "residual_icc21_ci95": rci,
        "raw_icc21": raw, "raw_icc21_ci95": rawi,
        "pass_point_estimate_ge_0.6": bool(rc >= ICC_BAR), "pass_ci_lower_ge_0.6": bool(rci[0] >= ICC_BAR),
    }

# ---------------------------------------------------------------- Part 2
pp_cols = ["game_id", "play_id", "nfl_id", "lined_up_position", "route_ran", "pressure_allowed",
           "peak_pressure_probability_allowed", "unblocked_pressure", "blitzing"]
pp = pl.read_csv(d / "player_play.csv", null_values=["NA"], columns=pp_cols, infer_schema_length=100000).join(
    games, on="game_id", how="inner")
route_tab = {(k if k is not None else "NULL"): int(v) for k, v in pp["route_ran"].value_counts().iter_rows()}
missing = [r for r in VERT + SHORT if r not in route_tab]
part2: dict = {"route_ran_table_REG": route_tab, "missing_labels": missing}
if missing:
    writeResults("phase-c-new-angle-checks", clean({"stopped": "missing route labels", "part2": part2}))
    print("STOP: missing route labels", missing)
    sys.exit(0)

rt = pp.filter(pl.col("route_ran").is_not_null()).group_by("nfl_id", maintain_order=True).agg(
    pl.len().alias("n_routes"),
    pl.col("route_ran").is_in(VERT).sum().alias("n_vert"),
    pl.col("route_ran").is_in(SHORT).sum().alias("n_short"),
)
wrs = af.filter((pl.col("combine_position") == "WR") & pl.col("top_speed").is_finite()).group_by("nfl_id", maintain_order=True).agg(
    pl.col("top_speed").mean().alias("ts"), pl.len().alias("n_att")).sort("nfl_id")
wrt = wrs.join(rt, on="nfl_id", how="left").with_columns(
    pl.col("n_routes").fill_null(0), pl.col("n_vert").fill_null(0), pl.col("n_short").fill_null(0))
n_wr_drafted = int(meta.filter(pl.col("combine_position") == "WR").height)
rr = wrt.filter(pl.col("n_routes") > 0).with_columns((pl.col("n_vert") / pl.col("n_routes")).alias("share"))
ts, sh = rr["ts"].to_numpy(), rr["share"].to_numpy()


def pear(ix, a=ts, b=sh):
    return float(np.corrcoef(a[ix], b[ix])[0, 1])


rr_all = np.arange(len(rr))
r_est = pear(rr_all)
r_ci = bootCI(pear, len(rr), rng)
sub = rr.filter(pl.col("n_routes") >= 50)
ts50, sh50 = sub["ts"].to_numpy(), sub["share"].to_numpy()
r50 = float(np.corrcoef(ts50, sh50)[0, 1])
r50_ci = bootCI(lambda ix: pear(ix, ts50, sh50), len(sub), rng)

both = (rr["n_vert"] >= 15) & (rr["n_short"] >= 15)
bm = both.to_numpy()


def diffMeans(ix):
    b, t = bm[ix], ts[ix]
    return float(t[b].mean() - t[~b].mean())


part2.update({
    "n_drafted_combine_wr": n_wr_drafted, "n_with_tracked_forty": int(wrt.height), "n_with_any_route": int(rr.height),
    "share_definition": "routes in {GO,POST,CORNER,WHEEL} / all non-null route_ran, REG",
    "r_topspeed_vs_vertical_share": r_est, "r_ci95": r_ci, "r_n": len(rr),
    "r_min50_routes": r50, "r_min50_routes_ci95": r50_ci, "r_min50_routes_n": len(sub),
    "vertical_share_mean": float(sh.mean()), "vertical_share_sd": float(sh.std(ddof=1)),
    "ge15_each_family": {
        "n_with": int(bm.sum()), "n_without": int((~bm).sum()),
        "mean_top_speed_with": float(ts[bm].mean()), "mean_top_speed_without": float(ts[~bm].mean()),
        "diff": diffMeans(rr_all), "diff_ci95": bootCI(diffMeans, len(rr), rng),
        "n_without_includes_zero_route_wrs": False,
    },
    "n_wr_tracked_zero_routes": int((wrt["n_routes"] == 0).sum()),
})

# ---------------------------------------------------------------- Part 3 counts
ub_plays = pp.filter(pl.col("unblocked_pressure") == True).select(KEYS).unique()
ol = pp.filter(pl.col("lined_up_position").is_in(OL_POS))
ol_ub_rows = int(ol.join(ub_plays, on=KEYS, how="semi").height)
ol_ok = ol.filter(pl.col("pressure_allowed").is_not_null() & pl.col("peak_pressure_probability_allowed").is_not_null()).join(
    ub_plays, on=KEYS, how="anti")
ol_snaps = ol_ok.group_by("nfl_id", maintain_order=True).len().rename({"len": "n_snaps"})

counts = {}
w = wide["WR"]
vsp = w.join(rt, on="nfl_id", how="inner").filter((pl.col("n_vert") >= 15) & (pl.col("n_short") >= 15))
counts["VSP"] = {"tracked_ge2_attempts_covariates_complete_drafted_WR": int(w.height), "n_complete_case": int(vsp.height)}
w = wide["OL"]
ks = w.join(ol_snaps, on="nfl_id", how="inner").filter(pl.col("n_snaps") >= 50)
counts["Kick-Slide"] = {
    "tracked_ge2_attempts_covariates_complete_drafted_OL": int(w.height), "n_complete_case": int(ks.height),
    "ol_rows_on_plays_with_unblocked_pressure_true": ol_ub_rows,
    "unblocked_pressure_non_null_OL_rows": int(ol["unblocked_pressure"].is_not_null().sum()),
}
w = wide["DL"]
dl_bl = pp.filter(pl.col("blitzing") == True).group_by("nfl_id", maintain_order=True).len().rename({"len": "n_blitz"})
go = w.join(dl_bl, on="nfl_id", how="inner").filter(pl.col("n_blitz") >= 50)
dl_rows = pp.filter(pl.col("lined_up_position").is_in(["EDGE", "INTERIOR_LINE"]))
counts["Get-Off"] = {
    "tracked_ge2_attempts_covariates_complete_drafted_DL": int(w.height), "n_complete_case": int(go.height),
    "share_of_EDGE_INTERIOR_LINE_rows_blitzing_TRUE": float(dl_rows.select((pl.col("blitzing") == True).sum() / pl.col("blitzing").is_not_null().sum()).item()),
}

# ---------------------------------------------------------------- Kick-Slide audit
olp = ol.filter(pl.col("peak_pressure_probability_allowed").is_not_null())
pl_stats = olp.group_by(KEYS, maintain_order=True).agg(
    pl.len().alias("k"), pl.col("peak_pressure_probability_allowed").max().alias("mx"),
    pl.col("peak_pressure_probability_allowed").min().alias("mn"),
    pl.col("peak_pressure_probability_allowed").std().alias("sd"),
    pl.col("peak_pressure_probability_allowed").mean().alias("mean"),
).filter(pl.col("k") >= 2)
identical = ((pl_stats["mx"] - pl_stats["mn"]).abs() < 1e-9)
xt = ol.group_by(pl.col("peak_pressure_probability_allowed").is_null().alias("prob_null"),
                 pl.col("pressure_allowed").is_null().alias("pa_null"), maintain_order=True).len()
xtab = {f"prob_null={r['prob_null']},pressure_allowed_null={r['pa_null']}": int(r["len"]) for r in xt.to_dicts()}

ol_d = ol_ok.join(meta.filter(pl.col("combine_position") == "OL").select("nfl_id"), on="nfl_id", how="inner")
pr = ol_d.group_by("nfl_id", maintain_order=True).agg(
    pl.len().alias("n"), pl.col("peak_pressure_probability_allowed").mean().alias("mp"),
    pl.col("pressure_allowed").cast(pl.Float64).mean().alias("pa")).sort("nfl_id").filter(pl.col("n") >= 50)
mp, pa = pr["mp"].to_numpy(), pr["pa"].to_numpy()
rho_fn = lambda ix: float(np.corrcoef(mp[ix], pa[ix])[0, 1])

audit = {
    "ol_positions": OL_POS, "ol_rows_REG": int(ol.height), "ol_rows_prob_non_null": int(olp.height),
    "b_plays_with_ge2_prob_rows": int(pl_stats.height),
    "b_share_plays_identical_values": float(identical.mean()),
    "b_median_within_play_sd": float(pl_stats["sd"].median()),
    "b_between_play_sd_of_play_means": float(pl_stats["mean"].std()),
    "b_overall_row_sd": float(olp["peak_pressure_probability_allowed"].std()),
    "b_n_distinct_values_prob": int(olp["peak_pressure_probability_allowed"].n_unique()),
    "c_crosstab_OL_rows": xtab,
    "d_n_players": len(pr), "d_pearson_mean_prob_vs_pressure_rate": rho_fn(np.arange(len(pr))),
    "d_pearson_ci95": bootCI(rho_fn, len(pr), rng),
    "d_spearman": float(np.corrcoef(pl.Series(mp).rank().to_numpy(), pl.Series(pa).rank().to_numpy())[0, 1]),
}

payload = {
    "question": "Outcome-blind feasibility checks for VSP (WR), Kick-Slide (OL), Get-Off (DL).",
    "leakage": "No outcome joined to a Combine feature. Part 2 joins Combine top speed to route_ran counts only; Part 3 uses player_play only.",
    "seed": SEED, "n_boot": N_BOOT, "residual_icc_bar": ICC_BAR, "season_type": "REG", "drafted": "players.draft_overall_pick not null",
    "feature_source": "attemptFeatures from notebooks/phase_c_audit_repro.py (usable attempts only)",
    "part1_residual_reliability": part1,
    "part2_wr_selection": part2,
    "part3_intersection_counts": counts,
    "part3_kick_slide_audit": audit,
}
path = writeResults("phase-c-new-angle-checks", clean(payload))

print(f"wrote {path}")
for pos, r in part1.items():
    print(pos, r["angle"], f"n={r['n_players']} resid ICC={r['residual_icc21']:.3f} {np.round(r['residual_icc21_ci95'], 3).tolist()} raw={r['raw_icc21']:.3f} pass={r['pass_point_estimate_ge_0.6']}")
print(f"P2 r={r_est:.3f} {np.round(r_ci, 3).tolist()} n={len(rr)}; >=15 each: with={int(bm.sum())} without={int((~bm).sum())}")
print("P3 counts", {k: v["n_complete_case"] for k, v in counts.items()})
print(f"Audit identical={audit['b_share_plays_identical_values']:.3f} d_r={audit['d_pearson_mean_prob_vs_pressure_rate']:.3f} n={audit['d_n_players']}")
