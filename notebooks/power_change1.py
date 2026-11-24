"""Change 1 power check: can the three candidate post-lock tests answer their question at our sample? OUTCOME-BLIND POWER CHECK.

Runs BEFORE any rule is written for the three "change 1" tests. No Combine feature is ever placed beside a real game outcome,
and no relation between game speed (or ground covered) and completion, air yards or EPA is computed. Real feature side,
real rep / cluster structure, real game-only reliabilities and outcome marginals; every outcome-to-exposure link is simulated.

FRAMES (written by --stage build, kept apart in --stage sim)
- keys   : rep keys + game-only structure (season, week, position, route, t_forward, target, man/zone, team-season; no passer id in player_play)
           + the own_curve 0/1 flag (needs his Combine ghost time to 95%; the ghost value is dropped).
- expo   : rep keys + game speed exposures only (peak pre-throw, peak through arrival, ground near top). Never meets `outc`.
- peak   : rep keys + #11's raw-centred route peak (speed_carry_stage2.zRoutes raw_c), game-only (test 2's outcome).
- outc   : rep keys + targeted-rep outcomes (completion, air yards, EPA). Used only for marginals and variance components.
- player : Combine-only (position, class, cbar, k, ghost time to 95%). Meets `peak` only through rep COUNTS.

TEST 1 (72% sensitivity): feasibility statement only; the recount is not run here.
TEST 2 (carry on own_curve late-throw reps): per-player late-rep counts; odd/even-week reliability of the late-rep peak
  (game-only, qeA_gates.gateReliability); overlap of the late-rep mean with the all-rep mean (game-only); power of
  speed_carry_stage2.estimateCarry at latent partial rho 0 / 0.30 / 0.42 for players with >= k late reps, outcome = position
  base + tau * latent partial of the regression-calibrated Combine capacity + mean of n_i draws from the real within-player
  pool (attenuation from both sides included); verdict-row probabilities (speed_carry_stage2.wordingRow); mechanical
  selection null (pooled game-only g(t) evaluated at his Combine-only threshold, as qeA_gates).
TEST 3 (game speed -> football result, targeted late reps): counts and cluster structure; outcome base rates, variances and
  player / team-season variance components (each outcome alone); exposure within/between SDs (exposure alone). Simulated
  y = base + beta * x + player effect + team-season effect + man and t_forward effects + noise, with the confounders
  either independent of x ("clean") or correlated with it ("confounded", assumed magnitudes). Designs D0 pooled,
  D1 player FE, D2 player FE + controls (cluster team-season), D3 player-season FE + controls, D4 = D2 on ALL targeted
  verticals (changes the estimand). Linear probability for completion; heavy-tailed real pools for air yards and EPA.
Run: BDB_DATA_DIR=<raw> PYTHONPATH=src:notebooks python notebooks/power_change1.py --stage build|sim
"""

import argparse
import os
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

LABEL = "outcome-blind power check"
OUT_NAME = "power-change1"
SEED = 20261123
DT_S = 0.1
TOP_FRAC = 0.95
STANCE_ALLOW_S = 0.3
KEY = ["game_id", "play_id", "nfl_id"]
N_SIM_2 = int(os.environ.get("PC1_NSIM2", "1000"))
N_BOOT_2 = int(os.environ.get("PC1_NBOOT2", "1000"))
N_SIM_3 = int(os.environ.get("PC1_NSIM3", "2000"))
RHOS_2 = (0.0, 0.30, 0.42)
KS_2 = (3, 5, 8, 12)
BETA_COMPLETION_PP = (0.0, 0.05, 0.10)  # completion per 1 yd/s of exposure
CONF_R = 0.3  # assumed corr of player / team-season effect with the cluster-mean exposure (confounded scenario)
CONF_MAN_SD = -0.10  # assumed man-coverage shift, outcome SDs (confounded scenario)
CONF_TF_SD = -0.10  # assumed shift per SD of t_forward, outcome SDs (confounded scenario)
EXPOSURES = ("peak_prethrow", "peak_arrival", "ground_near_peak")
OUTCOMES = ("completion", "air_yards", "epa")


def cacheDir() -> Path:
    d = Path(os.environ.get("PC1_CACHE", tempfile.gettempdir())) / "power_change1_cache"
    d.mkdir(parents=True, exist_ok=True)
    return d


