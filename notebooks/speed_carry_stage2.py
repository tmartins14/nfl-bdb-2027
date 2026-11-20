"""Speed Carry (test #11, T-Vert): population, feature, outcome and estimation for the pre-registration.

Question (pre-written, docs/angles-reframe.md, Tyler 2026-11-18): how much of a receiver's Combine forty
top speed shows up as his peak speed on vertical routes in regular-season games, within position?
Transfer estimand (WORKFLOW rule 1 exception): draft pick and NGS are reported alongside, not partialled
out in the primary.

STAGES
- Stage 0 (default, `main()`): counts, eligibility reconciliation and feature reliability. Combine side and
  game side are computed separately; only id sets and route COUNTS meet. No game speed value is read
  (route eligibility uses vmax_route.is_not_null() only). Writes results/speed-carry-stage0.json.
- `--check-game-side`: builds the game-only outcome tables (no Combine feature loaded) and prints shapes
  only, to prove the Stage-2 code paths run. Writes nothing.
- Stage 2 (the join): runs only if prereg_lock.requireLocked() passes (SPEED_CARRY_STAGE2=1, the lock
  marker docs/prereg/speed-carry.lock exists, notebooks/ and src/ unchanged since its code_commit) AND the
  rebuilt primary id set hashes to the marker's carry_idset_sha256 (idsetSha: SHA-256 of the sorted primary
  nfl_ids joined by ","; Stage 0 writes it to results/speed-carry-stage0.json). Otherwise it refuses.
- Game tracking is always rebuilt from raw data (rawDataDir) with reframe_deployment_check.seasonDeploy,
  pointed at a process-lifetime temporary directory: no cache path outside the repo is read.

DEFINITIONS (pinned)
- Population: combine_results position WR or TE; all players, drafted or not.
  Feature eligibility (rule 6, reliability as used): >= 2 usable forty attempts.
  Game eligibility: >= MIN_VERT REG vertical routes (route_ran in GO/POST/CORNER/WHEEL), 2023-25, play not
  nullified by penalty, player tracked >= 2 s after the snap, peak speed in the route window defined
  (vmax_route not null). No line-of-scrimmage requirement (that filter belongs to the deployment
  sensitivity only, because game tracking holds only Combine players and the LOS proxy needs a tracked
  Combine interior lineman on the play).
- Feature: mean forty top speed (yd/s) over usable attempts (viability_sg_check.fortyAttempt statuses ok and
  peak_at_end; no end-of-clip drop).
- Outcome: per vertical route, peak raw speed from ball_snap to pass_arrived (snap + 6 s if none); z-scored
  within season x position over all game-eligible Combine WR/TE routes (fixed scale for every sensitivity);
  player outcome = mean z over his routes, all seasons pooled.
- Primary: partial r of feature with outcome given position FE + Combine-class (draft_year) FE; 95% and
  99.5% percentile player bootstrap (NBOOT, SEED).
  The 99.5% interval is DESCRIPTIVE (reported for the BH disclosure only; no wording uses it).
  BH p (family m = 12): two-sided bootstrap p = min(1, 2 min((#{r* <= 0} + 1)/(B + 1), (#{r* >= 0} + 1)/(B + 1))).
- Secondary: rho = r / sqrt(rel_x * rel_y), both reliabilities method-of-moments on the same FE residual
  scale, re-estimated inside every bootstrap draw. No OLS slope claim.
- Descriptive only: SD ratio (true between-player game SD in yd/s / true Combine SD, Combine variance taken
  after class FE within position) per position.
- Rule-1 quantities (reported, not partialled): partial r of log pick (undrafted = 260, undrafted flag in
  the design) and of NGS athleticism score with the outcome, same FE, 95% bootstrap intervals.
- Named metric (Stage 2 only), speedCarry(): Speed Carry_i = ybar_i - fitted ybar_i from the primary OLS of
  the player outcome on position FE + class FE + the position-standardised Combine feature
  zc_i = (cbar_i - position mean) / position SD. Positive = reaches more game speed than his Combine speed
  and class predict (over-carry); in outcome z units. zc_i is reported next to it.
- Wording rows: see WORDING (claims of carrying use the lower bound of r; claims bounding carry use the
  upper bound of rho, the less flattering scale for each claim). Sign-flip rule (finalRow): if the point r
  of any of the sensitivities one_attempt_added, drafted_only, rookie_season_only, deployment_adjusted has
  the opposite sign to the primary point r, the row drops one step: R1->R2, R2->R4, R3->R5; R4, R5 and R6
  stay (R4->R5 was in the critic's map but R5 asserts upper95(rho) < 0.3, which an R4 result has not shown). The Stopwatch Gap version never triggers it. Both raw and final rows are reported.
"""

