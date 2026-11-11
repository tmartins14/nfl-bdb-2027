"""Phase C, Stage 2, test A2 (Indy Twin, WR): Combine A0 vs per-route separation.

Settings are fixed in docs/task-history/2026-11-11-phase-c-feasibility.md
(Pre-registration and Stage 2 feature definitions). Nothing here is tuned.
Gates run in order and stop at the first failure; outcomes are joined only
after the A0 reliability gate passes.
"""

import math

import numpy as np
import polars as pl

from bowl.paths import rawDataDir
from bowl.results import writeResults

SEED = 20261111
N_BOOT = 2000
RAW = rawDataDir()
DT = 0.1
BIN_W, BIN_LO, MIN_BINS, TOP_K = 0.25, 3.0, 8, 2
REL_FLOOR, R_FLOOR = 0.6, 0.15
THR_ROUTES = 50
rng = np.random.default_rng(SEED)


# ---------------------------------------------------------------- statistics
def betacf(a: float, b: float, x: float) -> float:
    """Continued fraction for the incomplete beta function (Lentz)."""
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 500):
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
        if abs(delta - 1) < 1e-14:
            break
    return h


def tPValue(t: float, df: int) -> float:
    """Two-sided p-value of a t statistic via the regularised incomplete beta."""
    x = df / (df + t * t)
    a, b = df / 2, 0.5
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    bt = math.exp(lbeta + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1) / (a + b + 2):
        return bt * betacf(a, b, x) / a
    return 1 - bt * betacf(b, a, 1 - x) / b


def spearmanBrown(r: float) -> float:
    """Spearman-Brown step-up for a half-length correlation."""
    return 2 * r / (1 + r)


def corrBoot(a: np.ndarray, b: np.ndarray) -> dict:
    """Pearson r with a 95% player-bootstrap interval."""
    n = len(a)
    r = float(np.corrcoef(a, b)[0, 1])
    bs = np.empty(N_BOOT)
    for i in range(N_BOOT):
        ix = rng.integers(0, n, n)
        bs[i] = np.corrcoef(a[ix], b[ix])[0, 1]
    lo, hi = np.nanpercentile(bs, [2.5, 97.5])
    return {"r": r, "ci95": [float(lo), float(hi)], "n": n}