# ---------------------------------------------------------------------------------------------
# Pure helpers
# ---------------------------------------------------------------------------------------------
def groundNearPeak(speed: np.ndarray, frac: float = TOP_FRAC, dt: float = DT_S) -> float:
    """Yards covered from the first frame at >= frac x the trace's peak to the last frame (the ball's arrival)."""
    s = np.asarray(speed, dtype=float)
    if len(s) == 0 or not np.isfinite(s).any():
        return float("nan")
    first = int(np.argmax(s >= frac * np.nanmax(s)))
    return float(np.sum(s[first:-1]) * dt) if len(s) - first > 1 else 0.0


def prethrowPeak(speed: np.ndarray, tForward: float, dt: float = DT_S) -> float:
    """Peak speed from the snap to the pass_forward frame."""
    i = min(int(round(tForward / dt)), len(speed) - 1)
    return float(np.max(speed[: i + 1]))


def denseFe(codes: np.ndarray) -> np.ndarray:
    """One-hot columns for integer codes (all levels; no intercept)."""
    u, inv = np.unique(codes, return_inverse=True)
    D = np.zeros((len(codes), len(u)))
    D[np.arange(len(codes)), inv] = 1.0
    return D


def clusterSlope(x: np.ndarray, D: np.ndarray, Y: np.ndarray, clus: np.ndarray) -> dict[str, np.ndarray]:
    """Slope on x for every column of Y, given nuisance design D (FWL), CR1 cluster SE, t(G - 1) 95% CI."""
    from qeA_gates import tQuantile975

    def resid(A: np.ndarray) -> np.ndarray:
        B, *_ = np.linalg.lstsq(D, A, rcond=None)
        return A - D @ B

    xt = resid(x[:, None])[:, 0]
    MY = resid(Y)
    sxx = float(xt @ xt)
    b = (xt @ MY) / sxx
    E = MY - xt[:, None] * b
    ug, inv = np.unique(clus, return_inverse=True)
    G, N, K = len(ug), len(x), np.linalg.matrix_rank(D) + 1
    S = np.zeros((G, Y.shape[1]))
    np.add.at(S, inv, xt[:, None] * E)
    se = np.sqrt((S**2).sum(0) * G / (G - 1) * (N - 1) / max(N - K, 1)) / sxx
    t = tQuantile975(G - 1)
    return {"b": b, "se": se, "lo": b - t * se, "hi": b + t * se, "G": G, "sxx": sxx, "t": t}


def clusterMeanZ(x: np.ndarray, codes: np.ndarray) -> np.ndarray:
    """Per-row standardised cluster mean of x (for building confounders correlated with the exposure's cluster mean)."""
    u, inv = np.unique(codes, return_inverse=True)
    m = np.bincount(inv, x) / np.bincount(inv)
    z = (m - m.mean()) / m.std() if m.std() > 0 else np.zeros_like(m)
    return z[inv], len(u)


def correlatedEffect(codes: np.ndarray, zRow: np.ndarray, sd: float, r: float, nsim: int,
                     rng: np.random.Generator) -> np.ndarray:
    """(rows, nsim) cluster effect with SD sd and corr r to the cluster-level z (zRow is z broadcast to rows)."""
    u, inv = np.unique(codes, return_inverse=True)
    zc = np.zeros(len(u))
    zc[inv] = zRow
    e = r * zc[:, None] + np.sqrt(1 - r**2) * rng.standard_normal((len(u), nsim))
    return sd * e[inv]