import argparse
import hashlib
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reframe_deployment_check as rdc  # noqa: E402
import viability_sg_check as vs  # noqa: E402
import prereg_dryrun as dry  # noqa: E402
from prereg_lock import requireHash, requireLocked  # noqa: E402
from reframe_game_structure import KEY, SEASONS, VERTICAL, loadPopulation, r6  # noqa: E402

from bowl.paths import rawDataDir, resultsDir  # noqa: E402
from bowl.results import writeResults  # noqa: E402

RAW = rawDataDir()
SEED = 20261118
NBOOT = 2000
MIN_VERT = 10
MIN_ATT = 2
POSITIONS = ["WR", "TE"]
USABLE = ["ok", "peak_at_end"]
STRONG = 0.3
SIGN_FLIP_SENS = ["one_attempt_added", "drafted_only", "rookie_season_only", "deployment_adjusted"]
WORDING = {
    "R1_carries_strongly": "lower95(r) > 0.3: 'Combine top speed carries to vertical routes (r at least L)'",
    "R2_carries_strength_open": "0 < lower95(r) <= 0.3 and upper95(rho) >= 0.3: 'carries; at least r = L, strength not resolved'",
    "R3_carries_weakly": "lower95(r) > 0 and upper95(rho) < 0.3: 'carries weakly: detectable, and below rho 0.3'",
    "R4_no_detectable_carry_open": "interval of r covers 0 and upper95(rho) >= 0.3: 'no detectable carry; cannot rule out rho up to U' (U = min(upper95(rho), 1))",
    "R5_no_strong_carry": "interval of r covers 0 and upper95(rho) < 0.3: 'no detectable carry, and carry is below rho 0.3'",
    "R6_negative": "upper95(r) < 0: 'faster Combine players reach lower vertical-route peaks (unexpected sign)'",
}
ROWS = list(WORDING)
DROP_ONE = {0: 1, 1: 3, 2: 4, 3: 3, 4: 4, 5: 5}  # R1->R2, R2->R4, R3->R5; R4, R5, R6 stay (R4->R5 would assert an unsupported bound)
_TMP: tempfile.TemporaryDirectory | None = None


# ---------------------------------------------------------------------------------------------
# Feature side (Combine only)
# ---------------------------------------------------------------------------------------------
def featureTable() -> pl.DataFrame:
    """Per Combine WR/TE: class, draft info, NGS, forty, ten split, k usable attempts, mean top speed, within var."""
    meta, _, _, af = vs.loadCombine()
    per = (
        af.filter(pl.col("status").is_in(USABLE))
        .group_by("nfl_id")
        .agg(pl.len().alias("k"), pl.col("top").mean().alias("cbar"), pl.col("top").var(ddof=1).alias("s2"))
    )
    return (
        meta.filter(pl.col("combine_position").is_in(POSITIONS))
        .join(per, on="nfl_id", how="left")
        .with_columns(pl.col("k").fill_null(0))
        .sort("nfl_id")
    )


def pooledAttemptVar(ft: pl.DataFrame) -> dict[str, float]:
    """Pooled within-player attempt variance per position (players with >= 2 usable attempts)."""
    out = {}
    for p in POSITIONS:
        d = ft.filter((pl.col("combine_position") == p) & (pl.col("k") >= 2))
        out[p] = float(((d["k"] - 1) * d["s2"]).sum() / (d["k"] - 1).sum())
    return out


def featureErrorVar(d: pl.DataFrame, pooled: dict[str, float]) -> np.ndarray:
    """Error variance of each player's attempt mean: pooled position attempt variance / k.

    The pooled variance (not each player's own 1-df s2) is used so a single erratic pair cannot dominate."""
    return np.array([pooled[p] for p in d["combine_position"].to_list()]) / d["k"].to_numpy()


