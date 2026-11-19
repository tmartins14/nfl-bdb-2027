"""Reach viability: outcome-blind power check for personal Combine motion envelopes on targeted passes.

OUTCOME-BLIND. No contest outcome (pass_result, PBU, incompletion, defender distance at arrival) is
loaded. Inputs from games: defender and receiver position/velocity at pass_forward, the targeted
receiver's position and time at pass_arrived (catch point, ball-flight time), route_ran, coverage
labels and team ids. Defender rows at pass_arrived are dropped as soon as they are read. Every
contest / closure outcome below is SIMULATED from the real geometry and real shrunk envelopes.

Run: BDB_DATA_DIR=... PYTHONPATH=src python notebooks/reach_viability.py   (REACH_REPS sets reps/cell)

Parts
1. DB envelope parameters from Combine tracking: vmax (forty max smoothed speed), tau (exponential
   acceleration time constant fitted on the forty's accelerating segment, memoryless so it is
   identifiable from moving starts), abrake (peak deceleration in the 45-degree back-pedal and
   transition; 2024 class set missing because those clips stop before the break). Attempt ICC(2,1),
   true between-player SD, shrinkage toward the stopwatch prediction (forty + ten split) by residual
   reliability (toward the DB mean when the stopwatch is missing). Reach-distance spread at 1.0/1.5/2.0 s.
2. Target-DB pairs: rule A closest tracked defender at pass_forward is a Combine DB; zone-handoff
   exclusion (second-closest tracked defender within 2 yd of the first); rule B nearest tracked
   MAN-assigned DB on a MAN_COVERAGE play, within 5 yd of the receiver at pass_forward.
3. Power simulation: truth envelope = generic + strength x (true personal - generic), true personal
   drawn from the shrinkage posterior. Contest ~ logistic(time margin); analysis = logistic on
   margin + route family + air time, leave-one-season-out log loss, generic vs personal (and vs
   stopwatch), DB-clustered bootstrap CI. Alternative continuous outcome: ball-flight closure.
"""

import os
from typing import Any

import numpy as np
import polars as pl

from bowl.paths import rawDataDir
from bowl.results import writeResults

RAW = rawDataDir()
SEED = 20261119
DT = 0.1
REACT = 0.2  # generic reaction delay after pass_forward, identical for every model
BACKPEDAL_V = 2.5  # yd/s, envelope scenarios
SEASONS = (2023, 2024, 2025)
KEY = ["game_id", "play_id", "nfl_id"]
PKEY = ["game_id", "play_id"]
TIME_FMT = "%Y-%m-%dT%H:%M:%S%.f"
FORTY = "FORTY_YARD_DASH"
BP45 = "BACK_PEDAL_AND_TRANSITION_45_DEGREE_REACTION"
BRAKE_DRILLS = [BP45, "BACK_PEDAL_AND_90_DEGREE_BREAK_TO_BALL", "BOX_DRILL", "W_DRILL"]
ROUTE_FAMILY = {
    "GO": "vertical", "POST": "vertical", "CORNER": "vertical", "WHEEL": "vertical",
    "HITCH": "hitchComeback",
    "OUT": "breaking", "IN": "breaking", "SLANT": "breaking", "CROSS": "breaking",
    "SCREEN": "flatScreen", "FLAT": "flatScreen", "ANGLE": "flatScreen",
}
FAMILIES = ["vertical", "hitchComeback", "breaking", "flatScreen"]
PARAMS = ["vmax", "tau", "abrake"]
CLIP = {"vmax": (6.0, 12.0), "tau": (0.3, 2.5), "abrake": (2.0, 15.0)}
N_BOOT = 500
REPS = int(os.environ.get("REACH_REPS", "200"))