# ---------------------------------------------------------------------------------------------
# Stage build
# ---------------------------------------------------------------------------------------------
def stageBuild() -> None:
    import film_meter as fm
    import film_queue as fq
    import speed_carry_stage2 as sc
    from bowl.paths import rawDataDir

    reps, prim, _ft, _sc, _att = fm.buildReps()
    ttt: dict[int, float] = {}
    keyRows, expoRows = [], []
    for r in reps:
        if r.nfl_id not in ttt:
            ttt[r.nfl_id] = fq.ghostTimeToTop(r.ghost_speed)
        thrown = r.t_forward is not None
        own = thrown and r.t_forward >= ttt[r.nfl_id] + STANCE_ALLOW_S
        keyRows.append((r.play[0], r.play[1], r.nfl_id, r.season, r.week, r.position, r.route, r.t_forward, r.t_arrived,
                        r.target, r.man, thrown, own, r.pass_result in ("S", "R")))
        s = r.game_speed
        through = r.t_arrived is not None and abs((len(s) - 1) * DT_S - r.t_arrived) <= DT_S / 2 + 1e-9
        expoRows.append((r.play[0], r.play[1], r.nfl_id,
                         prethrowPeak(s, r.t_forward) if thrown else None,
                         float(np.max(s)) if through else None,
                         groundNearPeak(s) if through else None))
    keys = pl.DataFrame(keyRows, orient="row", schema={
        "game_id": pl.Int64, "play_id": pl.Int64, "nfl_id": pl.Int64, "season": pl.Int64, "week": pl.Int64, "pos": pl.Utf8,
        "route": pl.Utf8, "t_forward": pl.Float64, "t_arrived": pl.Float64, "target": pl.Boolean, "man": pl.Boolean,
        "thrown": pl.Boolean, "own_curve": pl.Boolean, "sack_or_scramble": pl.Boolean})
    expo = pl.DataFrame(expoRows, orient="row", schema={"game_id": pl.Int64, "play_id": pl.Int64, "nfl_id": pl.Int64,
                                                        "peak_prethrow": pl.Float64, "peak_arrival": pl.Float64,
                                                        "ground_near_peak": pl.Float64})
    pp = pl.read_csv(rawDataDir() / "player_play.csv", null_values=["NA"], infer_schema_length=20000,
                     columns=[*KEY, "team_abbr", "lined_up_position", "expected_points_added", "pass_length", "pass_result"])
    # player_play has no QB rows, so the passer is not identifiable; team-season is the QB proxy
    team = pp.select(*KEY, "team_abbr").join(keys.select(KEY), on=KEY, how="semi")
    keys = (keys.join(team, on=KEY, how="left")
            .with_columns(pl.concat_str([pl.col("team_abbr"), pl.col("season").cast(pl.Utf8)], separator="-").alias("team_season")))
    outc = (keys.filter(pl.col("target")).select(KEY)
            .join(pp.select(*KEY, "expected_points_added", "pass_length", "pass_result"), on=KEY, how="left")
            .select(*KEY, (pl.col("pass_result") == "C").cast(pl.Float64).alias("completion"),
                    pl.col("pass_length").cast(pl.Float64).alias("air_yards"), pl.col("expected_points_added").alias("epa")))
    peak = sc.zRoutes().select(*KEY, "raw_c").join(keys.select(KEY), on=KEY, how="semi")
    player = (prim.select("nfl_id", "combine_position", "draft_year", "cbar", "k")
              .join(pl.DataFrame({"nfl_id": list(ttt), "ghost_ttt_s": list(ttt.values())}), on="nfl_id", how="inner"))
    c = cacheDir()
    for name, df in (("keys", keys), ("expo", expo), ("peak", peak), ("outc", outc), ("player", player)):
        df.write_parquet(c / f"{name}.parquet")
    print("reps", keys.height, "own_curve", int(keys["own_curve"].sum()), "targeted own_curve",
          int((keys["own_curve"] & keys["target"]).sum()), "players", player.height, "peak rows", peak.height)