def featureReliability(d: pl.DataFrame, pooled: dict[str, float], rng: np.random.Generator, nboot: int) -> dict[str, Any]:
    """Within-position single-attempt ICC and Spearman-Brown reliability as used (harmonic mean k), bootstrap CI."""
    out: dict[str, Any] = {}
    for p in POSITIONS:
        m = d.filter(pl.col("combine_position") == p)
        if m.height < 5:
            continue
        cb, k = m["cbar"].to_numpy(), m["k"].to_numpy().astype(float)
        s2 = m["s2"].to_numpy()

        def stat(ix: np.ndarray) -> tuple[float, float, float]:
            kk, ss = k[ix], s2[ix]
            sig2 = float(((kk - 1) * ss).sum() / (kk - 1).sum())
            tau2 = float(cb[ix].var(ddof=1) - (sig2 / kk).mean())
            icc = tau2 / (tau2 + sig2)
            kh = len(kk) / (1 / kk).sum()
            return icc, kh * icc / (1 + (kh - 1) * icc), sig2

        icc, sb, sig2 = stat(np.arange(m.height))
        bs = np.array([stat(rng.integers(0, m.height, m.height))[:2] for _ in range(nboot)])
        out[p] = {
            "n_players": m.height,
            "attempt_sd_ydps": float(np.sqrt(sig2)),
            "between_sd_ydps": float(np.sqrt(max(cb.var(ddof=1) - (sig2 / k).mean(), 0))),
            "icc_single_attempt": icc,
            "icc_ci95": np.percentile(bs[:, 0], [2.5, 97.5]).tolist(),
            "k_harmonic_mean": float(len(k) / (1 / k).sum()),
            "reliability_as_used_SB": sb,
            "reliability_ci95": np.percentile(bs[:, 1], [2.5, 97.5]).tolist(),
            "passes_gate_0p6": bool(sb >= 0.6),
        }
    return out


# ---------------------------------------------------------------------------------------------
# Game side (no Combine feature ever loaded here)
# ---------------------------------------------------------------------------------------------
def regLabels() -> pl.DataFrame:
    """REG, non-nullified player-play labels needed for vertical routes."""
    games = pl.scan_csv(RAW / "games.csv", null_values=["NA"]).filter(pl.col("season_type") == "REG").select("game_id", "season")
    return (
        pl.scan_csv(RAW / "player_play.csv", null_values=["NA"], infer_schema_length=20000)
        .filter(pl.col("play_nullified_by_penalty") != "Y")
        .select(*KEY, "route_ran")
        .join(games, on="game_id")
        .collect()
    )


def deployModule():  # noqa: ANN201 (module)
    """reframe_deployment_check with its tracking cache pointed at a temp dir owned by this process.

    Every run therefore rebuilds the per-play tracking table from rawDataDir(); nothing outside the repo is read."""
    global _TMP
    if _TMP is None:
        _TMP = tempfile.TemporaryDirectory(prefix="speed-carry-")
        rdc.CACHE = Path(_TMP.name)
    return rdc


def trackingRows(withValues: bool) -> pl.DataFrame:
    """Per tracked player-play from the deployment-check cache (same windows as the reframe).

    withValues=False returns only keys and availability flags; no speed value leaves this function."""
    parts = []
    for s in SEASONS:
        t = deployModule().seasonDeploy(s)
        cols = [*KEY, "long_enough", pl.col("vmax_route").is_not_null().alias("vr_ok")]
        if withValues:
            cols.append("vmax_route")
        parts.append(t.select(cols))
    return pl.concat(parts)


def verticalRoutes(withValues: bool = False) -> pl.DataFrame:
    """Combine WR/TE vertical routes passing the pinned game filters (keys, season, position, flags)."""
    pop = loadPopulation().select("nfl_id", "combine_position", "drafted")
    dy = pl.read_csv(RAW / "combine_results.csv", null_values=["NA"], columns=["nfl_id", "draft_year"])
    return (
        trackingRows(withValues)
        .join(regLabels(), on=KEY)
        .join(pop, on="nfl_id")
        .join(dy, on="nfl_id", how="left")
        .filter(pl.col("combine_position").is_in(POSITIONS) & pl.col("route_ran").is_in(VERTICAL))
    )


def losKeys() -> pl.DataFrame:
    """Player-play keys that survive the deployment check's non-null filters (LOS proxy needs a tracked OL)."""
    return deployModule().buildPlayTable().select(KEY).unique()


def routeCounts(v: pl.DataFrame) -> pl.DataFrame:
    """Per player: pinned vertical-route count, rookie-season count (season == draft_year). Counts only."""
    ok = v.filter(pl.col("long_enough") & pl.col("vr_ok"))
    return ok.group_by("nfl_id").agg(
        pl.len().alias("n_vert"),
        (pl.col("season") == pl.col("draft_year")).sum().alias("n_vert_rookie"),
    )


