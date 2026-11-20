"""Q-E2 Step 1 (gates only): outcome reliability, covariates and an outcome-blind power simulation. POST-LOCK, EXPLORATORY.

Implements Step 1 of "Rule for Q-E2" in docs/task-history/2026-11-20-phase-e-build.md (approved by Tyler 2026-11-20).
Nothing here joins a speed quantity (game peak speed, the #11 outcome, Combine speed) to a REAL production number.

OUTCOME-BLIND DESIGN
- The production side (rec_yards, targets) is built from route KEYS only (speed_carry_stage2.verticalRoutes(withValues=False)),
  and is used only for its own half-week reliability and its own distribution.
- The speed side (#11 route z, Combine forty top speed) is built separately and only ever meets SIMULATED outcomes.
- The real production numbers enter the simulation only as (a) a pooled, player-anonymous pool of within-player-centred
  per-route yards (the noise distribution), and (b) one scalar, the measured half-week reliability.
- The game-only-adjusted reliability (used to calibrate the simulation) adjusts for position FE, route shares and team passing
  only: no Combine measurement, no pick and no class, so no Combine feature touches a real outcome.

POPULATION: the 79 WR/TE of #11 (speed_carry_stage2.population; prereg_lock.readLock + requireHash on carry_idset_sha256;
requireLocked is deliberately NOT called). Route set: the #11 pinned vertical routes (GO/POST/CORNER/WHEEL, REG, not nullified,
tracked >= 2 s, vmax_route defined).

OUTCOMES (per player, equal weight)
- vYPRR = sum(rec_yards) / vertical routes. rec_yards null -> 0 (incompletions, INT, sacks, untargeted). Negatives kept.
- vertical target rate = targets / vertical routes.
- yards per vertical target = sum(rec_yards) / targets (players with >= 1 target in each half for its reliability).
- DPI: an ACCEPTED defensive pass interference is coded play_nullified_by_penalty = 'Y' in player_play, so those routes are
  already outside the #11 route set (they drop out rather than count 0). Their count is reported, as are declined-DPI
  completions that stay in with their catch yards.
- Half-week reliability: odd vs even week, players with >= MIN_HALF_ROUTES routes in each half; Pearson r of the halves,
  Spearman-Brown, 95% percentile player bootstrap (NBOOT, SEED). Gate: SB >= GATE.

COVARIATES (E2a/E2b design): position FE, class FE, log pick (undrafted = 260) + undrafted flag, NGS athleticism score
(missing filled with the position mean of the analysed players, plus a missing flag), route shares GO/POST/CORNER (WHEEL is the
reference; the four sum to 1), and route-weighted team-season pass yards per dropback excluding his own targets.
- Dropback (recorded choice): a REG, non-nullified play whose play-level pass_result is C, I, IN, S or R (complete, incomplete,
  interception, sack, scramble). Yards: pre_penalty_yards_gained (so penalty yards never count, matching the outcome's DPI rule).
- Offence: possession_team. Excluding his own: every dropback on which he was the target (any route) leaves both numerator and
  denominator of his team-season. Route-weighted: weights are his #11 vertical routes per (team_abbr, season).
- player_play holds plays with at least one Combine-tracked player, so team totals are over those plays (~all, not every play).

SIMULATION (outcome-blind; the X side is real, outcomes are simulated)
- Latent speed trait T: regression calibration on his real all-route #11 mean xbar: prior mean F b, between-player variance
  tau2 = residual variance of xbar on F minus mean error variance (pooled within-player route-z variance / n). T | xbar is drawn
  per replicate. The real odd-week and even-week #11 means are the estimator's X (never re-simulated).
- Latent production P = s (r zT_perp + sqrt(1 - r^2) u), zT_perp = T residualised on F and standardised: r is the latent PARTIAL
  correlation with the speed trait. E2b uses the latent Combine capacity C (speed_carry_sim regression calibration) instead.
- Observed half vYPRR = P + mean of n_half draws from the real pooled route-yard noise pool. s^2 is set (calibrateSignalVar,
  1,000-replicate pilot) so the MEAN simulated half-week correlation equals the measured one (the LOWER of raw and
  game-only-adjusted, i.e. conservative). E2a_primary_at_raw_reliability repeats the primary at the raw value (optimistic).
- INFO_E2a_target_rate (not in the rule, decides nothing): E2a with vertical target rate, noise from the pooled target indicator.
- Estimators: E2a = mean of partial r(odd #11, even vYPRR | F) and partial r(even #11, odd vYPRR | F); E2b = partial
  r(Combine forty top speed, full vYPRR | F); WR-only = E2a on WRs (no position FE). 95% percentile player bootstrap; every draw
  refits F. Rows: P1 lower > 0; P2 covers 0, upper >= 0.3; P3 covers 0, upper < 0.3; P4 upper < 0.
- Not simulated: the window coupling the cross-fit removes (no coupling exists in the simulated data), the untargeted-speed and
  same-route sensitivities, and the decomposition outcomes.
Run: TMPDIR=<cache dir> BDB_DATA_DIR=<raw dir> python notebooks/qe2_gates.py  ->  results/qe2-gates.json
"""

