"""Reactive Discount viability check (WR + DB): does forty top speed carry to speed after the throw?

Outcome-blind. HARD RULE: no Combine feature is correlated or regressed against any game measure.
The Combine side and the game side are computed separately; they meet only as id sets, and only
the counts of those intersections are kept. The game-side correlations below are game vs game (Phase A vs Phase B).

Run: uv run python notebooks/reactive_discount_check.py   (writes results/reactive-discount-check.json)

Combine side (reused from viability_sg_check.py): forty top speed as used (mean of the first two
usable attempts), single-attempt residual ICC net of forty, ten_yd_split, NGS, pick (+ undrafted
flag, position and draft-year fixed effects). Reliability of the mean of two attempts = Spearman-Brown
step-up, 2r/(1+r), the 2026-11-13 gate rule (gate_recheck.py). Cross-check against
results/viability-combine.json (core covariates forty, ten_yd_split, NGS).

Game side (REG, not nullified by penalty, pass plays = a pass_forward event exists on the play):
- Rows: WR combine-position players with a route_ran; DB combine-position players on defence
  (team != possession_team) who are not rushing (blitzing != TRUE).
- speed = centred 5-frame mean of s over the whole play track (window shrinks at the ends).
- Phase A (before the ball): frames snap <= t < pass_forward. Phase B (after the ball): pass_forward
  <= t <= end, end = first tackle / out_of_bounds / pass_outcome_incomplete / touchdown after
  pass_forward, else the last frame. A phase counts for a play only with >= 5 frames.
- WR after-catch variant (Y): own receptions only (target and a pass_outcome_caught /
  pass_outcome_touchdown event after pass_forward), frames catch <= t <= end, >= 5 frames.
- Per-play value = max of the smoothed speed in the phase.
- Per-player summary, fixed before looking: (p90) 90th percentile of the per-play maxima (linear
  interpolation); (top10) mean of the 10 largest. Halves are odd / even weeks; the half version of
  p90 is the half's own 90th percentile, of top10 the mean of the half's 5 largest (half the plays,
  half the top). Minimum plays per phase: 50 (primary) and 30 (secondary), with at least half of
  that in each half. Y: at least 15 catches, 7 per half.
- Pooled WR+DB values are z-scored within position (centre and SD from the halves pooled), so every
  pooled number is within-position.
- Reliability: odd/even split-half Pearson, Spearman-Brown, 2,000 player bootstrap (vg.reliability).
- A-B: Pearson r across players of the full-sample summaries (raw), and r / sqrt(relA x relB)
  (corrected), 2,000 player bootstrap that recomputes everything. Reactive residual: B regressed on
  A within position (full-sample slope, refit per bootstrap draw); half residuals = B_half minus
  slope x A_half, centred within position; split-half reliability of those.

Power (no outcomes): the planned tests are (D) r(C,A) - r(C,B) as a dependent-correlation difference
and (P) a partial r of C on the reactive residual. k = 6 baseline covariates, two-sided alpha 0.05,
80% power, n = overlap of the Combine ids as used with the game ids qualifying on A and B.
(D) is analytic (delta method, Steiger covariances of the correlations): the observed
correlations are rho x sqrt(rel x rel); the difference is disattenuated (r_CA/sqrt(relC relA) -
r_CB/sqrt(relC relB)) so the estimand is the TRUE difference rho_CA - rho_CB; SE evaluated at the
alternative with variance (1-r^2)^2/(n-k-1). rho_CA is the TRUE C-A correlation (0.2, 0.3, 0.4);
rho_AB is the true A-B correlation from this file. (P): observed MDE r = tanh(z/sqrt(n-k-3)),
true r needed = MDE / sqrt(relC x relResidual).
Verdict (strategy notes section 10, adapted): Combine reliability >= 0.6; each game measure >= 0.3;
overlap n >= 45; true r or true difference needed <= 0.50; separately difference needed <= 0.25.
"""

import json
import math
import sys
from pathlib import Path
from statistics import NormalDist
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import viability_combine as vc
import viability_game as vg
import viability_sg_check as sg

from bowl.paths import rawDataDir, resultsDir
from bowl.results import writeResults