def zRoutes() -> pl.DataFrame:
    """GAME-ONLY: pinned vertical routes of game-eligible players with z (within season x position) and raw-centred peak."""
    v = verticalRoutes(withValues=True).filter(pl.col("long_enough") & pl.col("vr_ok"))
    elig = v.group_by("nfl_id").len().filter(pl.col("len") >= MIN_VERT).select("nfl_id")
    over = ["season", "combine_position"]
    return v.join(elig, on="nfl_id").with_columns(
        ((pl.col("vmax_route") - pl.col("vmax_route").mean().over(over)) / pl.col("vmax_route").std().over(over)).alias("z"),
        (pl.col("vmax_route") - pl.col("vmax_route").mean().over(over)).alias("raw_c"),
    )


def routeOutcomes(rookieOnly: bool = False) -> pl.DataFrame:
    """GAME-ONLY outcome per player: mean/var/count of route z (within season x position) and raw-centred peaks.

    Standardisation uses all game-eligible Combine WR/TE routes, so the scale does not move between sensitivities."""
    v = zRoutes()
    if rookieOnly:
        v = v.filter(pl.col("season") == pl.col("draft_year"))
    return (
        v.group_by("nfl_id")
        .agg(pl.len().alias("n"), pl.col("z").mean().alias("ybar"), pl.col("z").var(ddof=1).alias("ys2"),
             pl.col("raw_c").mean().alias("rbar"), pl.col("raw_c").var(ddof=1).alias("rs2"))
        .filter(pl.col("n") >= MIN_VERT)
    )


def deploymentAdjustedOutcomes() -> pl.DataFrame:
    """GAME-ONLY: route z residualised on the deployment check's compact set (route depth excluded: mediator)."""
    d = deployModule().buildPlayTable().filter(pl.col("combine_position").is_in(POSITIONS) & pl.col("route_ran").is_in(VERTICAL)
                                    & pl.col("vmax_route").is_not_null())
    v = zRoutes()
    d = d.join(v.select(*KEY, "z"), on=KEY)
    d, groups = rdc.addDesign(d, rdc.VERT_CATS, rdc.VERT_NUMS, rdc.VERT_COMPACT)
    res = []
    for p in POSITIONS:  # deployment effects fitted within position
        m = d.filter(pl.col("combine_position") == p)
        X = np.column_stack([np.ones(m.height), m.select(groups["core"]).to_numpy().astype(float)])
        X = X[:, [0] + [j + 1 for j in rdc.pruneCols(X[:, 1:], groups["core"])]]
        y = m["z"].to_numpy()
        b, *_ = np.linalg.lstsq(X, y, rcond=None)
        res.append(m.select("nfl_id").with_columns(pl.Series("e", y - X @ b)))
    return (
        pl.concat(res).group_by("nfl_id")
        .agg(pl.len().alias("n"), pl.col("e").mean().alias("ybar"), pl.col("e").var(ddof=1).alias("ys2"))
        .filter(pl.col("n") >= MIN_VERT)
    )


# ---------------------------------------------------------------------------------------------
# Estimation (shared with speed_carry_sim.py; Y may hold many simulated outcome columns)
# ---------------------------------------------------------------------------------------------
def designMatrix(pos: np.ndarray, cls: np.ndarray, extra: np.ndarray | None = None) -> np.ndarray:
    """Intercept + position FE + class FE (+ optional covariates); constant columns dropped."""
    cols = [np.ones(len(pos))]
    for lv in np.unique(pos)[1:]:
        cols.append((pos == lv).astype(float))
    for lv in np.unique(cls)[1:]:
        cols.append((cls == lv).astype(float))
    if extra is not None:
        cols += [extra[:, j] for j in range(extra.shape[1])]
    F = np.column_stack(cols)
    return F[:, [0] + [j for j in range(1, F.shape[1]) if F[:, j].std() > 0]]