import os
import sys
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))

LABEL = "post-lock, exploratory; outcome-blind gates"
OUT_NAME = "qe2-gates"
SEED = 20261118
NBOOT = 2000
GATE = 0.3
DECIDE_BAR = 0.5
STRONG = 0.3
MIN_HALF_ROUTES = 3  # reframe_deployment_check.MIN_HALF_VERT
MIN_HALF_TARGETS = 1
DROPBACK = ("C", "I", "IN", "S", "R")
SHARE_ROUTES = ("GO", "POST", "CORNER")  # WHEEL is the reference category
LATENT_R = (0.0, 0.15, 0.3, 0.45)
NSIM = int(os.environ.get("QE2_NSIM", "1000"))
NBOOT_SIM = int(os.environ.get("QE2_NBOOT_SIM", "2000"))
E2A_ROWS = {
    "P1": "lower95 > 0",
    "P2": "interval covers 0, upper95 >= 0.3",
    "P3": "interval covers 0, upper95 < 0.3",
    "P4": "upper95 < 0",
}
E2B_ROWS = {"E2b_relates": "lower95 > 0", "E2b_not_shown": "otherwise"}


# ---------------------------------------------------------------------------------------------
# Pure functions
# ---------------------------------------------------------------------------------------------
def spearmanBrown(r: float) -> float:
    """Step a half-test correlation up to full length."""
    return 2 * r / (1 + r) if r > -1 else float("nan")


def outcomeRatios(yards: np.ndarray, targets: np.ndarray, routes: np.ndarray) -> dict[str, np.ndarray]:
    """vYPRR, target rate and yards per target from per-player totals (yards per target is nan with 0 targets)."""
    yards, targets, routes = (np.asarray(a, dtype=float) for a in (yards, targets, routes))
    with np.errstate(divide="ignore", invalid="ignore"):
        ypt = np.where(targets > 0, yards / np.where(targets > 0, targets, 1), np.nan)
    return {"vyprr": yards / routes, "tgt_rate": targets / routes, "ypt": ypt}


