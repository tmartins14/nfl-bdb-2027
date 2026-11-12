"""VSRP Stage 2: R1 effect test (locked primary), missingness check, sensitivities.

Spec: docs/task-history/2026-11-11-vsrp-zrange-prereg.md ("Shared rules", "R1 VSRP settings", Stage 2).
Outcome and context model are exactly Stage 1's (vsrp_stage1.py). Effect code (fitStd, bootstrap, t p-value,
pooled LOCO RMSE) follows phase_c_angle_vsp.py, which runs on import and so is copied, not imported.
STOP RULE: if R1 fails any kill rule the verdict is "dead", the JSON is written and nothing else is run.
"""

import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl

from bowl.results import writeResults

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("vsrp_stage1", HERE / "vsrp_stage1.py")
_s1 = importlib.util.module_from_spec(_spec)
sys.modules["vsrp_stage1"] = _s1
_spec.loader.exec_module(_s1)
_s0 = _s1._s0
RAW, SEED, N_BOOT, MIN_ROWS = _s1.RAW, _s1.SEED, _s1.N_BOOT, _s1.MIN_ROWS
scan, r6, attemptFeatures = _s1.scan, _s1.r6, _s1.attemptFeatures
KILL_N, KILL_R, MISS_FLAG, Q = 45, 0.15, 0.3, 0.05
BASE = ["draft_overall_pick", "ngs_athleticism_score", "forty"]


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


def z(a: np.ndarray, mu=None, sd=None) -> np.ndarray:
    """Standardise columns (ddof=1) with optional training mu/sd."""
    mu = a.mean(0) if mu is None else mu
    sd = a.std(0, ddof=1) if sd is None else sd
    return (a - mu) / sd


def fitStd(y: np.ndarray, X: np.ndarray) -> dict:
    """OLS of standardised y on standardised X with intercept; t, p, partial r of the last column."""
    ys, Xs = z(y[:, None])[:, 0], z(X)
    A = np.column_stack([np.ones(len(ys)), Xs])
    beta, *_ = np.linalg.lstsq(A, ys, rcond=None)
    res = ys - A @ beta
    df = len(ys) - A.shape[1]
    se = np.sqrt(res @ res / df * np.diag(np.linalg.inv(A.T @ A)))
    t = beta / se
    return {"beta": beta[1:], "t_last": float(t[-1]), "p_last": tTwoSidedP(float(t[-1]), df),
            "partial_r": float(t[-1] / np.sqrt(t[-1] ** 2 + df)), "df": df}


def ci(v: np.ndarray) -> list:
    """95% percentile interval, NaN-safe."""
    return [float(x) for x in np.nanpercentile(v, [2.5, 97.5])]


def bh(pv: list) -> list:
    """Benjamini-Hochberg adjusted p-values."""
    m = len(pv)
    o = np.argsort(pv)
    adj, run = np.empty(m), 1.0
    for rank in range(m, 0, -1):
        i = o[rank - 1]
        run = min(run, pv[i] * m / rank)
        adj[i] = run
    return adj.tolist()


def partialCorr(a: np.ndarray, b: np.ndarray, C: np.ndarray) -> float:
    """Correlation of a and b after residualising both on C (with intercept)."""
    ra, _ = _s1.olsResidual(a, C)
    rb, _ = _s1.olsResidual(b, C)
    return float(np.corrcoef(ra, rb)[0, 1])


def effect(y: np.ndarray, X: np.ndarray) -> dict:
    """Standardised OLS effect of the last column of X: partial r + player-bootstrap CI (fresh seeded rng), t, p."""
    n = len(y)
    fit = fitStd(y, X)
    rng = np.random.default_rng(SEED)
    bp = np.full(N_BOOT, np.nan)
    for i in range(N_BOOT):
        ix = rng.integers(0, n, n)
        with np.errstate(all="ignore"):
            try:
                bp[i] = fitStd(y[ix], X[ix])["partial_r"]
            except np.linalg.LinAlgError:
                pass
    return {"n": n, "partial_r": fit["partial_r"], "partial_r_ci95": ci(bp), "t": fit["t_last"], "df": fit["df"],
            "p_value": fit["p_last"], "n_boot_nan": int(np.isnan(bp).sum()),
            "standardised_coef": [float(b) for b in fit["beta"]]}