SEED = 20261111
N_BOOT = 2000
RAW = rawDataDir()
GROUPS: dict[str, list[str]] = {"WR": ["WR"], "DB": ["DB"], "WR+DB": ["WR", "DB"]}
POPS = ["drafted", "all"]
MIN_PLAYS = {"primary_50": 50, "secondary_30": 30}
MIN_CATCHES = 15
MIN_FRAMES = 5
END_EVENTS = ["tackle", "out_of_bounds", "pass_outcome_incomplete", "touchdown"]
CATCH_EVENTS = ["pass_outcome_caught", "pass_outcome_touchdown"]
DEFS = ["p90", "top10"]
K_COV = 6
ALPHA = 0.05
POWER = 0.80
RHO_CA = [0.2, 0.3, 0.4]
RHO_CA_PRIMARY = 0.3
COMBINE_BAR, GAME_BAR, MIN_OVERLAP = 0.6, 0.3, 45
NEED_BAR, NEED_BAR_DIFF = 0.50, 0.25
Z_TOTAL = NormalDist().inv_cdf(1 - ALPHA / 2) + NormalDist().inv_cdf(POWER)
Z_TOTAL_005 = NormalDist().inv_cdf(1 - 0.005 / 2) + NormalDist().inv_cdf(POWER)


def sb2(r: float | None) -> float | None:
    """Spearman-Brown step-up to the mean of two attempts."""
    return None if r is None else 2 * r / (1 + r)


# ---------------------------------------------------------------------------------------------
# Game side: per-play phase maxima
# ---------------------------------------------------------------------------------------------
def eligibleRows(pop: pl.DataFrame) -> pl.DataFrame:
    """REG, non-nullified WR / DB rows that can be in a phase table, with week parity."""
    games = vg.loadGames()
    cols = [
        "game_id",
        "play_id",
        "nfl_id",
        "team_abbr",
        "possession_team",
        "route_ran",
        "blitzing",
        "target",
        "play_nullified_by_penalty",
    ]
    pp = (
        vg.scan("player_play.csv")
        .filter(pl.col("play_nullified_by_penalty") != "Y")
        .select(cols)
        .join(games.lazy(), on="game_id")
        .collect()
        .join(pop.select("nfl_id", "combine_position"), on="nfl_id")
    )
    wr = (pl.col("combine_position") == "WR") & pl.col("route_ran").is_not_null()
    db = (
        (pl.col("combine_position") == "DB")
        & (pl.col("team_abbr") != pl.col("possession_team"))
        & (pl.col("blitzing").fill_null(False).not_())
    )
    return (
        pp.filter(wr | db)
        .with_columns((pl.col("week") % 2 == 1).alias("odd"))
        .select("game_id", "play_id", "nfl_id", "combine_position", "odd", "target")
        .sort("game_id", "play_id", "nfl_id")
    )


