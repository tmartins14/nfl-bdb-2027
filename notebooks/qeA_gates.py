"""Item A gates: a football consequence on runway verticals. POST-LOCK, EXPLORATORY. Outcome-blind design check only.

Question (Tyler, 2026-11-21): on the vertical reps where the runway was there, does Combine forty top speed (or Speed Carry)
relate to a football outcome? This file runs ONLY the game-only gates and outcome-blind power simulations that come before any
join. NO Combine feature (cbar, ghost, Speed Carry) is ever placed in the same frame as a real game outcome.

FRAMES (kept apart)
- keys   : rep keys + game-only fields (week, position, t_forward, pass_result, dropback, target) + rep-set membership flags.
           Membership of the own-curve set is computed from his Combine ghost; the ghost value itself is dropped before any
           outcome join, so outcomes only ever see a 0/1 membership flag (needed to define Tyler's rep set at all).
- outc   : player_play outcomes by key (game-only): target, EPA, pass_length, catch, separation_at_pass_forward.
- player : Combine-only per player (position, class, cbar, k, ghost time to 95%) + rep COUNTS per set (no outcome values).
- shareW : per-rep share of Combine peak reached before the throw (game speed / his ghost peak); feature side only.

REP SETS
- own_curve (Tyler's 1,721): thrown (pass_forward exists) and t_forward >= his mean-ghost time to 95% of peak + 0.3 s.
  Equals writeup-numbers runway_margin n_with_throw - negative_all_throws. No excuse rule is applied: the no_pass arm
  "dropback >= 3.5 s and not targeted" selects on the target outcome, so it must not be used to filter outcome reps.
- tpos: thrown and t_forward >= T_pos[position] (results/qe4-tpos.json, Combine-only, committed before Q-E4's gates).
  Q-E4's 1,517 (tpos minus no_pass excuses) is reproduced for reference only.

OUTCOMES (per rep, player_play): target 0/1; EPA per route (play EPA if targeted, else 0); air yards (pass_length | targeted);
catch (pass_result C | targeted); separation_at_pass_forward (all reps with a value).

GATES (game-only)
- Counts: players with >= 5 / 8 / 12 reps per set; reps per player percentiles; targeted reps.
- Reliability: odd vs even week player means, position FE residualised, Pearson, Spearman-Brown, 95% percentile player
  bootstrap (qe4_late_throw.halfReliability); >= 3 units per half (targeted-only outcomes: >= 2 targets per half). Also the
  one-way ANOVA single-rep ICC (position-centred, MoM) with a player bootstrap; it calibrates the simulation.

OUTCOME-BLIND POWER (real feature side, simulated outcomes)
- Latent Combine capacity C by per-position regression calibration (qe4_late_throw.combineLatent); the player's true outcome
  mean u_i = tau * latent partial-correlate of C given position + class FE at rho (qe4_late_throw.latentPartial); tau^2 = the
  real MoM between-player variance. Player means: binary Binomial(n_i, p_pos + u_i)/n_i; continuous mu_pos + u_i + mean of
  n_i draws from the real, player-anonymous pool of within-player-centred rep values (heavy tails kept).
- (a) player-level partial r, players with >= k reps (k 5, 8, 12): speed_carry_stage2.estimateCarry (bootstrap).
- (b) rep-level random-intercept model, all players with >= 1 rep: feasible GLS on player means with weights
  1 / (tau2 + sigmaW2 / n_i) (exact for a random-intercept LMM with a between-player regressor), x = cbar z within position,
  position + class FE, player-cluster sandwich SE (HC1), t(n - p). Checked against a rep-level logistic GEE (independence,
  player clusters) on simulated rep-level target data.
- (c) within-player (changes the estimand): rep-level share of Combine peak reached before the throw, player FE, cluster SE.
- Mechanical selection (own_curve only): g(t) = pooled game-only outcome mean by t_forward bin (no Combine); m_i =
  E_pooled[g(t) | t >= his threshold] (his threshold is Combine-only); the null is re-simulated with m_i added.
Run: BDB_DATA_DIR=<raw> PYTHONPATH=src:notebooks python notebooks/qeA_gates.py --stage build|gates
"""

import argparse
import json
import os
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

import film_queue as fq
import qe4_late_throw as q4

