"""Lineman stock vs tracking (EXPLORATORY, descriptive; outcomes for these buckets were already seen).

Question: for players whose mock-draft stock moved across the Combine, what did the Combine
tracking show, and does it disagree with the stopwatch? Lead: DL fallers beat their slot (+2.1
starts/season, n 19) and OL risers beat their slot (+2.4, n 12) in results/combine-stock.json.

Run: uv run python notebooks/lineman_stock_tracking.py

Sample: drafted players in DL, OL (focus) and WR, DB (contrast) with a stock class riser / steady /
faller, defined exactly as in combine_stock.py (same snapshots, same 1.5 SD drift threshold).
Performance residual = combine_stock's primary residual (starts per season beyond ln(pick) + year).

Tracking features, fixed before looking (attempt = first two per player x drill, usable ones
averaged; start = last raw s <= 0.5 before the first raw s >= 1.0, viability_combine convention):
- all groups, FORTY_YARD_DASH: top speed, peak acceleration in the first 1.5 s, tracked time from
  start to 10 yd (straight-line distance from the start-frame position).
- DL: PASS_RUSH_DRILL and FRONT_START_WAVE_DRILL_AND_LATERAL_REACTION: peak acceleration in the
  first 1.5 s and tracked time to 2 yd.
- OL: PASS_RUSH_DROP (kick-slide / drop) and PASS_PRO_MIRROR_DRILL: peak acceleration in the first
  1.5 s and peak lateral speed (|d y / dt| of the 5-frame smoothed y; field x is the drill axis).
Step 1: OLS of ln(pre EDP) - ln(post EDP) on z-scored official tests; Step 2: tracking by class;
Step 3: tracking residualised on the stopwatch (sign so that positive = tracking better than the
stopwatch predicts; time features are flipped); Step 4: Spearman within DL fallers / OL risers.
All intervals: percentile bootstrap over players, 2,000 draws, seed 20261111.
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
GROUPS = ["DL", "OL", "WR", "DB"]
CLASSES = cs.CLASSES
TESTS = [
    "forty",
    "ten_yd_split",
    "vertical",
    "broad_jump",
    "three_cone",
    "short_shuttle",
    "bench_reps",
    "combine_weight",
    "arm_length",
]
CORE_TESTS = ["forty", "ten_yd_split", "vertical", "broad_jump", "combine_weight", "arm_length"]
IND_GROUPS = {  # missing-test indicators (forty and ten split are missing together)
    "ind_forty": "forty",
    "ind_vertical": "vertical",
    "ind_broad_jump": "broad_jump",
    "ind_three_cone": "three_cone",
    "ind_short_shuttle": "short_shuttle",
    "ind_bench_reps": "bench_reps",
}
MIN_IND = 3
FORTY = vc.FORTY
DL_DRILLS = ["PASS_RUSH_DRILL", "FRONT_START_WAVE_DRILL_AND_LATERAL_REACTION"]
OL_DRILLS = ["PASS_RUSH_DROP", "PASS_PRO_MIRROR_DRILL"]
ALL_DRILLS = [FORTY, *DL_DRILLS, *OL_DRILLS]
# (key, drill, feature, +1 if higher is better else -1, same-thing covariates, label)
FORTY_COV = ["forty", "ten_yd_split", "combine_weight"]
BURST_COV = ["ten_yd_split", "short_shuttle", "combine_weight"]


def regFeatures(group: str) -> list[dict[str, Any]]:
    out = [
        ("forty.top_speed", FORTY, "top_speed", 1, FORTY_COV),
        ("forty.peak_accel_1p5s", FORTY, "peak_accel_1p5s", 1, FORTY_COV),
        ("forty.time_to_10yd", FORTY, "time_to_10yd", -1, FORTY_COV),
    ]
    if group == "DL":
        for d in DL_DRILLS:
            out.append((f"{d}.peak_accel_1p5s", d, "peak_accel_1p5s", 1, BURST_COV))
            out.append((f"{d}.time_to_2yd", d, "time_to_2yd", -1, BURST_COV))
    if group == "OL":
        for d in OL_DRILLS:
            out.append((f"{d}.peak_accel_1p5s", d, "peak_accel_1p5s", 1, BURST_COV))
            out.append((f"{d}.peak_lat_speed", d, "peak_lat_speed", 1, BURST_COV))
    return [{"key": k, "drill": d, "feat": f, "sign": s, "cov": c} for k, d, f, s, c in out]


def timeToDistance(x: np.ndarray, y: np.ndarray, i0: int, dist: float) -> float:
    """Seconds from start frame i0 until the straight-line distance from x[i0], y[i0] reaches dist."""
    d = np.hypot(x[i0:] - x[i0], y[i0:] - y[i0])
    hit = np.where(d >= dist)[0]
    if len(hit) == 0:
        return float("nan")
    j = int(hit[0])
    if j == 0:
        return 0.0
    lo, hi = d[j - 1], d[j]
    return ((j - 1) + (dist - lo) / (hi - lo)) * DT if hi != lo else j * DT


def attemptRow(g: pl.DataFrame, drill: str) -> dict[str, Any]:
    s, x, y = g["s"].to_numpy(), g["x"].to_numpy(), g["y"].to_numpy()
    f = vc.attemptFeatures(s)
    if f is None:
        return {"ok": False}
    i0 = len(s) - int(f["frames_after_start"])
    row: dict[str, Any] = {
        "ok": True,
        "top_speed": f["top_speed"],
        "peak_accel_1p5s": f["peak_accel_1p5s"],
        "started_moving": f["started_moving"],
    }
    if drill == FORTY:
        row["time_to_10yd"] = timeToDistance(x, y, i0, 10.0)
    if drill in DL_DRILLS:
        row["time_to_2yd"] = timeToDistance(x, y, i0, 2.0)
    if drill in OL_DRILLS:
        lat = np.abs(np.gradient(vc.movingMean5(y), DT))
        row["peak_lat_speed"] = float(lat[i0:].max())
    return row


def loadAttempts(ids: list[int]) -> pl.DataFrame:
    """One row per (nfl_id, drill, event, attempt) with features; first two attempts get ord 1, 2."""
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
        rows.append(
            {
                "nfl_id": pid,
                "drill_name": drill,
                "event_id": ev,
                "attempt": att,
                "t0": g["time"][0],
                **attemptRow(g, drill),
            }
        )
    af = pl.DataFrame(rows, infer_schema_length=None)
    af = af.sort(["nfl_id", "drill_name", "t0", "attempt", "event_id"], maintain_order=True)
    return af.with_columns(pl.col("t0").rank("ordinal").over(["nfl_id", "drill_name"]).alias("ord"))


def buildStockFrame() -> tuple[pl.DataFrame, dict[str, Any]]:
    """Drafted players in DL/OL/WR/DB with stock class and primary performance residual."""
    snap = cs.loadSnapshots()
    df, dinfo = cs.loadPlayers(snap)
    thr = cs.K * dinfo["drift_sd"]
    df = df.filter(
        pl.col("combine_position").is_in(cs.GROUPS) & pl.col("draft_overall_pick").is_not_null()
    ).with_columns(
        (pl.col("pre_edp").log() - pl.col("post_edp").log()).alias("sc"),
        (2026 - pl.col("draft_year")).alias("seasons"),
    )
    # same class and outcome definitions as combine_stock.main (verified against its json below)
    df = df.with_columns(
        (pl.col("career_games_started") / pl.col("seasons")).alias("prim"),
        pl.when(pl.col("sc").is_not_null() & (pl.col("sc") > thr))
        .then(pl.lit("riser"))
        .when(pl.col("sc").is_not_null() & (pl.col("sc") < -thr))
        .then(pl.lit("faller"))
        .when(pl.col("sc").is_not_null())
        .then(pl.lit("steady"))
        .when(pl.col("pre_edp").is_null() & pl.col("post_edp").is_not_null())
        .then(pl.lit("late"))
        .otherwise(pl.lit("none"))
        .alias("cls"),
    )
    res = pl.read_csv(rawDataDir() / "combine_results.csv", null_values=["NA"]).select(
        "nfl_id", *TESTS
    )
    df = df.join(res, on="nfl_id", how="left")
    frames = []
    for gname in GROUPS:
        gd = df.filter(pl.col("combine_position") == gname).sort("nfl_id")
        g = {
            "lp": np.log(gd["draft_overall_pick"].to_numpy().astype(float)),
            "yr": gd["draft_year"].to_numpy(),
            "sc": gd["sc"].fill_null(float("nan")).to_numpy().astype(float),
            "cls": gd["cls"].to_numpy(),
            "prim": gd["prim"].fill_null(float("nan")).to_numpy().astype(float),
            "sec": np.full(gd.height, np.nan),  # secondary outcome unused here
        }
        pt = cs.groupStats(g, np.arange(gd.height))
        gd = gd.with_columns(pl.Series("perf_resid", pt["prim_resid"]))
        for c in ("faller", "riser"):
            dinfo[f"check_{gname}_{c}"] = float(pt[f"prim_{c}"])
        frames.append(gd)
    return pl.concat(frames), dinfo


def bootCi(draws: np.ndarray) -> list[float | None]:
    d = draws[np.isfinite(draws)]
    if len(d) < 100:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def zScore(v: np.ndarray) -> np.ndarray:
    ok = ~np.isnan(v)
    out = np.full(len(v), np.nan)
    if ok.sum() > 2 and v[ok].std(ddof=1) > 0:
        out[ok] = (v[ok] - v[ok].mean()) / v[ok].std(ddof=1)
    return out


def bootMean(v: np.ndarray, rng: np.random.Generator) -> list[float | None]:
    if len(v) < 2:
        return [None, None]
    return bootCi(v[rng.integers(0, len(v), (N_BOOT, len(v)))].mean(axis=1))


def bootDiff(a: np.ndarray, b: np.ndarray, rng: np.random.Generator) -> list[float | None]:
    if len(a) < 2 or len(b) < 2:
        return [None, None]
    da = a[rng.integers(0, len(a), (N_BOOT, len(a)))].mean(axis=1)
    db = b[rng.integers(0, len(b), (N_BOOT, len(b)))].mean(axis=1)
    return bootCi(da - db)


def olsBeta(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    return np.linalg.lstsq(x, y, rcond=None)[0]


def step1(sd: pl.DataFrame, rng: np.random.Generator) -> dict[str, Any]:
    """Standardized OLS of stock change on z-scored official tests; three missing-data versions."""
    raw = {t: sd[t].fill_null(float("nan")).to_numpy().astype(float) for t in TESTS}
    z = {t: zScore(raw[t]) for t in TESTS}
    y = zScore(sd["sc"].to_numpy().astype(float))
    n = len(y)
    out: dict[str, Any] = {
        "n_players": n,
        "n_observed": {t: int((~np.isnan(raw[t])).sum()) for t in TESTS},
    }

    def fit(names: list[str], cols: dict[str, np.ndarray], mask: np.ndarray) -> dict[str, Any]:
        m = int(mask.sum())
        if m <= len(names) + 3:
            return {"n": m, "estimable": False}
        x = np.column_stack([np.ones(n)] + [cols[k] for k in names])
        idx = np.where(mask)[0]
        beta = olsBeta(x[idx], y[idx])
        res = y[idx] - x[idx] @ beta
        r2 = 1 - res.var() / y[idx].var()
        draws = np.empty((N_BOOT, len(names)))
        for b in range(N_BOOT):
            ib = idx[rng.integers(0, m, m)]
            draws[b] = olsBeta(x[ib], y[ib])[1:]
        return {
            "n": m,
            "estimable": True,
            "r2": float(r2),
            "coef": {k: float(beta[i + 1]) for i, k in enumerate(names)},
            "coef_ci95": {k: bootCi(draws[:, i]) for i, k in enumerate(names)},
        }

    full_mask = ~np.isnan(y) & np.all([~np.isnan(z[t]) for t in TESTS], axis=0)
    core_mask = ~np.isnan(y) & np.all([~np.isnan(z[t]) for t in CORE_TESTS], axis=0)
    out["complete_cases_all9"] = fit(TESTS, z, full_mask)
    out["complete_cases_core6"] = fit(CORE_TESTS, z, core_mask)
    cols = {t: np.where(np.isnan(z[t]), 0.0, z[t]) for t in TESTS}
    inds = []
    for name, t in IND_GROUPS.items():
        miss = np.isnan(raw[t])
        if MIN_IND <= miss.sum() <= n - MIN_IND:
            cols[name] = miss.astype(float)
            inds.append(name)
    out["mean_fill_with_missing_indicators"] = fit([*TESTS, *inds], cols, ~np.isnan(y))
    out["indicators_included"] = inds
    cls = sd["cls"].to_numpy()
    zc: dict[str, Any] = {}
    for c in CLASSES:
        mc = cls == c
        blk: dict[str, Any] = {"n": int(mc.sum())}
        for t in TESTS:
            v = z[t][mc & ~np.isnan(z[t])]
            blk[t] = {
                "n_observed": len(v),
                "share_missing": float(np.isnan(raw[t][mc]).mean()) if mc.any() else None,
                "mean_z": float(v.mean()) if len(v) else None,
                "mean_z_ci95": bootMean(v, rng),
            }
        zc[c] = blk
    out["official_test_z_by_class"] = zc
    return out


def playerFeatures(
    af: pl.DataFrame, regs: list[dict[str, Any]], base: pl.DataFrame
) -> pl.DataFrame:
    """Join per-player tracking features (mean of usable first-two attempts) onto base."""
    use = af.filter(pl.col("ok") & (pl.col("ord") <= 2))
    for r in regs:
        sub = (
            use.filter((pl.col("drill_name") == r["drill"]) & pl.col(r["feat"]).is_finite())
            .group_by("nfl_id", maintain_order=True)
            .agg(pl.col(r["feat"]).mean().alias(r["key"]))
        )
        base = base.join(sub, on="nfl_id", how="left")
    return base.sort("nfl_id")


def iccFor(
    af: pl.DataFrame, ids: list[int], r: dict[str, Any], group: str, jcells: list[dict], k: int
) -> dict[str, Any]:
    for c in jcells:
        if (
            c["population"] == "drafted"
            and c["group"] == group
            and c["drill"] == r["drill"]
            and c["feature"] == r["feat"]
            and c["raw_icc21"] is not None
        ):
            return {
                "raw_icc21": c["raw_icc21"],
                "ci95": c["raw_icc21_ci95"],
                "n": c["n_raw"],
                "source": "viability-combine.json",
            }
    use = af.filter(
        pl.col("ok")
        & (pl.col("ord") <= 2)
        & (pl.col("drill_name") == r["drill"])
        & pl.col("nfl_id").is_in(ids)
        & pl.col(r["feat"]).is_finite()
    )
    w1 = use.filter(pl.col("ord") == 1).select("nfl_id", pl.col(r["feat"]).alias("v1"))
    w2 = use.filter(pl.col("ord") == 2).select("nfl_id", pl.col(r["feat"]).alias("v2"))
    w = w1.join(w2, on="nfl_id").sort("nfl_id")
    if w.height < vc.MIN_PLAYERS:
        return {"raw_icc21": None, "ci95": [None, None], "n": w.height, "source": "computed, n<20"}
    est, ci = vc.rawIcc(
        w.select("v1", "v2").to_numpy().astype(float), np.random.default_rng([SEED, k])
    )
    return {"raw_icc21": est, "ci95": ci, "n": w.height, "source": "computed here (not in json)"}


def residualFit(
    sd: pl.DataFrame, key: str, cov: list[str], sign: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[str]]:
    """Design matrix, outcome, row index of players with feature and covariates.

    short_shuttle is mean-filled (z=0 on the observed mean) plus a missing indicator; the other
    covariates must be observed. Returns (X, y, rows, columns).
    """
    v = sd[key].fill_null(float("nan")).to_numpy().astype(float)
    hard = [c for c in cov if c != "short_shuttle"]
    ok = ~np.isnan(v)
    for c in hard:
        ok &= ~np.isnan(sd[c].fill_null(float("nan")).to_numpy().astype(float))
    cols = [np.ones(len(v))]
    names = ["intercept"]
    for c in hard:
        cols.append(sd[c].fill_null(float("nan")).to_numpy().astype(float))
        names.append(c)
    if "short_shuttle" in cov:
        ss = sd["short_shuttle"].fill_null(float("nan")).to_numpy().astype(float)
        miss = np.isnan(ss)
        use = ok & ~miss
        fill = ss[use].mean() if use.sum() else 0.0
        cols.append(np.where(miss, fill, ss))
        names.append("short_shuttle(mean-filled)")
        if 3 <= (ok & miss).sum() <= ok.sum() - 3:
            cols.append(miss.astype(float))
            names.append("short_shuttle_missing")
    x = np.column_stack(cols)
    rows = np.where(ok)[0]
    return x, sign * v, rows, names


def step23(
    sd: pl.DataFrame, regs: list[dict[str, Any]], icc: dict[str, Any], rng: np.random.Generator
) -> tuple[dict[str, Any], dict[str, Any], dict[str, np.ndarray]]:
    cls = sd["cls"].to_numpy()
    s2: dict[str, Any] = {}
    s3: dict[str, Any] = {}
    resid_full: dict[str, np.ndarray] = {}
    for r in regs:
        key = r["key"]
        v = sd[key].fill_null(float("nan")).to_numpy().astype(float)
        z = zScore(v)
        blk: dict[str, Any] = {
            "n_with_feature": int((~np.isnan(v)).sum()),
            "icc": icc[key],
            "by_class": {},
        }
        for c in CLASSES:
            mc = (cls == c) & ~np.isnan(z)
            blk["by_class"][c] = {
                "n": int(mc.sum()),
                "mean_raw": float(v[mc].mean()) if mc.any() else None,
                "mean_z": float(z[mc].mean()) if mc.any() else None,
                "mean_z_ci95": bootMean(z[mc], rng),
            }
        for c in ("riser", "faller"):
            a, b = z[(cls == c) & ~np.isnan(z)], z[(cls == "steady") & ~np.isnan(z)]
            blk[f"z_{c}_minus_steady"] = {
                "diff": float(a.mean() - b.mean()) if len(a) and len(b) else None,
                "ci95": bootDiff(a, b, rng),
            }
        s2[key] = blk
        # step 3: residual on same-thing stopwatch tests; positive = tracking better than stopwatch
        x, y, rows, names = residualFit(sd, key, r["cov"], r["sign"])
        n = len(rows)
        entry: dict[str, Any] = {"covariates": names, "n": n, "sign": r["sign"]}
        if n < len(names) + 8:
            entry["estimable"] = False
            s3[key] = entry
            continue
        beta = olsBeta(x[rows], y[rows])
        res = y[rows] - x[rows] @ beta
        sdres = float(res.std(ddof=len(names)))
        full = np.full(len(y), np.nan)
        full[rows] = res
        resid_full[key] = full
        rc = cls[rows]
        entry.update(
            {
                "estimable": True,
                "r2": float(1 - res.var() / y[rows].var()),
                "resid_sd": sdres,
                "by_class": {},
            }
        )
        draws = {c: np.full(N_BOOT, np.nan) for c in CLASSES}
        for b in range(N_BOOT):
            ib = rng.integers(0, n, n)
            bb = olsBeta(x[rows][ib], y[rows][ib])
            rb = y[rows][ib] - x[rows][ib] @ bb
            for c in CLASSES:
                mc = rc[ib] == c
                if mc.any():
                    draws[c][b] = rb[mc].mean() / sdres
        for c in CLASSES:
            mc = rc == c
            entry["by_class"][c] = {
                "n": int(mc.sum()),
                "mean_resid": float(res[mc].mean()) if mc.any() else None,
                "mean_resid_sd_units": float(res[mc].mean() / sdres) if mc.any() else None,
                "mean_resid_sd_units_ci95": bootCi(draws[c]),
            }
        s3[key] = entry
    return s2, s3, resid_full


def rankdata(v: np.ndarray) -> np.ndarray:
    """Average ranks (ties share the mean rank)."""
    order = np.argsort(v, kind="mergesort")
    r = np.empty(len(v))
    r[order] = np.arange(len(v), dtype=float)
    for u in np.unique(v):
        m = v == u
        if m.sum() > 1:
            r[m] = r[m].mean()
    return r + 1.0


def spearman(a: np.ndarray, b: np.ndarray) -> float:
    ra, rb = rankdata(a), rankdata(b)
    if ra.std() == 0 or rb.std() == 0:
        return float("nan")
    return float(np.corrcoef(ra, rb)[0, 1])


def step4(
    sd: pl.DataFrame, resid_full: dict[str, np.ndarray], cls_name: str, rng: np.random.Generator
) -> dict[str, Any]:
    cls = sd["cls"].to_numpy()
    perf = sd["perf_resid"].fill_null(float("nan")).to_numpy().astype(float)
    out: dict[str, Any] = {
        "class": cls_name,
        "n_class": int((cls == cls_name).sum()),
        "features": {},
    }
    for key, res in resid_full.items():
        m = (cls == cls_name) & ~np.isnan(res) & ~np.isnan(perf)
        n = int(m.sum())
        if n < 5:
            out["features"][key] = {"n": n, "rho": None, "ci95": [None, None]}
            continue
        a, b = res[m], perf[m]
        draws = np.empty(N_BOOT)
        for i in range(N_BOOT):
            ib = rng.integers(0, n, n)
            draws[i] = spearman(a[ib], b[ib])
        out["features"][key] = {"n": n, "rho": spearman(a, b), "ci95": bootCi(draws)}
    return out


def main() -> None:
    sf, dinfo = buildStockFrame()
    js = json.loads((resultsDir() / "combine-stock.json").read_text())["groups"]
    for g in GROUPS:  # consistency with combine_stock
        got = {
            c: int((sf.filter(pl.col("combine_position") == g)["cls"] == c).sum()) for c in CLASSES
        }
        want = {c: js[g]["class_counts"][c] for c in CLASSES}
        assert got == want, (g, got, want)
        for c in ("faller", "riser"):
            assert abs(dinfo[f"check_{g}_{c}"] - js[g]["primary"][f"mean_resid_{c}"]) < 1e-5
    ids = sorted(sf["nfl_id"].to_list())
    af = loadAttempts(ids)
    jcells = json.loads((resultsDir() / "viability-combine.json").read_text())["cells"]
    groups: dict[str, Any] = {}
    for gi, g in enumerate(GROUPS):
        gall = sf.filter(pl.col("combine_position") == g).sort("nfl_id")
        regs = regFeatures(g)
        gall = playerFeatures(af, regs, gall)
        sd = gall.filter(pl.col("cls").is_in(CLASSES)).sort("nfl_id")
        gids = gall["nfl_id"].to_list()
        sids = sd["nfl_id"].to_list()
        icc = {r["key"]: iccFor(af, gids, r, g, jcells, 100 * gi + j) for j, r in enumerate(regs)}
        start_flags = {}
        for r in regs:
            u = af.filter(
                pl.col("ok")
                & (pl.col("ord") <= 2)
                & (pl.col("drill_name") == r["drill"])
                & pl.col("nfl_id").is_in(sids)
            )
            start_flags[r["key"]] = {
                "n_usable_attempts": u.height,
                "share_start_unobserved": float(u["started_moving"].mean()) if u.height else None,
            }
        rng1 = np.random.default_rng([SEED, gi, 1])
        rng2 = np.random.default_rng([SEED, gi, 2])
        s1 = step1(sd, rng1)
        s2, s3, resid_full = step23(sd, regs, icc, rng2)
        for r in regs:
            s2[r["key"]]["start_flags"] = start_flags[r["key"]]
        entry: dict[str, Any] = {
            "n_drafted": gall.height,
            "n_with_class": sd.height,
            "class_counts": {c: int((sd["cls"] == c).sum()) for c in CLASSES},
            "step1_official_tests": s1,
            "step2_tracking_by_class": s2,
            "step3_tracking_minus_stopwatch": s3,
        }
        if g == "DL":
            entry["step4_faller"] = step4(
                sd, resid_full, "faller", np.random.default_rng([SEED, gi, 4])
            )
        if g == "OL":
            entry["step4_riser"] = step4(
                sd, resid_full, "riser", np.random.default_rng([SEED, gi, 4])
            )
        groups[g] = entry
    out = {
        "status": "EXPLORATORY and descriptive: outcomes for these buckets were already seen",
        "seed": SEED,
        "n_boot": N_BOOT,
        "threshold_ln": cs.K * dinfo["drift_sd"],
        "drills_used": {"forty": FORTY, "DL": DL_DRILLS, "OL": OL_DRILLS},
        "feature_rules": {
            "time_to_10yd": "forty; seconds from start frame until straight-line distance >= 10 yd",
            "time_to_2yd": "DL drills; same rule with 2 yd",
            "peak_lat_speed": "OL drills; max |d y/dt| of 5-frame smoothed y from the start frame",
            "peak_accel_1p5s": "max smoothed acceleration, first 1.5 s after start",
            "sign": "step 3 residuals are sign-flipped for time features: positive = tracking better",
        },
        "step3_residual_covariates": {
            "forty_features": FORTY_COV,
            "drill_features": BURST_COV + ["(short_shuttle mean-filled + missing indicator)"],
        },
        "groups": groups,
        "caveats": [
            "exploratory: the DL-faller and OL-riser lead was chosen after seeing outcomes",
            "tiny cells: 6 DL risers, 12 OL risers, 19 DL fallers, 11 OL fallers before missing tracking",
            "z-scores, standardisation and residual fits use the stock-class sample, not all players",
            "bootstrap refits step-1 and step-3 models per draw; step-4 uses fixed point residuals",
            "forty/ten split are strongly collinear; coefficients on the pair are unstable",
            "time features start at the last frame s <= 0.5, which is not a gun-start time",
        ],
    }
    path = writeResults("lineman-stock-tracking", cs.cleanValue(out))
    print(
        f"wrote {path.name} (EXPLORATORY); class n DL/OL: "
        f"{groups['DL']['class_counts']} {groups['OL']['class_counts']}"
    )
    for g, tag in (("DL", "step4_faller"), ("OL", "step4_riser")):
        f = groups[g][tag]
        best = sorted(
            ((k, v) for k, v in f["features"].items() if v["rho"] is not None),
            key=lambda kv: -abs(kv[1]["rho"]),
        )[:2]
        print(g, tag, "n_class", f["n_class"], [(k, v["n"], round(v["rho"], 2)) for k, v in best])


if __name__ == "__main__":
    main()
