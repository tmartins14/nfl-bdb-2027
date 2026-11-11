"""Phase C: Vertical Speed Premium (WR) effect test.

Spec: docs/task-history/2026-11-11-phase-c-feasibility.md, "Vertical Speed Premium spec" and
"VSP outcome gate". Outcome pipeline is copied unchanged from phase_c_vsp_outcome.py (that file
runs at import and writes results, so it is copied rather than imported). Feature comes from
attemptFeatures in phase_c_audit_repro.py, attempts paired by time order.

Run: uv run python notebooks/phase_c_angle_vsp.py
"""

import importlib.util
import json
import math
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
attemptFeatures = _audit.attemptFeatures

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

# =====================================================================  effect test
def betacf(a: float, b: float, x: float) -> float:
    """Continued fraction for the incomplete beta function (Numerical Recipes)."""
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c
        c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1) < 3e-16:
            break
    return h


def tTwoSidedP(t: float, df: int) -> float:
    """Two-sided p-value of a Student t statistic (no scipy)."""
    x = df / (df + t * t)
    a, b = df / 2, 0.5
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    bt = math.exp(lbeta + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1) / (a + b + 2):
        return bt * betacf(a, b, x) / a
    return 1 - bt * betacf(b, a, 1 - x) / b




KILL_N, KILL_R = 45, 0.15
c_prime_p = float(json.loads((Path(__file__).resolve().parent.parent / "results" / "angle-c-prime.json").read_text())["p_value_for_fdr"])

cr = pl.read_csv(RAW / "combine_results.csv", null_values=["NA"]).select(
    "nfl_id", "draft_year", "forty", "ngs_athleticism_score")
ply = pl.read_csv(RAW / "players.csv", null_values=["NA"]).select("nfl_id", "draft_overall_pick")
trk = pl.read_csv(RAW / "combine_tracking.csv", null_values=["NA"]).filter(pl.col("drill_name") == "FORTY_YARD_DASH")
arows = []
for (pid, att), g in sorted(trk.group_by(["nfl_id", "attempt"], maintain_order=True), key=lambda kv: kv[0]):
    f = attemptFeatures(g)
    if f["ok"] and np.isfinite(f["top_speed"]):
        arows.append({"nfl_id": pid, "attempt": int(att), "top_speed": float(f["top_speed"])})
af = pl.DataFrame(arows).sort("nfl_id", "attempt")
feat = (
    af.group_by("nfl_id", maintain_order=True)
    .agg(pl.len().alias("n_att"), pl.col("top_speed").mean().alias("top_speed"))
    .filter(pl.col("n_att") >= 2)
)
prem = p15.select("nfl_id", (pl.col("m_vertical") - pl.col("m_short")).alias("premium"),
                  pl.col("m_vertical").alias("deep"))
counts = {"drafted_combine_wr": len(wr_ids), "premium_threshold_ge15_each_family": prem.height}
d = prem.join(feat, on="nfl_id", how="inner")
counts["and_ge2_tracked_forty_attempts"] = d.height
d = d.join(ply, on="nfl_id", how="left").join(cr, on="nfl_id", how="left")
d = d.filter(pl.col("draft_overall_pick").is_not_null()); counts["and_draft_overall_pick"] = d.height
d = d.filter(pl.col("ngs_athleticism_score").is_not_null()); counts["and_ngs_athleticism_score"] = d.height
d = d.filter(pl.col("forty").is_not_null()); counts["and_official_forty"] = d.height
d = d.sort("nfl_id")
n = d.height
COV = ["draft_overall_pick", "ngs_athleticism_score", "forty"]
BASE_NAMES = COV + ["top_speed"]


def z(a: np.ndarray, mu=None, sd=None) -> np.ndarray:
    """Standardise columns (ddof=1) with optional training mu/sd."""
    mu = a.mean(0) if mu is None else mu
    sd = a.std(0, ddof=1) if sd is None else sd
    return (a - mu) / sd


def fitStd(y: np.ndarray, X: np.ndarray) -> dict:
    """OLS of standardised y on standardised X with intercept; coefficients, t, p, partial r of last column."""
    ys, Xs = z(y[:, None])[:, 0], z(X)
    A = np.column_stack([np.ones(len(ys)), Xs])
    beta, *_ = np.linalg.lstsq(A, ys, rcond=None)
    res = ys - A @ beta
    df = len(ys) - A.shape[1]
    s2 = res @ res / df
    se = np.sqrt(s2 * np.diag(np.linalg.inv(A.T @ A)))
    t = beta / se
    pr = t[-1] / np.sqrt(t[-1] ** 2 + df)
    return {"beta": beta[1:], "t_last": float(t[-1]), "p_last": tTwoSidedP(float(t[-1]), df), "partial_r": float(pr), "df": df}


def partialR(y: np.ndarray, X: np.ndarray) -> float:
    """Partial r of last column of X given the rest, from standardised OLS."""
    return fitStd(y, X)["partial_r"]


def bh(pv: list) -> list:
    """Benjamini-Hochberg adjusted p-values."""
    m = len(pv)
    o = np.argsort(pv)
    adj = np.empty(m)
    run = 1.0
    for rank in range(m, 0, -1):
        i = o[rank - 1]
        run = min(run, pv[i] * m / rank)
        adj[i] = run
    return adj.tolist()


FAM = ["A1", "A2", "B", "Kick-Slide", "Get-Off", "C-prime", "VSP"]


