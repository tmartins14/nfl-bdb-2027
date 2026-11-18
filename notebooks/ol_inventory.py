"""OL Combine inventory: every OL measure, its reliability as used, and its market weight. Outcome-blind.

HARD RULE: Combine side only. Inputs: combine_tracking, combine_results, players (draft pick,
used only for the drafted flag) and the Grinding the Mocks stock file (read as in combine_stock.py).
No game data and no performance value is read anywhere in this file.

Run: uv run python notebooks/ol_inventory.py

Population: combine_position OL, "drafted" (has a draft pick) and "all". Rows are sorted by nfl_id.

Clips and start (fixed before computing)
- Clip = (nfl_id, drill, event_id, attempt), PLAYER rows, drill names merged with
  results/phase-b-counts.json. Reps are ordered by first timestamp, then attempt, then event_id;
  "first two" = time order. dt = 0.1 s. sm = centred 5-frame mean of s (yd/s); acc = np.gradient(sm, dt).
- Start frame i0 = last raw frame with s <= 0.5 before the first raw s >= 1.0 ("rest start observed");
  otherwise frame 0 (start not observed). No raw s >= 1.0, or fewer than 5 frames: clip unusable.
- Active window = i0 through the last frame with sm >= 0.5 (at least 5 frames). All features use it,
  except the fixed-time features, which use elapsed time from i0.

Feature menu (units yd/s, yd, s; every feature defined in step3_feature_menu of the output)
- top_speed = max sm over the window. peak_accel = max acc over the window. peak_decel = -min acc
  over the window (positive = harder braking).
- Wave / mirror: dominant axis = axis (x or y) with the larger smoothed path length over the window;
  v = d(smoothed position)/dt on that axis. n_dir_changes = reversals of v with a +-1 yd/s hysteresis
  (a flip counts when |v| >= 1 with the opposite sign to the last |v| >= 1). cod_time = mean over
  change-of-direction episodes of the time from sm first < 1 (after sm >= 2) until sm >= 2 again; an
  episode counts only if a reversal falls between the last sm >= 2 frame before the dip and the
  recovery. mean_speed = mean sm over the window. lateral_speed = mean |v| on the dominant axis.
- Pull / screen: speed_1p0 and speed_2p0 = sm at i0 + 10 and i0 + 20 frames; dist_1p5 = raw path
  length from i0 to i0 + 15 frames (NaN when the clip ends first).
- Forty: flying_10_40 = time between first crossings of raw x = 20 and x = 50 (start line at x = 10,
  checked: x at frame 0 is 9.4 to 11.5, x max is 50.5 to 51.4), linear interpolation.

Reliability as used (WORKFLOW rule 6)
- Drills with 2+ reps (forty, short shuttle, three-cone, pass-rush drop): ICC(2,1) of rep 1 vs rep 2,
  stepped up by Spearman-Brown to the mean of 2 (2r / (1 + r), also applied to the interval ends).
  Players with fewer than 2 reps are outside the primary run.
- Single-rep sibling drills: composite across drills, standardised alpha = k r / (1 + (k - 1) r) with
  r = mean pairwise Pearson r over players with all k drills: pull3 (fold, deep, long) and lateral2
  (wave, mirror). Single-rep drills with no sibling (screen, and wave / mirror on their own) have no
  reliability estimate.
- Residual: OLS refit inside every bootstrap draw on forty, ten_yd_split, short_shuttle, three_cone,
  combine_weight, ngs_athleticism_score and draft-year dummies. A covariate with >= 3 missing and
  >= 3 observed is mean-filled and gets a missing indicator; a covariate with 1-2 missing drops those
  players. Columns are z-scored and constant columns dropped. Gate: raw >= 0.5 enters step 5,
  residual >= 0.6 is the pass flag (point estimate). An estimate needs n >= 20. Sensitivity
  (residual_sens_ngs_weight_ten): ngs_athleticism_score, combine_weight, ten_yd_split, draft-year dummies.

Market weight (step 5)
- Stock change = ln(pre EDP) - ln(post EDP), pre = 2 weeks else 1 week pre-Combine, post = 2 weeks else
  1 week post-Combine (combine_stock.py). Positive = rose.
- Feature as used: rep drills = mean of the first two reps (players with both); composites = mean of
  z-scored drill values (players with all k). Partial correlation with stock change net of forty,
  ten_yd_split, vertical, broad_jump, three_cone, short_shuttle, bench_reps, combine_weight and
  draft-year dummies (same missing-indicator rule); lean sensitivity: forty, ten_yd_split,
  combine_weight, year dummies. Bootstrap refits the regression per draw.

Bootstrap: 2,000 player resamples, percentile 95% intervals, seed 20261111 (one generator per
population x task). Floats rounded to 6 dp.
"""

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import combine_stock as cs
import viability_combine as vc

from bowl.paths import rawDataDir, resultsDir
from bowl.results import writeResults

