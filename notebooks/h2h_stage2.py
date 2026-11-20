"""Test #12, Speed Exchange Rate (rookie WR vs DB head-to-head): rep builder, feature, estimator.

OUTCOME-BLIND. The default main() writes results/h2h-stage0.json: exact counts only, built from ids,
labels and the Combine feature. It never reads a separation value. The outcome join lives in
joinOutcome(), which refuses unless prereg_lock.requireLocked() passes (SPEED_CARRY_STAGE2=1, lock marker
docs/prereg/speed-carry.lock, code unchanged since its code_commit) and runStage2 has matched the rebuilt
primary and >=1-attempt rep sets to h2h_rep_set_sha256 / h2h_ge1_rep_set_sha256 in the marker.
h2h_sim.py imports this module for the SAME estimator and never calls joinOutcome().

Pre-registered specification
- Reps: REG 2023-25 pass plays where a Combine WR and a Combine DB are mutual nearest tracked players at
  ball_snap, lateral gap <= 2 yd, depth <= 10 yd (rule R2, reframe_game_structure.bPairs), all routes.
  Reps need separation_at_pass_forward to be non-missing (availability flag only) and both players a
  Combine forty feature. Unit: rep.
- Outcome (Stage 2 only): player_play.separation_at_pass_forward of the receiver, in yd (the same column
  reframe_game_structure uses). Caveat: it is the receiver's separation from the nearest defender of any
  kind, which may not be the matched DB.
- Feature: forty top-speed gap = WR cbar - DB cbar, each cbar the mean over the player's usable forty
  attempts (statuses ok + peak_at_end; reframe_power_sim.loadCombineSpeed). PRIMARY needs both players
  to have >= 2 usable attempts (WORKFLOW rule 6); the set with >= 1 attempt is a sensitivity.
- Estimand delta: yd of separation per 1 yd/s of gap, with route fixed effects (OLS, weights 1).
  Sensitivity: route x season cells.
- Inference: INFERENCE (chosen in h2h_sim.py by null coverage >= 0.94 in simulation).
- Pre-written conclusion (conclusionFor), checked in this order: upper95 < 0 -> "unexpected sign: the slower
  player's side gains separation"; lower95 (raw gap) > 0 -> "speed edge buys separation: delta [CI]";
  U < 0.5 where U = max(upper95 on the raw gap, upper95 on the calibrated gap gap_cal) -> "a 1 yd/s
  Combine speed edge buys less than U yd of separation"; otherwise "no informative bound".
- p-value for the BH family: two-sided t p from the jackknife SE with the CI's df (min(WR, DB clusters) - 1).
- Stage 2 only, report-only sensitivity: add WR-DB gaps in log pick, undrafted flag and NGS score.
"""

import hashlib
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prereg_dryrun as dry  # noqa: E402
import prereg_lock  # noqa: E402
import reframe_power_sim as ps  # noqa: E402

from bowl.paths import rawDataDir, resultsDir  # noqa: E402
from bowl.results import writeResults  # noqa: E402

SEED = 20261118
UPPER_BOUND = 0.5
Z05 = 1.959964
MIN_ATTEMPTS = 2
RULE = "R2_any_aligned"
KEY = ["game_id", "play_id", "nfl_id"]
# Chosen by null coverage in h2h_sim.py (see results/h2h-sim.json, method_selection).
INFERENCE = "jack_cgm_t"
BOOT_B = 999


# ---------------------------------------------------------------------------------------------
# Reps and feature (outcome-blind)
# ---------------------------------------------------------------------------------------------
def buildReps() -> pl.DataFrame:
    """R2 WR-DB reps with separation available: ids and labels only (no outcome values).

    Built from raw tracking via rawDataDir() with the bPairs rule of reframe_game_structure (slow).
    """
    import reframe_game_structure as gsm

    pop = gsm.loadPopulation().select("nfl_id", "combine_position")
    pp = gsm.loadPlayerPlay()
    sns, fws = [], []
    for season in gsm.SEASONS:
        _, sn, fw = gsm.seasonTables(season)
        sns.append(sn)
        fws.append(fw)
    t = gsm.bPairs(pp, pl.concat(sns), pl.concat(fws), pop)[RULE]
    return (
        t.filter((pl.col("combine_position") == "WR") & pl.col("sep_avail"))
        .select(*KEY, "db_id", "route_ran", "route_group", "season", "week")
        .sort("game_id", "play_id", "nfl_id")
    )