def splitHalfReliability(a: np.ndarray, b: np.ndarray, seed: int = SEED, nboot: int = NBOOT) -> dict[str, Any]:
    """Pearson r of two aligned half scores, its Spearman-Brown step-up and a 95% percentile player bootstrap of the SB value."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    n = len(a)

    def sb(ix: np.ndarray) -> float:
        if np.std(a[ix]) == 0 or np.std(b[ix]) == 0:
            return float("nan")
        return spearmanBrown(float(np.corrcoef(a[ix], b[ix])[0, 1]))

    rHalf = float(np.corrcoef(a, b)[0, 1]) if n >= 3 else float("nan")
    rng = np.random.default_rng(seed)
    draws = np.array([sb(rng.integers(0, n, n)) for _ in range(nboot)]) if n >= 3 else np.array([np.nan])
    ok = draws[np.isfinite(draws)]
    ci = [float(np.percentile(ok, 2.5)), float(np.percentile(ok, 97.5))] if len(ok) else [float("nan")] * 2
    return {"n_players": int(n), "r_half": rHalf, "reliability_SB": spearmanBrown(rHalf), "ci95_SB": ci,
            "n_boot_used": len(ok)}


def residualize(F: np.ndarray, M: np.ndarray) -> np.ndarray:
    """OLS residuals of every column of M on F."""
    B, *_ = np.linalg.lstsq(F, M, rcond=None)
    return M - F @ B


def partialR(F: np.ndarray, x: np.ndarray, Y: np.ndarray) -> np.ndarray:
    """Partial correlation of x with each column of Y given the design F (F includes the intercept)."""
    Y = np.asarray(Y, dtype=float).reshape(len(x), -1)
    R = residualize(F, np.column_stack([x, Y]))
    xr, Yr = R[:, 0], R[:, 1:]
    return (xr @ Yr) / np.sqrt((xr**2).sum() * (Yr**2).sum(0))


def crossFitR(F: np.ndarray, xOdd: np.ndarray, xEven: np.ndarray, yOdd: np.ndarray, yEven: np.ndarray) -> np.ndarray:
    """E2a: mean of partial r(odd-week speed, even-week outcome) and partial r(even-week speed, odd-week outcome)."""
    return (partialR(F, xOdd, yEven) + partialR(F, xEven, yOdd)) / 2


def leaveOwnOut(teamYards: np.ndarray, teamDropbacks: np.ndarray, ownYards: np.ndarray, ownDropbacks: np.ndarray) -> np.ndarray:
    """Team-season yards per dropback with his own targeted dropbacks removed from numerator and denominator."""
    den = np.asarray(teamDropbacks, dtype=float) - np.asarray(ownDropbacks, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(den > 0, (np.asarray(teamYards, dtype=float) - np.asarray(ownYards, dtype=float)) / den, np.nan)


def e2aRow(lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    """Wording row index (0 = P1 ... 3 = P4) for each interval; mutually exclusive and exhaustive."""
    lo, hi = np.asarray(lo), np.asarray(hi)
    return np.where(lo > 0, 0, np.where(hi < 0, 3, np.where(hi >= STRONG, 1, 2))).astype(int)


def halfMeans(n: np.ndarray, pool: np.ndarray, nsim: int, rng: np.random.Generator) -> np.ndarray:
    """(players, nsim) means of n_i draws (with replacement) from pool: the simulated per-player half noise."""
    n = np.asarray(n, dtype=int)
    draws = pool[rng.integers(0, len(pool), size=(int(n.sum()), nsim))]
    starts = np.concatenate([[0], np.cumsum(n)[:-1]])
    return np.add.reduceat(draws, starts, axis=0) / n[:, None]


def signalVarForReliability(noiseOdd: float, noiseEven: float, rhoHalf: float) -> float:
    """Signal variance s2 with s2 / sqrt((s2 + noiseOdd)(s2 + noiseEven)) = rhoHalf (0 < rhoHalf < 1), by bisection."""
    if not 0 < rhoHalf < 1:
        raise ValueError(f"rhoHalf must be in (0, 1), got {rhoHalf}")
    f = lambda s2: s2 / np.sqrt((s2 + noiseOdd) * (s2 + noiseEven)) - rhoHalf
    lo, hi = 0.0, 1.0
    while f(hi) < 0:
        hi *= 2
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) < 0 else (lo, mid)
    return (lo + hi) / 2


def calibrateSignalVar(no: np.ndarray, ne: np.ndarray, pool: np.ndarray, rhoHalf: float, rng: np.random.Generator,
                       npilot: int = 1000) -> tuple[float, float]:
    """Signal variance whose MEAN simulated half-week correlation (heavy-tailed pool noise, these route counts) equals rhoHalf.

    The closed form (signalVarForReliability) is the starting bracket; with skewed noise the typical sample correlation sits
    above the population one, so the pilot (common random numbers, monotone in s2) corrects it. Returns (s2, closed-form s2)."""
    no, ne = np.asarray(no, dtype=int), np.asarray(ne, dtype=int)
    vp = float(pool.var())
    s0 = signalVarForReliability(vp * float((1 / no).mean()), vp * float((1 / ne).mean()), rhoHalf)
    Z = rng.standard_normal((len(no), npilot))
    No, Ne = halfMeans(no, pool, npilot, rng), halfMeans(ne, pool, npilot, rng)

    def meanCorr(s2: float) -> float:
        A, B = np.sqrt(s2) * Z + No, np.sqrt(s2) * Z + Ne
        A, B = A - A.mean(0), B - B.mean(0)
        return float(((A * B).sum(0) / np.sqrt((A**2).sum(0) * (B**2).sum(0))).mean())

    lo, hi = 0.0, 4 * s0
    while meanCorr(hi) < rhoHalf:
        hi *= 2
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if meanCorr(mid) < rhoHalf else (lo, mid)
    return (lo + hi) / 2, s0


def latentPartial(F: np.ndarray, L: np.ndarray, r: float, rng: np.random.Generator) -> np.ndarray:
    """Unit-variance latent outcome with partial correlation r to each column of the latent trait L given F."""
    Z = residualize(F, L)
    Z = (Z - Z.mean(0)) / Z.std(0)
    return r * Z + np.sqrt(1 - r**2) * rng.standard_normal(Z.shape)


def bootInterval(F: np.ndarray, cols: np.ndarray, stat: str, rng: np.random.Generator, nboot: int) -> tuple[np.ndarray, np.ndarray]:
    """95% percentile player-bootstrap bounds for each simulated column. cols = [xOdd, xEven, Yodd(nsim), Yeven(nsim)] for
    stat 'crossfit', or [x, Y(nsim)] for stat 'plain'; every draw refits F."""
    n = len(F)
    m = (cols.shape[1] - 2) // 2 if stat == "crossfit" else cols.shape[1] - 1
    out = np.empty((nboot, m))
    for b in range(nboot):
        ix = rng.integers(0, n, n)
        R = residualize(F[ix], cols[ix])
        if stat == "crossfit":
            xo, xe, Yo, Ye = R[:, 0], R[:, 1], R[:, 2:2 + m], R[:, 2 + m:]
            ro = (xo @ Ye) / np.sqrt((xo**2).sum() * (Ye**2).sum(0))
            re_ = (xe @ Yo) / np.sqrt((xe**2).sum() * (Yo**2).sum(0))
            out[b] = (ro + re_) / 2
        else:
            x, Y = R[:, 0], R[:, 1:]
            out[b] = (x @ Y) / np.sqrt((x**2).sum() * (Y**2).sum(0))
    return np.percentile(out, 2.5, axis=0), np.percentile(out, 97.5, axis=0)


def qe2Decision(reliability: dict[str, float], pLowerAt03: float) -> dict[str, Any]:
    """The rule's Step-1 decision: each outcome passes at SB >= GATE; the primary goes to Tyler if P(lower > 0 | r = 0.3) < 0.5."""
    passes = {k: bool(np.isfinite(v) and v >= GATE) for k, v in reliability.items()}
    toTyler = bool(pLowerAt03 < DECIDE_BAR)
    if not passes.get("vyprr", False):
        primary = "not run: vYPRR is too noisy to test"
    elif toTyler:
        primary = "Tyler decides"
    else:
        primary = "run Step 2 (gates passed)"
    return {"reliability_passes": passes, "too_noisy_to_test": [k for k, ok in passes.items() if not ok],
            "p_lower95_gt0_at_r0p3": pLowerAt03, "power_trigger_lt_0p5": toTyler, "primary_decision": primary}