def _fit(F: np.ndarray, x: np.ndarray, xErr: np.ndarray, Y: np.ndarray, yErr: np.ndarray) -> tuple[np.ndarray, ...]:
    """Partial r (per column of Y) and MoM reliabilities on the FE residual scale."""
    B, _, rank, _ = np.linalg.lstsq(F, np.column_stack([x, Y]), rcond=None)
    R = np.column_stack([x, Y]) - F @ B
    xr, Yr = R[:, 0], R[:, 1:]
    dof = max(len(x) - rank, 2)
    sxx, syy = (xr**2).sum(), (Yr**2).sum(0)
    r = (xr @ Yr) / np.sqrt(sxx * syy)
    relx = np.clip(1 - xErr.mean() / (sxx / dof), 0.1, 1.0)
    rely = np.clip(1 - yErr.mean(0) / (syy / dof), 0.1, 1.0)
    return r, relx * np.ones_like(r), rely


def estimateCarry(x: np.ndarray, xErr: np.ndarray, Y: np.ndarray, yErr: np.ndarray, F: np.ndarray,
                  rng: np.random.Generator, nboot: int = NBOOT) -> dict[str, np.ndarray]:
    """Partial r and disattenuated rho with percentile player-bootstrap intervals.

    x, xErr: (n,) feature and its error variance; Y, yErr: (n,) or (n, m) outcome means and their error variance
    (route var / n); F: (n, p) design. Every bootstrap draw refits the FE and re-estimates both reliabilities."""
    Y = Y.reshape(len(x), -1)
    yErr = yErr.reshape(len(x), -1)
    r, relx, rely = _fit(F, x, xErr, Y, yErr)
    rho = r / np.sqrt(relx * rely)
    n = len(x)
    rb = np.empty((nboot, Y.shape[1]))
    rhob = np.empty_like(rb)
    for b in range(nboot):
        ix = rng.integers(0, n, n)
        a, bx, by = _fit(F[ix], x[ix], xErr[ix], Y[ix], yErr[ix])
        rb[b], rhob[b] = a, a / np.sqrt(bx * by)
    q = lambda A, p: np.percentile(A, p, axis=0)  # noqa: E731
    pLo, pHi = ((rb <= 0).sum(0) + 1) / (nboot + 1), ((rb >= 0).sum(0) + 1) / (nboot + 1)
    return {
        "p_boot_two_sided": np.minimum(1.0, 2 * np.minimum(pLo, pHi)),
        "r": r, "r_lo95": q(rb, 2.5), "r_hi95": q(rb, 97.5), "r_lo995": q(rb, 0.25), "r_hi995": q(rb, 99.75),
        "rho": rho, "rho_lo95": q(rhob, 2.5), "rho_hi95": q(rhob, 97.5), "rel_x": relx, "rel_y": rely,
    }


def wordingRow(e: dict[str, np.ndarray]) -> np.ndarray:
    """Index into ROWS for each column (mutually exclusive, exhaustive)."""
    lo, hi, rhoHi = e["r_lo95"], e["r_hi95"], e["rho_hi95"]
    row = np.where(lo > STRONG, 0, np.where(lo > 0, np.where(rhoHi < STRONG, 2, 1),
                   np.where(hi < 0, 5, np.where(rhoHi < STRONG, 4, 3))))
    return row.astype(int)


def finalRow(rawRow: int, rPrimary: float, rSens: dict[str, float]) -> tuple[int, list[str]]:
    """Apply the sign-flip rule: drop one row if any SIGN_FLIP_SENS point r has the opposite sign to the primary."""
    flips = [k for k in SIGN_FLIP_SENS if k in rSens and np.sign(rSens[k]) != np.sign(rPrimary)]
    return (DROP_ONE[rawRow] if flips else rawRow), flips


def idsetSha(ids: list[int]) -> str:
    """SHA-256 of the sorted nfl_ids joined by ','."""
    return hashlib.sha256(",".join(str(int(i)) for i in sorted(ids)).encode()).hexdigest()


def speedCarry(j: pl.DataFrame) -> pl.DataFrame:
    """Named metric (Stage 2 only): residual of the player outcome on the primary model (FE + standardised feature).

    zc = (cbar - position mean) / position SD; Speed Carry = ybar - fitted(ybar | position FE, class FE, zc)."""
    zc = ((pl.col("cbar") - pl.col("cbar").mean().over("combine_position")) / pl.col("cbar").std().over("combine_position"))
    j = j.with_columns(zc.alias("zc"))
    F = designMatrix(j["combine_position"].to_numpy(), j["draft_year"].to_numpy(), j["zc"].to_numpy()[:, None])
    y = j["ybar"].to_numpy()
    b, *_ = np.linalg.lstsq(F, y, rcond=None)
    return j.select("nfl_id", "combine_position", "draft_year", "zc", "ybar", pl.Series("speed_carry", y - F @ b))