SEED = 20261111
N_BOOT = 2000
DT = vc.DT
START_S, RUN_S, END_S = 0.5, 1.0, 0.5
HYST, SLOW, FAST = 1.0, 1.0, 2.0
MIN_N = 20
MIN_MISS = 3
GATE_RAW, GATE_RES = 0.5, 0.6
FORTY = vc.FORTY
SHUTTLE, CONE = "SHORT_SHUTTLE", "THREE_CONE_DRILL"
WAVE = "FIVE_YARD_WAVE_DRILL_SLIDE_AND_SHUFFLE"
MIRROR = "PASS_PRO_MIRROR_DRILL"
PRD = "PASS_RUSH_DROP"
SCREEN = "SCREEN_DRILL"
PULLS = [
    "OL_PULL_DRILL_FOLD_BLOCK_RIGHT",
    "OL_PULL_DRILL_DEEP_SHORT_PULL_LEFT",
    "OL_PULL_DRILL_LONG_PULL_RIGHT",
]
SKILL_DRILLS_OL = [WAVE, *PULLS, MIRROR, PRD, SCREEN]
ALL_DRILLS = [FORTY, SHUTTLE, CONE, *SKILL_DRILLS_OL]
SHORT = {
    FORTY: "forty",
    SHUTTLE: "short_shuttle",
    CONE: "three_cone",
    PRD: "pass_rush_drop",
    SCREEN: "screen",
    WAVE: "wave",
    MIRROR: "mirror",
    PULLS[0]: "pull_fold",
    PULLS[1]: "pull_deep",
    PULLS[2]: "pull_long",
}
GENERIC = ["top_speed", "peak_accel", "peak_decel"]
PULL_X = ["speed_1p0", "speed_2p0", "dist_1p5"]
LAT_X = ["n_dir_changes", "cod_time", "mean_speed", "lateral_speed"]
FEATS = [*GENERIC, *PULL_X, *LAT_X, "flying_10_40"]
REP_FEATS = {FORTY: [*GENERIC, "flying_10_40"], SHUTTLE: GENERIC, CONE: GENERIC, PRD: GENERIC}
SINGLE_FEATS = {
    SCREEN: [*GENERIC, *PULL_X],
    WAVE: [*GENERIC, *LAT_X],
    MIRROR: [*GENERIC, *LAT_X],
    **{p: [*GENERIC, *PULL_X] for p in PULLS},
}
COMPOSITES = {
    "pull3": (PULLS, [*GENERIC, *PULL_X]),
    "lateral2": ([WAVE, MIRROR], [*GENERIC, *LAT_X]),
}
TESTS = [
    "forty",
    "ten_yd_split",
    "vertical",
    "broad_jump",
    "three_cone",
    "short_shuttle",
    "bench_reps",
]
RELI_COV = ["forty", "ten_yd_split", "short_shuttle", "three_cone", "combine_weight"]
RELI_COV = [*RELI_COV, "ngs_athleticism_score"]
MKT_COV = [*TESTS, "combine_weight"]
LEAN_COV = ["forty", "ten_yd_split", "combine_weight"]
SENS_COV = ["ngs_athleticism_score", "combine_weight", "ten_yd_split"]
OFFICIAL_REF = [*TESTS, "combine_weight", "ngs_athleticism_score"]
POPS = ["drafted", "all"]

DEFS = {
    "top_speed": "max of the 5-frame centred mean of s over the active window (yd/s)",
    "peak_accel": "max of ds/dt (np.gradient of the smoothed s, dt 0.1 s) over the active window (yd/s^2)",
    "peak_decel": "minus the min of ds/dt over the active window (positive = harder braking)",
    "speed_1p0": "smoothed s at 1.0 s after the start frame (NaN if the clip ends first)",
    "speed_2p0": "smoothed s at 2.0 s after the start frame (NaN if the clip ends first)",
    "dist_1p5": "raw path length from the start frame to 1.5 s later (yd; NaN if the clip ends first)",
    "n_dir_changes": "reversals of the dominant-axis velocity, +-1 yd/s hysteresis, over the active window",
    "cod_time": "mean seconds from smoothed s first < 1 yd/s (after >= 2) to back >= 2 yd/s, episodes with a reversal",
    "mean_speed": "mean smoothed s over the active window (yd/s)",
    "lateral_speed": "mean |velocity| on the dominant axis over the active window (yd/s)",
    "flying_10_40": "seconds between first crossings of x = 20 and x = 50 (start line x = 10), interpolated",
    "start_frame": "last raw frame with s <= 0.5 before the first raw s >= 1.0, else frame 0",
    "active_window": "start frame through the last frame with smoothed s >= 0.5",
}


def r6(o: Any) -> Any:
    return vc.cleanValue(o)


def arr(t: pl.DataFrame, c: str) -> np.ndarray:
    return t[c].cast(pl.Float64).fill_null(float("nan")).to_numpy()


def rngFor(*key: int) -> np.random.Generator:
    return np.random.default_rng([SEED, *key])


def ciOf(d: np.ndarray) -> list[float | None]:
    d = d[np.isfinite(d)]
    if len(d) < 200:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def sbUp(r: float) -> float:
    return 2 * r / (1 + r) if np.isfinite(r) and r > -1 else float("nan")