LABEL = "post-lock, exploratory"
OUT_NAME = "football-consequence-gates"
SEED = 20261121
KS = (5, 8, 12)
RHOS = (0.0, 0.15, 0.3, 0.45)
RHO_W = (0.05, 0.1, 0.15)
GATE_REL = 0.3
POWER_BAR = 0.5
N_SIM_A = int(os.environ.get("QEA_NSIM_A", "400"))
N_BOOT_A = int(os.environ.get("QEA_NBOOT_A", "400"))
N_SIM_B = int(os.environ.get("QEA_NSIM_B", "2000"))
N_SIM_GEE = int(os.environ.get("QEA_NSIM_GEE", "200"))
N_BOOT_REL = 1000
MIN_HALF = 3
MIN_HALF_TGT = 2
T_BIN_S = 0.25
KEY = ["game_id", "play_id", "nfl_id"]
OUTCOMES: dict[str, dict[str, str]] = {
    "target": {"kind": "binary", "on": "all", "col": "tgt"},
    "epa_route": {"kind": "continuous", "on": "all", "col": "epa_route"},
    "air_yards": {"kind": "continuous", "on": "targeted", "col": "air"},
    "catch": {"kind": "binary", "on": "targeted", "col": "catch"},
    "separation": {"kind": "continuous", "on": "all", "col": "sep"},
}
SETS = ("own_curve", "tpos")


_POOLED: dict[str, float] = {}


def pooledVar() -> dict[str, float]:
    """speed_carry_stage2.pooledAttemptVar, computed once (Combine-only)."""
    import speed_carry_stage2 as sc

    if not _POOLED:
        _POOLED.update(sc.pooledAttemptVar(sc.featureTable()))
    return _POOLED


def cacheDir() -> Path:
    d = Path(os.environ.get("QEA_CACHE", tempfile.gettempdir())) / "qeA_cache"
    d.mkdir(parents=True, exist_ok=True)
    return d


# ---------------------------------------------------------------------------------------------
# Pure helpers
# ---------------------------------------------------------------------------------------------
def tQuantile975(df: float) -> float:
    """0.975 quantile of Student t (Cornish-Fisher expansion; error < 1e-3 for df >= 10). scipy is not in the venv."""
    z = 1.959963984540054
    return z + (z**3 + z) / (4 * df) + (5 * z**5 + 16 * z**3 + 3 * z) / (96 * df**2) + (3 * z**7 + 19 * z**5 + 17 * z**3 - 15 * z) / (384 * df**3)


def logitClusterFit(X: np.ndarray, y: np.ndarray, grp: np.ndarray, iters: int = 25) -> tuple[np.ndarray, np.ndarray]:
    """Logistic regression by IRLS (= GEE with independence working correlation) and player-cluster sandwich SEs."""
    b = np.zeros(X.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(X @ b)))
        W = p * (1 - p)
        H = X.T @ (X * W[:, None])
        step = np.linalg.solve(H, X.T @ (y - p))
        b += step
        if np.abs(step).max() < 1e-8:
            break
    p = 1 / (1 + np.exp(-(X @ b)))
    Hinv = np.linalg.inv(X.T @ (X * (p * (1 - p))[:, None]))
    ug, inv = np.unique(grp, return_inverse=True)
    S = np.zeros((len(ug), X.shape[1]))
    np.add.at(S, inv, X * (y - p)[:, None])
    G = len(ug)
    V = Hinv @ (S.T @ S) @ Hinv * G / (G - 1)
    return b, np.sqrt(np.diag(V))


def anovaIcc(y: np.ndarray, g: np.ndarray) -> dict[str, float]:
    """One-way random-effects MoM: between-player variance, pooled within variance, single-rep ICC (unbalanced n0)."""
    y = np.asarray(y, dtype=float)
    ug, inv = np.unique(g, return_inverse=True)
    n = np.bincount(inv).astype(float)
    m = np.bincount(inv, y) / n
    N, G = len(y), len(ug)
    ssw = float(((y - m[inv]) ** 2).sum())
    ssb = float((n * (m - y.mean()) ** 2).sum())
    msw, msb = ssw / (N - G), ssb / (G - 1)
    n0 = (N - (n**2).sum() / N) / (G - 1)
    sb2 = (msb - msw) / n0
    return {"tau2": sb2, "sigmaW2": msw, "icc": sb2 / (sb2 + msw) if sb2 + msw > 0 else float("nan")}


def iccBoot(y: np.ndarray, g: np.ndarray, nboot: int, seed: int) -> list[float]:
    """95% percentile player-bootstrap interval of the single-rep ICC."""
    rng = np.random.default_rng(seed)
    ug, inv = np.unique(g, return_inverse=True)
    idx = [np.flatnonzero(inv == j) for j in range(len(ug))]
    out = []
    for _ in range(nboot):
        pick = rng.integers(0, len(ug), len(ug))
        yy = np.concatenate([y[idx[j]] for j in pick])
        gg = np.concatenate([np.full(len(idx[j]), b) for b, j in enumerate(pick)])
        out.append(anovaIcc(yy, gg)["icc"])
    a = np.array(out)
    a = a[np.isfinite(a)]
    return [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))]


def playerReliability(n: np.ndarray, icc: float) -> np.ndarray:
    """Spearman-Brown reliability of a player mean over n reps at single-rep ICC."""
    n = np.asarray(n, dtype=float)
    return n * icc / (1 + (n - 1) * icc) if icc > 0 else np.zeros_like(n)