# ---------------------------------------------------------------------------------------------
# Data side
# ---------------------------------------------------------------------------------------------
def loadSides() -> dict[str, Any]:
    """Population, production table (route keys only), speed table (#11 z) and covariates. They never share a frame."""
    import speed_carry_stage2 as sc
    from prereg_lock import readLock, requireHash
    from reframe_game_structure import KEY

    raw = sc.RAW
    ft = sc.featureTable()
    pooled = sc.pooledAttemptVar(ft)
    keysAll = sc.verticalRoutes(withValues=False)
    counts = sc.routeCounts(keysAll)
    prim = sc.population(ft, counts)
    requireHash(readLock(), "carry_idset_sha256", sc.idsetSha(prim["nfl_id"].to_list()))
    ids = prim.select("nfl_id")
    weeks = pl.read_csv(raw / "games.csv", null_values=["NA"], columns=["game_id", "week"])
    pp = pl.read_csv(raw / "player_play.csv", null_values=["NA"], infer_schema_length=20000,
                     columns=[*KEY, "team_abbr", "possession_team", "pass_result", "pre_penalty_yards_gained", "target",
                              "rec_yards", "play_description", "play_nullified_by_penalty", "route_ran"])
    games = pl.read_csv(raw / "games.csv", null_values=["NA"], columns=["game_id", "season", "season_type"])

    # --- production side: keys only, no speed value
    keys = (keysAll.filter(pl.col("long_enough") & pl.col("vr_ok")).join(ids, on="nfl_id")
            .select(*KEY, "route_ran", "season", "combine_position").join(weeks, on="game_id"))
    prod = keys.join(pp.select(*KEY, "team_abbr", "target", "rec_yards", "play_description"), on=KEY, how="left")
    dpiDeclined = int(prod.filter(pl.col("play_description").str.contains("Defensive Pass Interference, declined")).height)
    dpiAcceptedIn = int(prod.filter(pl.col("play_description").str.contains("Defensive Pass Interference")
                                    & ~pl.col("play_description").str.contains("Defensive Pass Interference, declined")).height)
    nullDpi = (pp.join(games.filter(pl.col("season_type") == "REG").select("game_id"), on="game_id").join(ids, on="nfl_id")
               .filter((pl.col("play_nullified_by_penalty") == "Y")
                       & pl.col("play_description").str.contains("Defensive Pass Interference")
                       & ~pl.col("play_description").str.contains("Defensive Pass Interference, declined")))
    nonTargetYards = int(prod.filter(~pl.col("target").fill_null(False) & pl.col("rec_yards").is_not_null()).height)
    prod = prod.with_columns(pl.col("rec_yards").fill_null(0).cast(pl.Float64).alias("yds"),
                             pl.col("target").fill_null(False).cast(pl.Float64).alias("tgt"),
                             (pl.col("week") % 2 == 1).alias("odd"))

    # --- covariates (game-only + Combine-side meta)
    plays = (pp.filter(pl.col("play_nullified_by_penalty") != "Y").unique(subset=["game_id", "play_id"])
             .join(games.filter(pl.col("season_type") == "REG").select("game_id", "season"), on="game_id")
             .filter(pl.col("pass_result").is_in(DROPBACK)))
    team = plays.group_by("possession_team", "season").agg(pl.col("pre_penalty_yards_gained").sum().alias("ty"),
                                                           pl.len().alias("tn"))
    own = (pp.filter(pl.col("target").fill_null(False)).join(ids, on="nfl_id")
           .join(plays.select("game_id", "play_id", "possession_team", "season", "pre_penalty_yards_gained"),
                 on=["game_id", "play_id"])
           .group_by("nfl_id", "possession_team", "season")
           .agg(pl.col("pre_penalty_yards_gained").sum().alias("oy"), pl.len().alias("on")))
    w = prod.group_by("nfl_id", "team_abbr", "season").len().rename({"len": "w", "team_abbr": "possession_team"})
    w = (w.join(team, on=["possession_team", "season"], how="left")
         .join(own, on=["nfl_id", "possession_team", "season"], how="left").with_columns(pl.col("oy", "on").fill_null(0)))
    w = w.with_columns(pl.Series("ypd", leaveOwnOut(w["ty"].to_numpy(), w["tn"].to_numpy(), w["oy"].to_numpy(),
                                                     w["on"].to_numpy())))
    teamCov = w.group_by("nfl_id").agg(((pl.col("ypd") * pl.col("w")).sum() / pl.col("w").sum()).alias("team_ypd_ex_own"),
                                       pl.col("ypd").is_null().sum().alias("ypd_missing_cells"))
    shares = prod.group_by("nfl_id").agg(*[(pl.col("route_ran") == r).mean().alias(f"share_{r}") for r in SHARE_ROUTES])
    cov = (prim.select("nfl_id", "combine_position", "draft_year", "pick", "drafted", "ngs_athleticism_score", "cbar", "k")
           .join(shares, on="nfl_id", how="left").join(teamCov, on="nfl_id", how="left")
           .with_columns(pl.col("pick").log().alias("log_pick"), (~pl.col("drafted")).cast(pl.Float64).alias("undrafted"),
                         pl.col("ngs_athleticism_score").is_null().cast(pl.Float64).alias("ngs_missing")))
    missing = {c: int(cov[c].null_count()) for c in
               ["combine_position", "draft_year", "log_pick", "ngs_athleticism_score", "team_ypd_ex_own",
                *[f"share_{r}" for r in SHARE_ROUTES], "cbar"]}
    cov = cov.with_columns(pl.col("ngs_athleticism_score").fill_null(pl.col("ngs_athleticism_score").mean()
                                                                     .over("combine_position")).alias("ngs_filled"))

    # --- speed side: #11 route z, separately (never joined to prod)
    z = sc.zRoutes().join(ids, on="nfl_id").join(weeks, on="game_id").with_columns((pl.col("week") % 2 == 1).alias("odd"))
    spd = z.group_by("nfl_id").agg(
        pl.len().alias("n"), pl.col("z").mean().alias("xbar"), pl.col("z").var(ddof=1).alias("s2"),
        pl.col("z").filter(pl.col("odd")).mean().alias("x_odd"), pl.col("z").filter(~pl.col("odd")).mean().alias("x_even"),
        pl.col("odd").sum().alias("n_odd"), (~pl.col("odd")).sum().alias("n_even"))
    info = {"n_routes_production_side": prod.height, "n_routes_speed_side": z.height,
            "dpi_accepted_in_route_set": dpiAcceptedIn,
            "dpi_accepted_nullified_plays_with_one_of_the_79_on_field_any_route": int(nullDpi.height),
            "dpi_accepted_vertical_routes_excluded": "not identifiable: nullified plays carry no route_ran in player_play",
            "dpi_declined_routes_kept_with_catch_yards": dpiDeclined,
            "rec_yards_on_untargeted_routes_kept": nonTargetYards,
            "negative_rec_yards_routes": int(prod.filter(pl.col("yds") < 0).height),
            "team_ypd_cells_missing": int(w["ypd"].null_count()),
            "dropback_plays_total": plays.height}
    return {"prim": prim, "prod": prod, "spd": spd, "cov": cov, "missing": missing, "pooled": pooled, "info": info}