def phasePlays(keys: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, Any]]:
    """One row per tracked player-play with the per-phase max speed and frame counts."""
    key = ["game_id", "play_id", "nfl_id"]
    parts, diag = [], {"tracks": 0, "tracks_with_snap_and_pass_forward": 0}
    ids = keys["game_id"].unique().sort()
    for season in vg.SEASONS:
        lf = (
            pl.scan_csv(RAW / f"game_tracking_{season}.csv", null_values=["NA"])
            .select(*key, "time", "s", "event")
            .filter(pl.col("game_id").is_in(ids.implode()))
        )
        t = lf.join(keys.lazy(), on=key, how="inner").collect().sort(*key, "time")
        t = t.with_columns(pl.col("time").str.to_datetime(vg.TIME_FMT))
        t = t.with_columns(
            pl.col("time").filter(pl.col("event") == "ball_snap").first().over(key).alias("t_snap"),
            pl.col("time")
            .filter(pl.col("event") == "pass_forward")
            .first()
            .over(key)
            .alias("t_pf"),
            pl.col("time").max().over(key).alias("t_last"),
            pl.col("s")
            .rolling_mean(window_size=5, center=True, min_samples=1)
            .over(key)
            .alias("s_sm"),
        )
        t = t.with_columns(
            pl.col("time")
            .filter(pl.col("event").is_in(END_EVENTS) & (pl.col("time") > pl.col("t_pf")))
            .min()
            .over(key)
            .alias("t_endev"),
            pl.col("time")
            .filter(pl.col("event").is_in(CATCH_EVENTS) & (pl.col("time") > pl.col("t_pf")))
            .min()
            .over(key)
            .alias("t_catch"),
        )
        t = t.with_columns(pl.coalesce("t_endev", "t_last").alias("t_end"))
        ina = (pl.col("time") >= pl.col("t_snap")) & (pl.col("time") < pl.col("t_pf"))
        inb = (pl.col("time") >= pl.col("t_pf")) & (pl.col("time") <= pl.col("t_end"))
        iny = (pl.col("time") >= pl.col("t_catch")) & (pl.col("time") <= pl.col("t_end"))
        p = t.group_by(key, maintain_order=True).agg(
            pl.col("s_sm").filter(ina).max().alias("A"),
            ina.sum().alias("nA"),
            pl.col("s_sm").filter(inb).max().alias("B"),
            inb.sum().alias("nB"),
            pl.col("s_sm").filter(iny).max().alias("Y"),
            iny.sum().alias("nY"),
            pl.col("t_snap").first().is_not_null().alias("has_snap"),
            pl.col("t_pf").first().is_not_null().alias("has_pf"),
        )
        diag["tracks"] += p.height
        diag["tracks_with_snap_and_pass_forward"] += int((p["has_snap"] & p["has_pf"]).sum())
        parts.append(p.drop("has_snap", "has_pf"))
        del t
    p = pl.concat(parts).sort(key).join(keys, on=key, how="left")
    p = p.with_columns(
        pl.when(pl.col("nA") >= MIN_FRAMES).then(pl.col("A")).otherwise(None).alias("A"),
        pl.when(pl.col("nB") >= MIN_FRAMES).then(pl.col("B")).otherwise(None).alias("B"),
        pl.when((pl.col("nY") >= MIN_FRAMES) & pl.col("target").fill_null(False))
        .then(pl.col("Y"))
        .otherwise(None)
        .alias("Y"),
    )
    diag["plays_A"] = int(p["A"].is_not_null().sum())
    diag["plays_B"] = int(p["B"].is_not_null().sum())
    diag["plays_Y"] = int(p["Y"].is_not_null().sum())
    diag["tracks_dropped_lt5_frames_A_among_with_pass_forward"] = int(
        ((p["nA"] < MIN_FRAMES) & (p["nB"] > 0)).sum()
    )
    diag["tracks_dropped_lt5_frames_B_among_with_pass_forward"] = int(
        ((p["nB"] < MIN_FRAMES) & (p["nA"] > 0)).sum()
    )
    return p, diag


def playerTable(p: pl.DataFrame, col: str) -> pl.DataFrame:
    """Per-player counts and p90 / top10 summaries (full, odd half, even half) of one phase column."""
    d = (
        p.filter(pl.col(col).is_not_null())
        .group_by("nfl_id", maintain_order=True)
        .agg(pl.col(col).alias("v"), pl.col("odd").alias("o"))
        .sort("nfl_id")
    )
    rows = []
    for pid, v, o in d.iter_rows():
        v, o = np.asarray(v, float), np.asarray(o, bool)
        vo, ve = v[o], v[~o]
        row: dict[str, Any] = {"nfl_id": pid, "n": len(v), "n_odd": len(vo), "n_even": len(ve)}
        row["p90_f"] = float(np.quantile(v, 0.9))
        row["p90_o"] = float(np.quantile(vo, 0.9)) if len(vo) else np.nan
        row["p90_e"] = float(np.quantile(ve, 0.9)) if len(ve) else np.nan
        row["top10_f"] = float(np.sort(v)[::-1][:10].mean())
        row["top10_o"] = float(np.sort(vo)[::-1][:5].mean()) if len(vo) >= 5 else np.nan
        row["top10_e"] = float(np.sort(ve)[::-1][:5].mean()) if len(ve) >= 5 else np.nan
        rows.append(row)
    return pl.DataFrame(rows, infer_schema_length=None).sort("nfl_id")