def withinZ(x: np.ndarray, pos: np.ndarray) -> np.ndarray:
    """x standardised within position (mean 0, SD 1 per position)."""
    z = np.empty(len(x))
    for p in np.unique(pos):
        m = pos == p
        z[m] = (x[m] - x[m].mean()) / x[m].std(ddof=1)
    return z


def glsSlope(X: np.ndarray, Y: np.ndarray, w: np.ndarray, j: int) -> dict[str, np.ndarray]:
    """WLS coefficient j for every column of Y with weights w, player-cluster sandwich SE (HC1) and t(n - p) 95% CI."""
    n, p = X.shape
    Xw = X * w[:, None]
    A = np.linalg.solve(X.T @ Xw, Xw.T)  # p x n
    B = A @ Y
    E = Y - X @ B
    se = np.sqrt((A[j][:, None] ** 2 * E**2).sum(0) * n / (n - p))
    t = tQuantile975(n - p)
    return {"b": B[j], "lo": B[j] - t * se, "hi": B[j] + t * se, "se": se}


def simPlayerMeans(kind: str, n: np.ndarray, base: np.ndarray, U: np.ndarray, pool: np.ndarray | None,
                   rng: np.random.Generator) -> np.ndarray:
    """(players, nsim) simulated player means: binary Binomial(n, clip(base + U)) / n; continuous base + U + pooled noise."""
    if kind == "binary":
        P = np.clip(base[:, None] + U, 0.005, 0.995)
        return rng.binomial(n.astype(int)[:, None], P) / n[:, None]
    from qe2_gates import halfMeans

    return base[:, None] + U + halfMeans(n.astype(int), pool, U.shape[1], rng)


def condMeanAbove(tGrid: np.ndarray, gOfT: np.ndarray, tPool: np.ndarray, thr: float) -> float:
    """Pooled mean of g(t) over thrown reps with t >= thr (the mechanical expected outcome of his rep set under the null)."""
    sel = tPool[tPool >= thr]
    if len(sel) == 0:
        return float("nan")
    ix = np.clip(np.searchsorted(tGrid, sel, side="right") - 1, 0, len(gOfT) - 1)
    return float(gOfT[ix].mean())


# ---------------------------------------------------------------------------------------------
# Stage build: rep keys, Combine-only player table, outcomes (three separate parquet files)
# ---------------------------------------------------------------------------------------------
def stageBuild() -> None:
    import film_meter as fm
    from bowl.paths import rawDataDir, resultsDir

    reps, prim, ft, sc, attempts = fm.buildReps()
    th = json.loads((resultsDir() / "qe4-tpos.json").read_text())["thresholds"]
    rows, shareRows, ttt = [], [], {}
    for r in reps:
        if r.nfl_id not in ttt:
            ttt[r.nfl_id] = fq.ghostTimeToTop(r.ghost_speed)
        ex = fq.excuseReason(r)
        thrown = r.t_forward is not None
        own = thrown and r.t_forward >= ttt[r.nfl_id] + fq.STANCE_ALLOW_S
        tp = thrown and r.t_forward >= th[r.position]["T_pos_s"]
        rows.append((r.play[0], r.play[1], r.nfl_id, r.week, r.season, r.position, r.t_forward, thrown, own, tp,
                     ex == "no_pass", r.pass_result in ("S", "R")))
        if own or tp:
            i = min(int(round(r.t_forward / fq.DT_S)), len(r.game_speed) - 1)
            shareRows.append((r.play[0], r.play[1], r.nfl_id, float(np.max(r.game_speed[: i + 1]) / np.max(r.ghost_speed)), own, tp))
    keys = pl.DataFrame(rows, orient="row", schema={
        "game_id": pl.Int64, "play_id": pl.Int64, "nfl_id": pl.Int64, "week": pl.Int64, "season": pl.Int64, "pos": pl.Utf8,
        "t_forward": pl.Float64, "thrown": pl.Boolean, "own_curve": pl.Boolean, "tpos": pl.Boolean, "no_pass": pl.Boolean,
        "sack_or_scramble": pl.Boolean})
    share = pl.DataFrame(shareRows, orient="row", schema={"game_id": pl.Int64, "play_id": pl.Int64, "nfl_id": pl.Int64,
                                                          "share_peak_pre_throw": pl.Float64, "own_curve": pl.Boolean, "tpos": pl.Boolean})
    player = (prim.select("nfl_id", "combine_position", "draft_year", "cbar", "k")
              .join(pl.DataFrame({"nfl_id": list(ttt), "ghost_ttt_s": list(ttt.values())}), on="nfl_id", how="inner"))
    pp = pl.read_csv(rawDataDir() / "player_play.csv", null_values=["NA"], infer_schema_length=20000,
                     columns=[*KEY, "target", "expected_points_added", "pass_length", "pass_result", "separation_at_pass_forward"])
    outc = keys.select(KEY).join(pp, on=KEY, how="left")
    c = cacheDir()
    keys.write_parquet(c / "keys.parquet")
    share.write_parquet(c / "share.parquet")
    player.write_parquet(c / "player.parquet")
    outc.write_parquet(c / "outc.parquet")
    print("reps", keys.height, "thrown", int(keys["thrown"].sum()), "own_curve", int(keys["own_curve"].sum()),
          "tpos", int(keys["tpos"].sum()), "players", player.height)