def productionHalves(prod: pl.DataFrame) -> pl.DataFrame:
    """Per player and half: routes, yards, targets (production side only)."""
    h = prod.group_by("nfl_id", "odd").agg(pl.len().alias("routes"), pl.col("yds").sum().alias("yards"),
                                           pl.col("tgt").sum().alias("targets"))
    o = h.filter(pl.col("odd")).drop("odd").rename({"routes": "ro", "yards": "yo", "targets": "to"})
    e = h.filter(~pl.col("odd")).drop("odd").rename({"routes": "re", "yards": "ye", "targets": "te"})
    return o.join(e, on="nfl_id", how="full", coalesce=True).fill_null(0).sort("nfl_id")


def gameOnlyDesign(d: pl.DataFrame) -> np.ndarray:
    """Intercept + position FE + route shares + team passing: the game-only adjustment for reliability (no Combine measurement)."""
    import speed_carry_stage2 as sc

    extra = d.select([f"share_{r}" for r in SHARE_ROUTES] + ["team_ypd_ex_own"]).to_numpy().astype(float)
    return sc.designMatrix(d["combine_position"].to_numpy(), np.zeros(d.height), extra)


def fullDesign(d: pl.DataFrame) -> np.ndarray:
    """The E2a/E2b design: position FE, class FE, log pick, undrafted, NGS (filled) + missing flag, route shares, team passing."""
    import speed_carry_stage2 as sc

    cols = ["log_pick", "undrafted", "ngs_filled", "ngs_missing", *[f"share_{r}" for r in SHARE_ROUTES], "team_ypd_ex_own"]
    return sc.designMatrix(d["combine_position"].to_numpy(), d["draft_year"].to_numpy(), d.select(cols).to_numpy().astype(float))