def pearson(a: np.ndarray, b: np.ndarray) -> float:
    ok = np.isfinite(a) & np.isfinite(b)
    if ok.sum() < 3 or a[ok].std() == 0 or b[ok].std() == 0:
        return float("nan")
    return float(np.corrcoef(a[ok], b[ok])[0, 1])


# ---------------------------------------------------------------- clips


def crossTime(x: np.ndarray, level: float) -> float:
    k = np.where(x >= level)[0]
    if len(k) == 0 or k[0] == 0:
        return float("nan")
    j = int(k[0])
    return ((j - 1) + (level - x[j - 1]) / (x[j] - x[j - 1])) * DT


def reversals(v: np.ndarray) -> list[int]:
    """Frame indices where the velocity sign flips, +-HYST yd/s hysteresis."""
    out: list[int] = []
    state = 0
    for i, vi in enumerate(v):
        if abs(vi) < HYST:
            continue
        sg = 1 if vi > 0 else -1
        if state != 0 and sg != state:
            out.append(i)
        state = sg
    return out


def codEpisodes(sm: np.ndarray, rev: list[int]) -> list[float]:
    """Seconds per change-of-direction episode (dip below SLOW after FAST, back to FAST)."""
    times: list[float] = []
    last_fast, i, n = -1, 0, len(sm)
    while i < n:
        if sm[i] >= FAST:
            last_fast = i
        elif sm[i] < SLOW and last_fast >= 0:
            j = i
            while j < n and sm[j] < FAST:
                j += 1
            if j < n and any(last_fast <= r <= j for r in rev):
                times.append((j - i) * DT)
            i, last_fast = j, -1
            continue
        i += 1
    return times


def clipFeatures(drill: str, x: np.ndarray, y: np.ndarray, s: np.ndarray) -> dict[str, Any] | None:
    n = len(s)
    run = np.where(s >= RUN_S)[0]
    if n < 5 or len(run) == 0:
        return None
    pre = np.where(s[: run[0]] <= START_S)[0]
    rest = bool(len(pre))
    i0 = int(pre[-1]) if rest else 0
    sm = vc.movingMean5(s)
    acc = np.gradient(sm, DT)
    mv = np.where(sm[i0:] >= END_S)[0]
    i1 = i0 + int(mv[-1]) if len(mv) else n - 1
    if i1 - i0 < 4:
        return None
    w = slice(i0, i1 + 1)
    xs, ys = vc.movingMean5(x), vc.movingMean5(y)
    px, py = float(np.abs(np.diff(xs[w])).sum()), float(np.abs(np.diff(ys[w])).sum())
    dom = "x" if px >= py else "y"
    v = np.gradient(xs if dom == "x" else ys, DT)[w]
    rev = reversals(v)
    eps = codEpisodes(sm[w], rev)
    seg = np.hypot(np.diff(x), np.diff(y))
    f: dict[str, Any] = dict.fromkeys(FEATS, float("nan"))
    f.update(
        top_speed=float(sm[w].max()),
        peak_accel=float(acc[w].max()),
        peak_decel=float(-acc[w].min()),
        mean_speed=float(sm[w].mean()),
        lateral_speed=float(np.abs(v).mean()),
        n_dir_changes=float(len(rev)),
        cod_time=float(np.mean(eps)) if eps else float("nan"),
    )
    if i0 + 10 < n:
        f["speed_1p0"] = float(sm[i0 + 10])
    if i0 + 20 < n:
        f["speed_2p0"] = float(sm[i0 + 20])
    if i0 + 15 < n:
        f["dist_1p5"] = float(seg[i0 : i0 + 15].sum())
    if drill == FORTY:
        f["flying_10_40"] = crossTime(x, 50.0) - crossTime(x, 20.0)
    f.update(
        rest_start=rest,
        n_frames=n,
        dur_s=(n - 1) * DT,
        win_s=(i1 - i0) * DT,
        path_yd=float(seg.sum()),
        dx=float(x[-1] - x[0]),
        dy=float(y[-1] - y[0]),
        dom_axis=dom,
        n_episodes=len(eps),
    )
    return f