def attachFeatures(reps: pl.DataFrame, cf: pl.DataFrame) -> pl.DataFrame:
    """Add WR and DB forty attempt count k, mean cbar and calibrated xcal; keep reps with both features."""
    w = cf.filter(pl.col("combine_position") == "WR").select(
        "nfl_id", pl.col("k").alias("k_wr"), pl.col("cbar").alias("c_wr"), pl.col("xcal").alias("x_wr"),
        pl.col("postvar").alias("pv_wr"), pl.col("pick").alias("pick_wr"), pl.col("drafted").alias("dr_wr"),
        pl.col("ngs_athleticism_score").alias("ngs_wr"))
    d = cf.filter(pl.col("combine_position") == "DB").select(
        pl.col("nfl_id").alias("db_id"), pl.col("k").alias("k_db"), pl.col("cbar").alias("c_db"),
        pl.col("xcal").alias("x_db"), pl.col("postvar").alias("pv_db"), pl.col("pick").alias("pick_db"),
        pl.col("drafted").alias("dr_db"), pl.col("ngs_athleticism_score").alias("ngs_db"))
    return reps.join(w, on="nfl_id", how="inner").join(d, on="db_id", how="inner").with_columns(
        (pl.col("c_wr") - pl.col("c_db")).alias("gap"),
        (pl.col("x_wr") - pl.col("x_db")).alias("gap_cal"),
    ).sort("game_id", "play_id", "nfl_id")


def primaryReps(reps: pl.DataFrame) -> pl.DataFrame:
    """PRIMARY rep set: both players have >= MIN_ATTEMPTS usable forty attempts."""
    return reps.filter((pl.col("k_wr") >= MIN_ATTEMPTS) & (pl.col("k_db") >= MIN_ATTEMPTS))


def repSetSha(reps: pl.DataFrame) -> str:
    """sha256 of the sorted int64 (game_id, play_id, nfl_id, db_id) rows."""
    key = reps.select(*KEY, "db_id").sort(*KEY, "db_id").to_numpy().astype(np.int64)
    return hashlib.sha256(key.tobytes()).hexdigest()


def codes(a: np.ndarray) -> np.ndarray:
    """Dense integer codes 0..G-1 for an array of labels."""
    return np.unique(a, return_inverse=True)[1].ravel()


