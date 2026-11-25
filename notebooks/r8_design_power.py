"""Round 8 design power (docs/task-history/2026-11-25-r8-total-and-chain.md). OUTCOME-BLIND DESIGN SIMULATION.

Questions (written in the task doc before any build):
1. Clip alone: power of outcome ~ mean Combine clip top speed + class FE (no forty) for the board WRs, at the real clip
   values, the real Rule E step-0 ID lists and the inventory reliabilities; with and without a 2-test max-T correction and
   under BH at m = 18. Plus the forty disclosure (forty-alone, both-in, commonality), simulated so its reading is fixed in
   advance.
2. Chain: link a = #11 (Combine clip -> Sunday peak, r 0.42, results/speed-carry.json). Candidate link-b designs where Sunday
   speed predicts an outcome; precision, effective n, the depth confound, and the precision of the product a * b.

HARD RULE: no Combine feature is joined to a game outcome, and no game speed is placed beside a game outcome. Raw data is
not read at all here (none is present in the cloud session). Inputs are committed results/ files only:
- same-forty-board.json: real clip, official forty, class, position, in_sunday_sample (Combine-only file).
- rule-e-step0.json: the fixed Rule E ID lists (68 deep, 63 completion; the 63 are a subset of the 68).
- outcome-inventory.json: game-only reliabilities, n, unit counts and SDs.
- speed-carry.json: link a (r, interval, rel_x, rel_y).
- power-change1.json, speed-to-result.json: game-only exposure SDs, outcome marginals, #14's SE and its game-only
  exposure-to-air-yards slope; the m = 14 BH list.
- Tests #15 and #16 unadjusted permutation p (0.950, 0.137) are taken from the task doc
  docs/task-history/2026-11-25-r7-rule-e.md, used ONLY as fixed entries of the BH family for the m = 18 arithmetic.
Every outcome is SIMULATED. Every value marked "assumed" in the output is a placeholder that the analyst must replace with
a game-only measurement (to-do list in the JSON) before a rule is written.

Run: PYTHONPATH=src uv run --no-dev python notebooks/r8_design_power.py
"""

import json
import math
from statistics import NormalDist
from typing import Any

import numpy as np
import polars as pl

from bowl.paths import resultsDir
from bowl.results import writeResults

SEED = 20261125
OUT_NAME = "r8-design-power"
N_SIM_T1 = 20000
N_SIM_CHAIN = 1000
N_BOOT_CHAIN = 399
N_SIM_REP = 400
N_MC = 4000
RHOS_T1 = [0.0, 0.2, 0.3, 0.4]
R12S = [0.0, 0.3]
REL_CLIP = 0.95  # speed-carry.json primary rel_x (mean clip top speed over usable attempts)
P_15_16 = {"#15 deep_per_vertical_oe beyond forty (Rule E)": 0.950, "#16 completion_per_target beyond forty (Rule E)": 0.137}
ND = NormalDist()