# ---------------------------------------------------------------------------------------------
# Test 2: the carry on own_curve late-throw reps
# ---------------------------------------------------------------------------------------------
def test2(keys: pl.DataFrame, peak: pl.DataFrame, player0: pl.DataFrame, rng: np.random.Generator) -> dict[str, Any]:
    import film_queue as fq
    import qe4_late_throw as q4
    import qeA_gates as qa
    from qe2_gates import halfMeans
    import speed_carry_stage2 as sc

    late = keys.filter(pl.col("own_curve")).select(*KEY, "week", "pos", "t_forward").join(peak, on=KEY, how="inner")
    per = late.group_by("nfl_id").len().rename({"len": "n"})
    nn = per["n"].to_numpy()
    counts = {"n_late_reps_with_peak": late.height, "n_players_any": per.height,
              **{f"n_players_ge{k}": int((nn >= k).sum()) for k in KS_2},
              "reps_per_player_pct_10_25_50_75_90": [float(v) for v in np.percentile(nn, [10, 25, 50, 75, 90])],
              "reps_per_player_min_max": [int(nn.min()), int(nn.max())]}
    rel = qa.gateReliability(late, "raw_c", False)  # GAME-ONLY: odd/even week, position FE, SB; single-rep ICC
    print(f"T2 late reps {late.height}, players {per.height}, >=5/8/12 {[counts[f'n_players_ge{k}'] for k in (5, 8, 12)]}; "
          f"SB {rel['half_split']['reliability_SB']:.2f} (n {rel['half_split']['n_players']}), ICC {rel['single_rep_icc']:.3f}")

    # GAME-ONLY overlap: late-rep player mean vs all-rep player mean (position-centred), players with >= 5 late reps
    allm = peak.join(keys.select(*KEY, "pos"), on=KEY).group_by("nfl_id", "pos").agg(pl.col("raw_c").mean().alias("all_m"))
    latm = late.group_by("nfl_id").agg(pl.col("raw_c").mean().alias("late_m"), pl.len().alias("n"))
    ov = allm.join(latm, on="nfl_id").filter(pl.col("n") >= 5)
    a = q4.positionResidual(ov["all_m"].to_numpy(), ov["pos"].to_numpy())
    b = q4.positionResidual(ov["late_m"].to_numpy(), ov["pos"].to_numpy())
    overlap = {"n_players_ge5": ov.height, "corr_late_mean_vs_all_rep_mean_position_resid": float(np.corrcoef(a, b)[0, 1]),
               "late_reps_share_of_all_reps": float(late.height / peak.height)}

    pooled = qa.pooledVar()
    tau2, sw2 = rel["tau2"], rel["sigmaW2"]
    pool = late.with_columns((pl.col("raw_c") - pl.col("raw_c").mean().over("nfl_id")).alias("w"))["w"].to_numpy()
    pool = pool * np.sqrt(len(pool) / max(len(pool) - per.height, 1))
    calib = {"mom_icc": rel["single_rep_icc"]}
    ih = rel["icc_implied_by_half_split"]
    if np.isfinite(ih) and ih > 0:
        calib["half_split_icc"] = ih
    pj = player0.join(per, on="nfl_id", how="inner").sort("nfl_id")  # Combine-only + counts
    posM = dict(late.group_by("pos").agg(pl.col("raw_c").mean()).rows())

    # mechanical selection: pooled g(t) of raw_c by t_forward among ALL thrown reps of the position (game-only)
    thrown = keys.filter(pl.col("thrown")).select(*KEY, "pos", "t_forward").join(peak, on=KEY)
    mech = np.empty(pj.height)
    for p_ in ("WR", "TE"):
        sub = thrown.filter(pl.col("pos") == p_)
        tv, yv = sub["t_forward"].to_numpy(), sub["raw_c"].to_numpy()
        grid = np.arange(np.floor(tv.min() / qa.T_BIN_S) * qa.T_BIN_S, tv.max() + qa.T_BIN_S, qa.T_BIN_S)
        bi = np.clip(np.searchsorted(grid, tv, side="right") - 1, 0, len(grid) - 1)
        gOfT = np.array([yv[bi == j].mean() if (bi == j).sum() >= 20 else np.nan for j in range(len(grid))])
        gOfT = np.where(np.isfinite(gOfT), gOfT, np.nanmean(yv))
        m = (pj["combine_position"] == p_).to_numpy()
        mech[m] = [qa.condMeanAbove(grid, gOfT, tv, t) for t in pj["ghost_ttt_s"].to_numpy()[m] + fq.STANCE_ALLOW_S]
    mz = mech.copy()
    for p_ in ("WR", "TE"):
        m = (pj["combine_position"] == p_).to_numpy()
        mz[m] -= mech[m].mean()

    power: dict[str, Any] = {}
    for cname, icc in calib.items():
        t2 = tau2 if cname == "mom_icc" else icc * sw2 / (1 - icc)
        tau = float(np.sqrt(max(t2, 0.0)))
        block: dict[str, Any] = {"icc": icc, "tau": tau}
        for k in KS_2:
            sel = pj.filter(pl.col("n") >= k)
            pos, cls = sel["combine_position"].to_numpy(), sel["draft_year"].to_numpy()
            x, kk, n = sel["cbar"].to_numpy(), sel["k"].to_numpy().astype(float), sel["n"].to_numpy().astype(float)
            F = sc.designMatrix(pos, cls)
            xErr = sc.featureErrorVar(sel, pooled)
            base = np.array([posM[p] for p in pos])
            lam = qa.playerReliability(n, t2 / (t2 + sw2))
            row: dict[str, Any] = {"n_players": int(len(x)), "mean_player_reliability": float(lam.mean())}
            mk = np.isin(pj["nfl_id"].to_numpy(), sel["nfl_id"].to_numpy())
            scen = [(f"rho={r}", r, None) for r in RHOS_2] + [("null_with_mechanical_selection", 0.0, mz[mk])]
            for label, rho, mm in scen:
                C = q4.combineLatent(pos, x, kk, pooled, N_SIM_2, rng)
                U = tau * q4.latentPartial(F, C, rho, rng)
                if mm is not None:
                    U = U + mm[:, None]
                Y = base[:, None] + U + halfMeans(n.astype(int), pool, N_SIM_2, rng)
                e = sc.estimateCarry(x, xErr, Y, np.repeat((sw2 / n)[:, None], N_SIM_2, axis=1), F, rng, nboot=N_BOOT_2)
                rows = sc.wordingRow(e)
                row[label] = {"p_lower95_gt0": float((e["r_lo95"] > 0).mean()), "p_upper95_lt0": float((e["r_hi95"] < 0).mean()),
                              "mean_r_hat": float(e["r"].mean()), "mean_rho_hat": float(np.mean(e["rho"])),
                              "ci95_width_r": float((e["r_hi95"] - e["r_lo95"]).mean()),
                              "p_upper95_lt_0.42": float((e["r_hi95"] < 0.42).mean()),
                              "verdict_row_probs": {sc.ROWS[i]: float((rows == i).mean()) for i in range(len(sc.ROWS))}}
            block[f"k>={k}"] = row
            if cname == "mom_icc":
                print(f"  [{cname}] k>={k} n={len(x)} lam={lam.mean():.2f}: P(lo>0) rho.30 {row['rho=0.3']['p_lower95_gt0']:.2f}, "
                      f".42 {row['rho=0.42']['p_lower95_gt0']:.2f}; width {row['rho=0.42']['ci95_width_r']:.2f}; "
                      f"null {row['rho=0.0']['p_lower95_gt0']:.3f}, mech null {row['null_with_mechanical_selection']['p_lower95_gt0']:.3f}")
        power[cname] = block
    from qe2_gates import partialR

    Fm = sc.designMatrix(pj["combine_position"].to_numpy(), pj["draft_year"].to_numpy())
    mechBlock = {"partial_r_cbar_vs_mechanical_mean": float(partialR(Fm, pj["cbar"].to_numpy(), mech)[0]),
                 "sd_mechanical_mean_over_tau": float(mz.std() / np.sqrt(max(tau2, 1e-12))),
                 "note": "m_i = pooled game-only mean peak of thrown reps at t >= his Combine-only threshold; no own outcome used"}
    return {"estimand": "partial r (position + class FE) between mean tracked Combine top speed and his mean raw-centred "
                        "vertical peak over own_curve late-throw reps; unit = player; population = the 79 with >= k late reps",
            "counts": counts, "reliability_game_only": rel, "overlap_with_all_rep_outcome_game_only": overlap,
            "mechanical_selection": mechBlock, "power": power,
            "n_sim": N_SIM_2, "n_boot_per_sim": N_BOOT_2}