def qualified(tab: pl.DataFrame, nmin: int) -> pl.DataFrame:
    """Players with at least nmin plays and nmin // 2 in each half."""
    return tab.filter(
        (pl.col("n") >= nmin) & (pl.col("n_odd") >= nmin // 2) & (pl.col("n_even") >= nmin // 2)
    )


# ---------------------------------------------------------------------------------------------
# Statistics on player-level vectors
# ---------------------------------------------------------------------------------------------
def rowCorr(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Pearson r along axis 1 of (B, n) arrays."""
    x = x - x.mean(1, keepdims=True)
    y = y - y.mean(1, keepdims=True)
    with np.errstate(all="ignore"):
        return (x * y).sum(1) / np.sqrt((x * x).sum(1) * (y * y).sum(1))


def zWithin(cols: list[np.ndarray], pos: np.ndarray) -> list[np.ndarray]:
    """z-score the (full, odd, even) vectors within position, centre and SD from the halves pooled."""
    out = [c.copy() for c in cols]
    for p in np.unique(pos):
        m = pos == p
        pooled = np.concatenate([cols[1][m], cols[2][m]])
        mu, sd = pooled.mean(), pooled.std(ddof=1)
        for i, c in enumerate(cols):
            out[i][m] = (c[m] - mu) / sd
    return out


def pct(v: np.ndarray) -> list[float]:
    """Percentile 95% interval ignoring NaN."""
    return [float(q) for q in np.nanpercentile(v, [2.5, 97.5])]


def abStats(z: dict[str, np.ndarray], pos: np.ndarray, rng: np.random.Generator) -> dict[str, Any]:
    """Raw / corrected A-B correlation and the reactive-residual reliability, with bootstrap CIs."""
    n = len(pos)
    codes = np.unique(pos, return_inverse=True)[1]
    npos = int(codes.max()) + 1

    def corrs(idx: np.ndarray) -> dict[str, np.ndarray]:
        r = rowCorr(z["Af"][idx], z["Bf"][idx])
        ra = 2 * rowCorr(z["Ao"][idx], z["Ae"][idx])
        ra = ra / (1 + rowCorr(z["Ao"][idx], z["Ae"][idx]))
        rb0 = rowCorr(z["Bo"][idx], z["Be"][idx])
        rb = 2 * rb0 / (1 + rb0)
        with np.errstate(all="ignore"):
            corr = np.where((ra > 0) & (rb > 0), r / np.sqrt(ra * rb), np.nan)
        pc = codes[idx]
        res_o, res_e = np.zeros(idx.shape), np.zeros(idx.shape)
        r2_num, r2_den = np.zeros(len(idx)), np.zeros(len(idx))
        for k in range(npos):
            m = (pc == k).astype(float)
            cnt = m.sum(1, keepdims=True)
            af, bf = z["Af"][idx], z["Bf"][idx]
            ma, mb = (m * af).sum(1, keepdims=True) / cnt, (m * bf).sum(1, keepdims=True) / cnt
            sxy = (m * (af - ma) * (bf - mb)).sum(1)
            sxx = (m * (af - ma) ** 2).sum(1)
            with np.errstate(all="ignore"):
                beta = sxy / sxx
            ro = z["Bo"][idx] - beta[:, None] * z["Ao"][idx]
            re = z["Be"][idx] - beta[:, None] * z["Ae"][idx]
            ro = ro - (m * ro).sum(1, keepdims=True) / cnt
            re = re - (m * re).sum(1, keepdims=True) / cnt
            res_o += m * ro
            res_e += m * re
            with np.errstate(all="ignore"):
                r2_num += sxy**2 / sxx
            r2_den += (m * (bf - mb) ** 2).sum(1)
        rr = rowCorr(res_o, res_e)
        return {
            "r": r,
            "rel_a": ra,
            "rel_b": rb,
            "corrected": corr,
            "res_half_r": rr,
            "res_sb": 2 * rr / (1 + rr),
            "r2_b_on_a": r2_num / r2_den,
        }

    pt = {k: float(v[0]) for k, v in corrs(np.arange(n)[None]).items()}
    bt = corrs(rng.integers(0, n, (N_BOOT, n)))
    out: dict[str, Any] = {}
    for k in ["r", "rel_a", "rel_b", "corrected", "res_sb", "r2_b_on_a"]:
        out[k] = pt[k]
        out[f"{k}_ci95"] = pct(bt[k])
    out["n_boot_nan_corrected"] = int(np.isnan(bt["corrected"]).sum())
    return out


# ---------------------------------------------------------------------------------------------
# Power
# ---------------------------------------------------------------------------------------------
def steigerCov(r12: float, r13: float, r23: float) -> float:
    """Asymptotic n x Cov(r12, r13) (Olkin-Siotani / Steiger), correlations sharing variable 1."""
    return (r23 - 0.5 * r12 * r13) * (1 - r12**2 - r13**2 - r23**2) + r23**3


def diffZ(
    d: float, rho_ca: float, rel_c: float, rel_a: float, rel_b: float, rho_ab: float, n_eff: float
) -> float | None:
    """|true difference| / SE of the disattenuated r(C,A) - r(C,B) at the alternative; None if infeasible."""
    rho_cb = rho_ca - d
    r_ca = rho_ca * math.sqrt(rel_c * rel_a)
    r_cb = rho_cb * math.sqrt(rel_c * rel_b)
    r_ab = rho_ab * math.sqrt(rel_a * rel_b)
    m = np.array([[1, r_ca, r_cb], [r_ca, 1, r_ab], [r_cb, r_ab, 1]])
    if abs(r_ca) >= 1 or abs(r_cb) >= 1 or np.linalg.eigvalsh(m).min() <= 1e-9:
        return None
    a, b = 1 / math.sqrt(rel_a * rel_c), 1 / math.sqrt(rel_b * rel_c)
    v1, v2 = (1 - r_ca**2) ** 2, (1 - r_cb**2) ** 2
    cv = steigerCov(r_ca, r_cb, r_ab)
    var = (a * a * v1 + b * b * v2 - 2 * a * b * cv) / (n_eff - 1)
    return abs(d) / math.sqrt(var) if var > 0 else None


def minDetectableDiff(
    rho_ca: float, rel_c: float, rel_a: float, rel_b: float, rho_ab: float, n_eff: float
) -> float | None:
    """Smallest true difference d > 0 with 80% power: grid scan for the first crossing, then bisection."""
    grid = np.round(np.arange(0.01, 1.2001, 0.01), 2)
    prev, hit = 0.0, None
    for d in grid:
        z = diffZ(float(d), rho_ca, rel_c, rel_a, rel_b, rho_ab, n_eff)
        if z is not None and z >= Z_TOTAL:
            hit = float(d)
            break
        prev = float(d) if z is not None else prev
    if hit is None:
        return None
    lo, hi = prev, hit
    for _ in range(40):
        mid = (lo + hi) / 2
        z = diffZ(mid, rho_ca, rel_c, rel_a, rel_b, rho_ab, n_eff)
        if z is not None and z >= Z_TOTAL:
            hi = mid
        else:
            lo = mid
    return hi


def mdeR(n: int, k: int, z: float) -> float | None:
    """Observed partial r detectable: tanh(z / sqrt(n - k - 3))."""
    df = n - k - 3
    return math.tanh(z / math.sqrt(df)) if df > 0 else None


def powerBlock(n: int, rel_c: float | None, ab: dict[str, Any]) -> dict[str, Any]:
    """Minimum detectable true difference (D) and true partial r (P) for one cell."""
    out: dict[str, Any] = {"n": n, "k": K_COV, "alpha": ALPHA, "power": POWER}
    ra, rb = ab["rel_a"], ab["rel_b"]
    rho_ab = ab["corrected"]
    ok = rel_c is not None and rel_c > 0 and ra > 0 and rb > 0 and n - K_COV - 1 > 1
    # (D)
    diff: dict[str, Any] = {}
    for rho in RHO_CA:
        d = None
        if ok and rho_ab is not None and np.isfinite(rho_ab):
            d = minDetectableDiff(
                rho, rel_c, ra, rb, float(np.clip(rho_ab, -0.99, 0.99)), n - K_COV
            )
        diff[f"rho_ca_{rho}"] = d
    out["diff_true_needed"] = diff
    out["diff_inputs"] = {
        "rel_c": rel_c,
        "rel_a": ra,
        "rel_b": rb,
        "rho_ab_true_clipped": None
        if rho_ab is None or not np.isfinite(rho_ab)
        else float(np.clip(rho_ab, -0.99, 0.99)),
    }
    # (P)
    rres = ab["res_sb"]
    mde = mdeR(n, K_COV, Z_TOTAL)
    mde005 = mdeR(n, K_COV, Z_TOTAL_005)
    okp = rel_c is not None and rel_c > 0 and rres > 0 and mde is not None
    out["partial"] = {
        "rel_residual": rres,
        "mde_observed_r_alpha05": mde,
        "true_r_needed_alpha05": mde / math.sqrt(rel_c * rres) if okp else None,
        "true_r_needed_alpha005": mde005 / math.sqrt(rel_c * rres) if okp and mde005 else None,
    }
    return out


# ---------------------------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------------------------
def main() -> None:
    """Combine side, game side, id overlaps, power, verdicts; write results/reactive-discount-check.json."""
    meta, pairs, ccounts, af = sg.loadCombine()
    comb = sg.combineSide(meta, pairs)
    covc = ["forty", "ten_yd_split", "ngs_athleticism_score"]
    meta_cc = set(meta.drop_nulls(covc)["nfl_id"])
    ids_ge1 = set(af.filter(pl.col("status") == "ok")["nfl_id"]) & meta_cc

    prev_combine = json.loads((resultsDir() / "viability-combine.json").read_text())["cells"]
    prev_sg = json.loads((resultsDir() / "viability-sg-check.json").read_text())["cells"]

    combine_side: dict[str, Any] = {}
    for pop in POPS:
        for g, comp in GROUPS.items():
            c = comb[(g, pop)]
            icc, ci = c.get("resid_icc"), c.get("resid_icc_ci95")
            prev = next(
                (
                    x
                    for x in prev_combine
                    if (x["population"], x["group"], x["drill"], x["feature"])
                    == (pop, g, vc.FORTY, "top_speed")
                ),
                None,
            )
            sgc = next(x for x in prev_sg if (x["group"], x["population"]) == (g, pop))
            combine_side[f"{pop}|{g}"] = {
                "n_group_players": c["n_group_players"],
                "n_two_attempts": c["n_two_attempts"],
                "n_complete_covariates_two_attempts": len(c["ids"]),
                "n_complete_covariates_ge1_usable_attempt": len(
                    ids_ge1
                    & set(
                        meta.filter(pl.col("combine_position").is_in(comp)).filter(
                            pl.col("drafted") if pop == "drafted" else pl.lit(True)
                        )["nfl_id"]
                    )
                ),
                "resid_icc_single_attempt": icc,
                "resid_icc_single_ci95": ci,
                "resid_reliability_mean_of_2": sb2(icc),
                "resid_reliability_mean_of_2_ci95": None
                if ci is None
                else [sb2(ci[0]), sb2(ci[1])],
                "k_residualising_covariates": c.get("k"),
                "covariates": c.get("covariates"),
                "matches_viability_sg_check_json": bool(
                    icc is not None
                    and sgc["combine_resid_icc"] is not None
                    and abs(icc - sgc["combine_resid_icc"]) < 1e-5
                    and len(c["ids"]) == sgc["n_combine_qualified"]
                ),
                "viability_combine_json_core_cov": None
                if prev is None
                else {
                    "raw_icc21": prev["raw_icc21"],
                    "resid_icc21_forty_ten_ngs": prev["resid_icc21"],
                    "resid_icc21_ci95": prev["resid_icc21_ci95"],
                    "n_resid": prev["n_resid"],
                },
            }

    pop_df = vg.loadPopulation().filter(pl.col("combine_position").is_in(["WR", "DB"]))
    keys = eligibleRows(pop_df)
    plays, pdiag = phasePlays(keys)
    tabs = {c: playerTable(plays, c) for c in ["A", "B", "Y"]}
    posmap = dict(pop_df.select("nfl_id", "combine_position").iter_rows())
    drafted = set(pop_df.filter(pl.col("drafted"))["nfl_id"])

    cells: list[dict[str, Any]] = []
    idx = 0
    for variant, bcol in [("B_all_after_ball", "B"), ("Y_wr_after_catch", "Y")]:
        for pop in POPS:
            for g, comp in GROUPS.items():
                if bcol == "Y" and g != "WR":
                    continue
                gids = {
                    i for i, p in posmap.items() if p in comp and (pop == "all" or i in drafted)
                }
                cset = set(comb[(g, pop)]["ids"])
                cset1 = ids_ge1 & gids
                for nname, nmin in MIN_PLAYS.items():
                    qa = qualified(tabs["A"], nmin).filter(pl.col("nfl_id").is_in(sorted(gids)))
                    qb = (
                        qualified(tabs["B"], nmin)
                        if bcol == "B"
                        else qualified(tabs["Y"], MIN_CATCHES)
                    ).filter(pl.col("nfl_id").is_in(sorted(gids)))
                    ab_ids = sorted(set(qa["nfl_id"]) & set(qb["nfl_id"]))
                    overlap = {
                        "combine_as_used_n": len(cset),
                        "combine_ge1_attempt_n": len(cset1),
                        "game_A_n": qa.height,
                        "game_B_n": qb.height,
                        "game_A_and_B_n": len(ab_ids),
                        "combine_x_A": len(cset & set(qa["nfl_id"])),
                        "combine_x_B": len(cset & set(qb["nfl_id"])),
                        "combine_x_A_and_B": len(cset & set(ab_ids)),
                        "combine_ge1_x_A_and_B": len(cset1 & set(ab_ids)),
                    }
                    rel_c = combine_side[f"{pop}|{g}"]["resid_reliability_mean_of_2"]
                    for dname in DEFS:
                        idx += 1
                        rng = np.random.default_rng([SEED, idx])
                        cell: dict[str, Any] = {
                            "variant": variant,
                            "population": pop,
                            "group": g,
                            "min_plays": nname,
                            "summary": dname,
                            "overlap": overlap,
                        }
                        # standalone reliabilities
                        for nm, q in [("A", qa), ("B", qb)]:
                            if q.height >= vg.MIN_CELL:
                                pos = np.array([posmap[i] for i in q["nfl_id"]])
                                zz = zWithin(
                                    [
                                        q[f"{dname}_f"].to_numpy(),
                                        q[f"{dname}_o"].to_numpy(),
                                        q[f"{dname}_e"].to_numpy(),
                                    ],
                                    pos,
                                )
                                cell[f"rel_{nm}_standalone"] = vg.reliability(zz[1], zz[2])
                            cell[f"n_{nm}_standalone"] = q.height
                        qab = qa.filter(pl.col("nfl_id").is_in(ab_ids)).join(
                            qb, on="nfl_id", suffix="_b"
                        )
                        cell["n_A_and_B"] = qab.height
                        if qab.height >= vg.MIN_CELL:
                            pos = np.array([posmap[i] for i in qab["nfl_id"]])
                            cell["n_A_and_B_by_position"] = {
                                p: int((pos == p).sum()) for p in sorted(set(pos))
                            }
                            za = zWithin([qab[f"{dname}_{h}"].to_numpy() for h in "foe"], pos)
                            zb = zWithin([qab[f"{dname}_{h}_b"].to_numpy() for h in "foe"], pos)
                            z = {
                                "Af": za[0],
                                "Ao": za[1],
                                "Ae": za[2],
                                "Bf": zb[0],
                                "Bo": zb[1],
                                "Be": zb[2],
                            }
                            ab = abStats(z, pos, rng)
                            cell["ab"] = ab
                            n_pow = overlap["combine_x_A_and_B"]
                            cell["power"] = powerBlock(n_pow, rel_c, ab)
                            cell["verdict"] = verdict(cell, rel_c, n_pow)
                        cells.append(cell)

    viable = [
        {k: c[k] for k in ("variant", "population", "group", "min_plays", "summary")} | c["verdict"]
        for c in cells
        if "verdict" in c
        and (c["verdict"]["viable_diff_le_0.50"] or c["verdict"]["viable_partial_le_0.50"])
    ]
    payload = {
        "question": "Reactive Discount (WR+DB): viability of forty top speed vs before-ball and after-ball game speed. Outcome-blind.",
        "hard_rule": "no Combine feature correlated or regressed on any game measure; id sets intersected, counts kept; A-B correlations are game vs game",
        "seed": SEED,
        "n_boot": N_BOOT,
        "method": __doc__,
        "constants": {
            "min_plays": MIN_PLAYS,
            "min_catches": MIN_CATCHES,
            "min_frames_per_phase": MIN_FRAMES,
            "end_events": END_EVENTS,
            "catch_events": CATCH_EVENTS,
            "k_covariates": K_COV,
            "alpha": ALPHA,
            "power": POWER,
            "rho_ca_grid": RHO_CA,
            "rho_ca_primary": RHO_CA_PRIMARY,
            "bars": {
                "combine_rel": COMBINE_BAR,
                "game_rel": GAME_BAR,
                "min_overlap": MIN_OVERLAP,
                "true_needed": NEED_BAR,
                "true_diff_needed_strict": NEED_BAR_DIFF,
            },
        },
        "combine_attempt_counts": ccounts,
        "combine_side": combine_side,
        "game_play_counts": pdiag,
        "game_players_with_any_phase_plays": {c: tabs[c].height for c in tabs},
        "cells": cells,
        "viable_cells": viable,
        "prior_combine_to_game_speed_joins": PRIOR_SEEN,
    }
    path = writeResults("reactive-discount-check", vc.cleanValue(payload))
    print(
        f"wrote {path.name}; plays A/B/Y = {pdiag['plays_A']}/{pdiag['plays_B']}/{pdiag['plays_Y']}"
    )
    for c in cells:
        if "ab" not in c or c["min_plays"] != "primary_50" or c["population"] != "drafted":
            continue
        ab = c["ab"]
        print(
            f"{c['variant'][:1]} {c['group']:5s} {c['summary']:5s} nAB={c['n_A_and_B']:3d} "
            f"relA={ab['rel_a']:.2f} relB={ab['rel_b']:.2f} rAB={ab['r']:.2f} "
            f"corr={ab['corrected']:.2f} relRes={ab['res_sb']:.2f} nOv={c['power']['n']} "
            f"diff@.3={c['power']['diff_true_needed']['rho_ca_0.3']}"
        )
    print(f"viable cells: {len(viable)}")


def verdict(cell: dict[str, Any], rel_c: float | None, n: int) -> dict[str, Any]:
    """Apply the fixed rule to one cell (reliability gates, overlap, true effect needed)."""
    ab, pw = cell["ab"], cell["power"]
    sa = cell.get("rel_A_standalone", {}).get("sb")
    sb_ = cell.get("rel_B_standalone", {}).get("sb")
    d3 = pw["diff_true_needed"][f"rho_ca_{RHO_CA_PRIMARY}"]
    pr = pw["partial"]["true_r_needed_alpha05"]
    gate_c = bool(rel_c is not None and rel_c >= COMBINE_BAR)
    gate_n = bool(n >= MIN_OVERLAP)
    gate_ab = bool(sa is not None and sb_ is not None and sa >= GAME_BAR and sb_ >= GAME_BAR)
    gate_res = bool(ab["res_sb"] >= GAME_BAR)
    return {
        "combine_rel": rel_c,
        "gate_combine_rel_ge_0.6": gate_c,
        "gate_overlap_n_ge_45": gate_n,
        "gate_A_and_B_rel_ge_0.3_standalone": gate_ab,
        "gate_residual_rel_ge_0.3": gate_res,
        "diff_true_needed_rho_ca_0.3": d3,
        "partial_true_r_needed": pr,
        "viable_diff_le_0.50": bool(
            gate_c and gate_n and gate_ab and d3 is not None and d3 <= NEED_BAR
        ),
        "viable_diff_le_0.25": bool(
            gate_c and gate_n and gate_ab and d3 is not None and d3 <= NEED_BAR_DIFF
        ),
        "viable_partial_le_0.50": bool(
            gate_c and gate_n and gate_res and pr is not None and pr <= NEED_BAR
        ),
    }


PRIOR_SEEN = {
    "source": "results/ and notebooks/ scan, 2026-11-13",
    "joined_combine_speed_to_game_outcome": [
        {
            "file": "results/angle-vsp.json (notebooks/phase_c_angle_vsp.py)",
            "combine": "forty tracked top speed, mean of attempts (WR)",
            "game": "Vertical Speed Premium: vertical-route minus short-route separation residual",
            "n": 46,
            "seen": "partial r -0.31 [-0.54, 0.00], zero-order -0.22",
        },
        {
            "file": "results/angle-vsrp.json (notebooks/vsrp_stage2.py)",
            "combine": "forty tracked top speed (WR)",
            "game": "context-adjusted receiver cushion",
            "n": 47,
            "seen": "partial r 0.10 [-0.15, 0.40], zero-order -0.02",
        },
        {
            "file": "results/angle-c-prime.json (notebooks/phase_c_angle_c.py C_PRIME)",
            "combine": "gauntlet peak speed (not forty), WR",
            "game": "Gauntlet Retention (reception outcome)",
            "n": 49,
            "seen": "partial r 0.27 [-0.01, 0.51]",
        },
        {
            "file": "results/phase-c-new-angle-checks.json part2",
            "combine": "mean forty top speed (WR)",
            "game": "route_ran counts only (selection check)",
            "n": None,
            "seen": "route counts only, no speed",
        },
        {
            "file": "results/lineman-stock-tracking.json (notebooks/lineman_stock_tracking.py)",
            "combine": "forty top speed and acceleration, WR / DB included as contrast groups",
            "game": "career starts per season residual (not tracking speed)",
            "n": None,
            "seen": "descriptive by stock class; not an in-game speed measure",
        },
    ],
    "never_joined_game_speed": (
        "No game speed measure (play max speed, ceiling, peak acceleration, time to 90%, phase speed) "
        "has been joined to any Combine feature. viability_sg_check.py intersected id sets only."
    ),
    "killed_before_any_join": [
        "results/angle-a2.json (A0 reliability gate)",
        "results/angle-c.json (n=44 < 45)",
        "Kick-Slide, Get-Off (gate kills in results/angle-vsrp.json BH table)",
    ],
}


if __name__ == "__main__":
    main()
