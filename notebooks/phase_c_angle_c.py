"""Phase C, Stage 2, test C: Gauntlet Retention (WR).

Settings are fixed by the pre-registration in
docs/task-history/2026-11-11-phase-c-feasibility.md. Gates run in order and
stop at the first failure. No outcome value is computed before the ICC gate
(step 1 only counts complete-case receptions).
"""

import math
import os
import sys

for _v in ("POLARS_MAX_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"  # single-threaded BLAS so lstsq is bit-reproducible

import numpy as np
import polars as pl

from bowl.paths import rawDataDir
from bowl.results import writeResults

VARIANT = sys.argv[1] if len(sys.argv) > 1 else "C_PRIME"
assert VARIANT in ("C", "C_PRIME"), VARIANT
IS_C = VARIANT == "C"
SEED = 20261111
N_BOOT = 2000
K_REC = 10
MIN_N = 45
ICC_FLOOR = 0.6
PARTIAL_R_FLOOR = 0.15
RAW = rawDataDir()
DRILL_MERGE = {
    "LINE": "LINE_DRILL",
    "OVER_SHOULDER_ADJUST": "OVER_THE_SHOULDER_ADJUST",
    "PASS_PRO-MIRROR_DRILL": "PASS_PRO_MIRROR_DRILL",
    "SPEED_OUT_LEFT": "SPEED_OUT_ROUTE_LEFT",
}
out: dict = {
    "test": "C_Gauntlet_Retention_WR" if IS_C else "C_prime_Gauntlet_Retention_WR",
    "seed": SEED,
    "n_boot": N_BOOT,
    "rules": {"min_n": MIN_N, "icc_floor": ICC_FLOOR, "partial_r_floor": PARTIAL_R_FLOOR, "folds_improved_needed": 2},
    "steps": {},
}
if not IS_C:
    out["amendment"] = (
        "covariate is gauntlet peak speed (max 5-frame smoothed s across gauntlet attempts) "
        "instead of forty top speed; forty not required"
    )


def scan(name: str) -> pl.LazyFrame:
    """Lazy-scan a raw CSV, reading the string NA as null."""
    return pl.scan_csv(RAW / name, null_values=["NA"], infer_schema_length=20000)


def finish(status: str, reason: str | None = None) -> None:
    """Write results and print a few lines."""
    out["status"] = status
    out["kill_reason"] = reason
    out.setdefault("p_value_for_fdr", 1.0)  # pre-outcome gate kills count as p = 1
    path = writeResults("angle-c" if IS_C else "angle-c-prime", out)
    print("wrote", path, "| status:", status, "|", reason or "")
    raise SystemExit(0)


def dummies(df: pl.DataFrame, col: str, prefix: str) -> pl.DataFrame:
    """Treatment-coded dummies for a categorical column (drops the first level)."""
    d = df.select(pl.col(col).cast(pl.Utf8)).to_dummies()
    return d.select(d.columns[1:]).rename(lambda c: c.replace(col + "_", prefix))


def olsResidual(y: np.ndarray, X: np.ndarray) -> tuple[np.ndarray, float]:
    """OLS with intercept via lstsq. Returns residuals and R^2."""
    A = np.column_stack([np.ones(len(y)), X])
    beta, *_ = np.linalg.lstsq(A, y, rcond=None)
    res = y - A @ beta
    return res, 1 - res.var() / y.var()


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


def icc21(m: np.ndarray) -> float:
    """ICC(2,1) (two-way random, absolute agreement, single rater) for an n x k matrix."""
    n, k = m.shape
    gm = m.mean()
    msr = k * ((m.mean(1) - gm) ** 2).sum() / (n - 1)
    msc = n * ((m.mean(0) - gm) ** 2).sum() / (k - 1)
    sse = ((m - m.mean(1, keepdims=True) - m.mean(0, keepdims=True) + gm) ** 2).sum()
    mse = sse / ((n - 1) * (k - 1))
    return float((msr - mse) / (msr + (k - 1) * mse + k * (msc - mse) / n))


def partialR(y: np.ndarray, X: np.ndarray, f: np.ndarray) -> tuple[float, float, int]:
    """Partial r of f with y given X, plus t statistic and df, from OLS of y on [1, X, f]."""
    A = np.column_stack([np.ones(len(y)), X, f])
    beta, *_ = np.linalg.lstsq(A, y, rcond=None)
    res = y - A @ beta
    df = len(y) - A.shape[1]
    s2 = (res @ res) / df
    se = math.sqrt(s2 * np.linalg.inv(A.T @ A)[-1, -1])
    t = beta[-1] / se
    return float(t / math.sqrt(t * t + df)), float(t), df


# ------------------------------------------------------------------ populations
games = scan("games.csv").filter(pl.col("season_type") == "REG").select("game_id", "week").collect()
cr = pl.read_csv(
    RAW / "combine_results.csv", null_values=["NA"], columns=["nfl_id", "combine_position", "draft_year", "ngs_athleticism_score", "forty"]
).filter(pl.col("combine_position") == "WR")
pl_ = pl.read_csv(RAW / "players.csv", null_values=["NA"], columns=["nfl_id", "draft_overall_pick"]).filter(
    pl.col("draft_overall_pick").is_not_null()
)
wr = cr.join(pl_, on="nfl_id")
out["n_drafted_combine_wr"] = wr.height
wr_with_ngs = wr.filter(pl.col("ngs_athleticism_score").is_not_null())

pp = scan("player_play.csv")
rec = (
    pp.filter(pl.col("yards_after_catch").is_not_null())
    .select(
        "game_id", "play_id", "nfl_id", "route_ran", "separation_at_pass_forward", "yards_after_catch", "expected_yards_after_catch"
    )
    .join(games.lazy(), on="game_id")
    .collect()
)
rec = rec.sort("game_id", "play_id", "nfl_id")  # fixed row order: polars collect order varies run to run (last-digit float noise)
n_rec_all = rec.height
rec = rec.drop_nulls()  # complete-case receptions, as in the outcome code
n_rec = rec.group_by("nfl_id", maintain_order=True).len().rename({"len": "n_rec"})
elig = wr_with_ngs.join(n_rec, on="nfl_id").filter(pl.col("n_rec") >= K_REC)

# ------------------------------------------------------------------ combine tracking features (no outcomes)
ct = pl.read_csv(RAW / "combine_tracking.csv", null_values=["NA"]).with_columns(
    pl.col("drill_name").replace(DRILL_MERGE)
)
ct = ct.filter(pl.col("nfl_id").is_in(elig["nfl_id"].to_list()))


def attemptTable(drill: str) -> pl.DataFrame:
    """Frames of one drill for eligible WRs, ordered in time, keyed by event_id (not attempt alone)."""
    return ct.filter(pl.col("drill_name") == drill).sort("nfl_id", "event_id", "time")


gaunt = attemptTable("GAUNTLET_DRILL")
gauntlet_ids = set(gaunt["nfl_id"].unique().to_list())
forty = attemptTable("FORTY_YARD_DASH")
forty_ids = set(forty["nfl_id"].unique().to_list())
pop_ids = sorted(gauntlet_ids & forty_ids) if IS_C else sorted(gauntlet_ids)
n1 = len(pop_ids)
out["steps"]["1_effect_population"] = {
    "drafted_combine_wr": wr.height,
    "with_non_null_ngs": wr_with_ngs.height,
    "with_ge_10_complete_case_receptions_and_ngs": elig.height,
    "of_which_tracked_gauntlet": len(gauntlet_ids),
    "n_effect_population": n1,
    "receptions_all_reg_before_complete_case": n_rec_all,
    "receptions_complete_case": rec.height,
    "k_receptions": K_REC,
    "min_n": MIN_N,
    "pass": bool(n1 >= MIN_N),
}
if IS_C:
    out["steps"]["1_effect_population"]["of_which_tracked_forty"] = len(forty_ids)
    no_trk = elig.filter(~pl.col("nfl_id").is_in(sorted(forty_ids)))
    out["steps"]["1_effect_population"]["eligible_without_tracked_forty"] = {
        "n": no_trk.height,
        "n_with_official_forty": int(no_trk["forty"].is_not_null().sum()),
        "n_without_official_forty": int(no_trk["forty"].is_null().sum()),
        "note": "official forty = combine_results.forty (non-null)",
    }
print("step1 n =", n1)
if n1 < MIN_N:
    finish("kill", f"n={n1} < {MIN_N}")

# ------------------------------------------------------------------ step 2: retention and gauntlet peak speed
rows = []
for (nid, ev), g in gaunt.filter(pl.col("nfl_id").is_in(pop_ids)).group_by(["nfl_id", "event_id"], maintain_order=True):
    s = g["s"].to_numpy()
    peak = s.max()
    idx = np.flatnonzero(s >= 0.8 * peak)
    span = s[idx[0] : idx[-1] + 1]
    rows.append((nid, ev, g["time"][0], float(np.median(span)), float(peak), len(span), len(s)))
att = pl.DataFrame(rows, schema=["nfl_id", "event_id", "t0", "ret", "peak", "n_span", "n_frames"], orient="row").sort(
    "nfl_id", "t0"
)
att = att.with_columns(pl.col("t0").cum_count().over("nfl_id").alias("k"))
n_att = att.group_by("nfl_id", maintain_order=True).len()
ret_player = att.group_by("nfl_id", maintain_order=True).agg(pl.col("ret").mean().alias("retention"))

g5 = gaunt.filter(pl.col("nfl_id").is_in(pop_ids)).with_columns(
    pl.col("s").rolling_mean(window_size=5, center=True, min_samples=5).over("nfl_id", "event_id").alias("s5")
)
top = g5.group_by("nfl_id", maintain_order=True).agg(pl.col("s5").max().alias("gauntlet_peak"))
if IS_C:  # original covariate: forty top speed = max 5-frame smoothed s in the fastest tracked forty attempt
    f5 = forty.filter(pl.col("nfl_id").is_in(pop_ids)).with_columns(
        pl.col("s").rolling_mean(window_size=5, center=True, min_samples=5).over("nfl_id", "event_id").alias("s5")
    )
    top = (
        f5.group_by("nfl_id", "event_id", maintain_order=True).agg(pl.col("s5").max().alias("t"))
        .group_by("nfl_id", maintain_order=True).agg(pl.col("t").max().alias("gauntlet_peak"))
    )

# ------------------------------------------------------------------ step 3: ICC gate (no outcomes joined)
two = att.filter(pl.col("nfl_id").is_in(n_att.filter(pl.col("len") >= 2)["nfl_id"].to_list())).filter(pl.col("k") <= 2)
w = two.pivot(on="k", index="nfl_id", values="ret").drop_nulls().sort("nfl_id").rename({"1": "a1", "2": "a2"})
M = np.column_stack([w["a1"].to_numpy(), w["a2"].to_numpy()])
rng = np.random.default_rng(SEED)
icc = icc21(M)
boots = np.array([icc21(M[rng.integers(0, len(M), len(M))]) for _ in range(N_BOOT)])
lo, hi = np.nanpercentile(boots, [2.5, 97.5])
diff = M[:, 1] - M[:, 0]
dlo, dhi = np.percentile([diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(N_BOOT)], [2.5, 97.5])
out["steps"]["3_icc_gate"] = {
    "n_players_two_attempts": len(M),
    "n_players_one_attempt": int((n_att["len"] == 1).sum()),
    "n_players_effect_population": n1,
    "n_attempts_total": att.height,
    "icc_2_1": icc,
    "icc_ci95": [float(lo), float(hi)],
    "mean_attempt2_minus_attempt1": float(diff.mean()),
    "mean_attempt2_minus_attempt1_ci95": [float(dlo), float(dhi)],
    "retention_mean_sd_attempt1": [float(M[:, 0].mean()), float(M[:, 0].std(ddof=1))],
    "retention_mean_sd_attempt2": [float(M[:, 1].mean()), float(M[:, 1].std(ddof=1))],
    "floor": ICC_FLOOR,
    "pass": bool(icc >= ICC_FLOOR),
    "attempt_key": "event_id ordered by time (attempt column collides for one player)",
    "peak_speed_mean": float(att["peak"].mean()),
    "span_frames_median": float(att["n_span"].median()),
}
print(f"step3 ICC(2,1)={icc:.3f} [{lo:.3f},{hi:.3f}] n={len(M)} a2-a1={diff.mean():.3f}")
if icc < ICC_FLOOR:
    finish("kill", f"ICC {icc:.3f} < {ICC_FLOOR}")

# ------------------------------------------------------------------ step 4: outcome and effect
rec_ctx = rec.with_columns(pl.col("yards_after_catch").cast(pl.Float64))
Xc = pl.concat([dummies(rec_ctx, "route_ran", "route_"), rec_ctx.select("separation_at_pass_forward")], how="horizontal").to_numpy().astype(float)
yacoe = (rec_ctx["yards_after_catch"] - rec_ctx["expected_yards_after_catch"]).to_numpy()
res, r2 = olsResidual(yacoe, Xc)
outc = rec_ctx.with_columns(pl.Series("resid", res)).group_by("nfl_id", maintain_order=True).agg(pl.col("resid").mean().alias("yacoe_adj"), pl.len().alias("n_rec"))

d = (
    wr.select("nfl_id", "draft_year", "draft_overall_pick", "ngs_athleticism_score")
    .join(ret_player, on="nfl_id")
    .join(top, on="nfl_id")
    .join(outc, on="nfl_id")
    .filter(pl.col("nfl_id").is_in(pop_ids))
    .sort("nfl_id")
)
n4 = d.height
y = d["yacoe_adj"].to_numpy()
Xb = d.select("draft_overall_pick", "ngs_athleticism_score", "gauntlet_peak").to_numpy().astype(float)
f = d["retention"].to_numpy()
z = lambda v: (v - v.mean(0)) / v.std(0, ddof=1)
Yz, Xz, Fz = z(y), z(Xb), z(f)
pr, tstat, dfree = partialR(Yz, Xz, Fz)
pval = tTwoSidedP(tstat, dfree)
A = np.column_stack([np.ones(n4), Xz, Fz])
beta = np.linalg.lstsq(A, Yz, rcond=None)[0]
bpr = np.empty(N_BOOT)
for i in range(N_BOOT):
    ix = rng.integers(0, n4, n4)
    try:
        bpr[i] = partialR(z(y[ix]), z(Xb[ix]), z(f[ix]))[0]
    except np.linalg.LinAlgError:
        bpr[i] = np.nan
plo, phi = np.nanpercentile(bpr, [2.5, 97.5])
out["steps"]["4_effect"] = {
    "n_players": n4,
    "n_receptions_total": int(d["n_rec"].sum()),
    "median_receptions_per_player": float(d["n_rec"].median()),
    "context_model": {"formula": "YACOE ~ route_ran (categorical) + separation_at_pass_forward", "n_fit_rows": rec_ctx.height, "r2": float(r2)},
    "predictors": ["draft_overall_pick", "ngs_athleticism_score", "gauntlet_peak_speed", "gauntlet_retention"],
    "standardised_coefficients": dict(zip(["intercept", "pick", "ngs", "gauntlet_peak", "retention"], map(float, beta))),
    "partial_r": pr,
    "partial_r_ci95": [float(plo), float(phi)],
    "t": tstat,
    "df": dfree,
    "p_value": pval,
    "n_boot": N_BOOT,
    "seed": SEED,
    "retention_gauntlet_peak_corr": float(np.corrcoef(f, Xb[:, 2])[0, 1]),
    "yacoe_adj_mean_sd": [float(y.mean()), float(y.std(ddof=1))],
}
print(f"step4 n={n4} partial r={pr:.3f} [{plo:.3f},{phi:.3f}] p={pval:.3f}")
out["p_value_for_fdr"] = pval

# ------------------------------------------------------------------ step 5: leave-one-class-out
yr = d["draft_year"].to_numpy()
folds = {}
fold_sse: dict = {}
for k in (2023, 2024, 2025):
    te, tr = yr == k, yr != k
    if te.sum() == 0 or tr.sum() < 10:
        folds[str(k)] = {"n_test": int(te.sum()), "note": "empty fold"}
        continue
    pred = {}
    for name, cols in (("baseline", [0, 1, 2]), ("plus_retention", [0, 1, 2, 3])):
        P = np.column_stack([Xb, f])[:, cols]
        mu, sd = P[tr].mean(0), P[tr].std(0, ddof=1)
        Atr = np.column_stack([np.ones(tr.sum()), (P[tr] - mu) / sd])
        b = np.linalg.lstsq(Atr, y[tr], rcond=None)[0]
        yh = np.column_stack([np.ones(te.sum()), (P[te] - mu) / sd]) @ b
        pred[name] = float(np.sqrt(np.mean((y[te] - yh) ** 2)))
        fold_sse.setdefault(k, {})[name] = float(np.sum((y[te] - yh) ** 2))
    folds[str(k)] = {
        "n_test": int(te.sum()),
        "n_train": int(tr.sum()),
        "rmse_baseline": pred["baseline"],
        "rmse_plus_retention": pred["plus_retention"],
        "improved": bool(pred["plus_retention"] < pred["baseline"]),
    }
n_imp = sum(v.get("improved", False) for v in folds.values())
out["steps"]["5_leave_one_class_out"] = {"folds": folds, "n_folds_improved": n_imp, "rmse_units": "raw adjusted-YACOE yards (predictors standardised on train fold)"}
print("step5 folds improved", n_imp, {k: (round(v.get("rmse_baseline", np.nan), 3), round(v.get("rmse_plus_retention", np.nan), 3)) for k, v in folds.items()})

kill_reasons = []
if pr < PARTIAL_R_FLOOR:
    kill_reasons.append(f"partial r {pr:.3f} < {PARTIAL_R_FLOOR}")
if n_imp < 2:
    kill_reasons.append(f"only {n_imp}/3 folds improved")
out["rule_checks"] = {
    "n_ge_45": True,
    **({} if IS_C else {"population_note": "forty not required (C-prime)"}),
    "icc_ge_0_6": True,
    "partial_r_ge_0_15": bool(pr >= PARTIAL_R_FLOOR),
    "folds_improved_ge_2": bool(n_imp >= 2),
}

# ------------------------------------------------------------------ step 6: secondary, catch-point speed ratio
want = rec.select("game_id", "play_id", "nfl_id").join(pl.DataFrame({"nfl_id": pop_ids}), on="nfl_id")
frames = []
for s_ in (2023, 2024, 2025):
    t = (
        pl.scan_csv(RAW / f"game_tracking_{s_}.csv", null_values=["NA"])
        .filter(pl.col("event").is_in(["pass_forward", "pass_arrived"]) & pl.col("nfl_id").is_in(pop_ids))
        .select("game_id", "play_id", "nfl_id", "event", "s")
        .collect()
        .unique(subset=["game_id", "play_id", "nfl_id", "event"], keep="first", maintain_order=True)
    )
    frames.append(t)
tr_ = pl.concat(frames).join(want, on=["game_id", "play_id", "nfl_id"])
pv = tr_.pivot(on="event", index=["game_id", "play_id", "nfl_id"], values="s").drop_nulls()
n_pairs = pv.height
sf_min = float(pv["pass_forward"].min())
pv = pv.with_columns((pl.col("pass_arrived") / pl.col("pass_forward")).alias("ratio"))
n_zero = int((pv["pass_forward"] == 0).sum())
pv = pv.filter(pl.col("pass_forward") > 0)
rp = pv.group_by("nfl_id", maintain_order=True).agg(pl.col("ratio").mean().alias("ratio"), pl.len().alias("n_catches")).join(ret_player, on="nfl_id").sort("nfl_id")
a, b_ = rp["retention"].to_numpy(), rp["ratio"].to_numpy()
rk = lambda v: np.argsort(np.argsort(v)).astype(float)
rr = float(np.corrcoef(a, b_)[0, 1])
rs = float(np.corrcoef(rk(a), rk(b_))[0, 1])
bp, bs = [], []
for _ in range(N_BOOT):
    ix = rng.integers(0, len(a), len(a))
    bp.append(np.corrcoef(a[ix], b_[ix])[0, 1])
    bs.append(np.corrcoef(rk(a[ix]), rk(b_[ix]))[0, 1])
out["steps"]["6_secondary_catch_point_ratio"] = {
    "n_players": len(rp),
    "n_catch_pairs": n_pairs,
    "n_dropped_zero_speed_at_pass_forward": n_zero,
    "min_speed_at_pass_forward": sf_min,
    "median_catches_per_player": float(rp["n_catches"].median()),
    "ratio_player_mean_median_iqr": [float(np.median(b_)), float(np.percentile(b_, 25)), float(np.percentile(b_, 75))],
    "pearson_r": rr,
    "pearson_ci95": [float(v) for v in np.nanpercentile(bp, [2.5, 97.5])],
    "spearman_r": rs,
    "spearman_ci95": [float(v) for v in np.nanpercentile(bs, [2.5, 97.5])],
    "note": "per-reception ratio = speed at pass_arrived / speed at pass_forward (REG, receptions, effect-population WRs); player mean; intervals only, no test",
}
print(f"step6 n={len(rp)} pearson={rr:.3f} spearman={rs:.3f}")

# ------------------------------------------------------------------ follow-up checks (descriptive, C_PRIME only; not part of the angle-c-prime output)
if not IS_C:
    crng = np.random.default_rng(SEED)
    chk: dict = {"seed": SEED, "n_boot": N_BOOT, "note": "descriptive follow-ups to C_PRIME; no p-values, no refits of the estimand"}

    def bootCi(fn, n: int) -> list:
        """95% percentile bootstrap interval of fn(index array) over players."""
        v = [fn(crng.integers(0, n, n)) for _ in range(N_BOOT)]
        return [float(q) for q in np.nanpercentile(v, [2.5, 97.5])]

    # a. residual reliability of retention net of per-attempt peak (no outcome)
    sp = g5.group_by("nfl_id", "event_id", maintain_order=True).agg(pl.col("s5").max().alias("peak_s5"))
    pa = att.join(sp, on=["nfl_id", "event_id"]).filter(pl.col("nfl_id").is_in(w["nfl_id"].to_list()) & (pl.col("k") <= 2)).sort("nfl_id", "k")
    ra = pa["ret"].to_numpy()
    pk = pa["peak_s5"].to_numpy()
    resid, r2a = olsResidual(ra, pk.reshape(-1, 1))
    pa = pa.with_columns(pl.Series("resid", resid))
    wr_ = pa.pivot(on="k", index="nfl_id", values="resid").sort("nfl_id")
    wp_ = pa.pivot(on="k", index="nfl_id", values="peak_s5").sort("nfl_id")
    Mr = np.column_stack([wr_["1"].to_numpy(), wr_["2"].to_numpy()])
    Mp = np.column_stack([wp_["1"].to_numpy(), wp_["2"].to_numpy()])
    chk["a_residual_reliability"] = {
        "n_players_paired": len(Mr),
        "n_attempts_pooled": int(pa.height),
        "regression": "per-attempt retention ~ per-attempt smoothed peak (5-frame), pooled over paired attempts",
        "pooled_r2": float(r2a),
        "icc_2_1_residual": icc21(Mr),
        "icc_2_1_residual_ci95": bootCi(lambda ix: icc21(Mr[ix]), len(Mr)),
        "icc_2_1_peak_speed": icc21(Mp),
        "icc_2_1_peak_speed_ci95": bootCi(lambda ix: icc21(Mp[ix]), len(Mp)),
        "icc_2_1_retention_for_reference": icc21(M),
    }

    # b. zero-order correlations on the effect sample
    cor = lambda a, b: float(np.corrcoef(a, b)[0, 1])
    pkr = Xb[:, 2]
    chk["b_zero_order"] = {
        "n_players": n4,
        "outcome_vs_retention": cor(y, f),
        "outcome_vs_retention_ci95": bootCi(lambda ix: cor(y[ix], f[ix]), n4),
        "outcome_vs_gauntlet_peak": cor(y, pkr),
        "outcome_vs_gauntlet_peak_ci95": bootCi(lambda ix: cor(y[ix], pkr[ix]), n4),
    }

    # c. pooled LOCO RMSE, n_test weighted (= sqrt of total squared error / total test n)
    nt = sum(v["n_test"] for v in folds.values())
    pooled = {nm: float(np.sqrt(sum(fold_sse[int(k)][nm] for k in folds) / nt)) for nm in ("baseline", "plus_retention")}
    chk["c_pooled_loco_rmse"] = {
        "n_test_total": int(nt),
        "per_fold_n_test": {k: v["n_test"] for k, v in folds.items()},
        "rmse_baseline": pooled["baseline"],
        "rmse_plus_retention": pooled["plus_retention"],
        "difference_plus_retention_minus_baseline": pooled["plus_retention"] - pooled["baseline"],
    }
    writeResults("angle-c-prime-checks", chk)
    print("checks:", {k: {kk: (round(vv, 3) if isinstance(vv, float) else vv) for kk, vv in v.items() if isinstance(vv, (int, float))} for k, v in chk.items() if isinstance(v, dict)})

finish("kill" if kill_reasons else "pass", "; ".join(kill_reasons) or None)