def sdRatio(d: pl.DataFrame, pooled: dict[str, float], rng: np.random.Generator, nboot: int) -> dict[str, Any]:
    """DESCRIPTIVE ONLY. True between-player game SD (yd/s, route peaks centred within season x position) / true
    Combine SD after class FE, per position."""
    out: dict[str, Any] = {}
    for p in POSITIONS:
        m = d.filter(pl.col("combine_position") == p)
        rb, re_ = m["rbar"].to_numpy(), (m["rs2"] / m["n"]).to_numpy()
        cb, ce = m["cbar"].to_numpy(), pooled[p] / m["k"].to_numpy()
        cls = m["draft_year"].to_numpy()

        def f(ix: np.ndarray) -> float:
            g = rb[ix].var(ddof=1) - re_[ix].mean()
            Fc = designMatrix(np.zeros(len(ix)), cls[ix])  # class FE within position
            bc, _, rk, _ = np.linalg.lstsq(Fc, cb[ix], rcond=None)
            c = ((cb[ix] - Fc @ bc) ** 2).sum() / max(len(ix) - rk, 2) - ce[ix].mean()
            return float(np.sqrt(max(g, 0) / c)) if c > 0 else float("nan")

        bs = np.array([f(rng.integers(0, m.height, m.height)) for _ in range(nboot)])
        out[p] = {"n": m.height, "sd_ratio": f(np.arange(m.height)), "ci95": np.nanpercentile(bs, [2.5, 97.5]).tolist()}
    return out


# ---------------------------------------------------------------------------------------------
# Populations
# ---------------------------------------------------------------------------------------------
def population(ft: pl.DataFrame, counts: pl.DataFrame, minAtt: int = MIN_ATT, draftedOnly: bool = False,
               rookie: bool = False) -> pl.DataFrame:
    """Feature table rows meeting the attempt and route-count rules (ids and counts only)."""
    c = "n_vert_rookie" if rookie else "n_vert"
    d = ft.join(counts, on="nfl_id").filter((pl.col("k") >= minAtt) & (pl.col(c) >= MIN_VERT))
    return d.filter(pl.col("drafted")) if draftedOnly else d


def countBlock(d: pl.DataFrame) -> dict[str, Any]:
    return {
        "total": d.height,
        "by_position": dict(d.group_by("combine_position").len().sort("combine_position").rows()),
        "by_position_class": {f"{a}|{b}": n for a, b, n in d.group_by("combine_position", "draft_year").len().sort("combine_position", "draft_year").rows()},
        "drafted": int(d["drafted"].sum()),
        "median_routes_by_position": {p: float(d.filter(pl.col("combine_position") == p)["n_vert"].median() or 0) for p in POSITIONS},
    }