# ---------------------------------------------------------------------------------------------
# Stage gates
# ---------------------------------------------------------------------------------------------
def outcomeFrame(keys: pl.DataFrame, outc: pl.DataFrame, setName: str) -> pl.DataFrame:
    """GAME-ONLY rep outcomes for one rep set (keys carry no Combine value: only the 0/1 membership flag)."""
    k = keys.filter(pl.col(setName)).select(*KEY, "week", "pos", "t_forward")
    o = outc.with_columns(
        pl.col("target").fill_null(False).cast(pl.Float64).alias("tgt"),
        pl.when(pl.col("target").fill_null(False)).then(pl.col("expected_points_added")).otherwise(0.0).alias("epa_route"),
        pl.when(pl.col("target").fill_null(False)).then(pl.col("pass_length")).otherwise(None).alias("air"),
        pl.when(pl.col("target").fill_null(False)).then((pl.col("pass_result") == "C").cast(pl.Float64)).otherwise(None).alias("catch"),
        pl.col("separation_at_pass_forward").alias("sep"))
    return k.join(o.select(*KEY, "tgt", "epa_route", "air", "catch", "sep"), on=KEY, how="left")


def gateReliability(df: pl.DataFrame, col: str, targetedOnly: bool) -> dict[str, Any]:
    """Odd/even SB reliability (position FE) and single-rep ICC with player bootstraps; GAME-ONLY."""
    d = df.filter(pl.col(col).is_not_null() & pl.col(col).is_not_nan())
    minHalf = MIN_HALF_TGT if targetedOnly else MIN_HALF
    h = (d.with_columns((pl.col("week") % 2 == 1).alias("odd")).group_by("nfl_id", "pos").agg(
        pl.col(col).filter(pl.col("odd")).mean().alias("yo"), pl.col("odd").sum().alias("no"),
        pl.col(col).filter(~pl.col("odd")).mean().alias("ye"), (~pl.col("odd")).sum().alias("ne"))
         .filter((pl.col("no") >= minHalf) & (pl.col("ne") >= minHalf)).sort("nfl_id"))
    half = (q4.halfReliability(h["yo"].to_numpy(), h["ye"].to_numpy(), h["pos"].to_numpy(), N_BOOT_REL, SEED)
            if h.height >= 10 else {"n_players": h.height, "reliability_SB": float("nan")})
    iccHalf = float("nan")
    if np.isfinite(half["reliability_SB"]) and half["reliability_SB"] > 0:
        rh = half["reliability_SB"] / (2 - half["reliability_SB"])
        nh = float(np.mean(2 / (1 / h["no"].to_numpy() + 1 / h["ne"].to_numpy())))
        iccHalf = rh / (nh - (nh - 1) * rh)
    dc = d.with_columns((pl.col(col) - pl.col(col).mean().over("pos")).alias("yc"))
    y, g = dc["yc"].to_numpy(), dc["nfl_id"].to_numpy()
    icc = anovaIcc(y, g)
    per = d.group_by("nfl_id").len()
    lam = playerReliability(per["len"].to_numpy(), icc["icc"])
    return {"n_reps": d.height, "n_players": per.height, "half_split": half, "min_units_per_half": minHalf,
            "single_rep_icc": icc["icc"], "single_rep_icc_ci95": iccBoot(y, g, 300, SEED + 1), "tau2": icc["tau2"],
            "sigmaW2": icc["sigmaW2"], "icc_implied_by_half_split": iccHalf, "mean_player_reliability_all": float(lam.mean()),
            "mean_player_reliability_by_k": {str(k): float(lam[per["len"].to_numpy() >= k].mean()) for k in KS},
            "gate_passes_on_half_split": bool(np.isfinite(half["reliability_SB"]) and half["reliability_SB"] >= GATE_REL)}