def loadClips(ids: list[int]) -> pl.DataFrame:
    merge = json.loads((resultsDir() / "phase-b-counts.json").read_text())["drill_merge_map"]
    trk = (
        pl.read_csv(
            rawDataDir() / "combine_tracking.csv",
            null_values=["NA"],
            columns=[
                "nfl_id",
                "entity_type",
                "drill_name",
                "attempt",
                "event_id",
                "time",
                "x",
                "y",
                "s",
            ],
        )
        .filter(pl.col("entity_type") == "PLAYER")
        .with_columns(pl.col("drill_name").replace(merge))
        .filter(pl.col("drill_name").is_in(ALL_DRILLS) & pl.col("nfl_id").is_in(ids))
        .sort(["nfl_id", "drill_name", "event_id", "attempt", "time"])
    )
    rows = []
    for (pid, drill, ev, att), g in trk.group_by(
        ["nfl_id", "drill_name", "event_id", "attempt"], maintain_order=True
    ):
        s = g["s"].to_numpy().astype(float)
        bad = bool(np.isnan(s).any())
        f = None if bad else clipFeatures(drill, g["x"].to_numpy(), g["y"].to_numpy(), s)
        row: dict[str, Any] = {
            "nfl_id": pid,
            "drill_name": drill,
            "event_id": ev,
            "attempt": att,
            "t0": g["time"][0],
            "ok": f is not None,
        }
        row.update(f if f is not None else dict.fromkeys(FEATS, float("nan")))
        rows.append(row)
    df = pl.DataFrame(rows, infer_schema_length=None)
    df = df.sort(["nfl_id", "drill_name", "t0", "attempt", "event_id"], maintain_order=True)
    return df.with_columns((pl.int_range(pl.len()).over(["nfl_id", "drill_name"]) + 1).alias("ord"))


def loadPlayers() -> pl.DataFrame:
    d = rawDataDir()
    res = pl.read_csv(d / "combine_results.csv", null_values=["NA"]).filter(
        pl.col("combine_position") == "OL"
    )
    ply = pl.read_csv(
        d / "players.csv", null_values=["NA"], columns=["nfl_id", "draft_overall_pick"]
    )
    t = (
        res.join(ply, on="nfl_id", how="left")
        .with_columns(pl.col("draft_overall_pick").is_not_null().alias("drafted"))
        .sort("nfl_id")
    )
    snap = cs.loadSnapshots()
    pre = cs.pickEdp(snap, cs.PRE, "pre_edp")
    post = cs.pickEdp(snap, cs.POST, "post_edp")
    t = t.join(pre, on="nfl_id", how="left").join(post, on="nfl_id", how="left")
    return t.with_columns((pl.col("pre_edp").log() - pl.col("post_edp").log()).alias("sc")).sort(
        "nfl_id"
    )


# ---------------------------------------------------------------- design and bootstrap kernels