def olsFit(y: np.ndarray, X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """OLS with intercept: returns beta and residuals."""
    A = np.column_stack([np.ones(len(y)), X])
    beta, *_ = np.linalg.lstsq(A, y, rcond=None)
    return beta, y - A @ beta


def zs(M: np.ndarray) -> np.ndarray:
    """Standardise columns (mean 0, sd 1, ddof=1)."""
    return (M - M.mean(0)) / M.std(0, ddof=1)


def partialR(y: np.ndarray, X: np.ndarray) -> tuple[float, float, int]:
    """Partial r of the LAST column of X, its t-test p, and df (all standardised)."""
    n = len(y)
    A = np.column_stack([np.ones(n), X])
    beta, *_ = np.linalg.lstsq(A, y, rcond=None)
    res = y - A @ beta
    df = n - A.shape[1]
    s2 = res @ res / df
    se = math.sqrt(s2 * np.linalg.inv(A.T @ A)[-1, -1])
    t = beta[-1] / se
    return float(t / math.sqrt(t * t + df)), tPValue(float(t), df), df


def partialRQuick(y: np.ndarray, X: np.ndarray) -> float:
    """Partial r of the last column by residualisation (bootstrap use)."""
    _, ry = olsFit(y, X[:, :-1])
    _, rx = olsFit(X[:, -1], X[:, :-1])
    d = math.sqrt((ry @ ry) * (rx @ rx))
    return float(ry @ rx / d) if d > 0 else float("nan")


# ---------------------------------------------------------------- envelope
def accelFrames(s: np.ndarray, time_ms: np.ndarray, seg: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Speed and acceleration per frame, vectorised over contiguous 10 Hz segments.

    seg: sorted segment ids (one per attempt/play per player). A frame is usable
    when the 5-frame centred mean exists for it and its two neighbours, i.e. 7
    frames i-3..i+3 are in one segment with exact 100 ms spacing. Acceleration
    is the central difference (sm[i+1]-sm[i-1])/(2*DT) of the 5-frame centred
    moving average of s. Returns (s_i, a_i) for usable frames.
    """
    brk = np.r_[True, (seg[1:] != seg[:-1]) | (np.diff(time_ms) != 100)]
    cid = np.cumsum(brk)
    n = len(s)
    c = np.r_[0.0, np.cumsum(s)]
    sm = np.full(n, np.nan)
    sm[2:n - 2] = (c[5:] - c[:-5]) / 5
    ok = np.zeros(n, bool)
    ok[3:n - 3] = (cid[:n - 6] == cid[6:])
    a = np.full(n, np.nan)
    a[1:n - 1] = (sm[2:] - sm[:-2]) / (2 * DT)
    return s[ok], a[ok]


def fitEnvelope(sp: np.ndarray, ac: np.ndarray) -> dict:
    """A-S envelope fit: 0.25 yd/s bins from 3 yd/s, top 2 accelerations per bin,
    OLS of a = A0 (1 - s/S0). Returns A0, S0, n_bins, n_frames, valid."""
    m = sp >= BIN_LO
    sp, ac = sp[m], ac[m]
    b = np.floor((sp - BIN_LO) / BIN_W).astype(int)
    xs, ys, nb = [], [], 0
    for k in np.unique(b):
        ix = np.where(b == k)[0]
        top = ix[np.argsort(-ac[ix])[:TOP_K]]
        xs.extend(sp[top])
        ys.extend(ac[top])
        nb += 1
    out = {"n_frames": len(sp), "n_bins": nb, "A0": np.nan, "S0": np.nan, "valid": False}
    if nb < 2:
        return out
    xs, ys = np.array(xs), np.array(ys)
    c1, c0 = np.polyfit(xs, ys, 1)
    out["slope"] = float(c1)
    if c1 < 0 and c0 > 0:
        out.update(A0=float(c0), S0=float(-c0 / c1), valid=True)
    return out


# ---------------------------------------------------------------- population
cr = pl.read_csv(RAW / "combine_results.csv", null_values=["NA"])
pl_ = pl.read_csv(RAW / "players.csv", null_values=["NA"], columns=["nfl_id", "draft_overall_pick"])
wr = (
    cr.filter(pl.col("combine_position") == "WR")
    .join(pl_.filter(pl.col("draft_overall_pick").is_not_null()), on="nfl_id")
    .select("nfl_id", "draft_year", "draft_overall_pick", "ngs_athleticism_score")
)
wr_ids = wr["nfl_id"].to_list()
out: dict = {
    "test": "A2 Indy Twin WR",
    "seed": SEED,
    "n_boot": N_BOOT,
    "settings": {
        "bin_width_yd_s": BIN_W, "bin_min_speed": BIN_LO, "top_k_per_bin": TOP_K, "min_bins": MIN_BINS,
        "accel": "central ds/dt on 5-frame centred moving average of s, 10 Hz",
        "reliability_floor": REL_FLOOR, "partial_r_floor": R_FLOOR, "min_routes": THR_ROUTES,
        "xy_snap_note": "x/y not used: speed taken from s, so no 1/60-yd snapping was needed",
    },
    "n_drafted_wr_combine": len(wr_ids),
    "steps": {},
}

# ---------------------------------------------------------------- step 1: A0/S0
ct = (
    pl.read_csv(RAW / "combine_tracking.csv", null_values=["NA"], infer_schema_length=20000)
    .filter((pl.col("entity_type") == "PLAYER") & pl.col("nfl_id").is_in(wr_ids))
    .with_columns(pl.col("time").str.to_datetime().dt.epoch("ms").alias("tms"))
    .sort("nfl_id", "event_id", "tms")
)
frames: dict = {}  # nfl_id -> {drill_name: (s, a)}
for (pid, drill, _eid), g in ct.group_by(["nfl_id", "drill_name", "event_id"], maintain_order=True):
    sp, ac = accelFrames(g["s"].to_numpy(), g["tms"].to_numpy(), np.zeros(g.height, int))
    frames.setdefault(pid, {}).setdefault(drill, []).append((sp, ac))


def pooled(drills: dict, names: list) -> tuple[np.ndarray, np.ndarray]:
    """Concatenate frames over the named drills."""
    parts = [p for nme in names for p in drills[nme]]
    if not parts:
        return np.array([]), np.array([])
    return np.concatenate([p[0] for p in parts]), np.concatenate([p[1] for p in parts])


rows = []
for pid, drills in frames.items():
    names = sorted(drills)
    f = fitEnvelope(*pooled(drills, names))
    h1, h2 = names[0::2], names[1::2]
    f1 = fitEnvelope(*pooled(drills, h1)) if h1 else {"valid": False, "n_bins": 0}
    f2 = fitEnvelope(*pooled(drills, h2)) if h2 else {"valid": False, "n_bins": 0}
    rows.append({"nfl_id": pid, "n_drills": len(names), **{k: f[k] for k in ("n_frames", "n_bins", "A0", "S0", "valid")},
                 "A0_h1": f1.get("A0", np.nan), "A0_h2": f2.get("A0", np.nan),
                 "ok_h1": bool(f1["valid"] and f1["n_bins"] >= MIN_BINS), "ok_h2": bool(f2["valid"] and f2["n_bins"] >= MIN_BINS)})
fit = pl.DataFrame(rows)
n_with_tracking = fit.height
keep = fit.filter(pl.col("n_bins") >= MIN_BINS)
n_lt8 = n_with_tracking - keep.height
n_invalid = keep.filter(~pl.col("valid")).height
keep = keep.filter(pl.col("valid"))
out["steps"]["1_envelope"] = {
    "n_drafted_wr_with_combine_tracking": n_with_tracking,
    "n_dropped_lt_8_bins": n_lt8,
    "n_dropped_invalid_fit_(slope>=0_or_A0<=0)": n_invalid,
    "n_players_kept": keep.height,
    "n_frames_per_player_median_min_max": [float(keep["n_frames"].median()), int(keep["n_frames"].min()), int(keep["n_frames"].max())],
    "n_bins_per_player_median_min_max": [float(keep["n_bins"].median()), int(keep["n_bins"].min()), int(keep["n_bins"].max())],
    "n_drills_per_player_median": float(keep["n_drills"].median()),
    "A0_mean_sd": [float(keep["A0"].mean()), float(keep["A0"].std())],
    "S0_mean_sd": [float(keep["S0"].mean()), float(keep["S0"].std())],
    "corr_A0_S0": float(np.corrcoef(keep["A0"].to_numpy(), keep["S0"].to_numpy())[0, 1]),
}

# ---------------------------------------------------------------- step 2: A0 reliability gate
rel = keep.filter(pl.col("ok_h1") & pl.col("ok_h2"))
a1, a2 = rel["A0_h1"].to_numpy(), rel["A0_h2"].to_numpy()
rb = corrBoot(a1, a2)
sbr = spearmanBrown(rb["r"])
bsb = np.empty(N_BOOT)
n = len(a1)
rng_b = np.random.default_rng(SEED)
for i in range(N_BOOT):
    ix = rng_b.integers(0, n, n)
    bsb[i] = spearmanBrown(np.corrcoef(a1[ix], a2[ix])[0, 1])
lo, hi = np.nanpercentile(bsb, [2.5, 97.5])
gate_pass = bool(sbr >= REL_FLOOR)
out["steps"]["2_A0_reliability_gate"] = {
    "n_players_in_split": n,
    "n_dropped_for_split_(a_half_lt_8_bins_or_invalid_or_one_drill)": keep.height - n,
    "raw_split_half_r": rb["r"],
    "spearman_brown_r": float(sbr),
    "spearman_brown_ci95": [float(lo), float(hi)],
    "floor": REL_FLOOR,
    "pass": gate_pass,
    "half_rule": "drills sorted by drill_name, alternately assigned; each half refit with the same envelope rule; half needs >= 8 bins and a valid fit",
}
out["pass_all_gates"] = False
if not gate_pass:
    out["verdict"] = {"kill": True, "rule": "A0 reliability below 0.6", "p_for_fdr": 1.0, "outcomes_joined": False}
    path = writeResults("angle-a2", out)
    print("wrote", path)
    print(f"A0 SB={sbr:.3f} CI=[{lo:.3f},{hi:.3f}] n={n} -> KILL, p=1")
    raise SystemExit(0)

# ---------------------------------------------------------------- step 3: outcome + effect
games = pl.read_csv(RAW / "games.csv", null_values=["NA"]).filter(pl.col("season_type") == "REG").select("game_id", "week")
pp = pl.scan_csv(RAW / "player_play.csv", null_values=["NA"], infer_schema_length=20000)


def dummies(df: pl.DataFrame, col: str, prefix: str) -> pl.DataFrame:
    """Treatment-coded dummies (drop first level)."""
    d = df.select(pl.col(col).cast(pl.Utf8)).to_dummies()
    return d.select(d.columns[1:]).rename(lambda c: c.replace(col + "_", prefix))


w = (
    pp.filter(pl.col("route_ran").is_not_null())
    .select("game_id", "play_id", "nfl_id", "route_ran", "team_coverage_man_zone", "cushion", "separation_at_pass_forward")
    .join(games.lazy(), on="game_id")
    .collect()
    .drop_nulls()
)
Xw = pl.concat([dummies(w, "route_ran", "route_"), dummies(w, "team_coverage_man_zone", "cov_"), w.select("cushion")],
               how="horizontal").to_numpy().astype(float)
_, res = olsFit(w["separation_at_pass_forward"].to_numpy(), Xw)
w = w.with_columns(pl.Series("resid", res))
po = (
    w.filter(pl.col("nfl_id").is_in(keep["nfl_id"].to_list()))
    .group_by("nfl_id", maintain_order=True).agg(pl.len().alias("n_routes"), pl.col("resid").mean().alias("outcome"))
    .sort("nfl_id")
    .filter(pl.col("n_routes") >= THR_ROUTES)
)
d = keep.select("nfl_id", "A0", "S0").join(po, on="nfl_id").join(wr, on="nfl_id").sort("nfl_id")
n_joined = d.height
d = d.filter(pl.col("ngs_athleticism_score").is_not_null())
n_ngs_drop = n_joined - d.height
y = d["outcome"].to_numpy()
P = d.select("draft_overall_pick", "ngs_athleticism_score", "S0", "A0").to_numpy().astype(float)
Z, zy = zs(P), zs(y[:, None])[:, 0]
pr, pval, df_ = partialR(zy, Z)
bsr = np.empty(N_BOOT)
nn = len(zy)
rng_p = np.random.default_rng(SEED)
for i in range(N_BOOT):
    ix = rng_p.integers(0, nn, nn)
    bsr[i] = partialRQuick(zy[ix], zs(P[ix]) if False else Z[ix])
plo, phi = np.nanpercentile(bsr, [2.5, 97.5])
beta, _ = olsFit(zy, Z)
out["steps"]["3_effect"] = {
    "n_wr_with_valid_A0_S0": keep.height,
    "n_with_ge_50_routes": n_joined,
    "n_dropped_missing_ngs": n_ngs_drop,
    "n_used": nn,
    "context_model_fit_rows": w.height,
    "median_routes_per_player": float(d["n_routes"].median()),
    "std_beta_[pick,ngs,S0,A0]": [float(b) for b in beta[1:]],
    "partial_r_A0": pr,
    "partial_r_ci95": [float(plo), float(phi)],
    "p_value": pval,
    "df_resid": df_,
    "boot_note": "player resamples of the standardised data (standardisation fixed on the full sample); percentile interval",
}

# ---------------------------------------------------------------- step 4: LOCO
yr = d["draft_year"].to_numpy()
cols_base, cols_full = [0, 1, 2], [0, 1, 2, 3]
folds = {}
for k in sorted(set(yr.tolist())):
    te, tr = yr == k, yr != k
    r = {"n_test": int(te.sum()), "n_train": int(tr.sum())}
    for nm, cols in (("baseline", cols_base), ("plus_A0", cols_full)):
        mu, sd = P[tr][:, cols].mean(0), P[tr][:, cols].std(0, ddof=1)
        Xtr, Xte = (P[tr][:, cols] - mu) / sd, (P[te][:, cols] - mu) / sd
        beta_, _ = olsFit(y[tr], Xtr)
        pred = beta_[0] + Xte @ beta_[1:]
        r[f"rmse_{nm}"] = float(np.sqrt(np.mean((y[te] - pred) ** 2)))
    r["improved"] = bool(r["rmse_plus_A0"] < r["rmse_baseline"])
    folds[int(k)] = r
n_imp = sum(f["improved"] for f in folds.values())
out["steps"]["4_loco"] = {"folds": folds, "n_folds_improved": n_imp,
                          "note": "outcome in raw units (yd); predictors standardised on training folds only"}
kill_r, kill_f = bool(pr < R_FLOOR), bool(n_imp < 2)
out["verdict"] = {
    "kill_partial_r_lt_0.15": kill_r,
    "kill_fewer_than_2_of_3_folds_improved": kill_f,
    "kill": bool(kill_r or kill_f),
    "p_for_fdr": pval,
    "outcomes_joined": True,
}
out["pass_all_gates"] = not (kill_r or kill_f)

# ---------------------------------------------------------------- step 5: like-for-like (game envelope)
reg_ids = games["game_id"].to_list()
gp = []
for s in (2023, 2024, 2025):
    g = (
        pl.scan_csv(RAW / f"game_tracking_{s}.csv", null_values=["NA"])
        .filter(pl.col("nfl_id").is_in(keep["nfl_id"].to_list()) & pl.col("game_id").is_in(reg_ids))
        .select("game_id", "play_id", "nfl_id", "time", "s")
        .collect()
        .with_columns(pl.col("time").str.to_datetime().dt.epoch("ms").alias("tms"))
        .sort("nfl_id", "game_id", "play_id", "tms")
    )
    key = (g["nfl_id"].cast(pl.Int64) * 10**3 + 0).to_numpy()  # placeholder to keep numpy dtype int
    seg = g.select(pl.struct("nfl_id", "game_id", "play_id").rank("dense").alias("sg"))["sg"].to_numpy()
    # segments are contiguous after sorting; rank over struct is order-consistent with the sort
    sp, ac = accelFrames(g["s"].to_numpy(), g["tms"].to_numpy(), seg)
    # owner of each usable frame
    ids = g["nfl_id"].to_numpy()
    brk = np.r_[True, (seg[1:] != seg[:-1]) | (np.diff(g["tms"].to_numpy()) != 100)]
    cid = np.cumsum(brk)
    n_ = len(ids)
    ok = np.zeros(n_, bool)
    ok[3:n_ - 3] = cid[:n_ - 6] == cid[6:]
    mu, sd = ac.mean(), ac.std()
    gp.append(pl.DataFrame({"nfl_id": ids[ok], "season": s, "s": sp, "a_raw": ac, "a_z": (ac - mu) / sd}))
    print(f"game {s}: usable frames {len(sp)}, season mean accel {mu:.3f}, sd {sd:.3f}")
gp = pl.concat(gp)
season_stats = {int(s): {"mean_accel": float(gp.filter(pl.col("season") == s)["a_raw"].mean()),
                         "sd_accel": float(gp.filter(pl.col("season") == s)["a_raw"].std())} for s in (2023, 2024, 2025)}
grow = []
for pid, gg in sorted(gp.group_by("nfl_id", maintain_order=True), key=lambda kv: kv[0]):
    f = fitEnvelope(gg["s"].to_numpy(), gg["a_z"].to_numpy())
    if f["n_bins"] >= MIN_BINS and f["valid"]:
        grow.append({"nfl_id": pid[0], "gA0": f["A0"], "gS0": f["S0"], "g_bins": f["n_bins"], "g_frames": f["n_frames"]})
gdf = pl.DataFrame(grow).join(keep.select("nfl_id", "A0", "S0"), on="nfl_id").sort("nfl_id")
rng = np.random.default_rng(SEED)
c = lambda a, b: corrBoot(gdf[a].to_numpy(), gdf[b].to_numpy())
out["steps"]["5_like_for_like"] = {
    "in_fdr_family": False,
    "n_players": gdf.height,
    "n_wr_combine_valid": keep.height,
    "game_frames_total": int(gp.height),
    "season_accel_mean_sd_removed": season_stats,
    "method": "same envelope on REG game frames of all plays (acceleration z-scored within season, so game A0 is in SD units); players need >= 8 bins and a valid fit",
    "S0_combine_vs_S0_game": c("S0", "gS0"),
    "A0_combine_vs_A0_game": c("A0", "gA0"),
    "A0_combine_vs_S0_game": c("A0", "gS0"),
    "S0_combine_vs_A0_game": c("S0", "gA0"),
    "game_bins_median": float(gdf["g_bins"].median()),
}

path = writeResults("angle-a2", out)
print("wrote", path)
e1, e2, e3, e4 = (out["steps"][k] for k in ("1_envelope", "2_A0_reliability_gate", "3_effect", "4_loco"))
print(f"envelope kept {e1['n_players_kept']}/{e1['n_drafted_wr_with_combine_tracking']} (lt8 bins {e1['n_dropped_lt_8_bins']})")
print(f"A0 SB={e2['spearman_brown_r']:.3f} CI={e2['spearman_brown_ci95']} n={e2['n_players_in_split']}")
print(f"n={e3['n_used']} (ngs drop {e3['n_dropped_missing_ngs']}) partial r={pr:.3f} CI=[{plo:.3f},{phi:.3f}] p={pval:.3f}")
print("folds", {k: (round(v['rmse_baseline'], 4), round(v['rmse_plus_A0'], 4), v['n_test']) for k, v in folds.items()}, "improved", n_imp)
print("verdict", out["verdict"])
l = out["steps"]["5_like_for_like"]
print("L4L", l["n_players"], {k: (round(l[k]['r'], 2), [round(v, 2) for v in l[k]['ci95']]) for k in ("S0_combine_vs_S0_game", "A0_combine_vs_A0_game")})