def powerBetween(player: pl.DataFrame, kind: str, tau2: float, sigmaW2: float, base: np.ndarray, pool: np.ndarray | None,
                 mech: np.ndarray | None, rng: np.random.Generator, rhos: tuple[float, ...] = RHOS) -> dict[str, Any]:
    """Designs (a) and (b) for one outcome. player: Combine-only rows with n (rep count for this outcome)."""
    import speed_carry_stage2 as sc

    pos, cls = player["combine_position"].to_numpy(), player["draft_year"].to_numpy()
    x, k, n = player["cbar"].to_numpy(), player["k"].to_numpy().astype(float), player["n"].to_numpy().astype(float)
    pooled = pooledVar()
    F = sc.designMatrix(pos, cls)
    xErr = sc.featureErrorVar(player, pooled)
    xz = withinZ(x, pos)
    X = np.column_stack([F, xz])
    w = 1 / (max(tau2, 1e-9) + sigmaW2 / n)
    tau = np.sqrt(max(tau2, 0.0))
    out: dict[str, Any] = {"n_players_b": int(len(x)), "n_reps": int(n.sum()), "tau": float(tau),
                           "effective_n_sum_reliability": float(playerReliability(n, tau2 / (tau2 + sigmaW2)).sum())}
    for rho in rhos:
        L = q4.combineLatent(pos, x, k, pooled, N_SIM_B, rng)
        U = tau * q4.latentPartial(F, L, rho, rng)
        if mech is not None:
            U = U + mech[:, None]
        Y = simPlayerMeans(kind, n, base, U, pool, rng)
        gb = glsSlope(X, Y, w, X.shape[1] - 1)
        row = {"b_GLS": {"p_lower95_gt0": float((gb["lo"] > 0).mean()), "p_upper95_lt0": float((gb["hi"] < 0).mean()),
                         "mean_slope_per_sd": float(gb["b"].mean()), "ci95_halfwidth": float(((gb["hi"] - gb["lo"]) / 2).mean()),
                         "halfwidth_in_player_sd": float(((gb["hi"] - gb["lo"]) / 2).mean() / tau) if tau > 0 else None}}
        for kk in KS:
            m = n >= kk
            if m.sum() < 15:
                row[f"a_k{kk}"] = {"n_players": int(m.sum()), "skipped": "fewer than 15 players"}
                continue
            Fa = sc.designMatrix(pos[m], cls[m])
            e = sc.estimateCarry(x[m], xErr[m], Y[m][:, :N_SIM_A], np.repeat((sigmaW2 / n[m])[:, None], N_SIM_A, axis=1),
                                 Fa, rng, nboot=N_BOOT_A)
            row[f"a_k{kk}"] = {"n_players": int(m.sum()), "p_lower95_gt0": float((e["r_lo95"] > 0).mean()),
                               "p_upper95_lt0": float((e["r_hi95"] < 0).mean()), "mean_r_hat": float(e["r"].mean()),
                               "ci95_halfwidth": float(((e["r_hi95"] - e["r_lo95"]) / 2).mean())}
        out[f"rho={rho}"] = row
    return out


def oracleCeiling(player: pl.DataFrame, rng: np.random.Generator) -> dict[str, float]:
    """Best case for ANY between-player design on these players: outcome measured without error (reliability 1)."""
    import speed_carry_stage2 as sc

    pos, cls = player["combine_position"].to_numpy(), player["draft_year"].to_numpy()
    x, k = player["cbar"].to_numpy(), player["k"].to_numpy().astype(float)
    pooled = pooledVar()
    F = sc.designMatrix(pos, cls)
    X = np.column_stack([F, withinZ(x, pos)])
    out = {}
    for rho in (0.15, 0.3, 0.45):
        U = q4.latentPartial(F, q4.combineLatent(pos, x, k, pooled, N_SIM_B, rng), rho, rng)
        g = glsSlope(X, U, np.ones(len(x)), X.shape[1] - 1)
        out[f"rho={rho}"] = float((g["lo"] > 0).mean())
    return out


def requiredReliability(player: pl.DataFrame, rng: np.random.Generator,
                        grid: tuple[float, ...] = (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8)) -> dict[str, float]:
    """Design (b) P(lower95 > 0) at rho 0.3 when the outcome's mean player reliability (at these real rep counts) is lam:
    Gaussian rep noise, ICC solved so mean_i n_i ICC / (1 + (n_i - 1) ICC) = lam."""
    n = player["n"].to_numpy().astype(float)
    out = {}
    for lam in grid:
        lo, hi = 1e-6, 0.999
        for _ in range(100):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if playerReliability(n, mid).mean() < lam else (lo, mid)
        icc = (lo + hi) / 2
        pool = rng.standard_normal(20000)
        r = powerBetween(player, "continuous", icc / (1 - icc), 1.0, np.zeros(len(n)), pool, None, rng, rhos=(0.3,))
        out[f"lam={lam}"] = r["rho=0.3"]["b_GLS"]["p_lower95_gt0"]
    return out


