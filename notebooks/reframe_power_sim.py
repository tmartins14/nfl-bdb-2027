"""Phase B reframe, step 2: outcome-blind power simulations for designs A (transfer), B (matchups), C (SOE).

HARD RULE: no game outcome value is read. The feature side is REAL (Combine forty top speed per
attempt, real players, real attempt counts, real within-player attempt noise). The game side is
REAL STRUCTURE ONLY (which players, how many plays/reps, which WR met which DB, route labels) read
from the id/label cache written by reframe_game_structure.py, plus SCALAR game-only variance
components from results/reframe-game-structure.json. Outcomes are SIMULATED.

Run after reframe_game_structure.py (it writes the cache).

Combine feature: forty top speed (yd/s) = mean over a player's forty attempts with a start
(viability_sg_check.fortyAttempt, statuses ok + peak_at_end; the end-of-clip drop is not used, per
the 2026-11-12 finding that those attempts reach the 40-yard line). Measurement model per
position: sigma_m^2 = pooled within-player attempt variance; tau^2 = var(cbar) - mean(sigma_m^2/k);
lambda_i = tau^2 / (tau^2 + sigma_m^2 / k_i). True capacity per replicate is drawn from
C_i | cbar_i ~ N(mu + lambda_i (cbar_i - mu), lambda_i sigma_m^2 / k_i), which reproduces the
joint law of (C, cbar) given the real observed cbar. Analyses use the regression-calibrated
x_i = E[C_i | cbar_i] (errors-in-variables correction), so slopes are not attenuated.

Designs (see the docstrings of simA, simB, simC for the estimand, unit, population and analysis).
"""

import json
import os
import sys
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import viability_sg_check as vs  # noqa: E402

from bowl.paths import resultsDir  # noqa: E402
from bowl.results import writeResults  # noqa: E402

SEED = 20261118
NSIM = 2000
Z05, Z005 = 1.959964, 2.807034
SHARE_PLACEHOLDER = 0.85
CACHE = Path(os.environ.get("REFRAME_CACHE", str(resultsDir().parent.parent / "reframe-cache")))
POSITIONS = ["WR", "TE", "DB", "DL", "OL"]