# ---------------------------------------------------------------------------------------------
# Stage 0
# ---------------------------------------------------------------------------------------------
def stage0() -> None:
    rng = np.random.default_rng(SEED)
    ft = featureTable()
    pooled = pooledAttemptVar(ft)
    v = verticalRoutes(withValues=False)
    counts = routeCounts(v)
    # reconciliation: game definitions x Combine attempt requirement
    los = losKeys()
    defs = {
        "G0_structure_def (long_enough; any vmax_route)": v.filter(pl.col("long_enough")),
        "G1_pinned (+ vmax_route not null)": v.filter(pl.col("long_enough") & pl.col("vr_ok")),
        "G2_deployment_def (+ LOS/sideline/lat/yards_to_go non-null)": v.filter(pl.col("long_enough") & pl.col("vr_ok")).join(los, on=KEY),
    }
    recon: dict[str, Any] = {}
    for gname, g in defs.items():
        cnt = g.group_by("nfl_id", "combine_position").len().filter(pl.col("len") >= MIN_VERT)
        for aname, amin in [("any_combine", -1), ("forty_ge1", 1), ("forty_ge2", 2)]:
            ids = cnt.join(ft.select("nfl_id", "k"), on="nfl_id").filter(pl.col("k") >= amin) if amin > 0 else cnt
            recon[f"{gname} | {aname}"] = dict(ids.group_by("combine_position").len().sort("combine_position").rows())
        recon[f"{gname} | routes_WR_TE"] = g.height
    prim = population(ft, counts)
    pops = {
        "primary": prim,
        "sens_one_attempt_added": population(ft, counts, minAtt=1),
        "sens_drafted_only": population(ft, counts, draftedOnly=True),
        "sens_rookie_season_only": population(ft, counts, rookie=True),
        "sens_stopwatch_gap_covariates_complete": prim.drop_nulls(["forty", "ten_yd_split", "ngs_athleticism_score"]),
        "sens_deployment_adjusted (G2 routes >= 10)": prim.join(
            defs["G2_deployment_def (+ LOS/sideline/lat/yards_to_go non-null)"].group_by("nfl_id").len()
            .filter(pl.col("len") >= MIN_VERT).select("nfl_id"), on="nfl_id"),
    }
    payload = {
        "question": "Speed Carry (test #11) Stage 0: eligibility, counts and feature reliability. No outcome read.",
        "hard_rule": "no game speed value read; game side contributes route counts and id sets only",
        "method": __doc__,
        "seed": SEED,
        "reconciliation_counts_players_ge10_vertical": recon,
        "populations": {k: countBlock(d) for k, d in pops.items()},
        "feature_reliability_primary": featureReliability(prim, pooled, rng, NBOOT),
        "feature_reliability_all_combine_ge2": featureReliability(ft.filter(pl.col("k") >= 2), pooled, rng, NBOOT),
        "pooled_attempt_sd_ydps": {p: float(np.sqrt(s)) for p, s in pooled.items()},
        "class_years": sorted(ft["draft_year"].unique().to_list()),
        "carry_idset_sha256": idsetSha(prim["nfl_id"].to_list()),
        "carry_idset_definition": "SHA-256 of the sorted primary nfl_ids joined by ','",
        "lock": "notebooks/prereg_lock.py: requireLocked() then requireHash(lock, 'carry_idset_sha256', ...)",
    }
    print("recon:", {k: v for k, v in recon.items() if "routes" not in k})
    print("primary:", payload["populations"]["primary"]["by_position"], "| feature rel:",
          {p: round(x["reliability_as_used_SB"], 3) for p, x in payload["feature_reliability_primary"].items()})
    print("wrote", writeResults("speed-carry-stage0", r6(payload)).name)


# ---------------------------------------------------------------------------------------------
# Stage 2 (refuses unless locked)
# ---------------------------------------------------------------------------------------------
def runOne(d: pl.DataFrame, out: pl.DataFrame, pooled: dict[str, float], rng: np.random.Generator,
           extraCols: list[str] | None = None, xCol: str = "cbar") -> dict[str, Any]:
    """One estimate. xCol other than cbar (rule-1 quantities) is treated as error-free (rel_x = 1)."""
    j = d.join(out, on="nfl_id").drop_nulls([xCol])
    extra = None
    if extraCols:
        j = j.drop_nulls(extraCols)
        extra = j.select(extraCols).to_numpy().astype(float)
    F = designMatrix(j["combine_position"].to_numpy(), j["draft_year"].to_numpy(), extra)
    xErr = featureErrorVar(j, pooled) if xCol == "cbar" else np.zeros(j.height)
    e = estimateCarry(j[xCol].to_numpy().astype(float), xErr, j["ybar"].to_numpy(),
                      (j["ys2"] / j["n"]).to_numpy(), F, rng)
    res = {k: float(np.ravel(v)[0]) for k, v in e.items()}
    res["n"] = j.height
    res["by_position"] = dict(j.group_by("combine_position").len().sort("combine_position").rows())
    res["wording_row"] = ROWS[int(wordingRow(e)[0])]
    return res


def gameOutcomes(isDry: bool, v: pl.DataFrame) -> tuple[tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame], dict[str, Any]]:
    """The three game-only outcome tables. In dry-run mode they leave here scrambled across players within position
    (seeded derangement, asserted), so no caller can reach an unscrambled outcome."""
    tables = [routeOutcomes(), routeOutcomes(rookieOnly=True), deploymentAdjustedOutcomes()]
    if not isDry:
        return (tables[0], tables[1], tables[2]), {}
    positions = dict(v.select("nfl_id", "combine_position").unique(subset="nfl_id").iter_rows())
    rng = dry.dryRng()
    reports, scr = {}, []
    for nm, t in zip(("all", "rookie", "deployment"), tables, strict=True):
        s, rep = dry.scrambleOutcomes(t, positions, rng, f"speed-carry outcomes {nm}")
        scr.append(s)
        reports[nm] = rep
    return (scr[0], scr[1], scr[2]), reports


