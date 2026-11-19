"""Speed Carry (test #11) outcome-blind power simulation, using the SAME estimator as Stage 2.

HARD RULE: no game speed value is read. Feature side is REAL (each player's real mean forty top speed,
real attempt count, pooled attempt variance). Game side is REAL STRUCTURE ONLY: each player's real
vertical-route count under the pinned rule (speed_carry_stage2.routeCounts, counts only) and real class
and position labels. Outcomes are SIMULATED. Scalars for the outcome noise come from game-only results
already in results/: route-level ICC per position (reframe-game-structure.json, variance components of
vertical-route peak speed) and the odd/even split-half reliability of the player outcome
(reframe-deployment-check.json, T-Vert primary). The simulator uses whichever implies the LOWER player
reliability (conservative) and reports both.

Data-generating process, per replicate:
- True Combine capacity C_i | cbar_i ~ N(mu + lambda_i (cbar_i - mu), lambda_i sigma^2 / k_i) per position
  (regression calibration on the real cbar; reproduces the joint law of C and cbar).
- True game level T_i = rho z(C_i) + sqrt(1 - rho^2) u_i (z within position; rho = within-position
  correlation of TRUE capacities, the estimand).
- Player outcome = sqrt(icc) T_i + sqrt((1 - icc) / n_i) e_i (route-z units), and the within-player route
  variance draw (1 - icc) chi2_{n_i - 1} / (n_i - 1), which feeds the reliability estimate as in Stage 2.
Analysis: speed_carry_stage2.estimateCarry (position + class FE, percentile player bootstrap, both
reliabilities re-estimated per draw) and wordingRow.
"""

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import speed_carry_stage2 as sc  # noqa: E402

from bowl.paths import resultsDir  # noqa: E402
from bowl.results import writeResults  # noqa: E402

RHOS = [0.0, 0.15, 0.3, 0.45, 0.6]
import os  # noqa: E402

NSIM, NBOOT = int(os.environ.get("SC_NSIM", "2000")), int(os.environ.get("SC_NBOOT", "2000"))
NSIM_SENS, NBOOT_SENS = NSIM // 2, NBOOT // 2


def outcomeIcc(d: pl.DataFrame, nCol: str) -> tuple[dict[str, float], dict[str, Any]]:
    """Route-level ICC per position: the lower-reliability of (variance components, split-half matched)."""
    gs = json.loads((resultsDir() / "reframe-game-structure.json").read_text())
    dc = json.loads((resultsDir() / "reframe-deployment-check.json").read_text())
    icc, info = {}, {}
    for p in sc.POSITIONS:
        n = d.filter(pl.col("combine_position") == p)[nCol].to_numpy().astype(float)
        m = float((1 / n).mean())
        iccVc = float(gs["designA_game_variance_components"]["WR_TE_vertical_vmax_route"][p]["icc_single"])
        relVc = iccVc / (iccVc + (1 - iccVc) * m)
        relSh = float(dc["cells"][f"T-Vert/{p}"]["sets"]["primary"]["reliability_outcome_split_half_SB"])
        iccSh = relSh * m / (1 - relSh + relSh * m)
        icc[p] = min(iccVc, iccSh)
        info[p] = {"icc_variance_components": iccVc, "implied_player_reliability_vc": relVc,
                   "split_half_reliability_deployment_check": relSh, "icc_matching_split_half": iccSh,
                   "icc_used": icc[p], "player_reliability_used": icc[p] / (icc[p] + (1 - icc[p]) * m),
                   "mean_inverse_routes": m}
    return icc, info