def reliabilityBlock(ph: pl.DataFrame, cov: pl.DataFrame) -> dict[str, Any]:
    """Half-week reliabilities of the three outcomes (raw, as the gate) and of vYPRR after the game-only adjustment."""
    ok = ph.filter((pl.col("ro") >= MIN_HALF_ROUTES) & (pl.col("re") >= MIN_HALF_ROUTES))
    o = outcomeRatios(ok["yo"].to_numpy(), ok["to"].to_numpy(), ok["ro"].to_numpy())
    e = outcomeRatios(ok["ye"].to_numpy(), ok["te"].to_numpy(), ok["re"].to_numpy())
    out: dict[str, Any] = {"min_routes_per_half": MIN_HALF_ROUTES}
    out["vyprr"] = splitHalfReliability(o["vyprr"], e["vyprr"])
    out["tgt_rate"] = splitHalfReliability(o["tgt_rate"], e["tgt_rate"])
    m = (ok["to"].to_numpy() >= MIN_HALF_TARGETS) & (ok["te"].to_numpy() >= MIN_HALF_TARGETS)
    out["ypt"] = splitHalfReliability(o["ypt"][m], e["ypt"][m]) | {"min_targets_per_half": MIN_HALF_TARGETS}
    j = ok.join(cov, on="nfl_id")
    F = gameOnlyDesign(j)
    oj = outcomeRatios(j["yo"].to_numpy(), j["to"].to_numpy(), j["ro"].to_numpy())
    ej = outcomeRatios(j["ye"].to_numpy(), j["te"].to_numpy(), j["re"].to_numpy())
    for k in ("vyprr", "tgt_rate"):
        R = residualize(F, np.column_stack([oj[k], ej[k]]))
        out[f"{k}_game_only_adjusted"] = splitHalfReliability(R[:, 0], R[:, 1]) | {
            "adjusted_for": "position FE, route shares GO/POST/CORNER, team pass yards per dropback ex own (no Combine measurement)",
            "note": "residualised once on the full sample; bootstrap resamples the residuals"}
    out["distribution"] = {
        "vyprr_full_mean": float(((ok["yo"] + ok["ye"]) / (ok["ro"] + ok["re"])).mean()),
        "vyprr_full_sd": float(((ok["yo"] + ok["ye"]) / (ok["ro"] + ok["re"])).std()),
        "tgt_rate_full_mean": float(((ok["to"] + ok["te"]) / (ok["ro"] + ok["re"])).mean()),
        "targets_per_player_median": float((ok["to"] + ok["te"]).median()),
        "players_with_ge1_target_each_half": int(m.sum()),
    }
    return out


# ---------------------------------------------------------------------------------------------
# Simulation
# ---------------------------------------------------------------------------------------------
def speedLatent(F: np.ndarray, xbar: np.ndarray, err: np.ndarray, nsim: int, rng: np.random.Generator) -> tuple[np.ndarray, dict]:
    """Draws of the latent speed trait T | xbar (regression calibration around the F-fitted mean)."""
    R = residualize(F, xbar[:, None])[:, 0]
    dof = len(xbar) - np.linalg.matrix_rank(F)
    tau2 = max((R**2).sum() / dof - err.mean(), 1e-6)
    lam = tau2 / (tau2 + err)
    m = xbar - R
    T = (m + lam * R)[:, None] + np.sqrt(lam * err)[:, None] * rng.standard_normal((len(xbar), nsim))
    return T, {"tau2_resid": float(tau2), "mean_error_var": float(err.mean()), "mean_lambda": float(lam.mean())}


def combineLatent(pos: np.ndarray, x: np.ndarray, k: np.ndarray, pooled: dict[str, float], nsim: int,
                  rng: np.random.Generator) -> np.ndarray:
    """Draws of the latent Combine capacity C | cbar (per-position regression calibration, as speed_carry_sim)."""
    mu, lam, xe = np.empty(len(x)), np.empty(len(x)), np.empty(len(x))
    for p in np.unique(pos):
        mm = pos == p
        xe[mm] = pooled[p] / k[mm]
        t2 = x[mm].var(ddof=1) - xe[mm].mean()
        mu[mm], lam[mm] = x[mm].mean(), t2 / (t2 + xe[mm])
    return (mu + lam * (x - mu))[:, None] + np.sqrt(lam * xe)[:, None] * rng.standard_normal((len(x), nsim))


def summarise(est: np.ndarray, lo: np.ndarray, hi: np.ndarray, r: float, rows: bool = True) -> dict[str, Any]:
    target = float(est.mean())
    out = {"mean_r_hat": target, "sd_r_hat": float(est.std()), "ci95_halfwidth": float(((hi - lo) / 2).mean()),
           "coverage_of_expected_estimate": float(((lo <= target) & (target <= hi)).mean()),
           "coverage_of_latent_r": float(((lo <= r) & (r <= hi)).mean()),
           "p_lower95_gt0": float((lo > 0).mean()), "p_upper95_lt0": float((hi < 0).mean())}
    if rows:
        rr = e2aRow(lo, hi)
        out["p_rows"] = {k: float((rr == i).mean()) for i, k in enumerate(E2A_ROWS)}
    else:
        out["p_rows"] = {"E2b_relates": float((lo > 0).mean()), "E2b_not_shown": float((lo <= 0).mean())}
    return out