def geeValidation(keysSet: pl.DataFrame, player: pl.DataFrame, base: float, tau2: float, rho: float,
                  rng: np.random.Generator) -> dict[str, Any]:
    """Rep-level check of design (b): logistic GEE (independence working correlation, player-cluster sandwich, t(G - 1))
    on simulated rep-level targets, against the GLS-on-means approximation. statsmodels is not in the venv, so the
    exchangeable GEE is not fitted; independence weights players by reps, so it is the less efficient of the two."""
    import speed_carry_stage2 as sc

    pos, cls = player["combine_position"].to_numpy(), player["draft_year"].to_numpy()
    x, k, n = player["cbar"].to_numpy(), player["k"].to_numpy().astype(float), player["n"].to_numpy().astype(int)
    pooled = pooledVar()
    F = sc.designMatrix(pos, cls)
    X = np.column_stack([F, withinZ(x, pos)])
    grp = np.repeat(np.arange(len(x)), n)
    Xr = X[grp]
    tau = np.sqrt(max(tau2, 0.0))
    tcrit = tQuantile975(len(x) - 1)
    hits, ok = 0, 0
    for _ in range(N_SIM_GEE):
        L = q4.combineLatent(pos, x, k, pooled, 1, rng)
        u = tau * q4.latentPartial(F, L, rho, rng)[:, 0]
        y = rng.binomial(1, np.clip(base + u, 0.005, 0.995)[grp]).astype(float)
        try:
            b, se = logitClusterFit(Xr, y, grp)
        except np.linalg.LinAlgError:
            continue
        ok += 1
        hits += int(b[-1] - tcrit * se[-1] > 0)
    return {"model": "logit GEE, independence, cluster sandwich", "rho": rho, "n_sim": N_SIM_GEE, "n_converged": ok,
            "p_lower95_gt0": hits / ok if ok else None}


def powerWithin(share: pl.DataFrame, kind: str, sigmaW2: float, base: float, pool: np.ndarray | None,
                rng: np.random.Generator, nsim: int = 1000) -> dict[str, Any]:
    """Design (c): rep-level share of Combine peak reached before the throw, within player (player FE), cluster SE.

    Outcome y_ij = a_i + rho_w * sqrt(sigmaW2) * s_ij(within-z) + sqrt(1 - rho_w^2) * noise; rho_w is the within-player
    rep-level correlation. Real s_ij values (feature side); noise from the pooled within-player pool (continuous) or
    Bernoulli at the pooled rate (binary, linear probability)."""
    g = share["nfl_id"].to_numpy()
    s = share["share_peak_pre_throw"].to_numpy()
    ug, inv = np.unique(g, return_inverse=True)
    sc_ = s - (np.bincount(inv, s) / np.bincount(inv))[inv]
    sz = sc_ / sc_.std()
    N, G = len(s), len(ug)
    out: dict[str, Any] = {"n_reps": int(N), "n_players": int(G), "effective_n_reps_minus_players": int(N - G),
                           "within_sd_share": float(sc_.std()), "between_sd_share": float((np.bincount(inv, s) / np.bincount(inv)).std())}
    tcrit = tQuantile975(G - 1)
    for rw in (0.0, *RHO_W):
        if kind == "binary":
            p = np.clip(base + rw * np.sqrt(base * (1 - base)) * sz[:, None] * np.ones((1, nsim)), 0.005, 0.995)
            Y = rng.binomial(1, p).astype(float)
        else:
            e = pool[rng.integers(0, len(pool), (N, nsim))] / np.sqrt(sigmaW2)
            Y = rw * sz[:, None] + np.sqrt(1 - rw**2) * e
        Yc = Y - (np.vstack([np.bincount(inv, Y[:, j]) for j in range(nsim)]).T / np.bincount(inv)[:, None])[inv]
        sxx = (sz**2).sum()
        b = (sz @ Yc) / sxx
        E = Yc - sz[:, None] * b
        clus = np.vstack([np.bincount(inv, sz * E[:, j]) for j in range(nsim)]).T  # G x nsim
        se = np.sqrt((clus**2).sum(0) * G / (G - 1)) / sxx
        out[f"rho_w={rw}"] = {"p_lower95_gt0": float((b - tcrit * se > 0).mean()), "p_upper95_lt0": float((b + tcrit * se < 0).mean())}
    return out