def simulateCell(d: pl.DataFrame, nCol: str, pooled: dict[str, float], icc: dict[str, float], nsim: int, nboot: int,
                 seed: int, extraCols: list[str] | None = None) -> dict[str, Any]:
    """Wording-row probabilities, half-widths and coverage at each true rho for one population."""
    rng = np.random.default_rng(seed)
    if extraCols:
        d = d.drop_nulls(extraCols)
    pos = d["combine_position"].to_numpy()
    n = d[nCol].to_numpy().astype(float)
    k = d["k"].to_numpy().astype(float)
    x = d["cbar"].to_numpy()
    xErr = sc.featureErrorVar(d, pooled)
    extra = d.select(extraCols).to_numpy().astype(float) if extraCols else None
    F = sc.designMatrix(pos, d["draft_year"].to_numpy(), extra)
    # per-position measurement model (MoM on this population)
    mu, tau, lam = np.empty(len(x)), np.empty(len(x)), np.empty(len(x))
    for p in sc.POSITIONS:
        m = pos == p
        t2 = x[m].var(ddof=1) - (pooled[p] / k[m]).mean()
        mu[m], tau[m] = x[m].mean(), np.sqrt(t2)
        lam[m] = t2 / (t2 + pooled[p] / k[m])
    ic = np.array([icc[p] for p in pos])
    out: dict[str, Any] = {"n": len(x), "by_position": dict(zip(*np.unique(pos, return_counts=True))), "by_rho": {}}
    for rho in RHOS:
        C = (mu + lam * (x - mu))[:, None] + np.sqrt(lam * xErr)[:, None] * rng.standard_normal((len(x), nsim))
        zc = (C - mu[:, None]) / tau[:, None]
        T = rho * zc + np.sqrt(1 - rho**2) * rng.standard_normal((len(x), nsim))
        Y = np.sqrt(ic)[:, None] * T + np.sqrt((1 - ic) / n)[:, None] * rng.standard_normal((len(x), nsim))
        s2 = (1 - ic)[:, None] * rng.chisquare((n - 1)[:, None] * np.ones((1, nsim))) / (n - 1)[:, None]
        e = sc.estimateCarry(x, xErr, Y, s2 / n[:, None], F, rng, nboot)
        row = sc.wordingRow(e)
        hw = (e["r_hi95"] - e["r_lo95"]) / 2
        out["by_rho"][f"rho={rho}"] = {
            "mean_r": float(e["r"].mean()),
            "mean_rho_hat": float(np.median(e["rho"])),
            "r_ci95_halfwidth": float(hw.mean()),
            "r_ci995_halfwidth": float(((e["r_hi995"] - e["r_lo995"]) / 2).mean()),
            "rho_ci95_halfwidth": float(((e["rho_hi95"] - e["rho_lo95"]) / 2).mean()),
            "rho_ci95_coverage": float(((e["rho_lo95"] <= rho) & (rho <= e["rho_hi95"])).mean()),
            "mean_rel_x": float(e["rel_x"].mean()), "mean_rel_y": float(e["rel_y"].mean()),
            "p_r_lower95_gt0": float((e["r_lo95"] > 0).mean()),
            "p_r_lower995_gt0": float((e["r_lo995"] > 0).mean()),
            "p_wording_row": {sc.ROWS[i]: float((row == i).mean()) for i in range(len(sc.ROWS))},
            "p_boot_p_lt_0p05": float((e["p_boot_two_sided"] < 0.05).mean()),
        }
    return out