# ---------------------------------------------------------------------------------------------
# Test 3: game speed -> football result on targeted late reps
# ---------------------------------------------------------------------------------------------
def structureBlock(k: pl.DataFrame) -> dict[str, Any]:
    per = k.group_by("nfl_id").len()["len"].to_numpy()
    pg = k.group_by("nfl_id", "game_id").len()["len"].to_numpy()
    ge2 = per[per >= 2]
    return {"n_reps": k.height, "n_players": int(len(per)), "reps_per_player_pct_10_25_50_75_90":
            [float(v) for v in np.percentile(per, [10, 25, 50, 75, 90])], "n_players_ge2": int(len(ge2)),
            "reps_in_players_ge2": int(ge2.sum()), "within_player_df": int(ge2.sum() - len(ge2)),
            "n_games": int(k["game_id"].n_unique()), "n_team_seasons": int(k["team_season"].n_unique()),
            "n_player_seasons": int(k.select("nfl_id", "season").unique().height),
            "share_player_game_cells_with_2plus": float((pg >= 2).mean()), "share_man": float(k["man"].cast(pl.Float64).mean())}


def outcomeMarginals(k: pl.DataFrame, outc: pl.DataFrame) -> dict[str, Any]:
    """Each outcome ALONE: base rate / mean, SD, and MoM variance shares by player and by team-season."""
    from qeA_gates import anovaIcc

    d = k.select(*KEY, "team_season").join(outc, on=KEY, how="left")
    out: dict[str, Any] = {}
    for o in OUTCOMES:
        dd = d.filter(pl.col(o).is_not_null() & pl.col(o).is_not_nan())
        y = dd[o].to_numpy()
        ip = anovaIcc(y, dd["nfl_id"].to_numpy())
        it = anovaIcc(y, dd["team_season"].to_numpy())
        out[o] = {"n": int(len(y)), "mean": float(y.mean()), "sd": float(y.std(ddof=1)),
                  "pct_5_50_95": [float(v) for v in np.percentile(y, [5, 50, 95])],
                  "icc_player": ip["icc"], "icc_team_season": it["icc"], "tau2_player": ip["tau2"], "tau2_team_season": it["tau2"]}
    return out