def writeAll(p_vsp: float, body: dict) -> None:
    """BH across the family of 7 and write the result."""
    ps_ = [1.0, 1.0, 1.0, 1.0, 1.0, c_prime_p, p_vsp]
    adj = bh(ps_)
    body["bh_family"] = {
        "q": 0.05,
        "table": [{"angle": a, "p": pp, "bh_adjusted_p": aa, "reject_at_q05": bool(aa <= 0.05)}
                  for a, pp, aa in zip(FAM, ps_, adj)],
    }
    body["p_value_for_fdr"] = p_vsp
    path = writeResults("angle-vsp", r6(body))
    print("wrote", path)
    print("BH:", {a: round(x, 4) for a, x in zip(FAM, adj)})


body = {
    "test": "Vertical Speed Premium (WR): premium ~ pick + NGS + forty + mean top_speed",
    "seed": SEED, "n_boot": N_BOOT, "season_type": "REG",
    "population_counts": counts, "n": n,
    "ttt_source_complete_case_drafted_wr_rows": src_cc_wr,
    "kill_rules_spec": {"n_min": KILL_N, "partial_r_min": KILL_R, "loco_pooled_must_improve": True},
}
if n < KILL_N:
    body.update(status="killed_n", kill_reason=f"n={n} < {KILL_N}")
    writeAll(1.0, body)
    print("KILLED n", n, counts)
    raise SystemExit

y = d["premium"].to_numpy()
yd = d["deep"].to_numpy()
X = d.select(BASE_NAMES).to_numpy().astype(float)
fit = fitStd(y, X)
zo_ts = float(np.corrcoef(X[:, 3], y)[0, 1])
zo_40 = float(np.corrcoef(X[:, 2], y)[0, 1])
fit_deep = fitStd(yd, X)

rng = np.random.default_rng(SEED)
bp, bz1, bz2, bd = (np.full(N_BOOT, np.nan) for _ in range(4))
for i in range(N_BOOT):
    ix = rng.integers(0, n, n)
    with np.errstate(all="ignore"):
        try:
            bp[i] = partialR(y[ix], X[ix])
            bd[i] = partialR(yd[ix], X[ix])
        except np.linalg.LinAlgError:
            pass
        bz1[i] = np.corrcoef(X[ix, 3], y[ix])[0, 1]
        bz2[i] = np.corrcoef(X[ix, 2], y[ix])[0, 1]


def ci(v: np.ndarray) -> list:
    """95% percentile interval, NaN-safe."""
    return [float(x) for x in np.nanpercentile(v, [2.5, 97.5])]


# ---- LOCO by draft_year, standardise on training fold
yr = d["draft_year"].to_numpy()
sse = {"baseline": 0.0, "plus_top_speed": 0.0}
folds = []
for k in (2023, 2024, 2025):
    te, tr = yr == k, yr != k
    row = {"draft_year": k, "n_test": int(te.sum()), "n_train": int(tr.sum())}
    for name, cols in (("baseline", [0, 1, 2]), ("plus_top_speed", [0, 1, 2, 3])):
        Xt = X[tr][:, cols]
        mu, sd = Xt.mean(0), Xt.std(0, ddof=1)
        A = np.column_stack([np.ones(tr.sum()), z(Xt, mu, sd)])
        beta, *_ = np.linalg.lstsq(A, y[tr], rcond=None)
        pred = np.column_stack([np.ones(te.sum()), z(X[te][:, cols], mu, sd)]) @ beta
        e = float(((y[te] - pred) ** 2).sum())
        sse[name] += e
        row[f"rmse_{name}"] = float(np.sqrt(e / te.sum())) if te.sum() else None
    folds.append(row)
pooled = {k: float(np.sqrt(v / n)) for k, v in sse.items()}
loco_pass = bool(pooled["plus_top_speed"] < pooled["baseline"])
pr_pass = bool(fit["partial_r"] >= KILL_R)
body.update(
    status="pass" if (pr_pass and loco_pass) else "killed",
    kill_rules={
        "partial_r_ge_0.15": {"value": fit["partial_r"], "pass": pr_pass},
        "pooled_loco_improved": {"baseline": pooled["baseline"], "plus_top_speed": pooled["plus_top_speed"], "pass": loco_pass},
        "n_ge_45": {"value": n, "pass": True},
    },
    feature="mean of per-attempt top_speed (attemptFeatures, usable attempts, >=2)",
    n_boot_nan=int(np.isnan(bp).sum()),
    main_effect={
        "partial_r_top_speed": fit["partial_r"], "partial_r_ci95": ci(bp),
        "t": fit["t_last"], "df": fit["df"], "p_value": fit["p_last"],
        "standardised_coef": dict(zip(BASE_NAMES, fit["beta"].tolist())),
        "zero_order_r_top_speed": zo_ts, "zero_order_r_top_speed_ci95": ci(bz1),
        "zero_order_r_forty": zo_40, "zero_order_r_forty_ci95": ci(bz2),
    },
    loco={"folds": folds, "pooled_rmse": pooled, "n_pooled": n},
    deep_only_main_effect_interval_only={
        "partial_r_top_speed": fit_deep["partial_r"], "partial_r_ci95": ci(bd), "n": n,
    },
    outcome_summary={"premium_mean": float(y.mean()), "premium_sd": float(y.std(ddof=1))},
)
writeAll(fit["p_last"], body)
print("counts", counts)
print(f"partial r {fit['partial_r']:.3f} {np.round(ci(bp), 3).tolist()} p={fit['p_last']:.4f} | zo ts {zo_ts:.3f} {np.round(ci(bz1), 3).tolist()} forty {zo_40:.3f} {np.round(ci(bz2), 3).tolist()}")
print("LOCO", {k: round(v, 4) for k, v in pooled.items()}, "pass", loco_pass, "| deep", round(fit_deep["partial_r"], 3), np.round(ci(bd), 3).tolist())