def simulateCell(d: pl.DataFrame, pool: np.ndarray, rhoHalf: float, sigmaW2: float, pooled: dict[str, float],
                 estimator: str, nsim: int, nboot: int, seed: int) -> dict[str, Any]:
    """One population x estimator ('E2a' cross-fit on real odd/even #11, or 'E2b' Combine speed) at every latent r."""
    rng = np.random.default_rng(seed)
    F = fullDesign(d)
    no, ne = d["ro"].to_numpy().astype(int), d["re"].to_numpy().astype(int)
    vPool = float(pool.var())
    s2, s2Closed = calibrateSignalVar(no, ne, pool, rhoHalf, np.random.default_rng(SEED + 1000))
    out: dict[str, Any] = {"n": d.height, "by_position": dict(d.group_by("combine_position").len().sort("combine_position").rows()),
                           "design_columns": int(F.shape[1]), "residual_df": int(d.height - np.linalg.matrix_rank(F)),
                           "target_half_reliability": rhoHalf, "signal_var": s2, "signal_var_closed_form": s2Closed,
                           "noise_pool_var": vPool, "by_r": {}}
    if estimator == "E2a":
        xo, xe = d["x_odd"].to_numpy(), d["x_even"].to_numpy()
        L, out["speed_latent"] = speedLatent(F, d["xbar"].to_numpy(), sigmaW2 / d["n"].to_numpy(), nsim, rng)
    else:
        x = d["cbar"].to_numpy()
    for r in LATENT_R:
        if estimator == "E2b":
            L = combineLatent(d["combine_position"].to_numpy(), x, d["k"].to_numpy().astype(float), pooled, nsim, rng)
        P = np.sqrt(s2) * latentPartial(F, L, r, rng)
        Yo, Ye = P + halfMeans(no, pool, nsim, rng), P + halfMeans(ne, pool, nsim, rng)
        relSim = np.array([np.corrcoef(Yo[:, j], Ye[:, j])[0, 1] for j in range(nsim)])
        if estimator == "E2a":
            est = crossFitR(F, xo, xe, Yo, Ye)
            lo, hi = bootInterval(F, np.column_stack([xo, xe, Yo, Ye]), "crossfit", rng, nboot)
        else:
            Y = (no[:, None] * Yo + ne[:, None] * Ye) / (no + ne)[:, None]
            est = partialR(F, x, Y)
            lo, hi = bootInterval(F, np.column_stack([x, Y]), "plain", rng, nboot)
        out["by_r"][f"r={r}"] = summarise(est, lo, hi, r, rows=estimator == "E2a") | {
            "simulated_half_reliability_mean": float(relSim.mean()),
            "simulated_SB_mean": float(spearmanBrown(float(relSim.mean())))}
    return out


def noisePool(prod: pl.DataFrame, col: str = "yds") -> np.ndarray:
    """Within-player-centred per-route values (yards, or the target indicator), pooled and player-anonymous."""
    return prod.with_columns((pl.col(col) - pl.col(col).mean().over("nfl_id")).alias("dev"))["dev"].to_numpy()