# ---------------------------------------------------------------------------------------------
# Estimator: OLS slope with fixed-effect cells, two-way (WR, DB) inference
# ---------------------------------------------------------------------------------------------
class Design:
    """Fixed design (gap, FE cells, WR and DB clusters) with a reusable bootstrap weight set.

    fit(y) returns the slope delta and 95% intervals for every inference method. The pigeonhole
    resampling weights are drawn once per design (common random numbers across fits), so the sim can
    run thousands of fits cheaply; every interval is still a valid bootstrap interval for its fit.
    """

    METHODS = ("cgm_z", "cgm_t", "pigeonhole_pct", "pigeonhole_z", "pigeonhole_t", "wild_t", "boot_cgm_t", "jack_cgm_t")

    def __init__(self, gap: np.ndarray, cell: np.ndarray, wr: np.ndarray, db: np.ndarray,
                 B: int = BOOT_B, seed: int = SEED + 1, extra: bool = True) -> None:
        self.extra = extra
        self.N = len(gap)
        self.x = np.asarray(gap, dtype=float)
        self.cell = codes(cell)
        self.R = int(self.cell.max()) + 1
        self.F = (self.cell[:, None] == np.arange(self.R)[None, :]).astype(float)
        self.cnt = self.F.sum(0)
        self.FT = self.F.T
        self.wi, self.di = codes(wr), codes(db)
        self.pi = codes(self.wi * (self.di.max() + 1) + self.di)
        self.Gw, self.Gd, self.Gp = int(self.wi.max()) + 1, int(self.di.max()) + 1, int(self.pi.max()) + 1
        self.xt = self.partial(self.x)
        self.sxx = float(self.xt @ self.xt)
        self.B = B
        self.rng = np.random.default_rng(seed)
        # pigeonhole weights: independent multinomial resampling of WRs and of DBs
        cw = self.rng.multinomial(self.Gw, np.full(self.Gw, 1 / self.Gw), size=B).T.astype(float)
        cd = self.rng.multinomial(self.Gd, np.full(self.Gd, 1 / self.Gd), size=B).T.astype(float)
        self.FxT = (self.F * self.x[:, None]).T
        self.Fx2T = (self.F * (self.x**2)[:, None]).T
        self.ws = {"pig": self._weightSet(cw[self.wi] * cd[self.di])}
        if self.extra:
            # one-way cluster bootstraps (WR, DB, pair) and leave-one-cluster-out jackknife weights
            cp = self.rng.multinomial(self.Gp, np.full(self.Gp, 1 / self.Gp), size=B).T.astype(float)
            self.ws["boot_w"] = self._weightSet(cw[self.wi])
            self.ws["boot_d"] = self._weightSet(cd[self.di])
            self.ws["boot_p"] = self._weightSet(cp[self.pi])
            for nm, g, G in (("w", self.wi, self.Gw), ("d", self.di, self.Gd), ("p", self.pi, self.Gp)):
                self.ws["jk_" + nm] = self._weightSet((g[:, None] != np.arange(G)[None, :]).astype(float))
        # sorted orders for cluster sums via reduceat
        self.ord = {}
        for nm, g in (("w", self.wi), ("d", self.di), ("p", self.pi)):
            o = np.argsort(g, kind="stable")
            gs = g[o]
            starts = np.r_[0, np.flatnonzero(np.diff(gs)) + 1]
            self.ord[nm] = (o, starts)

    def _weightSet(self, W: np.ndarray) -> dict[str, np.ndarray]:
        """Precompute the x-side weighted sums for a weight matrix (N x K) so slopes(y) is two matmuls."""
        Sw = self.FT @ W
        Sx = self.FxT @ W
        ok = Sw > 0
        Dxx = (self.Fx2T @ W - np.where(ok, Sx**2 / np.where(ok, Sw, 1), 0)).sum(0)
        return {"W": W, "Sw": Sw, "Sx": Sx, "ok": ok, "Dxx": Dxx}

    def slopes(self, name: str, y: np.ndarray) -> np.ndarray:
        """FE slope of y for every weight column of weight set `name`."""
        w = self.ws[name]
        Sy = (self.F * y[:, None]).T @ w["W"]
        Sxy = (self.F * (self.x * y)[:, None]).T @ w["W"]
        ok = w["ok"]
        Dxy = (Sxy - np.where(ok, w["Sx"] * Sy / np.where(ok, w["Sw"], 1), 0)).sum(0)
        return Dxy / w["Dxx"]

    def partial(self, v: np.ndarray) -> np.ndarray:
        """Remove FE-cell means (v is N or N x m)."""
        m = (self.FT @ v) / (self.cnt if v.ndim == 1 else self.cnt[:, None])
        return v - self.F @ m

    def clusterSum(self, S: np.ndarray, nm: str) -> np.ndarray:
        """Sum rows of S (N or N x m) within WR / DB / pair clusters."""
        o, starts = self.ord[nm]
        return np.add.reduceat(S[o], starts, axis=0)

    def cgmVar(self, S: np.ndarray) -> np.ndarray:
        """Two-way cluster variance of the slope from scores S = xt * resid (N or N x m)."""
        v = 0.0
        for nm, G, sgn in (("w", self.Gw, 1), ("d", self.Gd, 1), ("p", self.Gp, -1)):
            cs = self.clusterSum(S, nm)
            v = v + sgn * (G / (G - 1)) * (cs**2).sum(0)
        return np.maximum(v / self.sxx**2, 1e-12)

    def fit(self, y: np.ndarray, methods: tuple[str, ...] | None = None) -> dict[str, Any]:
        """Slope, SEs and 95% CI per method for outcome vector y (length N)."""
        methods = methods or self.METHODS
        yt = self.partial(np.asarray(y, dtype=float))
        b = float(self.xt @ yt / self.sxx)
        e = yt - self.xt * b
        se = float(np.sqrt(self.cgmVar(self.xt * e)))
        tcrit = _tQuantile(min(self.Gw, self.Gd) - 1)
        out: dict[str, Any] = {"est": b, "se_cgm": se}
        out["cgm_z"] = (b - Z05 * se, b + Z05 * se)
        out["cgm_t"] = (b - tcrit * se, b + tcrit * se)
        if any(m.startswith("pigeonhole") for m in methods):
            bs = self.slopes("pig", y)
            sb = float(bs.std(ddof=1))
            out["se_pigeonhole"] = sb
            out["pigeonhole_pct"] = tuple(np.quantile(bs, [0.025, 0.975]))
            out["pigeonhole_z"] = (b - Z05 * sb, b + Z05 * sb)
            out["pigeonhole_t"] = (b - tcrit * sb, b + tcrit * sb)
        if "boot_cgm_t" in methods:
            v = {nm: float(self.slopes("boot_" + nm, y).var(ddof=1)) for nm in "wdp"}
            sbc = float(np.sqrt(max(v["w"] + v["d"] - v["p"], 1e-12)))
            out["boot_cgm_t"] = (b - tcrit * sbc, b + tcrit * sbc)
            out["se_boot_cgm"] = sbc
        if "jack_cgm_t" in methods:
            v = {}
            for nm, G in (("w", self.Gw), ("d", self.Gd), ("p", self.Gp)):
                bj = self.slopes("jk_" + nm, y)
                v[nm] = (G - 1) / G * float(((bj - bj.mean()) ** 2).sum())
            sjk = float(np.sqrt(max(v["w"] + v["d"] - v["p"], 1e-12)))
            out["jack_cgm_t"] = (b - tcrit * sjk, b + tcrit * sjk)
            out["se_jack_cgm"] = sjk
        if "wild_t" in methods:
            xi_w = _webb(self.rng, (self.Gw, self.B))
            xi_d = _webb(self.rng, (self.Gd, self.B))
            eps = e[:, None] * ((xi_w[self.wi] + xi_d[self.di]) / np.sqrt(2.0))
            eps = self.partial(eps)
            bd = (self.xt @ eps) / self.sxx
            res = eps - self.xt[:, None] * bd[None, :]
            sstar = np.sqrt(self.cgmVar(self.xt[:, None] * res))
            tstar = bd / sstar
            q = np.quantile(tstar, [0.025, 0.975])
            out["wild_t"] = (b - q[1] * se, b - q[0] * se)
        return out