def loco(y: np.ndarray, X: np.ndarray, yr: np.ndarray) -> dict:
    """Leave-one-class-out RMSE per fold, baseline (all but last col) vs baseline + feature; pooled n-weighted."""
    k = X.shape[1]
    sse = {"baseline": 0.0, "plus_feature": 0.0}
    folds = []
    for c in (2023, 2024, 2025):
        te, tr = yr == c, yr != c
        row = {"draft_year": c, "n_test": int(te.sum()), "n_train": int(tr.sum())}
        for name, cols in (("baseline", list(range(k - 1))), ("plus_feature", list(range(k)))):
            Xt = X[tr][:, cols]
            mu, sd = Xt.mean(0), Xt.std(0, ddof=1)
            A = np.column_stack([np.ones(tr.sum()), z(Xt, mu, sd)])
            beta, *_ = np.linalg.lstsq(A, y[tr], rcond=None)
            pred = np.column_stack([np.ones(te.sum()), z(X[te][:, cols], mu, sd)]) @ beta
            e = float(((y[te] - pred) ** 2).sum())
            sse[name] += e
            row[f"rmse_{name}"] = float(np.sqrt(e / te.sum()))
        folds.append(row)
    n = len(y)
    pooled = {k_: float(np.sqrt(v / n)) for k_, v in sse.items()}
    return {"folds": folds, "pooled_rmse": pooled, "n_pooled": n, "pass": bool(pooled["plus_feature"] < pooled["baseline"])}


def topSpeed(wr_ids: list[int]) -> pl.DataFrame:
    """Mean tracked forty top_speed over usable attempts, players with >= 2 attempts."""
    trk = pl.read_csv(RAW / "combine_tracking.csv", null_values=["NA"]).filter(pl.col("drill_name") == "FORTY_YARD_DASH")
    rows = []
    for (pid, att), g in sorted(trk.group_by(["nfl_id", "attempt"], maintain_order=True), key=lambda kv: kv[0]):
        f = attemptFeatures(g)
        if f["ok"] and np.isfinite(f["top_speed"]):
            rows.append({"nfl_id": pid, "attempt": int(att), "top_speed": float(f["top_speed"])})
    af = pl.DataFrame(rows).sort("nfl_id", "attempt")
    return (af.group_by("nfl_id", maintain_order=True).agg(pl.len().alias("n_att"), pl.col("top_speed").mean())
            .filter(pl.col("n_att") >= _s0.MIN_ATT).sort("nfl_id"))


def nullShare(games: pl.DataFrame, ids: list[int]) -> pl.DataFrame:
    """Per player: share of WR/SLOT_WR route snaps (REG, not nullified) with null cushion."""
    pp = (scan("player_play.csv")
          .filter((pl.col("play_nullified_by_penalty") != "Y") & pl.col("route_ran").is_not_null()
                  & pl.col("lined_up_position").is_in(_s0.SLOT_OUT) & pl.col("nfl_id").is_in(ids))
          .select("game_id", "nfl_id", "cushion").join(games.lazy(), on="game_id").collect())
    return (pp.group_by("nfl_id", maintain_order=True)
            .agg(pl.len().alias("n_snaps"), pl.col("cushion").is_null().sum().alias("n_null"),
                 pl.col("cushion").is_null().mean().alias("null_share")).sort("nfl_id"))