def outcomePools(k: pl.DataFrame, outc: pl.DataFrame) -> dict[str, np.ndarray]:
    """Standardised, player-centred residual pools of each continuous outcome (heavy tails kept), outcome alone."""
    d = k.select(KEY).join(outc, on=KEY, how="left")
    pools = {}
    for o in ("air_yards", "epa"):
        dd = d.filter(pl.col(o).is_not_null() & pl.col(o).is_not_nan()).with_columns((pl.col(o) - pl.col(o).mean().over("nfl_id")).alias("w"))
        w = dd["w"].to_numpy()
        pools[o] = (w - w.mean()) / w.std()
    return pools


def exposureBlock(k: pl.DataFrame, expo: pl.DataFrame) -> dict[str, Any]:
    """Exposure ALONE: total, between-player and within-player SDs; corr with t_forward and man (no outcome)."""
    d = k.select(*KEY, "t_forward", "man").join(expo, on=KEY, how="left")
    out = {}
    for e in EXPOSURES:
        dd = d.filter(pl.col(e).is_not_null()).with_columns((pl.col(e) - pl.col(e).mean().over("nfl_id")).alias("w"),
                                                            pl.col(e).mean().over("nfl_id").alias("m"))
        x, w = dd[e].to_numpy(), dd["w"].to_numpy()
        ng = dd["nfl_id"].n_unique()
        out[e] = {"n": dd.height, "mean": float(x.mean()), "sd_total": float(x.std(ddof=1)),
                  "sd_within_player": float(np.sqrt((w**2).sum() / max(dd.height - ng, 1))),
                  "sd_between_player_means": float(dd.group_by("nfl_id").agg(pl.col(e).mean())[e].std()),
                  "corr_t_forward": float(np.corrcoef(x, dd["t_forward"].to_numpy())[0, 1]),
                  "corr_man": float(np.corrcoef(x[dd["man"].is_not_null().to_numpy()],
                                                dd.filter(pl.col("man").is_not_null())["man"].cast(pl.Float64).to_numpy())[0, 1])}
    return out