def _webb(rng: np.random.Generator, shape: tuple[int, int]) -> np.ndarray:
    """Webb six-point weights (mean 0, variance 1)."""
    vals = np.array([-np.sqrt(1.5), -1.0, -np.sqrt(0.5), np.sqrt(0.5), 1.0, np.sqrt(1.5)])
    return vals[rng.integers(0, 6, size=shape)]


def _tQuantile(df: int) -> float:
    """97.5th percentile of Student t via a Cornish-Fisher expansion (numpy only; error < 0.001 for df >= 20)."""
    z = Z05
    g1 = (z**3 + z) / 4
    g2 = (5 * z**5 + 16 * z**3 + 3 * z) / 96
    g3 = (3 * z**7 + 19 * z**5 + 17 * z**3 - 15 * z) / 384
    return float(z + g1 / df + g2 / df**2 + g3 / df**3)


def betaCf(a: float, b: float, x: float) -> float:
    """Continued fraction for the incomplete beta function (Lentz)."""
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 500):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 / (1 + aa * d if abs(1 + aa * d) > tiny else tiny)
        c = 1 + aa / c if abs(1 + aa / c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 / (1 + aa * d if abs(1 + aa * d) > tiny else tiny)
        c = 1 + aa / c if abs(1 + aa / c) > tiny else tiny
        de = d * c
        h *= de
        if abs(de - 1) < 1e-13:
            break
    return h


def betaInc(a: float, b: float, x: float) -> float:
    """Regularised incomplete beta I_x(a, b)."""
    if x <= 0 or x >= 1:
        return float(x >= 1)
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1) / (a + b + 2):
        return bt * betaCf(a, b, x) / a
    return 1 - bt * betaCf(b, a, 1 - x) / b


def tCdfTwoSidedP(t: float, df: int) -> float:
    """Two-sided Student-t p-value: I_{df/(df+t^2)}(df/2, 1/2)."""
    return float(betaInc(df / 2.0, 0.5, df / (df + t * t)))


def rowOf(lo: float, hi: float, hiU: float) -> str:
    """Conclusion row, mutually exclusive, checked in the pre-registered order."""
    if hi < 0:
        return "negative"
    positive, bounded = lo > 0, hiU < UPPER_BOUND
    if positive and bounded:
        return "positive_and_bounded"
    return "positive" if positive else ("bounded" if bounded else "uninformative")