def buildDesign(t: pl.DataFrame, cov: list[str]) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Z-scored design with draft-year dummies and missing indicators; keep = rows usable."""
    n = t.height
    keep = np.ones(n, dtype=bool)
    cols: list[np.ndarray] = []
    names: list[str] = []
    for c in cov:
        v = arr(t, c)
        miss = np.isnan(v)
        m = int(miss.sum())
        if m == 0:
            cols.append(v)
            names.append(c)
        elif MIN_MISS <= m <= n - MIN_MISS:
            cols += [np.where(miss, v[~miss].mean(), v), miss.astype(float)]
            names += [c, f"{c}_missing"]
        elif m < MIN_MISS:
            keep &= ~miss
            cols.append(np.where(miss, np.nanmean(v), v))
            names.append(c)
    yr = t["draft_year"].to_numpy()
    for lv in sorted({int(a) for a in np.unique(yr)})[1:]:
        cols.append((yr == lv).astype(float))
        names.append(f"fe_{lv}")
    x = np.column_stack(cols)
    ok = x[keep].std(axis=0) > 1e-12
    x = x[:, ok]
    names = [nm for nm, o in zip(names, ok, strict=True) if o]
    x = (x - x[keep].mean(axis=0)) / x[keep].std(axis=0)
    return x, keep, names


def residBatch(y: np.ndarray, x: np.ndarray | None, ix: np.ndarray) -> np.ndarray:
    """OLS residuals (B, n, k) of y (n, k) on x (n, p) plus intercept, refit for every row of ix."""
    yb = y[ix]
    if x is None:
        return yb - yb.mean(axis=1, keepdims=True)
    a = np.concatenate([np.ones((*ix.shape, 1)), x[ix]], axis=2)
    return yb - a @ (np.linalg.pinv(a) @ yb)


def corrBatch(r: np.ndarray) -> np.ndarray:
    c = r - r.mean(axis=1, keepdims=True)
    cov = np.einsum("bni,bnj->bij", c, c)
    sd = np.sqrt(np.einsum("bii->bi", cov))
    with np.errstate(all="ignore"):
        return cov / (sd[:, :, None] * sd[:, None, :])


def alphaBatch(r: np.ndarray) -> np.ndarray:
    k = r.shape[2]
    iu = np.triu_indices(k, 1)
    with np.errstate(all="ignore"):
        rb = corrBatch(r)[:, iu[0], iu[1]].mean(axis=1)
        return k * rb / (1 + (k - 1) * rb)


def dropConst(x: np.ndarray) -> np.ndarray:
    return x[:, x.std(axis=0) > 1e-12]


# ---------------------------------------------------------------- feature matrices


def clipValue(clips: pl.DataFrame, ids: np.ndarray, drill: str, feat: str, k: int) -> np.ndarray:
    """(N, k) matrix of feature values for rep 1..k of a drill, NaN where absent."""
    out = np.full((len(ids), k), np.nan)
    pos = {int(i): j for j, i in enumerate(ids)}
    sub = clips.filter((pl.col("drill_name") == drill) & (pl.col("ord") <= k))
    for pid, o, v in zip(sub["nfl_id"], sub["ord"], sub[feat], strict=True):
        if int(pid) in pos and v is not None:
            out[pos[int(pid)], int(o) - 1] = v
    return out


def buildRegistry(clips: pl.DataFrame, ids: np.ndarray) -> list[dict[str, Any]]:
    """Every feature unit: rep2 (2+ reps), composite (single-rep siblings) or single (no estimate)."""
    reg: list[dict[str, Any]] = []
    for drill, feats in REP_FEATS.items():
        for f in feats:
            reg.append(
                {
                    "id": f"{SHORT[drill]}.{f}",
                    "kind": "rep2",
                    "drills": [drill],
                    "feat": f,
                    "y": clipValue(clips, ids, drill, f, 2),
                }
            )
    for name, (drills, feats) in COMPOSITES.items():
        for f in feats:
            y = np.column_stack([clipValue(clips, ids, d, f, 1)[:, 0] for d in drills])
            reg.append(
                {"id": f"{name}.{f}", "kind": "composite", "drills": drills, "feat": f, "y": y}
            )
    for drill, feats in SINGLE_FEATS.items():
        for f in feats:
            reg.append(
                {
                    "id": f"{SHORT[drill]}.{f}",
                    "kind": "single",
                    "drills": [drill],
                    "feat": f,
                    "y": clipValue(clips, ids, drill, f, 1),
                }
            )
    return reg


def asUsed(e: dict[str, Any]) -> tuple[np.ndarray, np.ndarray]:
    """Feature value as used (primary: all k attempts / drills present) and any-rep sensitivity."""
    y = e["y"]
    full = np.isfinite(y).all(axis=1)
    if e["kind"] == "composite":
        mu, sd = np.nanmean(y[full], axis=0), np.nanstd(y[full], axis=0)
        z = (y - mu) / sd
        prim = np.where(full, z.mean(axis=1), np.nan)
        return prim, prim
    prim = np.where(full, y.mean(axis=1), np.nan)
    fin = np.isfinite(y)
    cnt = fin.sum(axis=1)
    any_rep = np.where(cnt > 0, np.where(fin, y, 0.0).sum(axis=1) / np.maximum(cnt, 1), np.nan)
    return prim, any_rep


# ---------------------------------------------------------------- step 4 reliability


def reliabilityOne(
    e: dict[str, Any],
    designs: dict[str, tuple[np.ndarray, np.ndarray]],
    rng: np.random.Generator,
) -> dict[str, Any]:
    y = e["y"]
    full = np.isfinite(y).all(axis=1)
    k = y.shape[1]
    out: dict[str, Any] = {"kind": e["kind"], "k": k, "n_complete": int(full.sum())}
    cases = [("raw", full, None)]
    cases += [(lab, full & kp, xd) for lab, (xd, kp) in designs.items()]
    for label, rows, xd in cases:
        n = int(rows.sum())
        blk: dict[str, Any] = {"n": n, "estimated": n >= MIN_N}
        if n >= MIN_N:
            yy = y[rows]
            ix = rng.integers(0, n, (N_BOOT, n))
            if e["kind"] == "rep2":
                if label == "raw":
                    est, ci = vc.rawIcc(yy, rng)
                else:
                    est, ci = vc.resIcc(yy, dropConst(xd[rows]), rng)
                blk.update(
                    single_icc=est,
                    single_icc_ci95=ci,
                    as_used=sbUp(est),
                    as_used_ci95=[sbUp(ci[0]), sbUp(ci[1])],
                    basis="Spearman-Brown, mean of 2 reps",
                )
            else:
                xx = None if xd is None else dropConst(xd[rows])
                est = float(alphaBatch(residBatch(yy, xx, np.arange(n)[None]))[0])
                draws = alphaBatch(residBatch(yy, xx, ix))
                blk.update(
                    as_used=est, as_used_ci95=ciOf(draws), basis=f"standardised alpha, k={k}"
                )
                if k == 2:
                    blk["inter_drill_r"] = pearson(yy[:, 0], yy[:, 1])
        out[label] = blk
    raw = out["raw"].get("as_used")
    res = out["residual"].get("as_used")
    out["pass_raw_ge_0p5"] = bool(raw is not None and np.isfinite(raw) and raw >= GATE_RAW)
    out["pass_resid_ge_0p6"] = bool(res is not None and np.isfinite(res) and res >= GATE_RES)
    return out


# ---------------------------------------------------------------- step 5 market weight


def marketOne(
    val: np.ndarray, sc: np.ndarray, x: np.ndarray, keep: np.ndarray, rng: np.random.Generator
) -> dict[str, Any]:
    rows = np.isfinite(val) & np.isfinite(sc) & keep
    n = int(rows.sum())
    xx = dropConst(x[rows]) if n else x[:0]
    out: dict[str, Any] = {"n": n, "n_design_cols": int(xx.shape[1]) if n else 0}
    if n < MIN_N or n - xx.shape[1] < 10:
        out["estimated"] = False
        return out
    y = np.column_stack([val[rows], sc[rows]])
    ix = rng.integers(0, n, (N_BOOT, n))
    full = np.arange(n)[None]
    pr = corrBatch(residBatch(y, xx, full))[0, 0, 1]
    pd_ = corrBatch(residBatch(y, xx, ix))[:, 0, 1]
    rr = corrBatch(residBatch(y, None, full))[0, 0, 1]
    rd = corrBatch(residBatch(y, None, ix))[:, 0, 1]
    out.update(
        estimated=True,
        partial_r=float(pr),
        partial_r_ci95=ciOf(pd_),
        raw_r=float(rr),
        raw_r_ci95=ciOf(rd),
    )
    return out


# ---------------------------------------------------------------- step 6 structure


def residVec(val: np.ndarray, x: np.ndarray, keep: np.ndarray) -> np.ndarray:
    rows = np.isfinite(val) & keep
    out = np.full(len(val), np.nan)
    if rows.sum() >= MIN_N:
        out[rows] = residBatch(val[rows][:, None], dropConst(x[rows]), np.arange(rows.sum())[None])[
            0, :, 0
        ]
    return out


def components(r: np.ndarray, thr: float) -> list[list[int]]:
    k = len(r)
    parent = list(range(k))

    def find(a: int) -> int:
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for i in range(k):
        for j in range(i + 1, k):
            if np.isfinite(r[i, j]) and abs(r[i, j]) >= thr:
                parent[find(i)] = find(j)
    groups: dict[int, list[int]] = {}
    for i in range(k):
        groups.setdefault(find(i), []).append(i)
    return sorted(groups.values())


def structure(
    names: list[str], vals: list[np.ndarray], x: np.ndarray, keep: np.ndarray, t: pl.DataFrame
) -> dict[str, Any]:
    k = len(names)
    out: dict[str, Any] = {"features": names}
    if k < 2:
        return out
    res = [residVec(v, x, keep) for v in vals]
    for label, mats in (("raw", vals), ("beyond_stopwatch_resid", res)):
        r = np.full((k, k), np.nan)
        nn = np.zeros((k, k), dtype=int)
        for i in range(k):
            for j in range(k):
                ok = np.isfinite(mats[i]) & np.isfinite(mats[j])
                nn[i, j] = int(ok.sum())
                if i == j:
                    r[i, j] = 1.0
                elif nn[i, j] >= 15:
                    r[i, j] = pearson(mats[i], mats[j])
        comp = components(r, 0.6)
        out[label] = {
            "r": {names[i]: {names[j]: r[i, j] for j in range(k)} for i in range(k)},
            "n_pair": {names[i]: {names[j]: int(nn[i, j]) for j in range(k)} for i in range(k)},
            "components_abs_r_ge_0p6": [[names[i] for i in g] for g in comp],
            "n_components_abs_r_ge_0p6": len(comp),
            "components_abs_r_ge_0p4": [[names[i] for i in g] for g in components(r, 0.4)],
        }
    ref: dict[str, Any] = {}
    for c in OFFICIAL_REF:
        v = arr(t, c)
        ref[c] = {
            names[i]: {
                "r": pearson(vals[i], v),
                "n": int((np.isfinite(vals[i]) & np.isfinite(v)).sum()),
            }
            for i in range(k)
        }
    out["raw_r_with_official_measures"] = ref
    return out


# ---------------------------------------------------------------- step 1 and 2


def coverage(t: pl.DataFrame, rng: np.random.Generator, clips: pl.DataFrame) -> dict[str, Any]:
    out: dict[str, Any] = {"n_ol": t.height, "n_drafted": int(t["drafted"].sum())}
    cols = [c for c in pl.read_csv(rawDataDir() / "combine_results.csv", n_rows=1).columns]
    cov: dict[str, Any] = {}
    for c in cols:
        if c in ("nfl_id", "combine_position"):
            continue
        v = t[c]
        d = t.filter(pl.col("drafted"))[c]
        cov[c] = {
            "n": int(v.drop_nulls().len()),
            "share_missing": float(v.null_count() / t.height),
            "n_drafted": int(d.drop_nulls().len()),
            "share_missing_drafted": float(d.null_count() / max(d.len(), 1)),
        }
    out["columns"] = cov
    took = np.column_stack([np.isfinite(arr(t, c)) for c in TESTS])
    n_took = took.sum(axis=1)
    out["n_tests_taken_counts"] = {str(i): int((n_took == i).sum()) for i in range(len(TESTS) + 1)}
    pats: dict[str, int] = {}
    for row in took:
        key = "+".join(c for c, b in zip(TESTS, row, strict=True) if b) or "none"
        pats[key] = pats.get(key, 0) + 1
    out["top_patterns"] = dict(sorted(pats.items(), key=lambda kv: (-kv[1], kv[0]))[:10])
    dr = t["drafted"].to_numpy()
    out["share_taking_each_test"] = {
        c: {
            "drafted": float(took[dr, i].mean()),
            "undrafted": float(took[~dr, i].mean()) if (~dr).any() else None,
        }
        for i, c in enumerate(TESTS)
    }
    yr = t["draft_year"].to_numpy()
    out["mean_tests_taken_by_draft_year"] = {
        str(int(y)): float(n_took[yr == y].mean()) for y in sorted(np.unique(yr))
    }
    tracked = {
        c: set(clips.filter((pl.col("drill_name") == d) & pl.col("ok"))["nfl_id"].to_list())
        for c, d in (("forty", FORTY), ("short_shuttle", SHUTTLE), ("three_cone", CONE))
    }
    ids = t["nfl_id"].to_numpy()
    out["tracked_vs_official"] = {}
    for c, s in tracked.items():
        tr = np.array([int(i) in s for i in ids])
        of = np.isfinite(arr(t, c))
        out["tracked_vs_official"][c] = {
            "tracked_and_official": int((tr & of).sum()),
            "tracked_only": int((tr & ~of).sum()),
            "official_only": int((~tr & of).sum()),
            "neither": int((~tr & ~of).sum()),
        }
    sc = arr(t, "sc")
    mk: dict[str, Any] = {"n_with_stock": int(np.isfinite(sc).sum())}
    for c in TESTS:
        v = np.isfinite(arr(t, c))
        a, b = sc[v & np.isfinite(sc)], sc[~v & np.isfinite(sc)]
        blk: dict[str, Any] = {"n_took": len(a), "n_skipped": len(b)}
        if len(a) >= 5 and len(b) >= 5:
            diff = a.mean() - b.mean()
            bd = np.array(
                [
                    a[rng.integers(0, len(a), len(a))].mean()
                    - b[rng.integers(0, len(b), len(b))].mean()
                    for _ in range(N_BOOT)
                ]
            )
            blk.update(
                mean_sc_took=float(a.mean()),
                mean_sc_skipped=float(b.mean()),
                diff_took_minus_skipped=float(diff),
                diff_ci95=ciOf(bd),
            )
        mk[c] = blk
    out["skipping_vs_stock_change"] = mk
    return out


def quart(v: np.ndarray) -> list[float | None]:
    v = v[np.isfinite(v)]
    return [float(np.percentile(v, p)) for p in (25, 50, 75)] if len(v) else [None, None, None]


def drillProfile(clips: pl.DataFrame, ids: list[int]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for drill in ALL_DRILLS:
        c = clips.filter((pl.col("drill_name") == drill) & pl.col("nfl_id").is_in(ids))
        u = c.filter(pl.col("ok"))
        if c.height == 0:
            out[SHORT[drill]] = {"n_players": 0}
            continue
        per = c.group_by("nfl_id").len()["len"].to_numpy()
        blk: dict[str, Any] = {
            "drill_name": drill,
            "n_players": int(c["nfl_id"].n_unique()),
            "n_clips": c.height,
            "n_clips_unusable": int((~c["ok"]).sum()),
            "reps_per_player_mean": float(per.mean()),
            "share_players_ge2_reps": float((per >= 2).mean()),
            "share_players_ge3_reps": float((per >= 3).mean()),
            "duration_s_q25_med_q75": quart(u["dur_s"].to_numpy()),
            "active_window_s_q25_med_q75": quart(u["win_s"].to_numpy()),
            "start_observed_share": float(u["rest_start"].mean()) if u.height else None,
            "dominant_axis_share_x": float((u["dom_axis"] == "x").mean()) if u.height else None,
            "path_yd_q25_med_q75": quart(u["path_yd"].to_numpy()),
            "net_abs_dx_med": float(np.median(np.abs(u["dx"].to_numpy()))) if u.height else None,
            "net_abs_dy_med": float(np.median(np.abs(u["dy"].to_numpy()))) if u.height else None,
        }
        if drill in (WAVE, MIRROR):
            nd = u["n_dir_changes"].to_numpy()
            blk["n_reversals_q25_med_q75"] = quart(nd)
            blk["share_clips_ge1_reversal"] = float((nd >= 1).mean())
            blk["n_cod_episodes_q25_med_q75"] = quart(u["n_episodes"].to_numpy().astype(float))
            blk["share_clips_with_cod_time"] = float(np.isfinite(u["cod_time"].to_numpy()).mean())
        out[SHORT[drill]] = blk
    return out


# ---------------------------------------------------------------- main


def runPop(
    pi: int, t: pl.DataFrame, clips_all: pl.DataFrame
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    ids = t["nfl_id"].to_numpy()
    clips = clips_all.filter(pl.col("nfl_id").is_in(ids.tolist()))
    reg = buildRegistry(clips, ids)
    xr, kr, nr = buildDesign(t, RELI_COV)
    xs, ks, _ = buildDesign(t, SENS_COV)
    designs = {"residual": (xr, kr), "residual_sens_ngs_weight_ten": (xs, ks)}
    xm, km, nm = buildDesign(t, MKT_COV)
    xl, kl, nl = buildDesign(t, LEAN_COV)
    sc = arr(t, "sc")
    res: dict[str, Any] = {
        "step1_official": coverage(t, rngFor(pi, 1), clips),
        "step2_tracked_drills": drillProfile(clips, ids.tolist()),
        "reliability_design_columns": nr,
        "reliability_design_rows_kept": int(kr.sum()),
        "market_design_columns": nm,
        "market_design_rows_kept": int(km.sum()),
        "market_lean_design_columns": nl,
    }
    rel: dict[str, Any] = {}
    mkt: dict[str, Any] = {}
    vals: dict[str, np.ndarray] = {}
    for fi, e in enumerate(reg):
        prim, anyv = asUsed(e)
        n_any = int(np.isfinite(anyv).sum())
        if e["kind"] == "single":
            rel[e["id"]] = {
                "kind": "single",
                "n_players_with_value": n_any,
                "estimated": False,
                "note": "one rep, no sibling drill: no reliability estimate",
                "pass_raw_ge_0p5": False,
                "pass_resid_ge_0p6": False,
            }
            continue
        r = reliabilityOne(e, designs, rngFor(pi, 4, fi))
        r["n_players_any_rep"] = n_any
        rel[e["id"]] = r
        if r["pass_raw_ge_0p5"]:
            vals[e["id"]] = prim
            m = marketOne(prim, sc, xm, km, rngFor(pi, 5, fi))
            m["lean_net_of_forty_ten_weight"] = marketOne(prim, sc, xl, kl, rngFor(pi, 6, fi))
            if e["kind"] == "rep2":
                m["any_rep_sensitivity"] = marketOne(anyv, sc, xm, km, rngFor(pi, 7, fi))
            mkt[e["id"]] = m
    res["step4_reliability"] = rel
    res["step5_market_weight"] = mkt
    names = sorted(vals)
    res["step6_structure"] = structure(names, [vals[k] for k in names], xr, kr, t)
    table = [
        {
            "feature": k,
            "n": rel[k]["n_complete"],
            "raw": rel[k]["raw"].get("as_used"),
            "resid": rel[k]["residual"].get("as_used"),
            "n_resid": rel[k]["residual"]["n"],
            "pass_resid": rel[k]["pass_resid_ge_0p6"],
            "mkt_r": mkt.get(k, {}).get("partial_r"),
            "mkt_ci": mkt.get(k, {}).get("partial_r_ci95"),
            "mkt_n": mkt.get(k, {}).get("n"),
        }
        for k in rel
        if rel[k]["kind"] != "single"
    ]
    res["summary_table"] = table
    return res, table


def main() -> None:
    players = loadPlayers()
    ids = players["nfl_id"].to_list()
    clips = loadClips(ids)
    out: dict[str, Any] = {
        "meta": {
            "seed": SEED,
            "n_boot": N_BOOT,
            "outcome_blind": True,
            "data": "combine_tracking, combine_results, players (drafted flag), GTM stock file; no game data",
            "units": "yd/s, yd, s",
            "gate_raw_for_market": GATE_RAW,
            "gate_resid": GATE_RES,
            "n_clips": clips.height,
            "n_clips_unusable": int((~clips["ok"]).sum()),
            "reps_rule": "first two reps in time order; composites need all k drills",
        },
        "step3_feature_menu": {
            "definitions": DEFS,
            "rep_drills_features": {SHORT[d]: f for d, f in REP_FEATS.items()},
            "single_rep_drills_features": {SHORT[d]: f for d, f in SINGLE_FEATS.items()},
            "composites": {
                k: {"drills": [SHORT[d] for d in v[0]], "features": v[1]}
                for k, v in COMPOSITES.items()
            },
        },
    }
    tables: dict[str, list[dict[str, Any]]] = {}
    for pi, pop in enumerate(POPS):
        t = players.filter(pl.col("drafted")) if pop == "drafted" else players
        out[pop], tables[pop] = runPop(pi, t, clips)
    path = writeResults("ol-inventory", r6(out))
    a = out["all"]
    cov = a["step1_official"]
    print(
        f"wrote {path.name}; OL {cov['n_ol']} (drafted {cov['n_drafted']}), stock n {cov['skipping_vs_stock_change']['n_with_stock']}"
    )
    print("n_tests_taken:", cov["n_tests_taken_counts"])
    for pop in POPS:
        rows = [r for r in tables[pop] if r["pass_resid"]]
        print(
            f"[{pop}] features {len(tables[pop])}, pass resid>=0.6: {[r['feature'] for r in rows]}"
        )
    for r in sorted(tables["all"], key=lambda r: -(r["raw"] if r["raw"] is not None else -9))[:8]:
        print(
            f"  {r['feature']:26s} n={r['n']} raw={r['raw']} resid={r['resid']} mkt={r['mkt_r']} n={r['mkt_n']}"
        )
    print(
        "components (all, resid):",
        a["step6_structure"].get("beyond_stopwatch_resid", {}).get("n_components_abs_r_ge_0p6"),
    )


if __name__ == "__main__":
    main()