def r6(x: Any) -> Any:
    """Round floats recursively for JSON; non-finite -> None."""
    if isinstance(x, (float, np.floating)):
        return None if not np.isfinite(x) else round(float(x), 6)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.bool_, bool)):
        return bool(x)
    if isinstance(x, dict):
        return {str(k): r6(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [r6(v) for v in x]
    if isinstance(x, np.ndarray):
        return [r6(v) for v in x.tolist()]
    return x


def loadResult(name: str) -> dict:
    """Read a committed results/<name>.json file."""
    return json.loads((resultsDir() / f"{name}.json").read_text())


def tQuantile975(dof: float) -> float:
    """Two-sided 95% t critical value (Cornish-Fisher; accurate to ~1e-3 for dof >= 10)."""
    z = ND.inv_cdf(0.975)
    return z + (z**3 + z) / (4 * dof) + (5 * z**5 + 16 * z**3 + 3 * z) / (96 * dof**2)


def bhAdjust(P: np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg adjusted p for every row of P (rows = sims, columns = tests)."""
    m = P.shape[1]
    order = np.argsort(P, axis=1)
    ps = np.take_along_axis(P, order, axis=1)
    adj = ps * m / np.arange(1, m + 1)
    adj = np.minimum.accumulate(adj[:, ::-1], axis=1)[:, ::-1]
    out = np.empty_like(adj)
    np.put_along_axis(out, order, np.minimum(adj, 1.0), axis=1)
    return out


def oneHot(codes: np.ndarray, dropFirst: bool = True) -> np.ndarray:
    """Dummy columns for a categorical array."""
    levels = sorted(set(codes.tolist()))
    use = levels[1:] if dropFirst else levels
    return np.column_stack([(codes == v).astype(float) for v in use]) if use else np.zeros((len(codes), 0))


def residualize(Z: np.ndarray, A: np.ndarray) -> np.ndarray:
    """Residual of every column of A on Z (OLS)."""
    B, *_ = np.linalg.lstsq(Z, A, rcond=None)
    return A - Z @ B


def fwlT(m: np.ndarray, EY: np.ndarray, dof: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Slope, t and residual SS of each column of EY on the (already residualised) regressor m."""
    mm = float(m @ m)
    b = (m @ EY) / mm
    rss = (EY**2).sum(0) - b**2 * mm
    return b, b / np.sqrt(np.maximum(rss, 1e-300) / dof / mm), rss


def stdz(v: np.ndarray) -> np.ndarray:
    """Centre and scale to SD 1."""
    return (v - v.mean()) / v.std()


# ---------------------------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------------------------
def boardPlayers() -> pl.DataFrame:
    """Combine-only board table (real clip, forty, class, position, Sunday flag)."""
    b = loadResult("same-forty-board")
    return pl.DataFrame(b["players"]).select(
        "nfl_id", "position", "class", "mean_clip_top_speed_ydps", "official_forty_s", "in_sunday_sample")


def inventoryRow(outcome: str, idSet: str) -> dict[str, float]:
    """Game-only n, reliability and unit counts for one outcome and player set."""
    o = loadResult("outcome-inventory")["outcomes"][outcome]["by_set"][idSet]
    return {"n": o["n_players"], "rel": o["reliability_SB"], "n_units": o["n_units_in_set"],
            "unit_sd": o["unit_sd"], "unit_mean": o["unit_mean"], "player_sd_of_means": o["player_sd_of_means"],
            "units_median": o["units_per_player_median"], "units_p10_p90": o["units_per_player_p10_p90"]}


def existingFamilyP() -> tuple[list[str], np.ndarray]:
    """Tests #1-#16: the m = 14 list from speed-to-result.json plus #15/#16 from the Rule E task doc."""
    fam = loadResult("speed-to-result")["bh"]["family"]["tests"]
    names = [t["test"] for t in fam] + list(P_15_16)
    p = np.array([t["p"] for t in fam] + list(P_15_16.values()))
    return names, p


# ---------------------------------------------------------------------------------------------
# Task 1: clip alone
# ---------------------------------------------------------------------------------------------
def task1Design(board: pl.DataFrame, ids: list[int]) -> dict[str, np.ndarray]:
    """Real feature side for one ID list: class FE design, clip and forty (sorted by nfl_id)."""
    d = board.filter(pl.col("nfl_id").is_in(ids)).sort("nfl_id")
    cls = d["class"].to_numpy()
    Z = np.column_stack([np.ones(len(d)), oneHot(cls)])
    return {"ids": d["nfl_id"].to_numpy(), "Z": Z, "clip": d["mean_clip_top_speed_ydps"].to_numpy(),
            "forty": d["official_forty_s"].to_numpy(), "cls": cls}


def fitThree(D: dict[str, np.ndarray], Y: np.ndarray) -> dict[str, np.ndarray]:
    """Clip-alone (primary), forty-alone and both-in fits, plus commonality partial R^2 beyond class FE."""
    Z, n = D["Z"], len(D["clip"])
    mc = residualize(Z, D["clip"][:, None])[:, 0]
    mf = residualize(Z, -D["forty"][:, None])[:, 0]  # sign: faster (smaller forty) is positive
    EY = residualize(Z, Y)
    tss = (EY**2).sum(0)
    k = Z.shape[1]
    bc, tc, rssc = fwlT(mc, EY, n - k - 1)
    _bf, tf, rssf = fwlT(mf, EY, n - k - 1)
    Zc, Zf = np.column_stack([Z, D["clip"]]), np.column_stack([Z, -D["forty"]])
    mc2 = residualize(Zf, D["clip"][:, None])[:, 0]
    mf2 = residualize(Zc, -D["forty"][:, None])[:, 0]
    _bc2, tc2, rssb = fwlT(mc2, residualize(Zf, Y), n - k - 2)
    _, tf2, _ = fwlT(mf2, residualize(Zc, Y), n - k - 2)
    r2c, r2f, r2b = 1 - rssc / tss, 1 - rssf / tss, 1 - rssb / tss
    rc = tc / np.sqrt(tc**2 + n - k - 1)
    rf = tf / np.sqrt(tf**2 + n - k - 1)
    return {"t_clip": tc, "r_clip": rc, "b_clip": bc, "t_forty": tf, "r_forty": rf, "t_clip_both": tc2,
            "t_forty_both": tf2, "r2_clip": r2c, "r2_forty": r2f, "r2_both": r2b,
            "unique_clip": r2b - r2f, "unique_forty": r2b - r2c, "common": r2c + r2f - r2b, "dof": n - k - 1}


def simOutcomes(D: dict[str, np.ndarray], rels: list[float], rho: float, r12: float, driver: str, S: int,
                rng: np.random.Generator) -> list[np.ndarray]:
    """Two correlated simulated player outcomes on the 68-player frame.

    y_k = rho * sqrt(rel_x * rel_k) * d + sqrt(1 - rho^2 rel_x rel_k) * w_k, corr(w_1, w_2) = r12, where d is the
    within-class standardised residual of the driver (clip, or minus the forty). rho is the correlation with the
    reliable part of the outcome and the error-free feature.
    """
    Z = D["Z"]
    drv = D["clip"] if driver == "clip" else -D["forty"]
    d = stdz(residualize(Z, drv[:, None])[:, 0])
    n = len(d)
    w1 = rng.standard_normal((n, S))
    w2 = r12 * w1 + math.sqrt(1 - r12**2) * rng.standard_normal((n, S))
    out = []
    for rel, w in zip(rels, (w1, w2)):
        lam = rho * math.sqrt(REL_CLIP * rel)
        out.append(lam * d[:, None] + math.sqrt(1 - lam**2) * w)
    return out


def verdictRows(r: np.ndarray, sig: np.ndarray, dof: int, rel: float) -> dict[str, float]:
    """Pre-written rows for the clip-alone primary: link / small (upper 95% rho < 0.30) / not settled."""
    z = np.arctanh(np.clip(r, -0.999, 0.999))
    hi = np.tanh(z + 1.96 / math.sqrt(dof - 1)) / math.sqrt(REL_CLIP * rel)
    lo = np.tanh(z - 1.96 / math.sqrt(dof - 1)) / math.sqrt(REL_CLIP * rel)
    small = (~sig) & (hi < 0.30)
    return {"R1_link_family_p_lt_05": float(sig.mean()), "R2_any_link_small_upper_rho_lt_030": float(small.mean()),
            "R3_not_settled": float(1 - sig.mean() - small.mean()),
            "mean_ci95_halfwidth_rho_scale": float(np.mean((hi - lo) / 2))}


def task1(board: pl.DataFrame, rng: np.random.Generator) -> dict[str, Any]:
    """Clip-alone power, max-T, BH, verdict rows and the forty disclosure."""
    step0 = loadResult("rule-e-step0")["player_ids"]
    deepIds, compIds = step0["deep_per_vertical_oe"], step0["completion_per_target"]
    D = task1Design(board, deepIds)
    sub = np.isin(D["ids"], compIds)
    Dc = {k: v[sub] for k, v in D.items()}
    Dc["Z"] = np.column_stack([np.ones(sub.sum()), oneHot(Dc["cls"])])
    inv = {"deep_per_vertical_oe": inventoryRow("deep_per_vertical_oe", "board_wr_94"),
           "completion_per_target": inventoryRow("completion_per_target", "board_wr_94"),
           "separation_targets": inventoryRow("separation_targets", "board_wr_94"),
           "deep_per_vertical": inventoryRow("deep_per_vertical", "board_wr_94")}
    famNames, famP = existingFamilyP()
    clipSd = {"deep_68": float(np.std(residualize(D["Z"], D["clip"][:, None]))),
              "completion_63": float(np.std(residualize(Dc["Z"], Dc["clip"][:, None])))}
    rcf = {"deep_68_within_class": float(np.corrcoef(residualize(D["Z"], D["clip"][:, None])[:, 0],
                                                     residualize(D["Z"], D["forty"][:, None])[:, 0])[0, 1])}

    pairs = {"primary_pair_deep_oe_and_completion": ("deep_per_vertical_oe", "completion_per_target"),
             "alt_pair_deep_oe_and_separation_targets": ("deep_per_vertical_oe", "separation_targets"),
             "alt_single_deep_raw": ("deep_per_vertical", "completion_per_target")}
    out: dict[str, Any] = {}
    nullCache: dict[tuple, dict[str, np.ndarray]] = {}
    for pname, (o1, o2) in pairs.items():
        rels = [inv[o1]["rel"], inv[o2]["rel"]]
        block: dict[str, Any] = {"outcomes": [o1, o2], "n": [len(D["ids"]), int(sub.sum())],
                                 "reliability_SB": rels}
        for r12 in R12S:
            key = (pname, r12)
            Y0 = simOutcomes(D, rels, 0.0, r12, "clip", N_SIM_T1, rng)
            f1, f2 = fitThree(D, Y0[0]), fitThree(Dc, Y0[1][sub])
            nullCache[key] = {"abs1": np.sort(np.abs(f1["t_clip"])), "abs2": np.sort(np.abs(f2["t_clip"])),
                              "t1": np.sort(f1["t_clip"]),
                              "max": np.sort(np.maximum(np.abs(f1["t_clip"]), np.abs(f2["t_clip"])))}
        for rho in RHOS_T1:
            rb: dict[str, Any] = {}
            for r12 in R12S:
                nc = nullCache[(pname, r12)]
                c1, c2 = np.quantile(nc["abs1"], 0.95), np.quantile(nc["abs2"], 0.95)
                c1b, c2b = np.quantile(nc["abs1"], 0.975), np.quantile(nc["abs2"], 0.975)
                cmax = np.quantile(nc["max"], 0.95)
                c1one = np.quantile(nc["t1"], 0.95)
                Y = simOutcomes(D, rels, rho, r12, "clip", N_SIM_T1, rng)
                f1, f2 = fitThree(D, Y[0]), fitThree(Dc, Y[1][sub])
                a1, a2 = np.abs(f1["t_clip"]), np.abs(f2["t_clip"])
                p1 = 1 - np.searchsorted(nc["abs1"], a1) / len(nc["abs1"])
                p2 = 1 - np.searchsorted(nc["abs2"], a2) / len(nc["abs2"])
                p1, p2 = np.maximum(p1, 1 / len(nc["abs1"])), np.maximum(p2, 1 / len(nc["abs2"]))
                S = len(p1)
                bh18 = bhAdjust(np.column_stack([np.tile(famP, (S, 1)), p1, p2]))
                bh17a = bhAdjust(np.column_stack([np.tile(famP, (S, 1)), p1]))
                sigMax1, sigMax2 = a1 > cmax, a2 > cmax
                rb[f"r12_{r12}"] = {
                    o1: {"single_a05": float((a1 > c1).mean()), "bonferroni_a025": float((a1 > c1b).mean()),
                         "maxT_2tests": float(sigMax1.mean()), "one_sided_a05_single": float((f1["t_clip"] > c1one).mean()),
                         "bh_m18_both_added": float((bh18[:, -2] < 0.05).mean()),
                         "bh_m17_only_this_added": float((bh17a[:, -1] < 0.05).mean()),
                         "verdict_rows_if_single_primary": verdictRows(f1["r_clip"], a1 > c1, int(f1["dof"]), rels[0]),
                         "verdict_rows_if_maxT_pair": verdictRows(f1["r_clip"], sigMax1, int(f1["dof"]), rels[0]),
                         "mean_r_obs": float(f1["r_clip"].mean())},
                    o2: {"single_a05": float((a2 > c2).mean()), "bonferroni_a025": float((a2 > c2b).mean()),
                         "maxT_2tests": float(sigMax2.mean()),
                         "bh_m18_both_added": float((bh18[:, -1] < 0.05).mean()),
                         "verdict_rows_if_maxT_pair": verdictRows(f2["r_clip"], sigMax2, int(f2["dof"]), rels[1]),
                         "mean_r_obs": float(f2["r_clip"].mean())},
                    "either_maxT": float((sigMax1 | sigMax2).mean()),
                    "critical_abs_t": {"single_1": float(c1), "single_2": float(c2), "maxT": float(cmax)},
                }
            block[f"rho_{rho}"] = rb
        out[pname] = block

    # Disclosure: what forty-alone / both-in / commonality look like when the clip vs the forty drives the outcome.
    disc: dict[str, Any] = {}
    rel = inv["deep_per_vertical_oe"]["rel"]
    for driver in ("clip", "forty"):
        for rho in (0.3, 0.4):
            Y = simOutcomes(D, [rel, rel], rho, 0.0, driver, N_SIM_T1, rng)[0]
            f = fitThree(D, Y)
            nc = nullCache[("primary_pair_deep_oe_and_completion", 0.0)]
            c1 = np.quantile(nc["abs1"], 0.95)
            share = np.where(f["r2_clip"] > 0.02, f["common"] / np.maximum(f["r2_clip"], 1e-9), np.nan)
            disc[f"truth_{driver}_rho_{rho}"] = {
                "P_clip_alone_sig_a05": float((np.abs(f["t_clip"]) > c1).mean()),
                "P_forty_alone_sig_a05_approx": float((np.abs(f["t_forty"]) > c1).mean()),
                "P_clip_sig_in_both_in_model": float((np.abs(f["t_clip_both"]) > tQuantile975(f["dof"] - 1)).mean()),
                "P_forty_sig_in_both_in_model": float((np.abs(f["t_forty_both"]) > tQuantile975(f["dof"] - 1)).mean()),
                "P_true_driver_has_larger_abs_t_in_both_in": float(
                    ((np.abs(f["t_clip_both"]) > np.abs(f["t_forty_both"])) if driver == "clip"
                     else (np.abs(f["t_forty_both"]) > np.abs(f["t_clip_both"]))).mean()),
                "r_clip_alone_mean_q05_q95": [float(f["r_clip"].mean()), *np.quantile(f["r_clip"], [0.05, 0.95])],
                "r_forty_alone_mean_q05_q95": [float(f["r_forty"].mean()), *np.quantile(f["r_forty"], [0.05, 0.95])],
                "commonality_median": {"unique_clip": float(np.median(f["unique_clip"])),
                                       "unique_forty": float(np.median(f["unique_forty"])),
                                       "common": float(np.median(f["common"]))},
                "share_common_of_clip_r2_median_q10_q90_when_r2_clip_gt_002": [
                    float(np.nanmedian(share)), *np.nanquantile(share, [0.1, 0.9])],
                "share_of_sims_with_r2_clip_gt_002": float(np.mean(f["r2_clip"] > 0.02)),
            }
    return {"inputs": {"inventory_board_wr_94": inv, "rel_clip": REL_CLIP, "clip_sd_within_class_ydps": clipSd,
                       "clip_forty_r": rcf, "existing_family_m16": dict(zip(famNames, famP.tolist())),
                       "n_sim": N_SIM_T1,
                       "separation_targets_id_assumption": "the 63 completion IDs (same unit = targets, same >= 3 per "
                                                           "half rule); to be confirmed by the analyst"},
            "power": out, "forty_disclosure_sim": disc}


# ---------------------------------------------------------------------------------------------
# Task 2a: between-player chain (link b at player level), joint simulation on the real #11 feature side
# ---------------------------------------------------------------------------------------------
def weightedSlopes(X: np.ndarray, y: np.ndarray, W: np.ndarray) -> np.ndarray:
    """Last-column coefficient of weighted OLS y ~ X for each row of weights W (B, n); batched normal equations."""
    XtWX = np.einsum("bn,ni,nj->bij", W, X, X)
    XtWy = np.einsum("bn,ni,n->bi", W, X, y)
    XtWX += np.eye(X.shape[1])[None] * 1e-9
    return np.linalg.solve(XtWX, XtWy[..., None])[:, -1, 0]


def chainBetween(board: pl.DataFrame, rng: np.random.Generator) -> dict[str, Any]:
    """Link a (clip -> Sunday mean peak) and link b (Sunday mean peak -> player outcome), same players, one bootstrap."""
    sc = loadResult("speed-carry")["results"]["primary"]
    d = board.filter(pl.col("in_sunday_sample")).sort("nfl_id")
    pos, cls = d["position"].to_numpy(), d["class"].to_numpy()
    F = np.column_stack([np.ones(len(d)), oneHot(pos), oneHot(cls)])
    zc = stdz(residualize(F, d["mean_clip_top_speed_ydps"].to_numpy()[:, None])[:, 0])
    n = len(d)
    relS = sc["rel_y"]
    lamA = sc["rho"] * math.sqrt(sc["rel_x"])  # corr(observed clip, true Sunday capacity)
    outcomes = {"deep_per_vertical_oe": inventoryRow("deep_per_vertical_oe", "carry_79"),
                "separation_targets": inventoryRow("separation_targets", "carry_79")}
    res: dict[str, Any] = {"n_link_a": n, "link_a_inputs": {"r": sc["r"], "rho": sc["rho"], "rel_x": sc["rel_x"],
                                                           "rel_sunday": relS}}
    tcrit = tQuantile975(n - F.shape[1] - 1)
    for oname, inv in outcomes.items():
        ny, rel = inv["n"], inv["rel"]
        ob: dict[str, Any] = {"n_link_b": ny, "rel_y": rel}
        scen = [(rb, 0.0) for rb in (0.0, 0.2, 0.3, 0.4, 0.5)] + [(0.0, 0.2)]
        for rhoB, direct in scen:
            low, wid, cov, bsig, dsig, asig, pts = [], [], [], [], [], [], []
            lamD = direct * math.sqrt(REL_CLIP)
            truth = lamA * rhoB * math.sqrt(rel)  # the mediated (indirect) path only
            vT = rhoB**2 + lamD**2 + 2 * rhoB * lamD * lamA
            for _ in range(N_SIM_CHAIN):
                sT = lamA * zc + math.sqrt(1 - lamA**2) * rng.standard_normal(n)
                sO = math.sqrt(relS) * sT + math.sqrt(1 - relS) * rng.standard_normal(n)
                yT = rhoB * sT + lamD * zc + math.sqrt(max(1 - vT, 1e-6)) * rng.standard_normal(n)
                yO = math.sqrt(rel) * yT + math.sqrt(1 - rel) * rng.standard_normal(n)
                has = np.zeros(n)
                has[rng.choice(n, ny, replace=False)] = 1.0
                sOs, yOs = stdz(sO), (yO - yO.mean()) / yO.std()
                Wb = rng.multinomial(n, np.full(n, 1 / n), size=N_BOOT_CHAIN).astype(float)
                W = np.vstack([np.ones(n), Wb])
                a = weightedSlopes(np.column_stack([F, zc]), sOs, W)
                b = weightedSlopes(np.column_stack([F, sOs]), yOs, W * has[None])
                chain = a * b / relS
                pts.append(chain[0])
                ci = np.quantile(chain[1:], [0.025, 0.975])
                low.append(ci[0] > 0)
                wid.append(ci[1] - ci[0])
                cov.append(ci[0] <= truth <= ci[1])
                bs = b[1:]
                bsig.append(np.quantile(bs, 0.025) > 0 or np.quantile(bs, 0.975) < 0)
                asig.append(np.quantile(a[1:], 0.025) > 0)
                m = has > 0
                Fm = F[m]
                mz = residualize(Fm, zc[m][:, None])[:, 0]
                _, td, _ = fwlT(mz, residualize(Fm, yOs[m][:, None]), int(m.sum()) - F.shape[1] - 1)
                dsig.append(abs(td[0]) > tcrit)
            ob[f"rhoB_{rhoB}_direct_{direct}"] = {
                "true_indirect_corr_scale": truth, "mean_chain_estimate": float(np.mean(pts)),
                "P_chain_boot95_lower_gt0": float(np.mean(low)),
                "mean_chain_ci_width": float(np.mean(wid)), "coverage_of_indirect": float(np.mean(cov)),
                "P_link_b_alone_boot95_excludes0": float(np.mean(bsig)), "P_link_a_lower_gt0": float(np.mean(asig)),
                "P_direct_clip_alone_sig_a05_for_comparison": float(np.mean(dsig))}
        res[oname] = ob
    res["note"] = ("chain = a_hat * b_hat / rel_sunday in SD units (outcome SD per clip SD); b is game-only (no clip "
                   "in its model), so it equals the mediated path only under complete mediation; the direct_0.2 "
                   "scenario shows the bias when the clip also reaches the outcome another way. rel_sunday fixed at "
                   "#11's value here; the real run re-estimates it in every bootstrap draw as #11 does. Players for "
                   "link b are a random subset of the 79 in each sim (the carry_79 outcome ID lists are game-side).")
    return res


# ---------------------------------------------------------------------------------------------
# Task 2b: within-player rep-level link-b designs
# ---------------------------------------------------------------------------------------------
def repStructure(cls: np.ndarray, totalReps: int, medianReps: float, sigmaLog: float, minReps: int,
                 rng: np.random.Generator) -> dict[str, np.ndarray]:
    """Simulated rep frame: players with the real classes, lognormal rep counts, team-seasons and games."""
    nP = len(cls)
    raw = np.exp(np.log(medianReps) + sigmaLog * rng.standard_normal(nP))
    cnt = np.maximum(np.round(raw * totalReps / raw.sum()).astype(int), minReps)
    seasonsFor = {2023: [0, 1, 2], 2024: [1, 2], 2025: [2]}
    player, ts, game = [], [], []
    for i in range(nP):
        seas = seasonsFor[int(cls[i])]
        team = rng.integers(32)
        teams = []
        for _ in seas:
            if rng.random() > 0.8:
                team = rng.integers(32)
            teams.append(team)
        sIdx = rng.integers(len(seas), size=cnt[i])
        tsi = np.array([teams[k] * 3 + seas[k] for k in sIdx])
        wk = rng.integers(17, size=cnt[i])
        player.append(np.full(cnt[i], i))
        ts.append(tsi)
        game.append(tsi * 17 + wk)
    return {"player": np.concatenate(player), "ts": np.concatenate(ts), "game": np.concatenate(game), "n_players": nP}


def groupEffect(codes: np.ndarray, sd: float, rng: np.random.Generator) -> np.ndarray:
    """Random effect per level, broadcast to rows."""
    u, inv = np.unique(codes, return_inverse=True)
    return sd * rng.standard_normal(len(u))[inv]


def demean(codes: np.ndarray, A: np.ndarray) -> np.ndarray:
    """Within-group demeaning (player fixed effects) of each column of A."""
    _u, inv = np.unique(codes, return_inverse=True)
    cnt = np.bincount(inv).astype(float)
    out = np.empty_like(A)
    for j in range(A.shape[1]):
        out[:, j] = A[:, j] - (np.bincount(inv, A[:, j]) / cnt)[inv]
    return out


def withinSlope(player: np.ndarray, clus: np.ndarray, x: np.ndarray, y: np.ndarray,
                controls: np.ndarray | None) -> dict[str, float]:
    """Player-FE slope of y on x (FWL on optional controls), CR1 SE by cluster, iid SE for the design effect."""
    cols = [x, y] + ([] if controls is None else list(controls.T))
    M = demean(player, np.column_stack(cols))
    xt, yt = M[:, 0], M[:, 1]
    if controls is not None:
        C = M[:, 2:]
        B, *_ = np.linalg.lstsq(C, np.column_stack([xt, yt]), rcond=None)
        xt, yt = xt - C @ B[:, 0], yt - C @ B[:, 1]
    sxx = float(xt @ xt)
    b = float(xt @ yt) / sxx
    e = yt - b * xt
    N = len(x)
    nP = len(np.unique(player))
    K = nP + 1 + (0 if controls is None else controls.shape[1])
    seIid = math.sqrt(float(e @ e) / (N - K) / sxx)
    u, inv = np.unique(clus, return_inverse=True)
    G = len(u)
    s = np.bincount(inv, xt * e)
    se = math.sqrt(float(s @ s) * G / (G - 1) * (N - 1) / (N - K)) / sxx
    return {"b": b, "se": se, "se_iid": seIid, "G": G, "N": N}


def betweenSlope(player: np.ndarray, x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """Player-mean slope (the level-consistency check for a Mundlak decomposition)."""
    _u, inv = np.unique(player, return_inverse=True)
    c = np.bincount(inv).astype(float)
    mx, my = np.bincount(inv, x) / c, np.bincount(inv, y) / c
    mx, my = mx - mx.mean(), my - my.mean()
    b = float(mx @ my) / float(mx @ mx)
    e = my - b * mx
    return b, math.sqrt(float(e @ e) / (len(mx) - 2) / float(mx @ mx))


def simRepDesign(design: str, cls: np.ndarray, p: dict[str, Any], rng: np.random.Generator) -> dict[str, Any]:
    """Power, precision, design effect and confounding bias for one within-player link-b design."""
    out: dict[str, Any] = {}
    ctl, unobs, same, within = ("confounder_observed_and_controlled", "confounder_unobserved",
                                "same_effect_within_and_between", "within_only")
    combos = [(sxw, beta, ctl, same) for sxw in p["sd_x_within_grid"] for beta in p["beta_grid"]]
    combos += [(0.7, beta, unobs, same) for beta in p["beta_grid"]]
    combos += [(0.7, beta, ctl, within) for beta in p["beta_grid"] if beta != 0]
    for sxw, beta, conf, level in combos:
        rows = []
        for _ in range(N_SIM_REP):
            st = repStructure(cls, p["n_reps"], p["median_reps"], p["sigma_log"], p["min_reps"], rng)
            pl_, ts, gm = st["player"], st["ts"], st["game"]
            N = len(pl_)
            mu = p["sd_x_between_true"] * rng.standard_normal(st["n_players"])[pl_]
            U = rng.standard_normal(N)
            sx_ts, sx_g = p["sd_x_ts"], p["sd_x_game"]
            resid = math.sqrt(max(sxw**2 - sx_ts**2 - sx_g**2 - (p["corr_u_x"] * sxw) ** 2, 1e-6))
            xw = (groupEffect(ts, sx_ts, rng) + groupEffect(gm, sx_g, rng) + p["corr_u_x"] * sxw * U
                  + resid * rng.standard_normal(N))
            x = mu + xw
            drive = x - mu.mean() if level == "same_effect_within_and_between" else xw
            base = (beta * drive + groupEffect(pl_, p["sd_y_player"], rng) + groupEffect(ts, p["sd_y_ts"], rng)
                    + groupEffect(gm, p["sd_y_game"], rng) + p["gamma_u_y"] * U)
            if design == "B3_deep_target_per_vertical":
                pr = np.clip(p["base_rate"] + base, 0.002, 0.6)
                y = (rng.random(N) < pr).astype(float)
            else:
                y = base + p["sd_y_resid"] * rng.standard_normal(N)
            ctrl = U[:, None] if conf == "confounder_observed_and_controlled" else None
            w = withinSlope(pl_, ts, x, y, ctrl)
            bb, sbb = betweenSlope(pl_, x, y)
            w["bb"], w["sbb"] = bb, sbb
            rows.append(w)
        b = np.array([r["b"] for r in rows])
        se = np.array([r["se"] for r in rows])
        seI = np.array([r["se_iid"] for r in rows])
        G = np.mean([r["G"] for r in rows])
        tc = tQuantile975(G - 1)
        bb = np.array([r["bb"] for r in rows])
        sbb = np.array([r["sbb"] for r in rows])
        zdiff = (bb - b) / np.sqrt(sbb**2 + se**2)
        N = np.mean([r["N"] for r in rows])
        deff = float(np.mean(se**2) / np.mean(seI**2))
        out[f"sdxw_{sxw}|beta_{beta}|{conf}|{level}"] = {
            "mean_b": float(b.mean()), "bias": float(b.mean() - beta), "mean_se_cr1": float(se.mean()),
            "mde80": float((tc + 0.8416) * se.mean()), "power_two_sided_a05": float((np.abs(b / se) > tc).mean()),
            "P_lower95_gt0": float((b - tc * se > 0).mean()), "n_reps": float(N), "clusters_team_season": float(G),
            "design_effect": deff, "effective_n_reps": float(N / deff),
            "between_player_slope_mean_se": [float(bb.mean()), float(sbb.mean())],
            "P_level_check_flags_difference": float((np.abs(zdiff) > 1.96).mean())}
    return out


def chainMc(bHat: float, seB: float, a: dict[str, float], rng: np.random.Generator, nDraw: int = N_MC) -> np.ndarray:
    """Monte Carlo draws of the rep-level chain: a* (per clip SD, true Sunday SD) x c x SD_true_between x b_w."""
    za = rng.normal(math.atanh(a["r"]), a["se_z"], nDraw)
    aStar = np.tanh(za) / math.sqrt(a["rel_s"])
    c = np.clip(rng.normal(a["c"], a["c_se"], nDraw), 0, 1)
    sd = a["sd_between_true"] * np.sqrt(rng.chisquare(a["n"] - 1, nDraw) / (a["n"] - 1))
    b = rng.normal(bHat, seB, nDraw)
    return aStar * c * sd * b


def chainRep(reps: dict[str, dict[str, Any]], rng: np.random.Generator) -> dict[str, Any]:
    """Precision of the rep-level chain at the default design, in outcome units per clip SD."""
    sc = loadResult("speed-carry")["results"]["primary"]
    a = {"r": sc["r"], "se_z": (math.atanh(sc["r_hi95"]) - math.atanh(sc["r_lo95"])) / (2 * 1.96), "rel_s": sc["rel_y"],
         "c": 0.9, "c_se": 0.05, "sd_between_true": 0.52, "n": 79}
    out: dict[str, Any] = {"inputs": {**a, "assumed": [("c (disattenuated corr of player-mean #11 route peak with "
                                                        "player-mean early-window peak)"), "sd_between_true (yd/s)"]}}
    for design, block in reps.items():
        db: dict[str, Any] = {}
        for key, v in block.items():
            if "|confounder_observed_and_controlled|same_effect" not in key or "sdxw_0.7" not in key:
                continue
            beta = float(key.split("|")[1].split("_")[1])
            lows, pvals = [], []
            for bHat in rng.normal(beta, v["mean_se_cr1"], 300):
                ch = chainMc(bHat, v["mean_se_cr1"], a, rng, 2000)
                lows.append(np.quantile(ch, 0.025) > 0)
                pvals.append(min(1.0, 2 * min((ch <= 0).mean(), (ch >= 0).mean()) + 1 / 2000))
            ch0 = chainMc(beta, v["mean_se_cr1"], a, rng)
            pv = np.array(pvals)
            db[f"beta_{beta}"] = {"chain_point_per_clip_sd": float(np.median(ch0)),
                                  "chain_expected_95": [float(x) for x in np.quantile(ch0, [0.025, 0.975])],
                                  "P_chain_lower95_gt0": float(np.mean(lows)),
                                  "P_chain_p_lt_bh_rank2_m19_0.00526": float(np.mean(pv < 0.05 * 2 / 19))}
        out[design] = db
    return out


def b1AirYards(rng: np.random.Generator) -> dict[str, Any]:
    """B1: #14's reps (completion on targeted verticals) with and without an air-yards control."""
    pc = loadResult("power-change1")["test3_speed_to_result"]["all_targeted_verticals_D4"]
    ex = pc["exposure"]["peak_prethrow"]
    comp = pc["outcome_marginals"]["completion"]
    air = pc["outcome_marginals"]["air_yards"]
    s14 = loadResult("speed-to-result")
    slopeAir = s14["secondary_air_yards"]["b"]
    sdAirWithin = math.sqrt(air["sd"] ** 2 - air["tau2_player"] - air["tau2_team_season"])
    otherAir = math.sqrt(max(sdAirWithin**2 - (slopeAir * ex["sd_within_player"]) ** 2, 1.0))
    nP, N = s14["n_players"], s14["n_reps"]
    out: dict[str, Any] = {"inputs": {"n_reps": N, "n_players": nP, "sd_x_within": ex["sd_within_player"],
                                      "air_on_x_within_slope_game_only_14": slopeAir, "sd_air_within": sdAirWithin,
                                      "implied_corr_x_air_within": slopeAir * ex["sd_within_player"] / sdAirWithin,
                                      "se_14_as_run": s14["primary_completion"]["se"]}}
    for delta in (-0.004, -0.008, -0.012):
        for beta in (0.0, 0.03):
            r_no, r_air = [], []
            for _ in range(N_SIM_REP):
                cnt = np.maximum(np.round(np.exp(1.0 * rng.standard_normal(nP)) * N / np.exp(0.5) / nP), 2).astype(int)
                pl_ = np.repeat(np.arange(nP), cnt)
                ts = np.repeat(rng.integers(72, size=nP), cnt)
                n = len(pl_)
                xw = ex["sd_within_player"] * rng.standard_normal(n)
                A = slopeAir * xw + otherAir * rng.standard_normal(n)
                pr = np.clip(comp["mean"] + beta * xw + delta * A + groupEffect(pl_, math.sqrt(comp["tau2_player"]), rng)
                             + groupEffect(ts, math.sqrt(comp["tau2_team_season"]), rng), 0.01, 0.99)
                y = (rng.random(n) < pr).astype(float)
                r_no.append(withinSlope(pl_, ts, xw, y, None))
                r_air.append(withinSlope(pl_, ts, xw, y, A[:, None]))
            blk = {}
            for nm, rr in (("as_14_no_air_control", r_no), ("with_air_yards_control", r_air)):
                b = np.array([r["b"] for r in rr])
                se = np.array([r["se"] for r in rr])
                tc = tQuantile975(np.mean([r["G"] for r in rr]) - 1)
                blk[nm] = {"mean_b": float(b.mean()), "bias": float(b.mean() - beta), "mean_se": float(se.mean()),
                           "mde80": float((tc + 0.8416) * se.mean())}
            out[f"delta_{delta}|beta_{beta}"] = blk
    out["note"] = ("delta = assumed completion change per air yard (game-only; to be measured from the CPOE model). Air "
                   "yards is downstream of rep speed at a fixed throw time, so the air-yards-adjusted slope is a "
                   "'same depth' contrast, not the total effect of speed; and the reps and #14's estimates are already seen.")
    return out


def task2(board: pl.DataFrame, rng: np.random.Generator) -> dict[str, Any]:
    """Link-b designs and chain precision."""
    carry = board.filter(pl.col("in_sunday_sample")).sort("nfl_id")
    cls = carry["class"].to_numpy()
    vert = inventoryRow("deep_per_vertical", "carry_79")
    sep = inventoryRow("separation_all_routes_extra", "carry_79")
    sigmaLog = math.log(vert["units_p10_p90"][1] / vert["units_median"]) / 1.2816
    retention = 0.5  # assumed share of vertical routes on dropbacks with t_forward >= the fixed window W
    common = {"n_reps": int(vert["n_units"] * retention), "median_reps": vert["units_median"] * retention,
              "sigma_log": sigmaLog, "min_reps": 5, "sd_x_within_grid": [0.5, 0.7, 0.9], "sd_x_between_true": 0.52,
              "sd_x_ts": 0.15, "sd_x_game": 0.15, "corr_u_x": 0.3}
    pB2 = {**common, "beta_grid": [0.0, 0.1, 0.2, 0.3], "sd_y_player": 0.35, "sd_y_ts": 0.3, "sd_y_game": 0.3,
           "gamma_u_y": 0.4, "sd_y_resid": 2.0}
    pB3 = {**common, "beta_grid": [0.0, 0.005, 0.01, 0.02], "base_rate": vert["unit_mean"], "sd_y_player": 0.027,
           "sd_y_ts": 0.015, "sd_y_game": 0.01, "gamma_u_y": 0.03}
    reps = {"B2_separation_at_throw_all_verticals": simRepDesign("B2", cls, pB2, rng),
            "B3_deep_target_per_vertical": simRepDesign("B3_deep_target_per_vertical", cls, pB3, rng)}
    return {"inputs": {"vertical_routes_carry_79": vert, "separation_all_routes_carry_79": sep,
                       "params_B2": pB2, "params_B3": pB3, "retention_assumed": retention,
                       "assumed_keys": ["retention", "sd_x_within_grid", "sd_x_between_true", "sd_x_ts", "sd_x_game",
                                        "corr_u_x", "gamma_u_y", "sd_y_ts", "sd_y_game", "sd_y_resid (B2)"],
                       "game_only_keys": ["n_reps (x retention)", "median_reps", "sigma_log", "sd_y_player",
                                          "base_rate (B3)"]},
            "B1_completion_given_air_yards_on_14_reps": b1AirYards(rng),
            "rep_level": reps, "chain_rep_level": chainRep(reps, rng), "B4_between_player_chain": chainBetween(board, rng)}


def designCatalog() -> dict[str, Any]:
    """Estimand, unit, effective n, re-used tests and game-only to-do per design (text; numbers live in the sim keys)."""
    reuseT1 = ["#15 and #16 (Rule E): identical players, outcomes, clip, forty and class FE. By the omitted-variable "
               "identity, the clip-alone OLS slope equals the both-in clip slope plus the both-in forty slope times the "
               "class-FE slope of forty on clip, so it is computable from rule-e-outcomes.json without a new join",
               "outcome-inventory (R7): outcome definitions, ID minimums, reliabilities",
               "same-forty-board (R6): clip and forty values", "#11 Speed Carry: vertical-route definition"]
    return {
        "T1_clip_alone_deep_oe_single": {
            "estimand": "partial correlation (class FE) of mean Combine clip top speed with deep targets per vertical "
                        "route run over expected; unit player; population the 68 board WRs of rule-e-step0",
            "effective_n": "68 players (the predictor varies only between players; the 11,730 routes are already in "
                           "the player mean, reliability 0.70)",
            "power_keys": "task1_clip_alone.power.primary_pair_deep_oe_and_completion.rho_*.r12_0.0.deep_per_vertical_oe",
            "reuses": reuseT1},
        "T1_clip_alone_pair_maxT": {
            "estimand": "as above plus completion per target (63 players); 2-test max-T",
            "effective_n": "68 and 63 players", "power_keys": "...maxT_2tests, either_maxT", "reuses": reuseT1},
        "T1_clip_alone_separation_targets": {
            "estimand": "partial correlation (class FE) of clip with separation at the throw on targets; unit player; 63",
            "effective_n": "63 players", "power_keys": "task1_clip_alone.power.alt_pair_deep_oe_and_separation_targets",
            "reuses": ["qeA Item A Option 1 (clip vs separation on late deep throws, r 0.05)",
                       "#13 separation on late-throw verticals (subset of these targets)",
                       "phase-c-outcome-reliability (separation per route)", "outcome-inventory", "same-forty-board"]},
        "T1_disclosure": {
            "rows": ["clip alone (primary, the only verdict)", "forty alone (interval only, no p, no verdict, not in "
                     "the family)", "both in (= #15/#16, cited, not re-run as a test)",
                     "commonality R2 pieces with player-bootstrap intervals (descriptive only)"],
            "sim_keys": "task1_clip_alone.forty_disclosure_sim"},
        "B1_completion_given_air_yards": {
            "estimand": "within-player change in completion per yd/s of pre-throw peak at fixed air yards and throw "
                        "time; unit targeted vertical rep; 1,154 reps, 75 players, 72 team-seasons",
            "effective_n": "about 1,154 reps / deff; SE 1.35x #14's because air yards and the exposure correlate "
                           "about 0.68 within player",
            "sim_keys": "task2_chain.B1_completion_given_air_yards_on_14_reps",
            "reuses": ["#14 (identical reps, exposure, outcome; its air-yards secondary is already seen)",
                       "power-change1 D4"]},
        "B2_separation_all_verticals_within": {
            "estimand": "within-player change in separation at pass_forward per yd/s of his peak speed in a fixed "
                        "early window [snap, snap + W], on every vertical route (targeted or not) of a dropback with "
                        "t_forward >= W; controls route, alignment, man/zone, cushion, down, distance, t_forward; "
                        "player FE; CR1 by team-season; Mundlak player-mean term as the level check",
            "effective_n": "about 5,500 reps (assumed 50% of 10,917 verticals), deff about 1.0 under the simulated "
                           "clustering; 79 players and about 77 team-season clusters; the chain is bounded by link a's "
                           "79 players",
            "sim_keys": "task2_chain.rep_level.B2_separation_at_throw_all_verticals; task2_chain.chain_rep_level",
            "reuses": ["#11 (vertical routes, peak definition, link a)", "outcome-inventory separation_all_routes_extra",
                       "qeA and #13 (separation at pass_forward on targeted late verticals, a subset)",
                       "#14 (targeted verticals, a subset; same exposure family)", "power-change1 (exposure SDs)",
                       "phase-c-outcome-reliability", "film_queue / film_meter (cushion, man/zone chips)"]},
        "B3_deep_target_within": {
            "estimand": "within-player change in P(targeted with air yards >= 20) per yd/s of early-window peak on a "
                        "vertical route of a dropback with t_forward >= W; same controls plus play action and dropback",
            "effective_n": "as B2", "sim_keys": "task2_chain.rep_level.B3_deep_target_per_vertical",
            "reuses": ["#11", "outcome-inventory deep_per_vertical", "#15 (same outcome, player level, with the clip)",
                       "#14 (targeted subset)", "power-change1"]},
        "B4_between_player_chain": {
            "estimand": "a = partial slope (position + class FE) of player-mean Sunday peak on clip (#11); b = partial "
                        "slope of the player outcome on player-mean Sunday peak (no clip); chain a*b/rel_sunday; one "
                        "player bootstrap for both",
            "effective_n": "79 players for a, 70-76 for b", "sim_keys": "task2_chain.B4_between_player_chain",
            "reuses": ["#11 (link a and the Sunday mediator values)", "outcome-inventory carry_79",
                       "#15/#16 outcomes", "qeA and #13 if separation"]},
        "game_only_todo_for_analyst": [
            "T1: player-level correlation of deep_per_vertical_oe with completion_per_target and with "
            "separation_targets on the board IDs (game-only; sets r12 for max-T)",
            "T1: confirm the separation_targets ID list equals the 63 completion IDs",
            "B2/B3: fix W (2.0 or 2.5 s) and count vertical routes with t_forward >= W per player (replaces the "
            "assumed 50% retention)",
            "B2/B3: exposure-only table: within- and between-player SD of the early-window peak, its game and "
            "team-season ICC, and its correlation with route, alignment, man/zone, cushion, t_forward, play action",
            "B2: outcome-only table: share of vertical routes with separation_at_pass_forward non-null (targeted vs "
            "not), player / team-season / game variance components and residual SD after controls",
            "B3: outcome-only: deep-target base rate on the retained reps; play-action and dropback fields available",
            "chain: exposure-only calibration c = disattenuated correlation of player-mean #11 route peak with "
            "player-mean early-window peak, and the true between-player SD of the early-window peak",
            "B4: the carry_79 ID lists that meet each outcome's minimum",
            "re-run notebooks/r8_design_power.py with the measured values in place of every 'assumed' key before "
            "a rule is written"],
    }


def main() -> None:
    """Run both design simulations and write results/r8-design-power.json."""
    rng = np.random.default_rng(SEED)
    board = boardPlayers()
    t1 = task1(board, rng)
    t2 = task2(board, rng)
    data = {"label": "outcome-blind design simulation; no Combine feature joined to a game outcome; no raw data read",
            "question": "R8: power of clip-alone tests and precision of link-b / chain designs at the real sample",
            "seed": SEED, "method": __doc__, "task1_clip_alone": t1, "task2_chain": t2,
            "design_catalog": designCatalog()}
    path = writeResults(OUT_NAME, r6(data))
    p = t1["power"]["primary_pair_deep_oe_and_completion"]["rho_0.3"]["r12_0.0"]
    print(f"T1 rho 0.3: deep single {p['deep_per_vertical_oe']['single_a05']:.2f}, maxT "
          f"{p['deep_per_vertical_oe']['maxT_2tests']:.2f}, BH m18 {p['deep_per_vertical_oe']['bh_m18_both_added']:.2f}")
    b2 = t2["rep_level"]["B2_separation_at_throw_all_verticals"][
        "sdxw_0.7|beta_0.0|confounder_observed_and_controlled|same_effect_within_and_between"]
    print(f"B2 MDE80 {b2['mde80']:.3f} yd per yd/s, deff {b2['design_effect']:.2f}, N {b2['n_reps']:.0f}")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