def stageGates() -> None:
    import speed_carry_stage2 as sc
    from bowl.results import writeResults

    c = cacheDir()
    keys, outc = pl.read_parquet(c / "keys.parquet"), pl.read_parquet(c / "outc.parquet")
    player0, share = pl.read_parquet(c / "player.parquet"), pl.read_parquet(c / "share.parquet")
    rng = np.random.default_rng(SEED)

    thrownN = int(keys["thrown"].sum())
    counts: dict[str, Any] = {
        "n_vertical_reps": keys.height, "n_thrown": thrownN,
        "own_curve_reps": int(keys["own_curve"].sum()), "own_curve_equals_1721": int(keys["own_curve"].sum()) == 1721,
        "tpos_reps_thrown": int(keys["tpos"].sum()),
        "tpos_minus_no_pass_reproduces_qe4_1517": int((keys["tpos"] & ~keys["no_pass"]).sum()),
        "both_sets": int((keys["own_curve"] & keys["tpos"]).sum())}
    for sname in SETS:
        s = keys.filter(pl.col(sname))
        counts[f"{sname}_no_pass_excused"] = int(s["no_pass"].sum())
        counts[f"{sname}_sack_or_scramble"] = int(s["sack_or_scramble"].sum())

    # Combine-only: how much does the own-curve threshold depend on the feature?
    posA, clsA = player0["combine_position"].to_numpy(), player0["draft_year"].to_numpy()
    Fc = sc.designMatrix(posA, clsA)
    from qe2_gates import partialR

    combineOnly = {"partial_r_cbar_vs_ghost_time_to_95": float(partialR(Fc, player0["cbar"].to_numpy(), player0["ghost_ttt_s"].to_numpy())[0]),
                   "ghost_time_to_95_sd_s_by_position": {p: float(player0.filter(pl.col("combine_position") == p)["ghost_ttt_s"].std())
                                                          for p in ("WR", "TE")}}
    print("combine-only partial r(cbar, ghost time to 95%):", round(combineOnly["partial_r_cbar_vs_ghost_time_to_95"], 3))

    results: dict[str, Any] = {}
    for sname in SETS:
        df = outcomeFrame(keys, outc, sname)
        per = df.group_by("nfl_id").agg(pl.len().alias("n"), pl.col("tgt").sum().alias("n_tgt"))
        nn = per["n"].to_numpy()
        setOut: dict[str, Any] = {"counts": {
            "n_reps": df.height, "n_targeted": int(df["tgt"].sum()), "n_players_any": per.height,
            **{f"n_players_ge{k}": int((nn >= k).sum()) for k in KS},
            "reps_per_player_pct_10_25_50_75_90": [float(v) for v in np.percentile(nn, [10, 25, 50, 75, 90])],
            "targets_per_player_median": float(per["n_tgt"].median()),
            "n_sep_nonnull": int(df["sep"].is_not_null().sum())}}
        print(sname, setOut["counts"]["n_reps"], "reps, targeted", setOut["counts"]["n_targeted"], "players >=5/8/12",
              [setOut["counts"][f"n_players_ge{k}"] for k in KS])

        # pooled game-only g(t) for the mechanical-selection check (own_curve only)
        thrown = outcomeFrame(keys.with_columns(pl.col("thrown").alias("all_thrown")), outc, "all_thrown")
        for oname, spec in OUTCOMES.items():
            col, targetedOnly = spec["col"], spec["on"] == "targeted"
            rel = gateReliability(df, col, targetedOnly)
            d = df.filter(pl.col(col).is_not_null() & pl.col(col).is_not_nan())
            pn = d.group_by("nfl_id").agg(pl.len().alias("n"))
            pl_ = player0.join(pn, on="nfl_id", how="inner").sort("nfl_id")  # Combine-only + counts
            posM = d.group_by("pos").agg(pl.col(col).mean().alias("m"))
            baseMap = dict(posM.rows())
            base = np.array([baseMap[p] for p in pl_["combine_position"].to_list()])
            pool = None
            if spec["kind"] == "continuous":
                pool = d.with_columns((pl.col(col) - pl.col(col).mean().over("nfl_id")).alias("w"))["w"].to_numpy()
                pool = pool * np.sqrt(len(pool) / max(len(pool) - pn.height, 1))
            entry: dict[str, Any] = {"reliability": rel}
            print(f"  {oname}: half-split SB {rel['half_split']['reliability_SB']:.2f} (n {rel['half_split']['n_players']}), "
                  f"ICC {rel['single_rep_icc']:.3f}, mean player rel {rel['mean_player_reliability_all']:.2f}")
            if rel["tau2"] > 0:
                entry["power"] = powerBetween(pl_, spec["kind"], rel["tau2"], rel["sigmaW2"], base, pool, None, rng)
                p = entry["power"]["rho=0.3"]
                print(f"    rho .3: b P(lo>0) {p['b_GLS']['p_lower95_gt0']:.2f}; a k5/8/12 "
                      + " ".join(f"{p[f'a_k{k}'].get('p_lower95_gt0', float('nan')):.2f}" for k in KS))
                ih = rel["icc_implied_by_half_split"]
                if np.isfinite(ih) and ih > rel["single_rep_icc"]:
                    t2o = ih * rel["sigmaW2"] / (1 - ih)
                    entry["power_optimistic_half_split_calibration"] = {"icc": ih, **powerBetween(
                        pl_, spec["kind"], t2o, rel["sigmaW2"], base, pool, None, rng, rhos=(0.3,))}
                    print(f"    optimistic (ICC {ih:.3f}) rho .3: b P(lo>0) "
                          f"{entry['power_optimistic_half_split_calibration']['rho=0.3']['b_GLS']['p_lower95_gt0']:.2f}")
                if sname == "own_curve":
                    # mechanical selection: g(t) pooled by t bin among ALL thrown reps of the position (game-only)
                    tt = thrown.filter(pl.col(col).is_not_null() & pl.col(col).is_not_nan())
                    mech = np.empty(pl_.height)
                    for p_ in ("WR", "TE"):
                        sub = tt.filter(pl.col("pos") == p_)
                        tv, yv = sub["t_forward"].to_numpy(), sub[col].to_numpy()
                        grid = np.arange(np.floor(tv.min() / T_BIN_S) * T_BIN_S, tv.max() + T_BIN_S, T_BIN_S)
                        bi = np.clip(np.searchsorted(grid, tv, side="right") - 1, 0, len(grid) - 1)
                        gOfT = np.array([yv[bi == j].mean() if (bi == j).sum() >= 20 else np.nan for j in range(len(grid))])
                        gOfT = np.where(np.isfinite(gOfT), gOfT, np.nanmean(yv))
                        m = (pl_["combine_position"] == p_).to_numpy()
                        thr = pl_["ghost_ttt_s"].to_numpy()[m] + fq.STANCE_ALLOW_S
                        mech[m] = [condMeanAbove(grid, gOfT, tv, t) for t in thr]
                    mz = mech - np.array([mech[(pl_["combine_position"] == p).to_numpy()].mean() for p in pl_["combine_position"].to_list()])
                    Fm = sc.designMatrix(pl_["combine_position"].to_numpy(), pl_["draft_year"].to_numpy())
                    entry["mechanical_selection"] = {
                        "partial_r_cbar_vs_mechanical_mean": float(partialR(Fm, pl_["cbar"].to_numpy(), mech)[0]),
                        "sd_mechanical_mean_over_tau": float(mz.std() / np.sqrt(rel["tau2"])),
                        "null_with_mechanical": powerBetween(pl_, spec["kind"], rel["tau2"], rel["sigmaW2"], base, pool, mz, rng,
                                                             rhos=(0.0,))["rho=0.0"]}
                    print(f"    mechanical null: b P(lo>0) {entry['mechanical_selection']['null_with_mechanical']['b_GLS']['p_lower95_gt0']:.3f},"
                          f" P(hi<0) {entry['mechanical_selection']['null_with_mechanical']['b_GLS']['p_upper95_lt0']:.3f}")
            else:
                entry["power"] = "no between-player variance measured (MoM tau2 <= 0): any between-player design has power ~ alpha/2"
            if oname in ("target", "separation"):
                sh = share.filter(pl.col(sname)).join(d.select(KEY), on=KEY, how="semi")  # semi-join on keys: no outcome values
                entry["within_player_design_c"] = powerWithin(sh, spec["kind"], rel["sigmaW2"], float(d[col].mean()), pool, rng)
                print("    within (c):", {k: v["p_lower95_gt0"] for k, v in entry["within_player_design_c"].items() if k.startswith("rho_w")})
            setOut[oname] = entry
        if sname == "own_curve":
            per1 = player0.join(df.group_by("nfl_id").agg(pl.len().alias("n")), on="nfl_id").sort("nfl_id")
            setOut["oracle_ceiling_p_lower95_gt0_reliability1"] = oracleCeiling(per1, rng)
            setOut["design_b_power_at_rho0.3_by_mean_player_reliability"] = requiredReliability(per1, rng)
            print("required reliability grid:", setOut["design_b_power_at_rho0.3_by_mean_player_reliability"])
            r = setOut["target"]["reliability"]
            setOut["gee_validation_target"] = geeValidation(df, per1, float(df["tgt"].mean()), r["tau2"], 0.3, rng)
            print("oracle:", setOut["oracle_ceiling_p_lower95_gt0_reliability1"], "GEE check:", setOut["gee_validation_target"])
        results[sname] = setOut

    payload = {"label": LABEL, "question": "Item A: football consequence on runway verticals. Game-only gates and outcome-blind "
               "power only; no Combine feature has met a real game outcome.", "method": __doc__, "seed": SEED,
               "n_sim": {"a": N_SIM_A, "a_boot": N_BOOT_A, "b": N_SIM_B, "gee": N_SIM_GEE}, "counts": counts,
               "combine_only": combineOnly, "by_set": results}
    print("wrote", writeResults(OUT_NAME, payload).name)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stage", choices=["build", "gates"], required=True)
    stageBuild() if ap.parse_args().stage == "build" else stageGates()


if __name__ == "__main__":
    main()