def designs(d: pl.DataFrame) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Nuisance design D and cluster codes for each candidate design (rows of d)."""
    n = d.height
    one = np.ones((n, 1))
    pos = (d["pos"] == "TE").cast(pl.Float64).to_numpy()[:, None]
    tf = d["t_forward"].to_numpy()[:, None]
    man = d["man"].fill_null(False).cast(pl.Float64).to_numpy()[:, None]
    manNa = d["man"].is_null().cast(pl.Float64).to_numpy()[:, None]
    rt = denseFe(d["route"].to_numpy())[:, 1:]
    ctrl = np.column_stack([tf, man, manNa, rt])
    pid = d["nfl_id"].to_numpy()
    ps = (d["nfl_id"].cast(pl.Utf8) + "-" + d["season"].cast(pl.Utf8)).to_numpy()
    ts = d["team_season"].to_numpy()
    return {"D0_pooled_posFE_tf_clusterPlayer": (np.column_stack([one, pos, tf]), pid),
            "D1_playerFE_clusterPlayer": (denseFe(pid), pid),
            "D2_playerFE_controls_clusterTeamSeason": (np.column_stack([denseFe(pid), ctrl]), ts),
            "D3_playerSeasonFE_controls_clusterTeamSeason": (np.column_stack([denseFe(ps), ctrl]), ts)}


def simOutcome(kind: str, d: pl.DataFrame, x: np.ndarray, beta: float, marg: dict[str, Any], pool: np.ndarray | None,
               confounded: bool, rng: np.random.Generator, nsim: int) -> np.ndarray:
    """(rows, nsim) simulated outcome. beta in outcome units per exposure unit."""
    n = d.height
    sdY = float(np.sqrt(marg["mean"] * (1 - marg["mean"]))) if kind == "binary" else marg["sd"]
    tp = float(np.sqrt(max(marg["tau2_player"], 0.0)))
    tt = float(np.sqrt(max(marg["tau2_team_season"], 0.0)))
    pid, ts = d["nfl_id"].to_numpy(), d["team_season"].to_numpy()
    r = CONF_R if confounded else 0.0
    zp, _ = clusterMeanZ(x, pid)
    zt, _ = clusterMeanZ(x, ts)
    lin = beta * (x - x.mean())[:, None] + correlatedEffect(pid, zp, tp, r, nsim, rng) + correlatedEffect(ts, zt, tt, r, nsim, rng)
    if confounded:
        man = d["man"].fill_null(False).cast(pl.Float64).to_numpy()
        tf = d["t_forward"].to_numpy()
        lin = lin + (CONF_MAN_SD * sdY * (man - man.mean()) + CONF_TF_SD * sdY * (tf - tf.mean()) / tf.std())[:, None]
    if kind == "binary":
        return rng.binomial(1, np.clip(marg["mean"] + lin, 0.01, 0.99)).astype(float)
    sdE = float(np.sqrt(max(sdY**2 - tp**2 - tt**2, 0.25 * sdY**2)))
    return marg["mean"] + lin + sdE * pool[rng.integers(0, len(pool), (n, nsim))]


def test3(keys: pl.DataFrame, expo: pl.DataFrame, outc: pl.DataFrame, rng: np.random.Generator) -> dict[str, Any]:
    sets = {"late_targeted": keys.filter(pl.col("own_curve") & pl.col("target")),
            "all_targeted_verticals_D4": keys.filter(pl.col("thrown") & pl.col("target") & ~pl.col("sack_or_scramble"))}
    out: dict[str, Any] = {"estimand": "within-player change in the outcome per 1 yd/s more exposure on a targeted rep "
                                       "(conditional on the target); unit = targeted rep, clustered in players and team-seasons",
                           "assumptions": {"confounded_corr_with_cluster_mean_exposure": CONF_R, "man_shift_outcome_sd": CONF_MAN_SD,
                                           "t_forward_shift_outcome_sd_per_sd": CONF_TF_SD,
                                           "player_and_team_season_effect_sd": "real MoM variance components of each outcome alone"},
                           "n_sim": N_SIM_3}
    for sname, k in sets.items():
        blk: dict[str, Any] = {"structure": structureBlock(k), "outcome_marginals": outcomeMarginals(k, outc),
                               "exposure": exposureBlock(k, expo)}
        st = blk["structure"]
        print(f"T3 {sname}: reps {st['n_reps']}, players {st['n_players']} (>=2: {st['n_players_ge2']}), within df "
              f"{st['within_player_df']}, team-seasons {st['n_team_seasons']}")
        marg = blk["outcome_marginals"]
        pools = outcomePools(k, outc)
        sdC = float(np.sqrt(marg["completion"]["mean"] * (1 - marg["completion"]["mean"])))
        power: dict[str, Any] = {}
        for e in EXPOSURES:
            d = k.join(expo.select(*KEY, e), on=KEY, how="inner").filter(pl.col(e).is_not_null()).sort(KEY)
            x = d[e].to_numpy()
            des = designs(d)
            if sname != "late_targeted":
                des = {"D4_allTargeted_playerFE_controls_clusterTeamSeason": des["D2_playerFE_controls_clusterTeamSeason"]}
            sdW = blk["exposure"][e]["sd_within_player"]
            eb: dict[str, Any] = {"n_reps": d.height}
            for o in OUTCOMES:
                kind = "binary" if o == "completion" else "continuous"
                ob: dict[str, Any] = {}
                for bpp in BETA_COMPLETION_PP:
                    # speed exposures: completion pp per 1 yd/s; ground: same pp per within-player SD as pre-throw peak per 1 yd/s
                    perUnitC = bpp if e != "ground_near_peak" else bpp * blk["exposure"]["peak_prethrow"]["sd_within_player"] / sdW
                    beta = perUnitC if kind == "binary" else perUnitC / sdC * marg[o]["sd"]
                    for conf in (False, True):
                        Y = simOutcome(kind, d, x, beta, marg[o], pools.get(o), conf, rng, N_SIM_3)
                        cell = {}
                        for dn, (D, cl) in des.items():
                            f = clusterSlope(x, D, Y, cl)
                            cell[dn] = {"p_lower95_gt0": float((f["lo"] > 0).mean()), "p_upper95_lt0": float((f["hi"] < 0).mean()),
                                        "mean_b": float(f["b"].mean()), "mean_se": float(f["se"].mean()), "clusters": int(f["G"]),
                                        "mde80_per_unit": float((f["t"] + 0.8416) * np.median(f["se"]))}
                        ob[f"beta_completion_pp_per_ydps={bpp}|{'confounded' if conf else 'clean'}"] = {"beta_outcome_units": beta, **cell}
                eb[o] = ob
            power[e] = eb
        blk["power"] = power
        out[sname] = blk
        pk = power["peak_prethrow"]["completion"]
        for lab in ("beta_completion_pp_per_ydps=0.1|clean", "beta_completion_pp_per_ydps=0.0|confounded"):
            print("   ", lab, {dn: round(v["p_lower95_gt0"], 3) for dn, v in pk[lab].items() if isinstance(v, dict)})
    return out


def test1() -> dict[str, Any]:
    return {"verdict": "feasible; descriptive recount, no power needed; not run here",
            "inputs": "Combine ghost time to 95% of peak (film_queue.ghostTimeToTop on film_queue.meanGhost) and game "
                      "t_forward per rep; no outcome and no game speed beyond the throw time",
            "code": "notebooks/writeup_numbers.py runwayMargins/main (the 7,803 = time_margin_negative_count_excluding_no_pass_"
                    "excuse, reproduces_7803) and film_queue.excuseReason; both hard-wire film_queue.STANCE_ALLOW_S = 0.3, so the "
                    "recount needs one parameterised count: for a in (0.2, 0.3, 0.4, 0.5), count thrown, non-no_pass reps with "
                    "t_forward < ghostTimeToTop + a, over 10,908 and over 9,536 thrown",
            "grid_note": "ghost time and t_forward are both on the 0.1 s frame grid, so 0.1 s allowance steps are resolvable",
            "knock_on": "the own_curve late-throw set used by tests 2 and 3 is the complement at a = 0.3; a different allowance "
                        "changes their rep counts, so the allowance must be fixed before either rule is written"}


def stageSim() -> None:
    from bowl.results import writeResults
    import film_queue as fq

    c = cacheDir()
    keys, expo, peak = (pl.read_parquet(c / f"{n}.parquet") for n in ("keys", "expo", "peak"))
    outc, player = pl.read_parquet(c / "outc.parquet"), pl.read_parquet(c / "player.parquet")
    rng = np.random.default_rng(SEED)
    payload = {"label": LABEL, "question": "Change 1: can the 72% sensitivity, the late-rep carry and the speed-to-result test "
               "answer their question at this sample? Outcome-blind: no Combine feature met a game outcome; no game speed "
               "met completion, air yards or EPA.", "method": __doc__, "seed": SEED,
               "test1_72pct_sensitivity": test1(), "test2_late_rep_carry": test2(keys, peak, player, rng),
               "test3_speed_to_result": test3(keys, expo, outc, rng)}
    print("wrote", writeResults(OUT_NAME, fq._round(payload, 4)).name)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stage", choices=["build", "sim"], required=True)
    stageBuild() if ap.parse_args().stage == "build" else stageSim()


if __name__ == "__main__":
    main()
