"""Viability map, Combine half: which Combine tracking features repeat across attempts.

Outcome-blind. Reads ONLY combine_tracking.csv, combine_results.csv and players.csv.

Run: uv run python notebooks/viability_combine.py

Method
- Rows: entity_type == PLAYER only (BALL rows excluded). Frames sorted by time, dt = 0.1 s.
- Drill names merged with results/phase-b-counts.json `drill_merge_map`. Drills: FORTY_YARD_DASH,
  SHORT_SHUTTLE, THREE_CONE_DRILL and every drill whose drill_type starts with SKILL_DRILLS.
- Attempts: key (event_id, attempt) within player x drill, ordered by first timestamp (then
  attempt label, then event_id); the first two are paired.
- Smoothed s = centred 5-frame moving mean (window shrinks at the clip edges). accel = ds/dt
  by np.gradient on smoothed s.
- Start = last frame with RAW s <= 0.5 before the first RAW s >= 1.0 (frame 0 when the clip
  opens already moving), the convention of phase_c_audit_repro.py. No s >= 1.0 -> attempt dropped.
- Features: top speed (max smoothed s from start); peak acceleration over frames in the first
  1.5 s after start; time to 90% of top speed from start (linear interpolation); peak
  deceleration (min accel over the whole attempt); SHORT_SHUTTLE / THREE_CONE only: turn time
  (0.1 s x frames with smoothed s < 1.5 from start) and duration (start to end of clip).
- Reliability: ICC(2,1) of attempt 1 vs 2, 2,000 player bootstrap draws, percentile 95%.
  Residual ICC: pooled OLS across both attempts within the cell on player covariates, ICC of
  residuals; the regression is refit in every bootstrap draw.
- Covariates: ngs_athleticism_score, forty, ten_yd_split for all; plus three_cone and
  short_shuttle for SHORT_SHUTTLE, THREE_CONE and skill drills. Players missing any are dropped
  from the residual analysis (counted). Sensitivity: the three-covariate set for non-forty drills.
- A drill is usable in a group x population only if >= 20 players have >= 2 attempts; an ICC is
  reported only if its own n >= 20.
"""

import json
from typing import Any

import numpy as np
import polars as pl

from bowl.paths import rawDataDir, resultsDir
from bowl.results import writeResults

SEED = 20261111
N_BOOT = 2000
DT = 0.1
START_S, RUN_S = 0.5, 1.0
ACC_WINDOW_FRAMES = 15  # 1.5 s at 10 Hz (frames start .. start+15)
TURN_S = 1.5
MIN_PLAYERS = 20
ICC_BAR = 0.6
FORTY = "FORTY_YARD_DASH"
AGILITY = ["SHORT_SHUTTLE", "THREE_CONE_DRILL"]
BASE_FEATURES = ["top_speed", "peak_accel_1p5s", "time_to_90pct_top", "peak_decel"]
AGILITY_FEATURES = ["turn_time", "duration"]
START_FEATURES = {"peak_accel_1p5s", "time_to_90pct_top", "turn_time", "duration"}
CORE_COV = ["ngs_athleticism_score", "forty", "ten_yd_split"]
FULL_COV = CORE_COV + ["three_cone", "short_shuttle"]
GROUPS: dict[str, list[str]] = {
    "DB": ["DB"],
    "OL": ["OL"],
    "DL": ["DL"],
    "WR": ["WR"],
    "TE": ["TE"],
    "WR+TE": ["WR", "TE"],
    "WR+DB": ["WR", "DB"],
    "DL+OL": ["DL", "OL"],
}
POPULATIONS = ["drafted", "all"]