def conclusionFor(lo: float, hi: float, est: float, hiCal: float | None = None) -> dict[str, Any]:
    """The pre-written conclusion for a 95% interval on the raw gap; the bound U uses max(hi, hiCal)."""
    U = hi if hiCal is None else max(hi, hiCal)
    row = rowOf(lo, hi, U)
    text = {
        "negative": f"unexpected sign: the slower player's side gains separation (delta {est:.2f} [{lo:.2f}, {hi:.2f}])",
        "bounded": f"a 1 yd/s Combine speed edge buys less than {U:.2f} yd of separation",
        "positive": f"speed edge buys separation: delta {est:.2f} yd per yd/s [{lo:.2f}, {hi:.2f}]",
        "positive_and_bounded": f"speed edge buys separation: delta {est:.2f} yd per yd/s [{lo:.2f}, {hi:.2f}]; "
        f"it buys less than {U:.2f} yd",
        "uninformative": "no informative bound",
    }[row]
    return {"row": row, "text": text, "bound_U": U, "upper_lt_0p5": bool(U < UPPER_BOUND), "lower_gt_0": bool(lo > 0)}


def makeDesign(reps: pl.DataFrame, feature: str = "gap", fe: str = "route", B: int = BOOT_B) -> Design:
    """Design from a rep table with features. fe: 'route' (primary) or 'route_season'."""
    route = reps["route_ran"].to_numpy()
    cell = route if fe == "route" else np.array([f"{r}|{s}" for r, s in zip(route, reps["season"].to_numpy())])
    return Design(reps[feature].to_numpy(), cell, reps["nfl_id"].to_numpy(), reps["db_id"].to_numpy(), B=B)


def estimateDelta(reps: pl.DataFrame, y: np.ndarray, feature: str = "gap", fe: str = "route",
                  method: str = INFERENCE, withCal: bool = True) -> dict[str, Any]:
    """Estimation function used by Stage 2 and by the simulation: delta, 95% CI by `method`, BH p, conclusion.

    The conclusion's bound U also uses the calibrated-gap interval when feature == "gap" and withCal.
    """
    des = makeDesign(reps, feature, fe)
    r = des.fit(y)
    lo, hi = r[method]
    df = min(des.Gw, des.Gd) - 1
    se = (hi - lo) / (2 * _tQuantile(df))
    out = {"n_reps": des.N, "n_wr": des.Gw, "n_db": des.Gd, "n_pairs": des.Gp, "est": r["est"], "se_cgm": r["se_cgm"],
           "method": method, "ci95": [lo, hi], "se": se, "df": df,
           "p_two_sided_t": tCdfTwoSidedP(r["est"] / se, df)}
    hiCal = None
    if withCal and feature == "gap":
        rc = makeDesign(reps, "gap_cal", fe).fit(y, (method,))
        hiCal = rc[method][1]
        out["est_calibrated"], out["ci95_calibrated"] = rc["est"], list(rc[method])
    out["conclusion"] = conclusionFor(lo, hi, r["est"], hiCal)
    return out


def covariateSensitivity(reps: pl.DataFrame, y: np.ndarray) -> dict[str, Any]:
    """Report-only: delta with route FE plus WR-DB gaps in log pick, undrafted flag and NGS score.

    OLS on dense dummies; SE from the leave-one-cluster-out jackknife (WR + DB - pair), t with min(G)-1 df.
    """
    d = reps.drop_nulls(["ngs_wr", "ngs_db"])
    mask = reps.select(pl.col("ngs_wr").is_not_null() & pl.col("ngs_db").is_not_null()).to_series().to_numpy()
    yy = np.asarray(y)[mask]
    route = d["route_ran"].to_numpy()
    F = (route[:, None] == np.unique(route)[None, :]).astype(float)
    cov = np.column_stack([np.log(d["pick_wr"].to_numpy()) - np.log(d["pick_db"].to_numpy()),
                           (~d["dr_wr"].to_numpy()).astype(float) - (~d["dr_db"].to_numpy()).astype(float),
                           d["ngs_wr"].to_numpy() - d["ngs_db"].to_numpy()])
    X = np.column_stack([d["gap"].to_numpy(), cov, F])
    wi, di = codes(d["nfl_id"].to_numpy()), codes(d["db_id"].to_numpy())
    pi = codes(wi * (di.max() + 1) + di)

    def slope(m: np.ndarray) -> float:
        return float(np.linalg.lstsq(X[m], yy[m], rcond=None)[0][0])

    b = slope(np.ones(len(yy), dtype=bool))
    v = 0.0
    for g, sgn in ((wi, 1), (di, 1), (pi, -1)):
        G = int(g.max()) + 1
        bj = np.array([slope(g != k) for k in range(G)])
        v += sgn * (G - 1) / G * float(((bj - bj.mean()) ** 2).sum())
    se = float(np.sqrt(max(v, 1e-12)))
    df = int(min(wi.max(), di.max()))
    t = _tQuantile(df)
    return {"n_reps": int(len(yy)), "est": b, "se": se, "ci95": [b - t * se, b + t * se],
            "p_two_sided_t": tCdfTwoSidedP(b / se, df), "covariates": ["d_log_pick", "d_undrafted", "d_ngs"],
            "note": "report-only; in case the WORKFLOW rule-1 exception is not extended to #12"}