def main() -> None:
    """Run Stage 2 and write results/angle-vsrp.json."""
    wr, games = _s1.population()
    wr_ids = wr["nfl_id"].to_list()
    rows = _s1.cushionRows(games)
    cw = rows.filter(pl.col("nfl_id").is_in(wr_ids)).group_by("nfl_id", maintain_order=True).len().filter(
        pl.col("len") >= MIN_ROWS)
    feat = topSpeed(wr_ids)
    r1_ids = sorted(set(cw["nfl_id"].to_list()) & set(feat["nfl_id"].to_list()))

    # outcome: player mean residual under each context (primary exactly as Stage 1)
    y_by = {}
    r2 = {}
    for kind in ("primary", "plus_coverage", "no_alignment"):
        res, r2[kind] = _s1.olsResidual(rows["cushion"].to_numpy().astype(float), _s1.contextDesign(rows, kind))
        m = (rows.with_columns(pl.Series("resid", res)).filter(pl.col("nfl_id").is_in(r1_ids))
             .group_by("nfl_id", maintain_order=True).agg(pl.col("resid").mean().alias("y")).sort("nfl_id"))
        y_by[kind] = m

    d = (wr.filter(pl.col("nfl_id").is_in(r1_ids)).join(feat.select("nfl_id", "top_speed"), on="nfl_id")
         .join(y_by["primary"].rename({"y": "y_primary"}), on="nfl_id")
         .join(y_by["plus_coverage"].rename({"y": "y_plus_coverage"}), on="nfl_id")
         .join(y_by["no_alignment"].rename({"y": "y_no_alignment"}), on="nfl_id")
         .join(nullShare(games, r1_ids), on="nfl_id").sort("nfl_id"))
    n_pop = d.height
    d = d.drop_nulls(BASE + ["top_speed", "y_primary"])
    n = d.height
    yr = d["draft_year"].to_numpy()
    X = d.select(BASE + ["top_speed"]).to_numpy().astype(float)
    y = d["y_primary"].to_numpy()
    out: dict = {"stage": 2, "test": "R1 VSRP: mean residual cushion ~ pick + NGS + forty + mean tracked forty top_speed",
                 "season_type": "REG", "seed": SEED, "n_boot": N_BOOT,
                 "n_population_r1": n_pop, "n": n, "n_by_class": {str(int(c)): int((yr == c).sum()) for c in (2023, 2024, 2025)},
                 "context_r2_primary": r2["primary"]}

    # ---- Step A
    eff = effect(y, X)
    eff["zero_order_r_top_speed"] = float(np.corrcoef(X[:, 3], y)[0, 1])
    rng = np.random.default_rng(SEED)
    bz = np.array([np.corrcoef(X[ix, 3], y[ix])[0, 1] for ix in (rng.integers(0, n, n) for _ in range(N_BOOT))])
    eff["zero_order_r_top_speed_ci95"] = ci(bz)
    lo = loco(y, X, yr)
    kills = {"n_ge_45": {"value": n, "pass": bool(n >= KILL_N)},
             "partial_r_ge_0.15": {"value": eff["partial_r"], "pass": bool(eff["partial_r"] >= KILL_R)},
             "pooled_loco_improved": {**lo["pooled_rmse"], "pass": lo["pass"]}}
    alive = all(v["pass"] for v in kills.values())
    cp = json.loads((HERE.parent / "results" / "angle-c-prime.json").read_text())["p_value_for_fdr"]
    vp = json.loads((HERE.parent / "results" / "angle-vsp.json").read_text())["p_value_for_fdr"]
    names = ["A1", "A2", "B", "Kick-Slide", "Get-Off", "C-prime", "VSP", "Z1", "R1"]
    ps_ = [1.0, 1.0, 1.0, 1.0, 1.0, float(cp), float(vp), 1.0, float(eff["p_value"])]
    adj = bh(ps_)
    out.update(main_effect=eff, loco=lo, kill_rules=kills, verdict="alive" if alive else "dead",
               bh_family={"q": Q, "m": 9, "table": [{"angle": a, "p": p, "bh_adjusted_p": q, "reject_at_q05": bool(q <= Q)}
                                                    for a, p, q in zip(names, ps_, adj)]},
               r1_bh_adjusted_p=adj[-1], r1_discovery_at_q05=bool(alive and adj[-1] <= Q))

    # ---- Step B (run whatever the verdict: locked check, reported next to R1)
    ns = d["null_share"].to_numpy()
    C = X[:, :3]
    rng = np.random.default_rng(SEED)
    bm = np.full(N_BOOT, np.nan)
    for i in range(N_BOOT):
        ix = rng.integers(0, n, n)
        with np.errstate(all="ignore"):
            bm[i] = partialCorr(ns[ix], X[ix, 3], C[ix])
    r_miss = partialCorr(ns, X[:, 3], C)
    sens = {"null_share_covariate": effect(y, np.column_stack([X[:, :3], ns, X[:, 3]])),
            "plus_coverage_context": effect(d["y_plus_coverage"].to_numpy(), X),
            "no_alignment_context": effect(d["y_no_alignment"].to_numpy(), X)}
    for v in sens.values():
        v["descriptive_only"] = True
    out["missingness"] = {
        "null_share_mean": float(ns.mean()), "null_share_median": float(np.median(ns)), "null_share_max": float(ns.max()),
        "partial_r_null_share_vs_top_speed": r_miss, "partial_r_ci95": ci(bm), "n_boot_nan": int(np.isnan(bm).sum()),
        "threshold": MISS_FLAG, "caveat_flag": bool(abs(r_miss) > MISS_FLAG)}
    out["sensitivity_refits"] = sens
    out["choices_not_fixed_by_prereg"] = [
        "null share uses all non-nullified REG route snaps at WR/SLOT_WR (before dropping null cushion)",
        "partial correlation of null share and top speed: both residualised on pick, NGS, forty, correlation of residuals; CI by player bootstrap",
        "sensitivity refits use the same player set, 2,000 bootstrap draws and seed; plus_coverage and no_alignment recompute the outcome under the Stage 1 contexts",
        "zero-order r CI uses player bootstrap, seed 20261111",
        "BH p-values for C-prime and VSP read from results/angle-c-prime.json and results/angle-vsp.json"]

    if alive:
        raise SystemExit("R1 alive: S1/S3/S4 not implemented in this run (add under the locked rules)")
    out["stop_rule"] = "R1 failed a kill rule: verdict dead; S1, S3, S4 and all other variants not run"
    path = writeResults("angle-vsrp", r6(out))
    print("wrote", path)
    print(f"R1 n={n} by class {out['n_by_class']} | verdict {out['verdict']}")
    print(f"partial r {eff['partial_r']:.3f} {np.round(eff['partial_r_ci95'], 3).tolist()} t={eff['t']:.2f} p={eff['p_value']:.4f}"
          f" | zero-order {eff['zero_order_r_top_speed']:.3f} {np.round(eff['zero_order_r_top_speed_ci95'], 3).tolist()}")
    print("kill:", {k: v["pass"] for k, v in kills.items()})
    for f in lo["folds"]:
        print(f"LOCO {f['draft_year']} n={f['n_test']} base {f['rmse_baseline']:.4f} +feat {f['rmse_plus_feature']:.4f}")
    print("LOCO pooled", {k: round(v, 4) for k, v in lo["pooled_rmse"].items()})
    print(f"BH R1 adj p={adj[-1]:.4f} discovery={out['r1_discovery_at_q05']}")
    m = out["missingness"]
    print(f"null share mean {m['null_share_mean']:.3f}; partial r vs speed {m['partial_r_null_share_vs_top_speed']:.3f} "
          f"{np.round(m['partial_r_ci95'], 3).tolist()} flag={m['caveat_flag']}")
    for k_, v in sens.items():
        print(f"sens {k_}: pr {v['partial_r']:.3f} {np.round(v['partial_r_ci95'], 3).tolist()} p={v['p_value']:.3f}")


if __name__ == "__main__":
    main()