def run() -> None:
    from reframe_game_structure import r6

    from bowl.results import writeResults

    s = loadSides()
    ph = productionHalves(s["prod"])
    rel = reliabilityBlock(ph, s["cov"])
    print("reliability SB:", {k: round(rel[k]["reliability_SB"], 3) for k in
                              ["vyprr", "tgt_rate", "ypt", "vyprr_game_only_adjusted", "tgt_rate_game_only_adjusted"]}, flush=True)
    rhoHalf = min(rel["vyprr"]["r_half"], rel["vyprr_game_only_adjusted"]["r_half"])
    pool = noisePool(s["prod"])
    spd = s["spd"]
    sigmaW2 = float(((spd["n"] - 1) * spd["s2"]).sum() / (spd["n"] - 1).sum())
    # simulation population: real halves on both sides; counts are identical (same route keys)
    d = (ph.filter((pl.col("ro") >= MIN_HALF_ROUTES) & (pl.col("re") >= MIN_HALF_ROUTES)).select("nfl_id", "ro", "re")
         .join(spd.select("nfl_id", "n", "xbar", "x_odd", "x_even", "n_odd", "n_even"), on="nfl_id")
         .join(s["cov"], on="nfl_id").sort("nfl_id"))
    assert (d["ro"] == d["n_odd"]).all() and (d["re"] == d["n_even"]).all(), "production and speed route counts differ"
    sim: dict[str, Any] = {}
    if 0 < rhoHalf < 1:
        cells = {"E2a_primary_crossfit": (d, "E2a"), "E2b_combine_speed": (d, "E2b"),
                 "E2a_WR_only": (d.filter(pl.col("combine_position") == "WR"), "E2a")}
        for i, (nm, (dd, est)) in enumerate(cells.items()):
            sim[nm] = simulateCell(dd, pool, rhoHalf, sigmaW2, s["pooled"], est, NSIM, NBOOT_SIM, SEED + 10 + i)
            c = sim[nm]["by_r"]["r=0.3"]
            print(nm, "n", sim[nm]["n"], "| r=0.3 hw", round(c["ci95_halfwidth"], 3), "P(lo>0)", round(c["p_lower95_gt0"], 3),
                  "| r=0 P(lo>0)", round(sim[nm]["by_r"]["r=0.0"]["p_lower95_gt0"], 3), flush=True)
        rawHalf = rel["vyprr"]["r_half"]
        if 0 < rawHalf < 1 and rawHalf != rhoHalf:  # optimistic bound: reliability as raw (not adjusted)
            sim["E2a_primary_at_raw_reliability"] = simulateCell(d, pool, rawHalf, sigmaW2, s["pooled"], "E2a", NSIM,
                                                                 NBOOT_SIM, SEED + 20)
            c = sim["E2a_primary_at_raw_reliability"]["by_r"]["r=0.3"]
            print("E2a_primary_at_raw_reliability | r=0.3 hw", round(c["ci95_halfwidth"], 3), "P(lo>0)",
                  round(c["p_lower95_gt0"], 3), flush=True)
        # INFORMATIONAL, not in the rule: E2a with vertical target rate (the decomposition outcome that passes its gate)
        tHalf = min(rel["tgt_rate"]["r_half"], rel["tgt_rate_game_only_adjusted"]["r_half"])
        if 0 < tHalf < 1:
            sim["INFO_E2a_target_rate"] = simulateCell(d, noisePool(s["prod"], "tgt"), tHalf, sigmaW2, s["pooled"], "E2a",
                                                       NSIM, NBOOT_SIM, SEED + 30) | {
                "status": "informational for Tyler's decision; not part of the approved rule, decides nothing"}
            c = sim["INFO_E2a_target_rate"]["by_r"]["r=0.3"]
            print("INFO_E2a_target_rate | r=0.3 hw", round(c["ci95_halfwidth"], 3), "P(lo>0)", round(c["p_lower95_gt0"], 3),
                  flush=True)
        pAt03 = sim["E2a_primary_crossfit"]["by_r"]["r=0.3"]["p_lower95_gt0"]
    else:
        pAt03 = float("nan")
    decision = qe2Decision({k: rel[k]["reliability_SB"] for k in ["vyprr", "tgt_rate", "ypt"]}, pAt03)
    print("decision:", decision["primary_decision"], "| too noisy:", decision["too_noisy_to_test"])
    payload = {
        "label": LABEL,
        "question": "Q-E2 Step 1 gates: outcome reliability, covariates, outcome-blind power of E2a (primary), E2b and WR-only.",
        "hard_rule": "no speed quantity joined to a real production outcome; real production used only for its own reliability "
                     "and distribution; speed side meets simulated outcomes only",
        "method": __doc__, "seed": SEED, "nboot_reliability": NBOOT, "nsim": NSIM, "nboot_sim": NBOOT_SIM,
        "population": {"n": s["prim"].height, "by_position": dict(s["prim"].group_by("combine_position").len().sort("combine_position").rows()),
                       "idset_hash_checked": "carry_idset_sha256 (prereg_lock.requireHash; requireLocked not called)",
                       "n_with_ge3_routes_each_half": d.height},
        "route_set_and_dpi": s["info"],
        "reliability": rel,
        "gate": GATE,
        "covariates": {"missing_counts_before_fill": s["missing"],
                       "ngs_fill": "position mean of the analysed players, with an ngs_missing flag",
                       "dropback_definition": "REG, not nullified, play-level pass_result in C/I/IN/S/R; yards = pre_penalty_yards_gained; "
                                              "offence = possession_team; his targeted dropbacks (any route) removed; weights = his #11 "
                                              "vertical routes per (team_abbr, season)",
                       "design_columns_full": int(fullDesign(d).shape[1])},
        "simulation_calibration": {"half_reliability_used": rhoHalf,
                                   "chosen_as": "lower of raw and game-only-adjusted vYPRR half-week correlation",
                                   "pooled_within_player_route_z_var": sigmaW2, "noise_pool_size": len(pool)},
        "simulation": sim,
        "wording_rows_E2a": E2A_ROWS, "wording_rows_E2b": E2B_ROWS,
        "decision": decision,
        "disclosure": {"reused_data": ["#11 (Speed Carry) route set, population and route-z outcome (results/speed-carry.json)",
                                       "VSP (Phase C): Combine forty vs separation on the same vertical routes",
                                       "target-rate week-to-week reliability profiled game-only (results/viability-game.json)"],
                       "outside_bh_family": "m stays 11"},
    }
    print("wrote", writeResults(OUT_NAME, r6(payload)).name)


if __name__ == "__main__":
    run()