# ---------------------------------------------------------------------------------------------
# Stage 2 (guarded) and Stage 0
# ---------------------------------------------------------------------------------------------
def joinOutcome(reps: pl.DataFrame) -> pl.DataFrame:
    """Attach separation_at_pass_forward (the ONLY place a game outcome value is read). Guarded."""
    isDry = dry.isDryRun()
    if not isDry:
        prereg_lock.requireLocked()
    sep = pl.read_csv(rawDataDir() / "player_play.csv", null_values=["NA"], infer_schema_length=20000,
                      columns=[*KEY, "separation_at_pass_forward"])
    j = reps.join(sep, on=KEY, how="left").drop_nulls("separation_at_pass_forward")
    if isDry:  # dry run: the unscrambled outcome never leaves this function
        j, rep = dry.scrambleWithinGroup(j, ["separation_at_pass_forward"], "route_ran", dry.dryRng(1), "h2h separation within route")
        DRY_REPORTS.append(rep)
    return j


DRY_REPORTS: list[dict[str, Any]] = []


def runStage2() -> dict[str, Any]:
    """Primary estimate plus sensitivities. Guarded; not run during pre-registration."""
    isDry = dry.isDryRun()
    lock = dry.DRY_LOCK if isDry else prereg_lock.requireLocked()
    allReps = attachFeatures(buildReps(), ps.loadCombineSpeed()[0])
    reps = primaryReps(allReps)
    if not isDry:
        prereg_lock.requireHash(lock, "h2h_rep_set_sha256", repSetSha(reps))
        prereg_lock.requireHash(lock, "h2h_ge1_rep_set_sha256", repSetSha(allReps))
    reps = joinOutcome(reps)
    y = reps["separation_at_pass_forward"].to_numpy()
    out = {"primary": estimateDelta(reps, y), "code_commit": lock["code_commit"]}
    a1 = joinOutcome(allReps)
    out["sens_ge1_attempt"] = estimateDelta(a1, a1["separation_at_pass_forward"].to_numpy())
    out["sens_route_x_season_fe"] = estimateDelta(reps, y, fe="route_season")
    out["sens_calibrated_feature"] = estimateDelta(reps, y, feature="gap_cal", withCal=False)
    out["sens_baseline_covariates"] = covariateSensitivity(reps, y)
    if isDry:
        out["dry_run"] = {"note": "SHUFFLED-OUTCOME DRY RUN; noise by construction, not a result", "seed": dry.DRYRUN_SEED,
                          "derangement_reports": DRY_REPORTS}
        path = dry.dryWrite(dry.outName("h2h", True), ps.r6(out))
    else:
        path = writeResults("h2h-stage2", ps.r6(out))
    print(f"wrote {path.name}")
    return out


def countBlock(t: pl.DataFrame) -> dict[str, Any]:
    """Reps, WR, DB, pairs and reps-per-player summaries for a rep table."""
    if t.height == 0:
        return {"reps": 0}
    wr = t.group_by("nfl_id").len()
    db = t.group_by("db_id").len()
    pr = t.group_by("nfl_id", "db_id").len()
    return {"reps": t.height, "n_wr": wr.height, "n_db": db.height, "n_pairs": pr.height,
            "median_reps_per_wr": float(wr["len"].median()), "median_reps_per_db": float(db["len"].median()),
            "max_reps_per_wr": int(wr["len"].max()), "max_reps_per_db": int(db["len"].max()),
            "median_reps_per_pair": float(pr["len"].median()), "max_reps_per_pair": int(pr["len"].max())}