def r6(x: Any) -> Any:
    """Round floats recursively; non-finite to None; numpy scalars to Python."""
    if isinstance(x, (float, np.floating)):
        return None if not np.isfinite(x) else round(float(x), 6)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, dict):
        return {str(k): r6(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [r6(v) for v in x]
    return x


# ----------------------------------------------------------------------------- Combine envelopes
def movingMean5(s: np.ndarray) -> np.ndarray:
    """Centred 5-frame moving mean; the window shrinks at the clip edges."""
    k = np.ones(5)
    return np.convolve(s, k, mode="same") / np.convolve(np.ones(len(s)), k, mode="same")


def fortyParams(s: np.ndarray) -> tuple[float, float]:
    """(vmax, tau) from one forty clip. tau from log(vmax - v) ~ t on 0.3-0.9 vmax frames before the peak."""
    if len(s) < 8:
        return np.nan, np.nan
    sm = movingMean5(s)
    vmax = float(sm.max())
    j = int(sm.argmax())
    seg = np.arange(j + 1)
    m = (sm[seg] >= 0.3 * vmax) & (sm[seg] <= 0.9 * vmax)
    if m.sum() < 4:
        return vmax, np.nan
    t = seg[m] * DT
    y = np.log(vmax * 1.01 - sm[seg][m])
    slope = np.polyfit(t, y, 1)[0]
    return vmax, (float(-1.0 / slope) if slope < 0 else np.nan)


def peakDecel(s: np.ndarray) -> float:
    """Peak deceleration magnitude (yd/s^2) from smoothed speed."""
    if len(s) < 8:
        return np.nan
    return float(-np.gradient(movingMean5(s), DT).min())


def iccBatch(y: np.ndarray) -> np.ndarray:
    """ICC(2,1) for y of shape (B, n, 2)."""
    _, n, k = y.shape
    gm = y.mean(axis=(1, 2), keepdims=True)
    rm, cm = y.mean(axis=2, keepdims=True), y.mean(axis=1, keepdims=True)
    msr = k * np.sum((rm - gm) ** 2, axis=(1, 2)) / (n - 1)
    msc = n * np.sum((cm - gm) ** 2, axis=(1, 2)) / (k - 1)
    mse = np.sum((y - rm - cm + gm) ** 2, axis=(1, 2)) / ((n - 1) * (k - 1))
    with np.errstate(all="ignore"):
        return (msr - mse) / (msr + (k - 1) * mse + k * (msc - mse) / n)


def loadAttempts(dbIds: list[int]) -> pl.DataFrame:
    """One row per DB attempt: nfl_id, drill_name, ord, vmax, tau, decel."""
    trk = (
        pl.scan_csv(RAW / "combine_tracking.csv", null_values=["NA"])
        .filter(
            (pl.col("entity_type") == "PLAYER")
            & pl.col("nfl_id").is_in(dbIds)
            & pl.col("drill_name").is_in([FORTY, *BRAKE_DRILLS])
        )
        .select("nfl_id", "draft_year", "drill_name", "event_id", "attempt", "time", "s")
        .collect()
        .sort(["nfl_id", "drill_name", "event_id", "attempt", "time"])
    )
    rows = []
    for (pid, yr, drill, ev, att), g in trk.group_by(
        ["nfl_id", "draft_year", "drill_name", "event_id", "attempt"], maintain_order=True
    ):
        s = g["s"].to_numpy().astype(float)
        vmax, tau = fortyParams(s) if drill == FORTY else (np.nan, np.nan)
        rows.append({
            "nfl_id": pid, "draft_year": yr, "drill_name": drill, "t0": g["time"][0],
            "vmax": vmax, "tau": tau, "decel": peakDecel(s), "started_moving": bool(s[0] > 0.5),
        })
    af = pl.DataFrame(rows, infer_schema_length=None).sort(["nfl_id", "drill_name", "t0"])
    return af.with_columns(pl.col("t0").rank("ordinal").over(["nfl_id", "drill_name"]).alias("ord"))


def paramModel(att: pl.DataFrame, meta: pl.DataFrame, col: str, rng: np.random.Generator) -> tuple[dict, pl.DataFrame]:
    """Reliability, true SD and shrunk per-DB estimates for one parameter.

    att: nfl_id, ord, value column `col` (finite rows only). meta: every DB with forty, ten_yd_split.
    Returns (summary, per-DB frame with est, pred (stopwatch), postSd, rel, meanShrunk).
    """
    a = att.filter(pl.col(col).is_finite()).select("nfl_id", "ord", pl.col(col).alias("v"))
    w = a.filter(pl.col("ord") == 1).join(a.filter(pl.col("ord") == 2), on="nfl_id", suffix="2")
    y = w.select("v", "v2").to_numpy()
    icc = float(iccBatch(y[None])[0]) if len(y) >= 10 else np.nan
    ix = rng.integers(0, len(y), (N_BOOT, len(y)))
    ci = np.nanpercentile(iccBatch(y[ix]), [2.5, 97.5]).tolist() if len(y) >= 10 else [np.nan, np.nan]
    sdSingle = float(a["v"].std())
    mu = float(a.group_by("nfl_id").agg(pl.col("v").mean())["v"].mean())
    iccC = float(np.clip(icc, 0.0, 1.0)) if np.isfinite(icc) else 0.0
    sdTrue = np.sqrt(iccC) * sdSingle
    # stopwatch prediction: OLS of attempt values on forty + ten split (players with both)
    am = a.join(meta, on="nfl_id").drop_nulls(["forty", "ten_yd_split"])
    X = np.column_stack([np.ones(am.height), am["forty"].to_numpy(), am["ten_yd_split"].to_numpy()])
    beta, *_ = np.linalg.lstsq(X, am["v"].to_numpy(), rcond=None)
    am = am.with_columns(pl.Series("e", am["v"].to_numpy() - X @ beta))
    we = am.filter(pl.col("ord") == 1).join(am.filter(pl.col("ord") == 2), on="nfl_id", suffix="2")
    ye = we.select("e", "e2").to_numpy()
    iccR = float(iccBatch(ye[None])[0]) if len(ye) >= 10 else np.nan
    ciR = np.nanpercentile(iccBatch(ye[rng.integers(0, len(ye), (N_BOOT, len(ye)))]), [2.5, 97.5]).tolist() if len(ye) >= 10 else [np.nan, np.nan]
    iccRC = float(np.clip(iccR, 0.0, 1.0)) if np.isfinite(iccR) else 0.0
    sdResTrue = np.sqrt(iccRC) * float(am["e"].std())
    agg = a.group_by("nfl_id").agg(pl.col("v").mean().alias("xbar"), pl.len().alias("k"))
    m = meta.join(agg, on="nfl_id", how="left").with_columns(pl.col("k").fill_null(0))
    hasSw = (m["forty"].is_not_null() & m["ten_yd_split"].is_not_null()).to_numpy()
    k = m["k"].to_numpy().astype(float)
    xbar = m["xbar"].fill_null(np.nan).to_numpy()
    pred = np.where(hasSw, beta[0] + beta[1] * m["forty"].fill_null(0).to_numpy() + beta[2] * m["ten_yd_split"].fill_null(0).to_numpy(), mu)
    r = np.where(hasSw, iccRC, iccC)
    sdp = np.where(hasSw, sdResTrue, sdTrue)
    rel = np.where(k > 0, k * r / (1 + (k - 1) * r + 1e-12), 0.0)
    est = np.where(k > 0, pred + rel * (np.nan_to_num(xbar) - pred), pred)
    relRaw = np.where(k > 0, k * iccC / (1 + (k - 1) * iccC + 1e-12), 0.0)
    meanShrunk = np.where(k > 0, mu + relRaw * (np.nan_to_num(xbar) - mu), mu)
    lo, hi = CLIP[{"vmax": "vmax", "tau": "tau", "decel": "abrake"}[col]]
    out = pl.DataFrame({
        "nfl_id": m["nfl_id"], "est": np.clip(est, lo, hi), "pred": np.clip(pred, lo, hi),
        "postSd": np.sqrt(np.clip(1 - rel, 0, 1)) * sdp, "rel": rel, "meanShrunk": np.clip(meanShrunk, lo, hi), "k": k,
    })
    summ = {
        "n_players_ge1_attempt": int(agg.height), "n_players_ge2_attempts": int(len(y)),
        "attempt_icc21": icc, "attempt_icc21_ci95": ci, "mean": mu, "sd_single_attempt": sdSingle,
        "between_player_true_sd": sdTrue, "stopwatch_beta_forty_ten": beta.tolist(),
        "residual_icc21_beyond_forty_ten": iccR, "residual_icc21_ci95": ciR, "n_residual_pairs": int(len(ye)),
        "residual_true_sd": sdResTrue, "mean_reliability_used_in_shrinkage_among_tracked": float(rel[k > 0].mean()),
    }
    return summ, out


# ----------------------------------------------------------------------------- motion model
def norm(v: np.ndarray) -> np.ndarray:
    return np.sqrt((v ** 2).sum(-1))


def timeToReach(D: np.ndarray, v0: np.ndarray, vmax: np.ndarray, tau: np.ndarray, ab: np.ndarray, react: float) -> np.ndarray:
    """Point-mass time to cover displacement D (n,2) from velocity v0 (n,2).

    Reaction (coast at v0) -> brake the velocity component not aimed at the target at constant ab
    (keeping the aimed component) -> exponential acceleration toward vmax along the remaining line.
    """
    D1 = D - v0 * react
    L1 = np.maximum(norm(D1), 1e-6)
    e = D1 / L1[:, None]
    u = (v0 * e).sum(1)
    up = np.maximum(u, 0.0)
    bad = v0 - up[:, None] * e
    tb = norm(bad) / ab
    D2 = D1 - bad * (tb / 2)[:, None] - e * (up * tb)[:, None]
    L2 = norm(D2)
    cosang = np.clip((e * D2).sum(1) / np.maximum(L2, 1e-6), 0.0, 1.0)
    u2 = up * cosang
    vm = np.maximum(vmax, u2 + 1e-3)
    t = L2 / vm + 0.5 * tau
    for _ in range(30):
        ex = np.exp(-t / tau)
        f = vm * t - (vm - u2) * tau * (1 - ex) - L2
        fp = vm - (vm - u2) * ex
        t = np.maximum(t - f / fp, 0.0)
    return react + tb + t


def reachAlong(dirU: np.ndarray, v0: np.ndarray, vmax, tau, ab, T: np.ndarray, react: float, cap: np.ndarray | None = None) -> np.ndarray:
    """Distance reachable along unit direction dirU (n,2) by time T (n,), by bisection; optional cap."""
    n = len(T)
    lo, hi = np.zeros(n), np.full(n, 30.0) if cap is None else cap.copy()
    if cap is not None:
        ok = timeToReach(dirU * hi[:, None], v0, vmax, tau, ab, react) <= T
    for _ in range(35):
        mid = (lo + hi) / 2
        inside = timeToReach(dirU * mid[:, None], v0, vmax, tau, ab, react) <= T
        lo, hi = np.where(inside, mid, lo), np.where(inside, hi, mid)
    out = lo
    if cap is not None:
        out = np.where(ok, cap, lo)
    return out


def envelopeSpread(env: dict[str, np.ndarray]) -> dict:
    """Reach distance stats across DBs for straight ahead (from rest) and 90/180 turns from a backpedal."""
    n = len(env["vmax"])
    res = {}
    scen = {
        "straightFromRest": (np.tile([1.0, 0.0], (n, 1)), np.zeros((n, 2))),
        "turn90FromBackpedal": (np.tile([0.0, 1.0], (n, 1)), np.tile([-BACKPEDAL_V, 0.0], (n, 1))),
        "turn180FromBackpedal": (np.tile([1.0, 0.0], (n, 1)), np.tile([-BACKPEDAL_V, 0.0], (n, 1))),
    }
    for name, (u, v0) in scen.items():
        for T in (1.0, 1.5, 2.0):
            d = reachAlong(u, v0, env["vmax"], env["tau"], env["abrake"], np.full(n, T), 0.0)
            res[f"{name}|{T}"] = d
    return res


# ----------------------------------------------------------------------------- game geometry
def buildPairs(pos: pl.DataFrame) -> tuple[pl.DataFrame, dict]:
    """Target-defender geometry at pass_forward plus the receiver catch point. No outcome columns."""
    games = pl.read_csv(RAW / "games.csv", null_values=["NA"]).filter(pl.col("season_type") == "REG").select("game_id", "season")
    pp = (
        pl.scan_csv(RAW / "player_play.csv", null_values=["NA"], infer_schema_length=20000)
        .select("game_id", "play_id", "nfl_id", "team_abbr", "possession_team", "target", "route_ran",
                "team_coverage_man_zone", "coverage_assignment", "play_nullified_by_penalty")
        .collect()
        .join(games, on="game_id")
        .filter(pl.col("play_nullified_by_penalty") != "Y")
    )
    tg = pp.filter(pl.col("target") == True).select(
        "game_id", "play_id", pl.col("nfl_id").alias("tid"), "route_ran", "team_coverage_man_zone", "season"
    ).unique(PKEY, keep="none")
    defn = pp.filter(pl.col("team_abbr") != pl.col("possession_team")).select(*KEY, "coverage_assignment")
    out, conv = [], []
    for s in SEASONS:
        trk = (
            pl.scan_csv(RAW / f"game_tracking_{s}.csv", null_values=["NA"])
            .filter(pl.col("event").is_in(["pass_forward", "pass_arrived"]))
            .select(*KEY, "time", "x", "y", "s", "dir", "event")
            .collect()
            .with_columns(pl.col("time").str.strptime(pl.Datetime("ms"), TIME_FMT, strict=False))
            .sort("time")
        )
        pf = trk.filter(pl.col("event") == "pass_forward").unique(KEY, keep="first")
        # receiver-only arrival rows; every defender arrival row is discarded here
        pa = trk.filter(pl.col("event") == "pass_arrived").unique(KEY, keep="first").join(
            tg.select("game_id", "play_id", "tid"), left_on=["game_id", "play_id", "nfl_id"], right_on=["game_id", "play_id", "tid"]
        ).select("game_id", "play_id", pl.col("x").alias("cx"), pl.col("y").alias("cy"), pl.col("time").alias("t_pa"))
        del trk
        rec = pf.join(tg, left_on=["game_id", "play_id", "nfl_id"], right_on=["game_id", "play_id", "tid"]).select(
            "game_id", "play_id", pl.col("nfl_id").alias("tid"), pl.col("x").alias("rx"), pl.col("y").alias("ry"),
            pl.col("s").alias("rs"), pl.col("dir").alias("rdir"), pl.col("time").alias("t_pf"),
            "route_ran", "team_coverage_man_zone", "season",
        ).join(pa, on=PKEY)
        d = pf.join(defn, on=KEY).join(rec, on=PKEY).join(pos, on="nfl_id", how="left").with_columns(
            ((pl.col("x") - pl.col("rx")) ** 2 + (pl.col("y") - pl.col("ry")) ** 2).sqrt().alias("dRec")
        )
        out.append(d)
        conv.append(rec)
    d = pl.concat(out, how="diagonal_relaxed")
    rec = pl.concat(conv, how="diagonal_relaxed")
    # direction convention from receivers only: velocity at pass_forward vs displacement to catch point
    th = np.deg2rad(rec["rdir"].to_numpy())
    disp = np.column_stack([(rec["cx"] - rec["rx"]).to_numpy(), (rec["cy"] - rec["ry"]).to_numpy()])
    sp = rec["rs"].to_numpy()
    good = (sp > 2) & (norm(disp) > 1)
    cosA = np.mean(((np.sin(th) * disp[:, 0] + np.cos(th) * disp[:, 1]) / norm(disp))[good])
    cosB = np.mean(((np.cos(th) * disp[:, 0] + np.sin(th) * disp[:, 1]) / norm(disp))[good])
    info = {"dir_convention_mean_cos_sinx_cosy": float(cosA), "dir_convention_mean_cos_cosx_siny": float(cosB),
            "n_targets_receiver_tracked_pf_and_pa": rec.height}
    useA = cosA >= cosB
    d = d.with_columns(
        ((pl.col("t_pa") - pl.col("t_pf")).dt.total_milliseconds() / 1000.0).alias("air"),
        (pl.col("s") * (pl.col("dir").radians().sin() if useA else pl.col("dir").radians().cos())).alias("vx"),
        (pl.col("s") * (pl.col("dir").radians().cos() if useA else pl.col("dir").radians().sin())).alias("vy"),
    ).sort([*PKEY, "dRec"])
    return d, info


def ruleFrames(d: pl.DataFrame) -> dict[str, pl.DataFrame]:
    """Pair sets for rule A (closest tracked defender is a DB), A minus zone handoffs, and rule B (man)."""
    d = d.filter((pl.col("air") > 0.2) & (pl.col("air") < 5.0))
    d = d.with_columns(pl.col("dRec").rank("ordinal").over(PKEY).alias("rk"))
    first = d.filter(pl.col("rk") == 1)
    second = d.filter(pl.col("rk") == 2).select(*PKEY, pl.col("x").alias("x2"), pl.col("y").alias("y2"))
    a = first.filter(pl.col("combine_position") == "DB").join(second, on=PKEY, how="left").with_columns(
        ((pl.col("x") - pl.col("x2")) ** 2 + (pl.col("y") - pl.col("y2")) ** 2).sqrt().alias("d12")
    )
    aEx = a.filter(pl.col("d12").is_null() | (pl.col("d12") > 2.0))
    man = d.filter((pl.col("team_coverage_man_zone") == "MAN_COVERAGE") & (pl.col("coverage_assignment") == "MAN")
                   & (pl.col("combine_position") == "DB"))
    man = man.filter(pl.col("dRec") == pl.col("dRec").min().over(PKEY)).unique(PKEY, keep="first")
    return {"A_closestTracked": a, "A_minusZoneHandoff": aEx, "B_manAssigned_anyDist": man,
            "B_manAssigned_le5yd": man.filter(pl.col("dRec") <= 5.0)}


def countFrame(f: pl.DataFrame) -> dict:
    per = f.group_by("nfl_id").len()
    fam = f.with_columns(pl.col("route_ran").replace_strict(ROUTE_FAMILY, default="other").alias("fam"))
    return {
        "n_pairs": f.height, "n_dbs": per.height, "n_dbs_ge10": int((per["len"] >= 10).sum()),
        "n_dbs_ge30": int((per["len"] >= 30).sum()), "median_pairs_per_db": float(per["len"].median()),
        "by_season": dict(f.group_by("season").len().sort("season").rows()),
        "by_route_family": {k: {"pairs": v1, "dbs": v2} for k, v1, v2 in fam.group_by("fam").agg(pl.len(), pl.col("nfl_id").n_unique()).rows()},
        "share_db_within_3yd_of_receiver_at_pf": float((f["dRec"] <= 3).mean()),
    }


# ----------------------------------------------------------------------------- simulation
def fitLogit(X: np.ndarray, y: np.ndarray) -> np.ndarray:
    b = np.zeros(X.shape[1])
    for _ in range(15):
        p = 1 / (1 + np.exp(-np.clip(X @ b, -30, 30)))
        W = p * (1 - p) + 1e-9
        H = X.T @ (X * W[:, None]) + 1e-6 * np.eye(X.shape[1])
        b = b + np.linalg.solve(H, X.T @ (y - p))
    return b


def expectedAuc(score: np.ndarray, p: np.ndarray) -> float:
    o = np.argsort(score)
    pp, qq = p[o], 1 - p[o]
    cumNeg = np.cumsum(qq) - qq
    return float((pp * cumNeg).sum() / (pp.sum() * qq.sum()))


def calibrateContest(m: np.ndarray, auc: float, rate: float) -> tuple[float, float]:
    def inner(b: float) -> float:
        lo, hi = -20.0, 20.0
        for _ in range(50):
            a = (lo + hi) / 2
            if (1 / (1 + np.exp(-(a + b * m)))).mean() < rate:
                lo = a
            else:
                hi = a
        return (lo + hi) / 2
    lo, hi = 0.0, 20.0
    for _ in range(40):
        b = (lo + hi) / 2
        a = inner(b)
        if expectedAuc(m, 1 / (1 + np.exp(-(a + b * m)))) < auc:
            lo = b
        else:
            hi = b
    b = (lo + hi) / 2
    return inner(b), b


class Design:
    """Fixed geometry, envelopes and model matrices for one pair set."""

    def __init__(self, f: pl.DataFrame, env: dict[str, pl.DataFrame]) -> None:
        f = f.with_columns(pl.col("route_ran").replace_strict(ROUTE_FAMILY, default="other").alias("fam"))
        e = env["joined"]
        f = f.join(e, on="nfl_id", how="inner")
        self.n = f.height
        self.D = np.column_stack([(f["cx"] - f["x"]).to_numpy(), (f["cy"] - f["y"]).to_numpy()])
        self.v0 = np.column_stack([f["vx"].to_numpy(), f["vy"].to_numpy()])
        self.air = f["air"].to_numpy()
        self.season = f["season"].to_numpy()
        ids = f["nfl_id"].to_numpy()
        self.dbU, self.dbIdx = np.unique(ids, return_inverse=True)
        self.fam = f["fam"].to_numpy()
        F = np.column_stack([(self.fam == k).astype(float) for k in FAMILIES[1:]])
        self.ctx = np.column_stack([np.ones(self.n), F, self.air])
        self.P = {p: {k: f[f"{p}_{k}"].to_numpy() for k in ("est", "pred", "postSd")} for p in PARAMS}
        self.mu = {p: env["mu"][p] for p in PARAMS}
        self.dist0 = norm(self.D)
        self.unit = self.D / np.maximum(self.dist0, 1e-6)[:, None]

    def params(self, kind: str) -> tuple[np.ndarray, ...]:
        if kind == "generic":
            return tuple(np.full(self.n, self.mu[p]) for p in PARAMS)
        return tuple(self.P[p]["est" if kind == "personal" else "pred"] for p in PARAMS)

    def margin(self, th: tuple) -> np.ndarray:
        return np.clip(self.air - timeToReach(self.D, self.v0, *th, REACT), -3, 3)

    def closure(self, th: tuple) -> np.ndarray:
        return reachAlong(self.unit, self.v0, *th, self.air, REACT, cap=self.dist0)

    def trueParams(self, s: float, rng: np.random.Generator) -> tuple:
        out = []
        for p in PARAMS:
            lo, hi = CLIP[p]
            # posterior draw at the DB level, shared by all of his plays
            z = rng.standard_normal(len(self.dbU))[self.dbIdx]
            tp = np.clip(self.P[p]["est"] + z * self.P[p]["postSd"], lo, hi)
            out.append(np.clip(self.mu[p] + s * (tp - self.mu[p]), lo, hi))
        return tuple(out)


def clusterCi(diff: np.ndarray, idx: np.ndarray, nDb: int, rng: np.random.Generator) -> tuple[float, float, float]:
    sd = np.bincount(idx, diff, nDb)
    nd = np.bincount(idx, None, nDb).astype(float)
    W = rng.multinomial(nDb, np.full(nDb, 1 / nDb), N_BOOT)
    g = (W @ sd) / (W @ nd)
    return float(diff.mean()), float(np.percentile(g, 2.5)), float(np.percentile(g, 97.5))


def losoLoss(feat: np.ndarray, ctx: np.ndarray, y: np.ndarray, season: np.ndarray, binary: bool) -> np.ndarray:
    X = np.column_stack([ctx, feat])
    loss = np.empty(len(y))
    for s in SEASONS:
        te = season == s
        tr = ~te
        if binary:
            b = fitLogit(X[tr], y[tr])
            p = np.clip(1 / (1 + np.exp(-(X[te] @ b))), 1e-9, 1 - 1e-9)
            loss[te] = -(y[te] * np.log(p) + (1 - y[te]) * np.log(1 - p))
        else:
            b, *_ = np.linalg.lstsq(X[tr], y[tr], rcond=None)
            loss[te] = (y[te] - X[te] @ b) ** 2
    return loss


def runCell(ds: Design, s: float, outcome: str, target: float, rng: np.random.Generator, ab: tuple | None) -> dict:
    feats = {k: (ds.margin(ds.params(k)) if outcome == "contest" else ds.closure(ds.params(k))) for k in ("generic", "personal", "stopwatch")}
    noiseSd = None
    if outcome == "closure":
        c0 = feats["personal"]
        noiseSd = float(np.sqrt(c0.var() * (1 - target) / target))
    rows = {"gainVsGeneric": [], "gainVsStopwatch": []}
    for _ in range(REPS):
        th = ds.trueParams(s, rng)
        if outcome == "contest":
            m = ds.margin(th)
            y = (rng.random(ds.n) < 1 / (1 + np.exp(-(ab[0] + ab[1] * m)))).astype(float)
        else:
            y = ds.closure(th) + rng.normal(0, noiseSd, ds.n)
        L = {k: losoLoss(v, ds.ctx, y, ds.season, outcome == "contest") for k, v in feats.items()}
        for name, base in (("gainVsGeneric", "generic"), ("gainVsStopwatch", "stopwatch")):
            rows[name].append(clusterCi(L[base] - L["personal"], ds.dbIdx, len(ds.dbU), rng))
    res = {"strength": s, "outcome": outcome, "target": target, "reps": REPS}
    for name, v in rows.items():
        v = np.array(v)
        res[name] = {
            "mean_gain": float(v[:, 0].mean()), "sd_gain": float(v[:, 0].std()),
            "gain_q05_q50_q95": np.percentile(v[:, 0], [5, 50, 95]).tolist(),
            "mean_ci_halfwidth": float(((v[:, 2] - v[:, 1]) / 2).mean()),
            "p_ci_excludes_0_positive": float((v[:, 1] > 0).mean()),
            "p_ci_excludes_0_negative": float((v[:, 2] < 0).mean()),
        }
    return res


def effectiveN(diff: np.ndarray, idx: np.ndarray) -> dict:
    nDb = idx.max() + 1
    n = len(diff)
    ni = np.bincount(idx, None, nDb).astype(float)
    mi = np.bincount(idx, diff, nDb) / ni
    ssb = (ni * (mi - diff.mean()) ** 2).sum()
    ssw = ((diff - mi[idx]) ** 2).sum()
    msb, msw = ssb / (nDb - 1), ssw / (n - nDb)
    m0 = (n - (ni ** 2).sum() / n) / (nDb - 1)
    icc = (msb - msw) / (msb + (m0 - 1) * msw)
    mbar = (ni ** 2).sum() / n
    return {"n_rows": n, "n_dbs": int(nDb), "icc_by_db": float(icc), "share_between_db_ss": float(ssb / (ssb + ssw)),
            "kish_n_eff": float(n / (1 + (mbar - 1) * max(icc, 0))), "sd_diff": float(diff.std())}


def main() -> None:
    rng = np.random.default_rng(SEED)
    cr = pl.read_csv(RAW / "combine_results.csv", null_values=["NA"])
    pos = cr.select("nfl_id", "combine_position")
    meta = cr.filter(pl.col("combine_position") == "DB").select("nfl_id", "draft_year", "forty", "ten_yd_split").sort("nfl_id")
    att = loadAttempts(meta["nfl_id"].to_list())
    out: dict[str, Any] = {"seed": SEED, "reps_per_cell": REPS, "react_s": REACT, "backpedal_speed_yds": BACKPEDAL_V,
                           "n_combine_dbs": meta.height}
    forty = att.filter(pl.col("drill_name") == FORTY).filter(pl.col("ord") <= 2)
    bp = att.filter((pl.col("drill_name") == BP45) & (pl.col("draft_year") != 2024) & (pl.col("ord") <= 2))
    out["forty_share_started_moving"] = float(forty["started_moving"].mean())
    out["forty_share_tau_fitted"] = float(forty["tau"].is_finite().mean())
    bpAll = att.filter((pl.col("drill_name") == BP45) & (pl.col("ord") <= 2))
    w = bpAll.filter(pl.col("ord") == 1).join(bpAll.filter(pl.col("ord") == 2), on="nfl_id", suffix="2").drop_nulls(["decel", "decel2"])
    out["bp45_decel_diagnostic"] = {
        "icc21_including_2024": float(iccBatch(w.select("decel", "decel2").to_numpy()[None])[0]), "n_including_2024": w.height,
        "mean_decel_by_class": dict(bpAll.group_by("draft_year").agg(pl.col("decel").mean()).sort("draft_year").rows()),
        "note": "2024 class 45-degree clips stop before the break (docs/research/2026-11-phase-a.md); envelope uses 2023+2025 only",
    }
    env, summ = {}, {}
    for p, src, col in (("vmax", forty, "vmax"), ("tau", forty, "tau"), ("abrake", bp, "decel")):
        summ[p], env[p] = paramModel(src, meta, col, rng)
    out["envelope_parameters"] = summ
    # cross-drill braking (player means; 2024 BP45 excluded)
    bm = att.filter(~((pl.col("drill_name") == BP45) & (pl.col("draft_year") == 2024))).group_by("nfl_id", "drill_name").agg(
        pl.col("decel").mean()).pivot(on="drill_name", index="nfl_id", values="decel")
    cols = [c for c in BRAKE_DRILLS if c in bm.columns]
    cm = {}
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            z = bm.select(a, b).drop_nulls()
            cm[f"{a}~{b}"] = {"n": z.height, "r": float(np.corrcoef(z[a], z[b])[0, 1]) if z.height > 10 else None}
    out["cross_drill_braking_correlation_player_means"] = cm
    # envelope spread across DBs
    joined = meta.select("nfl_id")
    for p in PARAMS:
        joined = joined.join(env[p].select("nfl_id", *[pl.col(c).alias(f"{p}_{c}") for c in ("est", "pred", "postSd", "meanShrunk", "rel")]), on="nfl_id")
    mu = {p: summ[p]["mean"] for p in PARAMS}
    kinds = {
        "stopwatch": {p: joined[f"{p}_pred"].to_numpy() for p in PARAMS},
        "trackingShrunkToMean": {p: joined[f"{p}_meanShrunk"].to_numpy() for p in PARAMS},
        "personalShrunkToStopwatch": {p: joined[f"{p}_est"].to_numpy() for p in PARAMS},
    }
    spreads = {k: envelopeSpread(v) for k, v in kinds.items()}
    n = joined.height
    gen = envelopeSpread({p: np.full(n, mu[p]) for p in PARAMS})
    trackedBoth = (joined["vmax_rel"].to_numpy() > 0) & (joined["abrake_rel"].to_numpy() > 0)
    es = {}
    for key in gen:
        es[key] = {
            "generic_reach_yd": float(gen[key][0]),
            **{f"sd_{k}": float(v[key].std()) for k, v in spreads.items()},
            "sd_personal_minus_stopwatch": float((spreads["personalShrunkToStopwatch"][key] - spreads["stopwatch"][key]).std()),
            "sd_personal_minus_stopwatch_dbs_tracked_forty_and_bp45": float((spreads["personalShrunkToStopwatch"][key] - spreads["stopwatch"][key])[trackedBoth].std()),
        }
    out["envelope_reach_spread"] = {"n_dbs": n, "n_dbs_tracked_forty_and_bp45_non2024": int(trackedBoth.sum()), "scenarios": es}
    # game geometry
    d, info = buildPairs(pos)
    out["geometry_info"] = info
    rules = ruleFrames(d)
    out["pair_counts"] = {k: countFrame(v) for k, v in rules.items()}
    out["pair_counts"]["scout_R1_reference"] = "results/reframe-game-structure.json R1_man_assigned_aligned: 401 reps / 59 DBs, 12 with >=10 (snap-alignment rule)"
    envJ = {"joined": joined, "mu": mu}
    designs = {k: Design(rules[k], envJ) for k in ("A_closestTracked", "A_minusZoneHandoff", "B_manAssigned_le5yd")}
    out["design_structure"] = {}
    for k, ds in designs.items():
        mg, mp, ms = (ds.margin(ds.params(x)) for x in ("generic", "personal", "stopwatch"))
        out["design_structure"][k] = {
            "n_rows": ds.n, "n_dbs": len(ds.dbU), "sd_margin_generic": float(mg.std()),
            "corr_margin_personal_generic": float(np.corrcoef(mp, mg)[0, 1]),
            "effn_personal_minus_generic": effectiveN(mp - mg, ds.dbIdx),
            "effn_personal_minus_stopwatch": effectiveN(mp - ms, ds.dbIdx),
            "sd_personal_minus_generic_by_family": {f: float((mp - mg)[ds.fam == f].std()) for f in FAMILIES if (ds.fam == f).sum() > 20},
        }
    print("pairs", {k: (v["n_pairs"], v["n_dbs"]) for k, v in out["pair_counts"].items() if isinstance(v, dict)})
    # simulations
    dsA = designs["A_closestTracked"]
    mg0 = dsA.margin(dsA.params("generic"))
    cal = {auc: calibrateContest(mg0, auc, 0.38) for auc in (0.65, 0.72, 0.80)}
    out["contest_calibration"] = {str(k): {"intercept": v[0], "slope_per_s_margin": v[1]} for k, v in cal.items()}
    cells = []
    strengths = (0.0, 0.5, 1.0, 2.0, 4.0)
    for s in strengths:
        for auc in (0.65, 0.72, 0.80):
            cells.append({"design": "A_closestTracked", **runCell(dsA, s, "contest", auc, rng, cal[auc])})
        for k in ("A_minusZoneHandoff", "B_manAssigned_le5yd"):
            cells.append({"design": k, **runCell(designs[k], s, "contest", 0.72, rng, cal[0.72])})
        for r2 in (0.3, 0.6):
            cells.append({"design": "A_closestTracked", **runCell(dsA, s, "closure", r2, rng, None)})
        cells.append({"design": "B_manAssigned_le5yd", **runCell(designs["B_manAssigned_le5yd"], s, "closure", 0.6, rng, None)})
        print("done strength", s, flush=True)
    out["simulation_cells"] = cells
    for c in cells:
        if c["strength"] in (1.0, 4.0):
            g = c["gainVsGeneric"]
            print(c["design"], c["outcome"], c["target"], c["strength"], "P+", round(g["p_ci_excludes_0_positive"], 2),
                  "Psw+", round(c["gainVsStopwatch"]["p_ci_excludes_0_positive"], 2))
    print("wrote", writeResults("reach-viability", r6(out)))


if __name__ == "__main__":
    main()