def stage2() -> None:
    isDry = dry.isDryRun()
    lock = dry.DRY_LOCK if isDry else requireLocked()
    rng = np.random.default_rng(SEED)
    ft = featureTable()
    pooled = pooledAttemptVar(ft)
    v = verticalRoutes(withValues=False)
    counts = routeCounts(v)
    prim = population(ft, counts)
    if not isDry:
        requireHash(lock, "carry_idset_sha256", idsetSha(prim["nfl_id"].to_list()))
    (outAll, outRookie, outDep), scramble = gameOutcomes(isDry, v)
    ftL = ft.with_columns(pl.col("pick").log().alias("log_pick"), (~pl.col("drafted")).cast(pl.Float64).alias("undrafted"))
    primL = population(ftL, counts)
    res: dict[str, Any] = {"primary": runOne(prim, outAll, pooled, rng)}
    res["sensitivities"] = {
        "deployment_adjusted": runOne(prim, outDep, pooled, rng),
        "drafted_only": runOne(population(ft, counts, draftedOnly=True), outAll, pooled, rng),
        "one_attempt_added": runOne(population(ft, counts, minAtt=1), outAll, pooled, rng),
        "rookie_season_only": runOne(population(ft, counts, rookie=True), outRookie, pooled, rng),
        "stopwatch_gap_partial_pick_ngs_forty_ten": runOne(
            primL, outAll, pooled, rng, ["log_pick", "undrafted", "ngs_athleticism_score", "forty", "ten_yd_split"]),
    }
    raw = ROWS.index(res["primary"]["wording_row"])
    fin, flips = finalRow(raw, res["primary"]["r"], {k: v["r"] for k, v in res["sensitivities"].items()})
    res["wording"] = {"raw_row": ROWS[raw], "final_row": ROWS[fin], "sign_flips": flips,
                      "U_capped": min(res["primary"]["rho_hi95"], 1.0)}
    res["rule1_reported_not_partialled"] = {
        "log_pick_given_undrafted_flag": runOne(primL, outAll, pooled, rng, ["undrafted"], xCol="log_pick"),
        "ngs_athleticism_score": runOne(primL, outAll, pooled, rng, xCol="ngs_athleticism_score"),
    }
    res["descriptive_sd_ratio_game_over_combine"] = sdRatio(prim.join(outAll, on="nfl_id"), pooled, rng, NBOOT)
    sc = speedCarry(prim.join(outAll, on="nfl_id"))
    res["speed_carry_metric"] = {"definition": speedCarry.__doc__, "players": sc.to_dicts()}
    res["notes"] = {"sensitivities": "cannot rescue a null primary; Stopwatch Gap version is an interval only",
                    "interval_995": "descriptive, for BH reporting only", "bh_family_m": 12}
    payload = {"question": "Speed Carry (test #11) Stage 2, locked run", "method": __doc__, "seed": SEED,
               "nboot": NBOOT, "wording_rows": WORDING, "carry_idset_sha256": lock["carry_idset_sha256"],
               "code_commit": lock["code_commit"], "results": res}
    if isDry:
        payload["question"] = "Speed Carry (test #11) SHUFFLED-OUTCOME DRY RUN; noise by construction, not a result"
        payload["dry_run"] = {"seed": dry.DRYRUN_SEED, "derangement_reports": scramble}
    print("wording:", res["wording"]["raw_row"], "->", res["wording"]["final_row"])
    if isDry:
        print("wrote", dry.dryWrite(dry.outName("speed-carry", True), r6(payload)).name)
    else:
        print("wrote", writeResults("speed-carry", r6(payload)).name)


def checkGameSide() -> None:
    """Build every game-only outcome table and print shapes only (no Combine feature loaded, no values printed)."""
    for nm, f in [("all", lambda: routeOutcomes()), ("rookie", lambda: routeOutcomes(True)), ("deploy", deploymentAdjustedOutcomes)]:
        t = f()
        print(f"{nm}: players {t.height}, columns {t.columns}, null ybar {t['ybar'].null_count()}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage2", action="store_true")
    ap.add_argument("--check-game-side", action="store_true")
    a = ap.parse_args()
    if a.check_game_side:
        checkGameSide()
    elif a.stage2:
        stage2()
    else:
        stage0()


if __name__ == "__main__":
    main()