def stage0() -> dict[str, Any]:
    """Exact counts for the pre-registration. No separation value is read."""
    cf, model = ps.loadCombineSpeed()
    allReps = buildReps()
    allFeat = attachFeatures(allReps, cf)
    reps = primaryReps(allFeat)
    digest = repSetSha(reps)
    des = makeDesign(reps)
    gap = reps["gap"].to_numpy()
    routeCounts = reps.group_by("route_ran").len().sort("len", descending=True)
    cells = reps.group_by("route_ran", "season").len()
    payload = {
        "question": "Test #12 Speed Exchange Rate: exact Stage 0 counts for the rookie WR vs DB head-to-head.",
        "hard_rule": "outcome-blind: ids, labels and the Combine feature only; no separation value read",
        "method": __doc__,
        "rule": "R2_any_aligned: REG 2023-25, mutual nearest tracked WR/DB at ball_snap, lateral <= 2 yd, depth <= 10 yd, all routes",
        "seed": SEED,
        "inference_method": INFERENCE,
        "bootstrap_reps": BOOT_B,
        "reps_matched_before_feature_filter": countBlock(allReps),
        "reps_dropped_no_combine_feature": allReps.height - allFeat.height,
        "reps_with_feature_ge1_attempt": countBlock(allFeat),
        "primary_definition": f"both players >= {MIN_ATTEMPTS} usable forty attempts",
        "primary": countBlock(reps),
        "primary_reps_dropped_vs_ge1": allFeat.height - reps.height,
        "primary_share_dropped_vs_ge1": (allFeat.height - reps.height) / allFeat.height,
        "wr_with_lt2_attempts": int(allFeat.filter(pl.col("k_wr") < 2)["nfl_id"].n_unique()),
        "db_with_lt2_attempts": int(allFeat.filter(pl.col("k_db") < 2)["db_id"].n_unique()),
        "h2h_ge1_rep_set_sha256": repSetSha(allFeat),
        "by_season": {str(s): countBlock(g) for (s,), g in sorted(reps.partition_by("season", as_dict=True).items())},
        "by_route_group": {str(s): countBlock(g) for (s,), g in sorted(reps.partition_by("route_group", as_dict=True).items())},
        "by_route": {r: n for r, n in routeCounts.iter_rows()},
        "route_fe_cells": {"routes": routeCounts.height, "route_x_season_cells": cells.height,
                           "min_reps_per_route_x_season": int(cells["len"].min()),
                           "route_x_season_cells_lt_5_reps": int((cells["len"] < 5).sum())},
        "attempts_per_player": {
            "wr_median_k": float(reps.group_by("nfl_id").agg(pl.col("k_wr").first())["k_wr"].median()),
            "db_median_k": float(reps.group_by("db_id").agg(pl.col("k_db").first())["k_db"].median()),
        },
        "feature": {"gap_mean_ydps": float(gap.mean()), "gap_sd_ydps": float(gap.std()),
                    "gap_sd_after_route_fe": float(np.sqrt(des.sxx / des.N)),
                    "tau_wr": model["WR"]["tau"], "tau_db": model["DB"]["tau"],
                    "mean_lambda_wr": model["WR"]["mean_lambda"], "mean_lambda_db": model["DB"]["mean_lambda"]},
        "h2h_rep_set_sha256": digest,
        "rep_set_sha256_note": "sha256 of the sorted int64 (game_id, play_id, nfl_id, db_id) rows of the primary rep set; Stage 2 refuses if its raw rebuild differs",
    }
    path = writeResults("h2h-stage0", ps.r6(payload))
    p = payload["primary"]
    print(f"wrote {path.name}: reps {p['reps']} WR {p['n_wr']} DB {p['n_db']} pairs {p['n_pairs']}; "
          f"dropped no-feature {payload['reps_dropped_no_combine_feature']}; "
          f"ge1-attempt sensitivity {payload['reps_with_feature_ge1_attempt']['reps']}")
    return payload


def main(argv: list[str]) -> None:
    if "--stage2" in argv:
        runStage2()
    else:
        stage0()


if __name__ == "__main__":
    main(sys.argv[1:])