def cleanValue(o: Any) -> Any:
    """Recursively convert numpy types, round floats to 6 dp, non-finite to None."""
    if isinstance(o, dict):
        return {str(k): cleanValue(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [cleanValue(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else round(float(o), 6)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def movingMean5(s: np.ndarray) -> np.ndarray:
    """Centred 5-frame moving mean; the window shrinks at the clip edges."""
    k = np.ones(5)
    num = np.convolve(s, k, mode="same")
    den = np.convolve(np.ones(len(s)), k, mode="same")
    return num / den


def attemptFeatures(s: np.ndarray) -> dict[str, Any] | None:
    """Feature dict for one attempt from its raw speed trace, or None when no start is found."""
    n = len(s)
    run = np.where(s >= RUN_S)[0]
    if n < 5 or len(run) == 0:
        return None
    pre = np.where(s[: run[0]] <= START_S)[0]
    i0 = int(pre[-1]) if len(pre) else 0
    sm = movingMean5(s)
    acc = np.gradient(sm, DT)
    top = float(sm[i0:].max())
    win = acc[i0 : i0 + ACC_WINDOW_FRAMES + 1]
    after = sm[i0:]
    j = int(np.where(after >= 0.9 * top)[0][0])
    if j == 0:
        t90 = 0.0
    else:
        lo, hi = after[j - 1], after[j]
        t90 = ((j - 1) + (0.9 * top - lo) / (hi - lo)) * DT if hi != lo else j * DT
    return {
        "top_speed": top,
        "peak_accel_1p5s": float(win.max()) if len(win) >= 3 else np.nan,
        "time_to_90pct_top": t90,
        "peak_decel": float(acc.min()),
        "turn_time": float(np.sum(after < TURN_S) * DT),
        "duration": float((n - 1 - i0) * DT),
        "started_moving": bool(i0 == 0 and s[0] > START_S),
        "frames_after_start": int(n - i0),
    }


def iccBatch(y: np.ndarray) -> np.ndarray:
    """ICC(2,1) for y of shape (B, n, 2): two-way random, absolute agreement, single measurement."""
    _, n, k = y.shape
    gm = y.mean(axis=(1, 2), keepdims=True)
    rm, cm = y.mean(axis=2, keepdims=True), y.mean(axis=1, keepdims=True)
    msr = k * np.sum((rm - gm) ** 2, axis=(1, 2)) / (n - 1)
    msc = n * np.sum((cm - gm) ** 2, axis=(1, 2)) / (k - 1)
    mse = np.sum((y - rm - cm + gm) ** 2, axis=(1, 2)) / ((n - 1) * (k - 1))
    with np.errstate(all="ignore"):
        return (msr - mse) / (msr + (k - 1) * mse + k * (msc - mse) / n)


def residualIccBatch(y: np.ndarray, x: np.ndarray, ix: np.ndarray) -> np.ndarray:
    """Residual ICC(2,1) for each resample row of ix (B, n): pooled OLS across attempts, refit per draw."""
    b, n = ix.shape
    yy = np.concatenate([y[ix, 0], y[ix, 1]], axis=1)  # (B, 2n)
    xx = np.concatenate([x[ix], x[ix]], axis=1)  # (B, 2n, p)
    a = np.concatenate([np.ones((b, 2 * n, 1)), xx], axis=2)
    beta = np.einsum("bpm,bm->bp", np.linalg.pinv(a), yy)
    r = yy - np.einsum("bmp,bp->bm", a, beta)
    return iccBatch(np.stack([r[:, :n], r[:, n:]], axis=2))


def rawIcc(y: np.ndarray, rng: np.random.Generator) -> tuple[float, list[float]]:
    """Point ICC(2,1) and percentile bootstrap interval over players."""
    n = len(y)
    est = float(iccBatch(y[None])[0])
    ix = rng.integers(0, n, (N_BOOT, n))
    v = iccBatch(y[ix])
    return est, [float(q) for q in np.nanpercentile(v, [2.5, 97.5])]


def resIcc(y: np.ndarray, x: np.ndarray, rng: np.random.Generator) -> tuple[float, list[float]]:
    """Point residual ICC and percentile bootstrap interval (regression refit per draw)."""
    n = len(y)
    est = float(residualIccBatch(y, x, np.arange(n)[None])[0])
    v = residualIccBatch(y, x, rng.integers(0, n, (N_BOOT, n)))
    return est, [float(q) for q in np.nanpercentile(v, [2.5, 97.5])]


def loadAttempts() -> tuple[pl.DataFrame, pl.DataFrame, dict[str, list[str]]]:
    """Per-attempt feature frame (first two attempts per player x drill), player meta, drill types."""
    d = rawDataDir()
    merge = json.loads((resultsDir() / "phase-b-counts.json").read_text())["drill_merge_map"]
    res = pl.read_csv(d / "combine_results.csv", null_values=["NA"]).select(
        "nfl_id", "combine_position", *FULL_COV
    )
    ply = pl.read_csv(d / "players.csv", null_values=["NA"]).select("nfl_id", "draft_overall_pick")
    meta = (
        res.join(ply, on="nfl_id", how="left")
        .with_columns(pl.col("draft_overall_pick").is_not_null().alias("drafted"))
        .sort("nfl_id")
    )
    trk = (
        pl.read_csv(
            d / "combine_tracking.csv",
            null_values=["NA"],
            columns=[
                "nfl_id",
                "entity_type",
                "drill_type",
                "drill_name",
                "attempt",
                "event_id",
                "time",
                "s",
            ],
        )
        .filter(pl.col("entity_type") == "PLAYER")
        .with_columns(pl.col("drill_name").replace(merge))
    )
    skill = set(
        trk.filter(pl.col("drill_type").str.starts_with("SKILL_DRILLS"))["drill_name"].unique()
    )
    keep = skill | {FORTY, *AGILITY}
    trk = trk.filter(pl.col("drill_name").is_in(sorted(keep))).sort(
        ["nfl_id", "drill_name", "event_id", "attempt", "time"]
    )
    rows = []
    for (pid, drill, ev, att), g in trk.group_by(
        ["nfl_id", "drill_name", "event_id", "attempt"], maintain_order=True
    ):
        g = g.sort("time")
        f = attemptFeatures(g["s"].to_numpy())
        rows.append(
            {
                "nfl_id": pid,
                "drill_name": drill,
                "event_id": ev,
                "attempt": att,
                "t0": g["time"][0],
                "ok": f is not None,
                **(f or {}),
            }
        )
    af = pl.DataFrame(rows, infer_schema_length=None)
    af = af.sort(["nfl_id", "drill_name", "t0", "attempt", "event_id"], maintain_order=True)
    af = af.with_columns(pl.col("t0").rank("ordinal").over(["nfl_id", "drill_name"]).alias("ord"))
    drill_types = {
        k: sorted(v)
        for k, v in trk.group_by("drill_name").agg(pl.col("drill_type").unique().sort()).iter_rows()
    }
    return af, meta, drill_types


def main() -> None:
    af_all, meta, drill_types = loadAttempts()
    n_unusable = int((~af_all["ok"]).sum())
    first2 = af_all.filter(pl.col("ord") <= 2)
    ok = first2.filter(pl.col("ok"))
    ge2_all = (
        first2.group_by(["nfl_id", "drill_name"], maintain_order=True)
        .len()
        .filter(pl.col("len") >= 2)
    )
    meta_pos = meta.drop_nulls("combine_position")

    drills = sorted(af_all["drill_name"].unique())
    cells: list[dict[str, Any]] = []
    usability: dict[str, dict[str, Any]] = {}
    tracked_forty: dict[str, dict[str, Any]] = {}
    idx = 0
    for pop in POPULATIONS:
        mp = meta_pos if pop == "all" else meta_pos.filter(pl.col("drafted"))
        for gname, positions in GROUPS.items():
            gm = mp.filter(pl.col("combine_position").is_in(positions))
            ids = set(gm["nfl_id"])
            f_any = af_all.filter(
                (pl.col("drill_name") == FORTY) & pl.col("nfl_id").is_in(sorted(ids))
            )
            f_ok = f_any.filter(pl.col("ok"))
            tracked_forty[f"{pop}|{gname}"] = {
                "n_players_in_group": gm.height,
                "n_tracked_forty_ge1_attempt": f_any["nfl_id"].n_unique(),
                "n_tracked_forty_ge1_usable_attempt": f_ok["nfl_id"].n_unique(),
            }
            for drill in drills:
                n_ge2 = ge2_all.filter(
                    (pl.col("drill_name") == drill) & pl.col("nfl_id").is_in(sorted(ids))
                ).height
                usable = n_ge2 >= MIN_PLAYERS
                usability[f"{pop}|{gname}|{drill}"] = {"n_ge2_attempts": n_ge2, "usable": usable}
                if not usable:
                    continue
                feats = BASE_FEATURES + (AGILITY_FEATURES if drill in AGILITY else [])
                cov = CORE_COV if drill == FORTY else FULL_COV
                dd = ok.filter(
                    (pl.col("drill_name") == drill) & pl.col("nfl_id").is_in(sorted(ids))
                )
                for feat in feats:
                    idx += 1
                    rng = np.random.default_rng([SEED, idx])
                    v = dd.filter(pl.col(feat).is_finite()).select("nfl_id", "ord", feat)
                    w1 = v.filter(pl.col("ord") == 1).select("nfl_id", pl.col(feat).alias("v1"))
                    w2 = v.filter(pl.col("ord") == 2).select("nfl_id", pl.col(feat).alias("v2"))
                    w = gm.join(w1, on="nfl_id").join(w2, on="nfl_id").sort("nfl_id")
                    cell: dict[str, Any] = {
                        "population": pop,
                        "group": gname,
                        "drill": drill,
                        "feature": feat,
                        "n_ge2_attempts_players": n_ge2,
                        "n_raw": w.height,
                        "covariates": cov,
                        "start_dependent": feat in START_FEATURES,
                    }
                    if w.height >= MIN_PLAYERS:
                        y = w.select("v1", "v2").to_numpy().astype(float)
                        cell["raw_icc21"], cell["raw_icc21_ci95"] = rawIcc(y, rng)
                    else:
                        cell["raw_icc21"] = cell["raw_icc21_ci95"] = None
                    wc = w.drop_nulls(cov)
                    cell["n_resid"] = wc.height
                    cell["n_dropped_missing_cov"] = w.height - wc.height
                    cell["n_dropped_by_covariate"] = {c: int(w[c].is_null().sum()) for c in cov}
                    if wc.height >= MIN_PLAYERS:
                        y = wc.select("v1", "v2").to_numpy().astype(float)
                        x = wc.select(cov).to_numpy().astype(float)
                        cell["raw_icc21_on_resid_subset"] = float(iccBatch(y[None])[0])
                        cell["resid_icc21"], cell["resid_icc21_ci95"] = resIcc(y, x, rng)
                    else:
                        cell["raw_icc21_on_resid_subset"] = None
                        cell["resid_icc21"] = cell["resid_icc21_ci95"] = None
                    # sensitivity: three-covariate set for drills whose primary set is larger
                    if cov is not CORE_COV:
                        wk = w.drop_nulls(CORE_COV)
                        cell["core_cov_n_resid"] = wk.height
                        if wk.height >= MIN_PLAYERS:
                            y = wk.select("v1", "v2").to_numpy().astype(float)
                            x = wk.select(CORE_COV).to_numpy().astype(float)
                            cell["core_cov_resid_icc21"], cell["core_cov_resid_icc21_ci95"] = (
                                resIcc(y, x, rng)
                            )
                        else:
                            cell["core_cov_resid_icc21"] = cell["core_cov_resid_icc21_ci95"] = None
                    r, rr = cell["raw_icc21"], cell["resid_icc21"]
                    cell["repeats"] = bool(rr is not None and rr >= ICC_BAR)
                    cell["repeats_raw_only"] = bool(
                        r is not None and r >= ICC_BAR and rr is not None and rr < ICC_BAR
                    )
                    cell["residual_not_estimable"] = bool(rr is None)
                    cells.append(cell)

    # per-drill meaningfulness diagnostics (all attempts, first two per player)
    diag: dict[str, Any] = {}
    for drill in drills:
        a = ok.filter(pl.col("drill_name") == drill)
        if a.height == 0:
            continue
        moving = float(a["started_moving"].mean())
        short = float((a["frames_after_start"] < ACC_WINDOW_FRAMES + 1).mean())
        diag[drill] = {
            "drill_types": drill_types.get(drill, []),
            "n_attempts": a.height,
            "share_started_moving": moving,
            "share_less_than_1p5s_after_start": short,
            "median_frames_after_start": float(a["frames_after_start"].median()),
            "median_top_speed": float(a["top_speed"].median()),
            "share_t90_zero": float((a["time_to_90pct_top"] == 0).mean()),
            "start_unobserved_gt_half": bool(moving > 0.5),
        }
        if drill in AGILITY:
            diag[drill]["median_duration"] = float(a["duration"].median())
            diag[drill]["duration_p25_p75"] = [
                float(a["duration"].quantile(0.25)),
                float(a["duration"].quantile(0.75)),
            ]
            diag[drill]["median_turn_time"] = float(a["turn_time"].median())
    meaningless = sorted(k for k, v in diag.items() if v["start_unobserved_gt_half"])
    for c in cells:
        c["start_unobserved"] = bool(
            c["start_dependent"] and diag[c["drill"]]["start_unobserved_gt_half"]
        )

    # cross-check against existing audit numbers (forty top speed ICC, drafted; different smoothing/pairing)
    audit = json.loads((resultsDir() / "phase-c-audit-repro.json").read_text())["results"][
        "drafted"
    ]
    xcheck = {}
    for g in ["DB", "OL", "DL", "WR", "TE"]:
        mine = next(
            (
                c
                for c in cells
                if (c["population"], c["group"], c["drill"], c["feature"])
                == ("drafted", g, FORTY, "top_speed")
            ),
            None,
        )
        xcheck[g] = {
            "audit_icc21": audit[g]["retest_top_speed"]["icc21"]["est"],
            "audit_n": audit[g]["retest_top_speed"]["icc21"]["n"],
            "this_icc21": mine["raw_icc21"] if mine else None,
            "this_n": mine["n_raw"] if mine else None,
        }

    resid_tested = [c for c in cells if c["resid_icc21"] is not None]
    passing = sorted(
        [c for c in cells if c["repeats"]],
        key=lambda c: (c["population"], c["group"], c["drill"], c["feature"]),
    )
    payload = {
        "question": "Which Combine tracking features repeat across attempts, beyond the stopwatch, per position group?",
        "data": "Combine only: combine_tracking, combine_results, players. No game tracking, no outcomes.",
        "seed": SEED,
        "n_boot": N_BOOT,
        "icc_bar": ICC_BAR,
        "min_players": MIN_PLAYERS,
        "method": __doc__,
        "drill_merge_map_source": "results/phase-b-counts.json",
        "n_attempts_without_start_dropped": n_unusable,
        "counts": {
            "cells_listed": len(cells),
            "cells_with_raw_icc": sum(c["raw_icc21"] is not None for c in cells),
            "cells_with_resid_icc": len(resid_tested),
            "cells_repeats": len(passing),
            "cells_repeats_raw_only": sum(c["repeats_raw_only"] for c in cells),
            "cells_residual_not_estimable": sum(c["residual_not_estimable"] for c in cells),
            "cells_repeats_not_start_unobserved": sum(not c["start_unobserved"] for c in passing),
        },
        "tracked_forty_by_group_population": tracked_forty,
        "drill_usability": usability,
        "drill_diagnostics": diag,
        "drills_start_unobserved": meaningless,
        "audit_crosscheck_forty_top_speed_drafted": xcheck,
        "cells": cells,
    }
    path = writeResults("viability-combine", cleanValue(payload))
    cnt = payload["counts"]
    print(f"wrote {path}")
    print(
        f"drills={len(drills)} cells={cnt['cells_listed']} raw={cnt['cells_with_raw_icc']} resid={cnt['cells_with_resid_icc']} "
        f"repeats={cnt['cells_repeats']} raw_only={cnt['cells_repeats_raw_only']} resid_na={cnt['cells_residual_not_estimable']}"
    )
    print("start-unobserved drills:", len(meaningless))
    for c in [c for c in passing if c["population"] == "drafted"][:8]:
        print(
            c["population"],
            c["group"],
            c["drill"],
            c["feature"],
            f"n={c['n_resid']} resid={c['resid_icc21']:.3f}",
        )


if __name__ == "__main__":
    main()