def simulatePrimaryFinal(u: pl.DataFrame, pooled: dict[str, float], icc: dict[str, float], nsim: int, nboot: int,
                         seed: int) -> dict[str, Any]:
    """Primary estimate plus the sign-flip rule, all sensitivities drawn from the SAME simulated players.

    u is the one-attempt-added population (a superset of every sign-flip sensitivity). One true T per player;
    the all-seasons outcome is shared by primary, drafted-only, one-attempt-added and deployment-adjusted
    (deployment adjustment is approximated as no change: the deployment share was 0.02-0.05). The rookie-season
    outcome draws independent route noise with the rookie route count (overstates flips slightly; conservative)."""
    rng = np.random.default_rng(seed)
    pos = u["combine_position"].to_numpy()
    n, nr = u["n_vert"].to_numpy().astype(float), np.maximum(u["n_vert_rookie"].to_numpy().astype(float), 2)
    k, x, cls = u["k"].to_numpy().astype(float), u["cbar"].to_numpy(), u["draft_year"].to_numpy()
    xErr = sc.featureErrorVar(u, pooled)
    prim = k >= sc.MIN_ATT
    masks = {"one_attempt_added": np.ones(len(x), bool), "drafted_only": prim & u["drafted"].to_numpy(),
             "rookie_season_only": prim & (u["n_vert_rookie"].to_numpy() >= sc.MIN_VERT),
             "deployment_adjusted": prim & (u["n_vert_g2"].to_numpy() >= sc.MIN_VERT)}
    mu, tau, lam = np.empty(len(x)), np.empty(len(x)), np.empty(len(x))
    for p in sc.POSITIONS:
        m = pos == p
        t2 = x[m].var(ddof=1) - (pooled[p] / k[m]).mean()
        mu[m], tau[m], lam[m] = x[m].mean(), np.sqrt(t2), t2 / (t2 + pooled[p] / k[m])
    ic = np.array([icc[p] for p in pos])
    Fp = sc.designMatrix(pos[prim], cls[prim])
    out: dict[str, Any] = {"n_primary": int(prim.sum()), "n_by_mask": {kk: int(v.sum()) for kk, v in masks.items()}, "by_rho": {}}
    for rho in RHOS:
        C = (mu + lam * (x - mu))[:, None] + np.sqrt(lam * xErr)[:, None] * rng.standard_normal((len(x), nsim))
        T = rho * (C - mu[:, None]) / tau[:, None] + np.sqrt(1 - rho**2) * rng.standard_normal((len(x), nsim))

        def draw(nn: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
            Y = np.sqrt(ic)[:, None] * T + np.sqrt((1 - ic) / nn)[:, None] * rng.standard_normal((len(x), nsim))
            s2 = (1 - ic)[:, None] * rng.chisquare((nn - 1)[:, None] * np.ones((1, nsim))) / (nn - 1)[:, None]
            return Y, s2 / nn[:, None]

        Y, YE = draw(n)
        YR, YRE = draw(nr)
        e = sc.estimateCarry(x[prim], xErr[prim], Y[prim], YE[prim], Fp, rng, nboot)
        raw = sc.wordingRow(e)
        rs = {}
        for nm, m in masks.items():
            yy, ee = (YR, YRE) if nm == "rookie_season_only" else (Y, YE)
            rs[nm] = sc._fit(sc.designMatrix(pos[m], cls[m]), x[m], xErr[m], yy[m], ee[m])[0]
        fr = [sc.finalRow(int(raw[i]), float(e["r"][i]), {kk: float(v[i]) for kk, v in rs.items()}) for i in range(nsim)]
        fin = np.array([f[0] for f in fr])
        trig = np.array([bool(f[1]) for f in fr])
        out["by_rho"][f"rho={rho}"] = {
            "r_ci95_halfwidth": float(((e["r_hi95"] - e["r_lo95"]) / 2).mean()),
            "rho_ci95_coverage": float(((e["rho_lo95"] <= rho) & (rho <= e["rho_hi95"])).mean()),
            "p_boot_p_lt_0p05": float((e["p_boot_two_sided"] < 0.05).mean()),
            "p_sign_flip_triggered": float(trig.mean()),
            "p_raw_row": {sc.ROWS[i]: float((raw == i).mean()) for i in range(len(sc.ROWS))},
            "p_final_row": {sc.ROWS[i]: float((fin == i).mean()) for i in range(len(sc.ROWS))},
        }
    return out


def main() -> None:
    ft = sc.featureTable()
    pooled = sc.pooledAttemptVar(ft)
    counts = sc.routeCounts(sc.verticalRoutes(withValues=False))
    prim = sc.population(ft, counts)
    icc, iccInfo = outcomeIcc(prim, "n_vert")
    print("icc used:", {p: round(v, 4) for p, v in icc.items()},
          "player rel:", {p: round(v["player_reliability_used"], 3) for p, v in iccInfo.items()})
    g2 = (sc.verticalRoutes(withValues=False).filter(pl.col("long_enough") & pl.col("vr_ok")).join(sc.losKeys(), on=sc.KEY)
          .group_by("nfl_id").len().rename({"len": "n_vert_g2"}))
    union = sc.population(ft, counts, minAtt=1).join(g2, on="nfl_id", how="left").with_columns(pl.col("n_vert_g2").fill_null(0))
    res = {"primary_with_sign_flip_rule": simulatePrimaryFinal(union, pooled, icc, NSIM, NBOOT, sc.SEED + 100)}
    for p in ["rho=0.0", "rho=0.3", "rho=0.45"]:
        c = res["primary_with_sign_flip_rule"]["by_rho"][p]
        print(p, "flip", round(c["p_sign_flip_triggered"], 3), {k[:3]: round(v, 2) for k, v in c["p_final_row"].items()}, flush=True)
    res["primary"] = simulateCell(prim, "n_vert", pooled, icc, NSIM, NBOOT, sc.SEED)
    for p in ["rho=0.0", "rho=0.3", "rho=0.45"]:
        c = res["primary"]["by_rho"][p]
        print(p, "hw", round(c["r_ci95_halfwidth"], 3), "cov", round(c["rho_ci95_coverage"], 3),
              {k[:3]: round(v, 2) for k, v in c["p_wording_row"].items()}, flush=True)
    ftL = ft.with_columns(pl.col("pick").log().alias("log_pick"), (~pl.col("drafted")).cast(pl.Float64).alias("undrafted"))
    sens = {
        "one_attempt_added": (sc.population(ft, counts, minAtt=1), "n_vert", None),
        "drafted_only": (sc.population(ft, counts, draftedOnly=True), "n_vert", None),
        "rookie_season_only": (sc.population(ft, counts, rookie=True), "n_vert_rookie", None),
        "stopwatch_gap_partial_pick_ngs_forty_ten": (sc.population(ftL, counts), "n_vert",
                                                     ["log_pick", "undrafted", "ngs_athleticism_score", "forty", "ten_yd_split"]),
    }
    sens["deployment_adjusted_G2_routes"] = (prim.join(g2, on="nfl_id").filter(pl.col("n_vert_g2") >= sc.MIN_VERT), "n_vert_g2", None)
    res["sensitivities"] = {}
    for i, (nm, (d, nc, ex)) in enumerate(sens.items()):
        res["sensitivities"][nm] = simulateCell(d, nc, pooled, icc, NSIM_SENS, NBOOT_SENS, sc.SEED + 1 + i, ex)
        c = res["sensitivities"][nm]["by_rho"]["rho=0.3"]
        print(nm, res["sensitivities"][nm]["n"], "hw", round(c["r_ci95_halfwidth"], 3), "P(lo>0)", round(c["p_r_lower95_gt0"], 2), flush=True)
    payload = {
        "question": "Speed Carry (test #11): outcome-blind precision and wording-row probabilities at the pinned n.",
        "hard_rule": "no game speed value read; real Combine features, real route counts, simulated outcomes",
        "method": __doc__,
        "estimator": "speed_carry_stage2.estimateCarry (identical code to the locked Stage 2)",
        "seed": sc.SEED, "nsim": NSIM, "nboot": NBOOT, "nsim_sensitivities": NSIM_SENS, "nboot_sensitivities": NBOOT_SENS,
        "wording": sc.WORDING,
        "outcome_noise_calibration": iccInfo,
        "results": res,
        "not_simulated": "SD-ratio precision; the deployment-adjusted cell uses the unadjusted ICC (residualising on "
                         "deployment may lower outcome reliability slightly, so its half-width is a mild underestimate)",
    }
    print("wrote", writeResults("speed-carry-sim", sc.r6(payload)).name)


if __name__ == "__main__":
    main()