def r6(x: Any) -> Any:
    """Round floats recursively; NaN/inf -> None."""
    if isinstance(x, (float, np.floating)):
        x = float(x)
        return None if not np.isfinite(x) else round(x, 6)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, dict):
        return {str(k): r6(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [r6(v) for v in x]
    return x


# ---------------------------------------------------------------------------------------------
# Combine side (real)
# ---------------------------------------------------------------------------------------------
def loadCombineSpeed() -> tuple[pl.DataFrame, dict[str, dict[str, float]]]:
    """Per player: k attempts, mean forty top speed, calibrated x and lambda; per-position model."""
    meta, _, _, af = vs.loadCombine()
    att = af.filter(pl.col("status").is_in(["ok", "peak_at_end"]))
    per = att.group_by("nfl_id").agg(
        pl.len().alias("k"), pl.col("top").mean().alias("cbar"), pl.col("top").var(ddof=1).alias("s2")
    )
    cf = per.join(meta, on="nfl_id").filter(pl.col("combine_position").is_in(POSITIONS))
    model: dict[str, dict[str, float]] = {}
    parts = []
    for p in POSITIONS:
        d = cf.filter(pl.col("combine_position") == p)
        m2 = d.filter(pl.col("k") >= 2)
        sig2 = float(((m2["k"] - 1) * m2["s2"]).sum() / (m2["k"] - 1).sum())
        mu = float(d["cbar"].mean())
        tau2 = float(d["cbar"].var() - (sig2 / d["k"]).mean())
        lam = tau2 / (tau2 + sig2 / d["k"].to_numpy())
        model[p] = {
            "n_players": d.height,
            "n_ge2_attempts": m2.height,
            "mu": mu,
            "tau": float(np.sqrt(tau2)),
            "sigma_attempt": float(np.sqrt(sig2)),
            "mean_lambda": float(lam.mean()),
            "icc_single_attempt": tau2 / (tau2 + sig2),
        }
        parts.append(
            d.with_columns(
                pl.Series("lam", lam),
                (mu + pl.Series(lam) * (pl.col("cbar") - mu)).alias("xcal"),
                pl.lit(mu).alias("mu"),
                pl.lit(np.sqrt(tau2)).alias("tau"),
                (pl.Series(lam) * sig2 / pl.col("k")).alias("postvar"),
            )
        )
    return pl.concat(parts).sort("nfl_id"), model


def drawTrue(d: pl.DataFrame, rng: np.random.Generator, nsim: int) -> np.ndarray:
    """True capacity draws (n x nsim) given each player's real cbar."""
    m = d["xcal"].to_numpy()[:, None]
    sd = np.sqrt(d["postvar"].to_numpy())[:, None]
    return m + sd * rng.standard_normal((d.height, nsim))


# ---------------------------------------------------------------------------------------------
# Vectorised regression helpers
# ---------------------------------------------------------------------------------------------
def olsSlope(X: np.ndarray, Y: np.ndarray, j: int) -> tuple[np.ndarray, np.ndarray]:
    """Coefficient j and its HC1 SE for every column of Y (X fixed, n x p)."""
    n, p = X.shape
    A = np.linalg.solve(X.T @ X, X.T)  # p x n
    B = A @ Y
    E = Y - X @ B
    a = A[j]
    se = np.sqrt((a**2) @ (E**2) * n / (n - p))
    return B[j], se


def partialOut(F: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Residual of v (n or n x m) on fixed-effect matrix F."""
    b, *_ = np.linalg.lstsq(F, v, rcond=None)
    return v - F @ b


def clusterVar(xt: np.ndarray, E: np.ndarray, groups: list[np.ndarray], signs: list[int]) -> np.ndarray:
    """Multi-way cluster-robust variance of the FWL slope sum(xt*y)/sum(xt^2) (CGM), CR1 per way."""
    den = (xt**2).sum() ** 2
    S = xt[:, None] * E
    v = np.zeros(E.shape[1])
    for g, sgn in zip(groups, signs):
        G = int(g.max()) + 1
        M = np.zeros((G, len(g)))
        M[g, np.arange(len(g))] = 1.0
        cs = M @ S
        v += sgn * (G / (G - 1)) * (cs**2).sum(0) / den
    return np.maximum(v, 1e-12)


def summarise(est: np.ndarray, se: np.ndarray, truth: float, extra: dict[str, np.ndarray] | None = None) -> dict[str, Any]:
    """Precision and decision probabilities across replicates."""
    lo, hi = est - Z05 * se, est + Z05 * se
    out = {
        "true": truth,
        "mean_est": float(est.mean()),
        "sd_est": float(est.std()),
        "mean_ci95_halfwidth": float((Z05 * se).mean()),
        "coverage95": float(((lo <= truth) & (truth <= hi)).mean()),
        "p_lower95_gt0": float((lo > 0).mean()),
        "p_upper95_lt0": float((hi < 0).mean()),
        "p_excl0_alpha005": float((np.abs(est / se) > Z005).mean()),
    }
    for k, v in (extra or {}).items():
        out[k] = float(v.mean())
    return out


# ---------------------------------------------------------------------------------------------
# Design A: like-for-like transfer
# ---------------------------------------------------------------------------------------------
def gameParamsA(gs: dict[str, Any]) -> dict[str, dict[str, dict[str, float]]]:
    """Scalar game-only parameters per outcome x position: true between SD and noise model."""
    vc = gs["designA_game_variance_components"]
    out: dict[str, dict[str, dict[str, float]]] = {"ceiling": {}, "vertical": {}, "explosive": {}}
    for p in POSITIONS:
        c = vc[p]
        sb = c["ceiling_split_half"]["sb"]
        sdo = c["ceiling_p95_between_player_sd"]
        med = gs["designA_counts"][p]["median_plays"]
        out["ceiling"][p] = {"sd_true": float(np.sqrt(sb) * sdo), "noise_at_median": (1 - sb) * sdo**2,
                             "median_n": med, "sb": sb}
    for p in ["WR", "TE"]:
        v = vc["WR_TE_vertical_vmax_route"][p]
        out["vertical"][p] = {"sd_true": v["sd_between"], "sd_within": v["sd_within"]}
    e = vc["DB_explosive_vmax"]
    out["explosive"]["DB"] = {"sd_true": e["sd_between"], "sd_within": e["sd_within"]}
    return out


def simA(cf: pl.DataFrame, counts: pl.DataFrame, gp: dict, rng: np.random.Generator) -> dict[str, Any]:
    """Transfer: true within-position correlation rho between Combine capacity and the game speed outcome.

    Estimand: rho_A = within-position correlation between true Combine forty top speed and the
    player's true game speed outcome (common across pooled positions), estimated as the slope of the
    game outcome (scaled by its true SD) on the regression-calibrated Combine capacity (scaled by
    tau). Unit: player. Analysis: OLS with position FE, HC1 SE. Also the mean share of Combine
    capacity reached (game level / Combine top speed) per position, and per-position slopes with a
    DerSimonian-Laird random-effects pooled estimate (hierarchical partial pooling across positions).
    """
    cells = {
        "A1_ceiling_all5": ("ceiling", POSITIONS, "n_plays", 100),
        "A1_ceiling_WR_TE_DB": ("ceiling", ["WR", "TE", "DB"], "n_plays", 100),
        "A2_vertical_WR_TE": ("vertical", ["WR", "TE"], "n_vertical", 10),
        "A2_vertical_WR": ("vertical", ["WR"], "n_vertical", 10),
        "A3_explosive_DB": ("explosive", ["DB"], "n_explosive", 5),
    }
    rhos = [0.0, 0.2, 0.3, 0.45, 0.6, 0.75]
    out: dict[str, Any] = {}
    for name, (kind, poss, ncol, nmin) in cells.items():
        d = cf.join(counts.select("nfl_id", ncol), on="nfl_id").filter(
            pl.col("combine_position").is_in(poss) & (pl.col(ncol) >= nmin)
        ).sort("nfl_id")
        posv = d["combine_position"].to_numpy()
        n = d.height
        sdT = np.array([gp[kind][p]["sd_true"] for p in posv])
        if kind == "ceiling":
            noise = np.array([gp[kind][p]["noise_at_median"] * gp[kind][p]["median_n"] for p in posv]) / d[ncol].to_numpy()
        else:
            noise = np.array([gp[kind][p]["sd_within"] ** 2 for p in posv]) / d[ncol].to_numpy()
        rel = sdT**2 / (sdT**2 + noise)
        tau = d["tau"].to_numpy()
        mu = d["mu"].to_numpy()
        # PLACEHOLDER share level (0.85 x Combine mean): the real game level is never combined with the
        # Combine mean here, so the mean share is not pre-revealed; only its precision is simulated.
        levelT = SHARE_PLACEHOLDER * mu
        F = np.column_stack([(posv == p).astype(float) for p in poss])
        xs = (d["xcal"].to_numpy() - mu) / tau
        X = np.column_stack([F, xs])
        res: dict[str, Any] = {
            "n_players": n,
            "n_by_position": {p: int((posv == p).sum()) for p in poss},
            "eligibility": f"{ncol} >= {nmin}",
            "mean_game_outcome_reliability": float(rel.mean()),
            "mean_combine_lambda": float(d["lam"].mean()),
            "effective_n_note": "one row per player; plays only sharpen the player outcome (reliability above)",
            "by_rho": {},
        }
        for rho in rhos:
            for het in ([False, True] if len(poss) >= 3 else [False]):
                C = drawTrue(d, rng, NSIM)
                zc = (C - mu[:, None]) / tau[:, None]
                rp = np.full(n, rho)
                if het:
                    # heterogeneous transfer: per-position rho spread +-0.15 around the mean
                    offs = {p: o for p, o in zip(poss, np.linspace(-0.15, 0.15, len(poss)))}
                    rp = np.clip(np.array([rho + offs[p] for p in posv]), -0.95, 0.95)
                T = rp[:, None] * zc + np.sqrt(1 - rp[:, None] ** 2) * rng.standard_normal((n, NSIM))
                Y = T + np.sqrt(noise / sdT**2)[:, None] * rng.standard_normal((n, NSIM))  # in true-SD units
                est, se = olsSlope(X, Y, X.shape[1] - 1)
                # share of Combine capacity reached (levels in yd/s), mean per position
                Ylev = levelT[:, None] + sdT[:, None] * Y
                share = Ylev / d["cbar"].to_numpy()[:, None]
                shareSe = {p: share[posv == p].std(0, ddof=1) / np.sqrt((posv == p).sum()) for p in poss}
                # per-position slopes, then DL random-effects pooling
                pe, pv = [], []
                for p in poss:
                    m = posv == p
                    Xp = np.column_stack([np.ones(m.sum()), xs[m]])
                    b, s = olsSlope(Xp, Y[m], 1)
                    pe.append(b)
                    pv.append(s**2)
                pe, pv = np.array(pe), np.array(pv)
                if len(poss) >= 3:
                    w = 1 / pv
                    fe = (w * pe).sum(0) / w.sum(0)
                    Q = (w * (pe - fe) ** 2).sum(0)
                    t2 = np.maximum(0, (Q - (len(poss) - 1)) / (w.sum(0) - (w**2).sum(0) / w.sum(0)))
                    ws = 1 / (pv + t2)
                    re = (ws * pe).sum(0) / ws.sum(0)
                    rese = np.sqrt(1 / ws.sum(0))
                    hier = summarise(re, rese, rho)
                    hier["note"] = "DerSimonian-Laird random-effects mean of per-position slopes (k positions)"
                else:
                    hier = None
                # share-of-capacity metric: reliability across players (true vs observed share)
                trueShare = (levelT[:, None] + sdT[:, None] * T) / C
                relShare = np.array([
                    np.mean([np.corrcoef(trueShare[posv == p, i], share[posv == p, i])[0, 1] ** 2 for p in poss])
                    for i in range(0, NSIM, 20)
                ])
                sdTrueShare = np.mean([trueShare[posv == p].std(0, ddof=1) for p in poss], axis=0)
                key = f"rho={rho}" + (" heterogeneous" if het else "")
                s = summarise(est, se, rho)
                s.update(
                    p_lower95_gt_0p3=float((est - Z05 * se > 0.3).mean()),
                    p_upper95_lt_0p3=float((est + Z05 * se < 0.3).mean()),
                    p_lower95_gt_0p5=float((est - Z05 * se > 0.5).mean()),
                    hier_random_effects=hier,
                    share_metric_reliability=float(relShare.mean()),
                    share_true_between_player_sd=float(sdTrueShare.mean()),
                    slope_units_ci95_halfwidth={p: float((Z05 * se).mean() * gp[kind][p]["sd_true"] / tau[posv == p][0]) for p in poss},
                    p_slope_upper95_lt1_by_position={
                        p: float((((est + Z05 * se) * gp[kind][p]["sd_true"] / tau[posv == p][0]) < 1).mean()) for p in poss
                    },
                    per_position_ci95_halfwidth={p: float((Z05 * np.sqrt(pv[i])).mean()) for i, p in enumerate(poss)},
                    share_ci95_halfwidth_by_position={p: float((Z05 * shareSe[p]).mean()) for p in poss},
                    implied_slope_ydps_per_ydps={p: float(rho * gp[kind][p]["sd_true"] / tau[posv == p][0]) for p in poss},
                )
                res["by_rho"][key] = s
        out[name] = res
        r3 = res["by_rho"]["rho=0.3"]
        print(f"A {name}: n={n} rel={rel.mean():.2f} hw(rho)={r3['mean_ci95_halfwidth']:.3f} "
              f"P(lo>0|rho=.3)={r3['p_lower95_gt0']:.2f} P(lo>0|.45)={res['by_rho']['rho=0.45']['p_lower95_gt0']:.2f}")
    return out


# ---------------------------------------------------------------------------------------------
# Design B: rookie-vs-rookie matchups
# ---------------------------------------------------------------------------------------------
def simB(cf: pl.DataFrame, gs: dict[str, Any], rng: np.random.Generator) -> dict[str, Any]:
    """Matchups: per-rep effect of the Combine top-speed gap (WR minus matched DB) on separation.

    Estimand: delta_B = yards of separation per 1 yd/s of true Combine top-speed gap between the
    receiver and the DB matched to him by a fixed alignment rule at ball_snap, within route type.
    Unit: rep (route x matched DB). Population: WR route reps where both players are Combine-tracked
    and the rule matches a DB. Model: y = delta*(C_wr - C_db) + route FE + u_wr + v_db + e, with
    u, v sized from game-only variance components; part of u and v is the speed effect itself.
    Analysis: OLS on the calibrated gap with route FE, two-way cluster-robust SE (WR, DB) minus the
    pair intersection (Cameron-Gelbach-Miller). Secondary: separate WR-speed and DB-speed slopes.
    Comparator (the old shape): WR-only player-level slope of mean separation on WR speed.
    """
    vcB = gs["designB_game_variance_components"]
    pos = cf.select("nfl_id", "combine_position", "xcal", "postvar", "tau", "mu")
    out: dict[str, Any] = {}
    deltas = [0.0, 0.1, 0.2, 0.3, 0.5, 0.75, 1.0]
    for rule in ["R2_any_aligned", "R1_man_assigned_aligned"]:
        t = pl.read_parquet(CACHE / f"pairsB_{rule}.parquet")
        for outcome, vck, availCol, rg in [("sep_at_fwd", "sep_at_fwd_vertical", "sep_avail", "vertical"),
                                           ("pair_dist_at_fwd", "pair_dist_at_fwd_vertical", "pair_dist_avail", "vertical"),
                                           ("sep_at_fwd", "sep_at_fwd_all", "sep_avail", "all")]:
            if rule != "R2_any_aligned" and rg == "all":
                continue
            rgf = (pl.col("route_group") == "vertical") if rg == "vertical" else pl.lit(True)
            d = (
                t.filter(rgf & pl.col(availCol) & (pl.col("combine_position") == "WR"))
                .join(pos.drop("combine_position"), on="nfl_id")
                .join(pos.filter(pl.col("combine_position") == "DB").drop("combine_position")
                      .rename({c: f"db_{c}" for c in ["xcal", "postvar", "tau", "mu"]}).rename({"nfl_id": "db_id"}), on="db_id")
                .sort("game_id", "play_id", "nfl_id")
            )
            N = d.height
            wid = d["nfl_id"].to_numpy()
            did = d["db_id"].to_numpy()
            wu, wi = np.unique(wid, return_inverse=True)
            du, di = np.unique(did, return_inverse=True)
            pu, pi_ = np.unique(np.column_stack([wi, di]), axis=0, return_inverse=True)
            pi_ = pi_.ravel()
            # player-level frames for true-capacity draws
            wpl = d.group_by("nfl_id").agg(pl.col("xcal").first(), pl.col("postvar").first(), pl.col("tau").first(),
                                           pl.col("mu").first()).sort("nfl_id")
            dpl = d.group_by("db_id").agg(pl.col("db_xcal").first().alias("xcal"), pl.col("db_postvar").first().alias("postvar"),
                                          pl.col("db_tau").first().alias("tau"), pl.col("db_mu").first().alias("mu")).sort("db_id")
            tauW, tauD = float(wpl["tau"][0]), float(dpl["tau"][0])
            sdbW, sdbD = vcB[vck]["by_off"]["sd_between"], vcB[vck]["by_db"]["sd_between"]
            sdw = 0.5 * (vcB[vck]["by_off"]["sd_within"] + vcB[vck]["by_db"]["sd_within"])
            rt = d["route_ran"].to_numpy()
            F = np.column_stack([(rt == r).astype(float) for r in np.unique(rt)])
            gap = d["xcal"].to_numpy() - d["db_xcal"].to_numpy()
            gt = partialOut(F, gap)
            xw = partialOut(F, d["xcal"].to_numpy())
            xd = partialOut(F, d["db_xcal"].to_numpy())
            # naive iid variance of the slope for the design effect
            cell: dict[str, Any] = {
                "reps": N, "n_wr": len(wu), "n_db": len(du), "n_pairs": len(pu),
                "median_reps_per_wr": float(np.median(np.bincount(wi))),
                "median_reps_per_db": float(np.median(np.bincount(di))),
                "tau_wr_ydps": tauW, "tau_db_ydps": tauD,
                "sd_between_wr": sdbW, "sd_between_db": sdbD, "sd_within": sdw,
                "max_delta_compatible_wr_side": sdbW / tauW, "max_delta_compatible_db_side": sdbD / tauD,
                "gap_sd_ydps": float(gap.std()),
                "by_delta": {},
            }
            for delta in deltas:
                CW = drawTrue(wpl, rng, NSIM)
                CD = drawTrue(dpl, rng, NSIM)
                vW = max(sdbW**2 - (delta * tauW) ** 2, 0.0)
                vD = max(sdbD**2 - (delta * tauD) ** 2, 0.0)
                uW = np.sqrt(vW) * rng.standard_normal((len(wu), NSIM))
                uD = np.sqrt(vD) * rng.standard_normal((len(du), NSIM))
                Y = delta * (CW[wi] - CD[di]) + uW[wi] + uD[di] + sdw * rng.standard_normal((N, NSIM))
                Yt = partialOut(F, Y)
                b = (gt[:, None] * Yt).sum(0) / (gt**2).sum()
                E = Yt - gt[:, None] * b
                v2 = clusterVar(gt, E, [wi, di, pi_], [1, 1, -1])
                viid = (E**2).sum(0) / (N - F.shape[1] - 1) / (gt**2).sum()
                se = np.sqrt(v2)
                s = summarise(b, se, delta)
                s["design_effect_cluster_vs_iid"] = float((v2 / viid).mean())
                s["effective_reps"] = float(N / (v2 / viid).mean())
                s["implied_player_level_r_wr_side"] = min(delta * tauW / sdbW, 1.0) if sdbW > 0 else None
                s["implied_player_level_r_db_side"] = min(delta * tauD / sdbD, 1.0) if sdbD > 0 else None
                s["compatible_with_game_variance"] = bool(delta * tauW <= sdbW and delta * tauD <= sdbD)
                s["p_upper95_lt_0p5"] = float((b + Z05 * se < 0.5).mean())
                # separate slopes (two regressors), cluster by WR and DB
                Xs = np.column_stack([xw, xd])
                A = np.linalg.solve(Xs.T @ Xs, Xs.T)
                Bs = A @ Yt
                Es = Yt - Xs @ Bs
                for j, nm in [(0, "wr_speed_slope"), (1, "db_speed_slope")]:
                    a = A[j]
                    vv = np.zeros(NSIM)
                    for g, sgn in [(wi, 1), (di, 1), (pi_, -1)]:
                        G = int(g.max()) + 1
                        M = np.zeros((G, N))
                        M[g, np.arange(N)] = 1.0
                        vv += sgn * (G / (G - 1)) * ((M @ (a[:, None] * Es)) ** 2).sum(0)
                    s[nm] = summarise(Bs[j], np.sqrt(np.maximum(vv, 1e-12)), delta if j == 0 else -delta)
                # old-shape comparator: WR player means of these reps on WR calibrated speed
                ym = np.zeros((len(wu), NSIM))
                np.add.at(ym, wi, Yt)
                ym /= np.bincount(wi)[:, None]
                Xp = np.column_stack([np.ones(len(wu)), wpl["xcal"].to_numpy()])
                bp, sp = olsSlope(Xp, ym, 1)
                s["old_shape_wr_player_level"] = summarise(bp, sp, delta)
                cell["by_delta"][f"delta={delta}"] = s
            out[f"{rule}|{outcome}|{rg}|WR"] = cell
            c3 = cell["by_delta"]["delta=0.3"]
            print(f"B {rule} {outcome} {rg}: reps={N} WR={len(wu)} DB={len(du)} hw={c3['mean_ci95_halfwidth']:.3f} yd/(yd/s) "
                  f"DEFF={c3['design_effect_cluster_vs_iid']:.2f} P(lo>0|.3)={c3['p_lower95_gt0']:.2f} "
                  f"P(lo>0|.5)={cell['by_delta']['delta=0.5']['p_lower95_gt0']:.2f} cov0={cell['by_delta']['delta=0.0']['coverage95']:.3f}")
    return out


# ---------------------------------------------------------------------------------------------
# Design C: separation over expected with Combine capacity as known input
# ---------------------------------------------------------------------------------------------
def simC(cf: pl.DataFrame, gs: dict[str, Any], rng: np.random.Generator) -> dict[str, Any]:
    """SOE: WR route reps, separation_at_pass_forward adjusted for route + coverage (+/- cushion).

    Estimand C1: delta_C = yards of adjusted separation per 1 yd/s of true Combine top speed,
    between WRs (unit: player; reps sharpen each WR's mean). Total effect = without cushion;
    direct effect = with cushion (cushion is partly the defence's response to speed).
    Estimand C2: delta_vertical - delta_breaking (within-WR contrast of route types).
    Analysis: OLS of player means (or the vertical-minus-breaking difference) on calibrated speed,
    HC1; C1 also with the standing baseline (pick + undrafted flag, NGS score, forty).
    Anchored on the player-level correlation r_p between true speed and the true adjusted level.
    """
    vcC = gs["designC_game_variance_components"]
    reps = pl.read_parquet(CACHE / "repsC.parquet").filter((pl.col("combine_position") == "WR") & pl.col("sep_avail"))
    nr = reps.group_by("nfl_id").agg(
        pl.len().alias("n"),
        (pl.col("route_group") == "vertical").sum().alias("nv"),
        (pl.col("route_group") == "breaking").sum().alias("nb"),
    )
    d = cf.filter(pl.col("combine_position") == "WR").join(nr, on="nfl_id").filter(pl.col("n") >= 50).sort("nfl_id")
    n = d.height
    tau = float(d["tau"][0])
    xs = d["xcal"].to_numpy()
    base = d.drop_nulls(["forty", "ngs_athleticism_score"])
    out: dict[str, Any] = {"n_wr": n, "n_wr_with_baseline": base.height, "tau_ydps": tau,
                           "median_reps": float(d["n"].median()), "by_spec": {}}
    for spec in ["route_cov", "route_cov_cushion"]:
        v = vcC[spec]
        sdb, sdw = v["all"]["sd_between"], v["all"]["sd_within"]
        rel = sdb**2 / (sdb**2 + sdw**2 / d["n"].to_numpy())
        res: dict[str, Any] = {"sd_between": sdb, "sd_within": sdw, "mean_player_reliability": float(rel.mean()),
                               "C1": {}, "C1_with_baseline": {}, "C2_vertical_minus_breaking": {}}
        for rp in [0.0, 0.15, 0.3, 0.45, 0.6]:
            delta = rp * sdb / tau
            C = drawTrue(d, rng, NSIM)
            a = delta * (C - d["mu"].to_numpy()[:, None]) + np.sqrt(1 - rp**2) * sdb * rng.standard_normal((n, NSIM))
            Y = a + (sdw / np.sqrt(d["n"].to_numpy()))[:, None] * rng.standard_normal((n, NSIM))
            X = np.column_stack([np.ones(n), xs])
            b, se = olsSlope(X, Y, 1)
            s = summarise(b / sdb * tau, se / sdb * tau, rp)  # in r_p units
            s["delta_yd_per_ydps"] = delta
            s["mean_ci95_halfwidth_yd_per_ydps"] = float((Z05 * se).mean())
            res["C1"][f"r_p={rp}"] = s
            m = np.isin(d["nfl_id"].to_numpy(), base["nfl_id"].to_numpy())
            Xb = np.column_stack([
                np.ones(m.sum()), base["pick"].to_numpy(), (~base["drafted"].to_numpy()).astype(float),
                base["ngs_athleticism_score"].to_numpy(), base["forty"].to_numpy(), xs[m],
            ])
            Xb = Xb[:, [0] + [j for j in range(1, Xb.shape[1]) if Xb[:, j].std() > 0]]
            bb, sb_ = olsSlope(Xb, Y[m], Xb.shape[1] - 1)
            res["C1_with_baseline"][f"r_p={rp}"] = summarise(bb / sdb * tau, sb_ / sdb * tau, rp)
        # C2: vertical minus breaking
        vv, vb = v["vertical"], v["breaking"]
        relv = vv["icc_single"] * d["nv"].median() / (1 + (d["nv"].median() - 1) * vv["icc_single"])
        relb = vb["icc_single"] * d["nb"].median() / (1 + (d["nb"].median() - 1) * vb["icc_single"])
        rvb = float(np.clip(v["vert_break_player_means_r"] / np.sqrt(relv * relb), -0.95, 0.95))
        ok = (d["nv"] >= 10).to_numpy() & (d["nb"] >= 10).to_numpy()
        res["C2_n_wr"] = int(ok.sum())
        res["C2_true_corr_vertical_breaking_levels"] = rvb
        for rp in [0.0, 0.15, 0.3, 0.45, 0.6]:
            dv = rp * vv["sd_between"] / tau
            C = drawTrue(d, rng, NSIM)
            z1 = rng.standard_normal((n, NSIM))
            z2 = rvb * z1 + np.sqrt(1 - rvb**2) * rng.standard_normal((n, NSIM))
            av = dv * (C - d["mu"].to_numpy()[:, None]) + np.sqrt(1 - rp**2) * vv["sd_between"] * z1
            ab = vb["sd_between"] * z2
            yv = av + (vv["sd_within"] / np.sqrt(np.maximum(d["nv"].to_numpy(), 1)))[:, None] * rng.standard_normal((n, NSIM))
            yb = ab + (vb["sd_within"] / np.sqrt(np.maximum(d["nb"].to_numpy(), 1)))[:, None] * rng.standard_normal((n, NSIM))
            Dd = (yv - yb)[ok]
            X = np.column_stack([np.ones(ok.sum()), xs[ok]])
            b, se = olsSlope(X, Dd, 1)
            s = summarise(b, se, dv)
            s["note"] = "true and estimates in yards per yd/s; vertical-only effect anchored at r_p, breaking effect 0"
            res["C2_vertical_minus_breaking"][f"r_p_vertical={rp}"] = s
        out["by_spec"][spec] = res
        c = res["C1"]["r_p=0.3"]
        print(f"C {spec}: n={n} rel={rel.mean():.2f} hw(r_p)={c['mean_ci95_halfwidth']:.3f} P(lo>0|.3)={c['p_lower95_gt0']:.2f} "
              f"C2 hw={res['C2_vertical_minus_breaking']['r_p_vertical=0.3']['mean_ci95_halfwidth']:.3f} yd/(yd/s)")
    return out


def main() -> None:
    rng = np.random.default_rng(SEED)
    gs = json.loads((resultsDir() / "reframe-game-structure.json").read_text())
    cf, model = loadCombineSpeed()
    print("combine model:", {p: (m["n_players"], round(m["tau"], 3), round(m["sigma_attempt"], 3), round(m["mean_lambda"], 3)) for p, m in model.items()})
    counts = pl.read_parquet(CACHE / "countsA.parquet")
    a = simA(cf, counts, gameParamsA(gs), rng)
    b = simB(cf, gs, rng)
    c = simC(cf, gs, rng)
    payload = {
        "question": "Phase B reframe: outcome-blind power for transfer (A), matchup (B) and SOE (C) designs.",
        "hard_rule": "no game outcome value read; real Combine features, real game structure, simulated outcomes",
        "method": __doc__,
        "seed": SEED,
        "nsim": NSIM,
        "alpha": {"ci": 0.05, "strict": 0.005},
        "combine_measurement_model": model,
        "inputs": ["results/reframe-game-structure.json", "cache: countsA, pairsB_*, repsC (ids/labels/counts only)",
                   "combine_tracking.csv forty attempts via viability_sg_check.loadCombine"],
        "designA_transfer": a,
        "designB_matchups": b,
        "designC_soe": c,
    }
    path = writeResults("reframe-power-sim", r6(payload))
    print(f"wrote {path.name}")


if __name__ == "__main__":
    main()
