"""Phase C, Stage 1: reproduce public tracking-audit reliability leads on our Combine data.

Combine data only (combine_tracking, combine_results, players). No game tracking.

Run: uv run python notebooks/phase_c_audit_repro.py

Method notes
- Forty = FORTY_YARD_DASH rows. Orientation is absent, `dis` is ignored, `a` is ignored.
- 2025 x/y are snapped to the 1/60-yd grid used by 2023-24.
- Start frame: last frame with s <= START_S before the first frame with s >= RUN_S
  (frame 0 when the clip opens already moving). Clips are trimmed (start x ~ 10.5-11.5,
  end x ~ 50.5), so distance from the detected start never reaches 40 yd; times use the
  fixed field lines instead: x=20 (10 yd after the x=10 start line) and x=50, linearly
  interpolated between 10 Hz frames. first10 = start -> x=20, forty = start -> x=50,
  10-40 split = x=20 -> x=50 (independent of start detection).
- Acceleration = ds/dt from `s`: 5-point least-squares slope (Savitzky-Golay order 1,
  window 0.5 s) on `s`. Peak start acceleration = max from start to the x=20 line (first 10 yd).
  Sensitivity: 3-point central difference.
- Pairs: attempt 1 vs attempt 2 (attempt and event_id are 1:1 and at most 2 per player).
- Pearson r and ICC(2,1) (two-way random, absolute agreement) with 2,000 player-level
  bootstrap resamples, seed 20270106, percentile 95% interval.
"""

import numpy as np
import polars as pl

from bowl.paths import rawDataDir
from bowl.results import writeResults

SEED = 20270106
N_BOOT = 2000
GROUPS = ["DB", "DL", "OL", "TE", "WR"]
START_S, RUN_S = 0.5, 1.0
GRID = 60.0
LINE_10, LINE_40 = 20.0, 50.0  # start line x=10 yd; 10-yd and 40-yd lines

LEADS = {
    "forty_10to40_vs_official_forty_r": 0.95,
    "first10_vs_official_ten_yd_split_r": 0.28,
    "top_speed_test_retest_r": "0.89-0.98",
    "peak_start_accel_test_retest_r": {"WR": 0.02, "DB": 0.26, "DL": 0.65},
}


def snapGrid(v: np.ndarray) -> np.ndarray:
    """Snap coordinates to the 1/60-yd grid."""
    return np.round(v * GRID) / GRID


def slopeAccel(s: np.ndarray, dt: float = 0.1, half: int = 2) -> np.ndarray:
    """ds/dt by local least-squares line over 2*half+1 frames (edges use shrunken windows)."""
    n = len(s)
    out = np.full(n, np.nan)
    for i in range(n):
        lo, hi = max(0, i - half), min(n, i + half + 1)
        k = np.arange(lo, hi) - i
        if len(k) >= 3:
            out[i] = np.sum(k * (s[lo:hi] - s[lo:hi].mean())) / np.sum((k - k.mean()) ** 2) / dt
    return out


def centralAccel(s: np.ndarray, dt: float = 0.1) -> np.ndarray:
    """3-point central difference of s (np.gradient)."""
    return np.gradient(s, dt)


def timeAt(d: np.ndarray, t: np.ndarray, target: float) -> float:
    """Time at which d first reaches target (linear interpolation); NaN if never or at frame 0."""
    idx = np.where(d >= target)[0]
    if len(idx) == 0 or idx[0] == 0:
        return np.nan
    j = idx[0]
    return t[j - 1] + (target - d[j - 1]) / (d[j] - d[j - 1]) * (t[j] - t[j - 1])


def attemptFeatures(g: pl.DataFrame) -> dict:
    """Features for one forty attempt (frames sorted by time)."""
    g = g.sort("time")
    x, s = snapGrid(g["x"].to_numpy()), g["s"].to_numpy()
    t = np.arange(len(x)) * 0.1  # 10 Hz
    run = np.where(s >= RUN_S)[0]
    if len(run) == 0 or x[-1] < x[0]:
        return {"ok": False, "wrong_direction": bool(x[-1] < x[0])}
    pre = np.where(s[: run[0]] <= START_S)[0]
    i0 = int(pre[-1]) if len(pre) else 0
    xm = np.maximum.accumulate(x)  # guard against small backward jitter
    tc20, tc50 = timeAt(xm, t, LINE_10), timeAt(xm, t, LINE_40)
    t10, t40 = tc20 - t[i0], tc50 - t[i0]
    cross20 = np.where(xm >= LINE_10)[0]
    stop = int(cross20[0]) + 1 if len(cross20) else i0
    a_sg, a_cd = slopeAccel(s), centralAccel(s)
    win = slice(i0, stop)
    have = stop > i0
    return {
        "ok": bool(np.isfinite(t10) and np.isfinite(t40)),
        "t10": t10, "t40": t40, "t10_40": tc50 - tc20,
        "top_speed": float(np.max(s[i0:])),
        "peak_acc": float(np.nanmax(a_sg[win])) if have else np.nan,
        "peak_acc_cd": float(np.nanmax(a_cd[win])) if have else np.nan,
        "started_moving": bool(i0 == 0 and s[0] > START_S),
        "x_first": float(x[0]), "x_last": float(x[-1]),
    }


def pearson(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.corrcoef(a, b)[0, 1])


def icc21(a: np.ndarray, b: np.ndarray) -> float:
    """ICC(2,1): two-way random effects, absolute agreement, single measurement."""
    y = np.column_stack([a, b])
    n, k = y.shape
    gm = y.mean()
    msr = k * np.sum((y.mean(1) - gm) ** 2) / (n - 1)
    msc = n * np.sum((y.mean(0) - gm) ** 2) / (k - 1)
    sse = np.sum((y - y.mean(1, keepdims=True) - y.mean(0, keepdims=True) + gm) ** 2)
    mse = sse / ((n - 1) * (k - 1))
    return float((msr - mse) / (msr + (k - 1) * mse + k * (msc - mse) / n))


def boot(a: np.ndarray, b: np.ndarray, fn, rng: np.random.Generator) -> dict:
    """Point estimate, 95% percentile bootstrap interval, n."""
    n = len(a)
    if n < 4:
        return {"est": None, "lo": None, "hi": None, "n": int(n)}
    vals = np.empty(N_BOOT)
    for i in range(N_BOOT):
        ix = rng.integers(0, n, n)
        with np.errstate(all="ignore"):
            vals[i] = fn(a[ix], b[ix])
    lo, hi = np.nanpercentile(vals, [2.5, 97.5])
    return {"est": round(fn(a, b), 4), "lo": round(float(lo), 4), "hi": round(float(hi), 4), "n": int(n)}


def summarise(a, b, rng) -> dict:
    return {"pearson": boot(a, b, pearson, rng), "icc21": boot(a, b, icc21, rng)}


def main() -> None:
    d = rawDataDir()
    res = pl.read_csv(d / "combine_results.csv", null_values=["NA"])
    ply = pl.read_csv(d / "players.csv", null_values=["NA"])
    trk = pl.read_csv(d / "combine_tracking.csv").filter(pl.col("drill_name") == "FORTY_YARD_DASH")

    # distinct reps: attempt and event_id must be 1:1 within a player
    ae = trk.group_by("nfl_id", maintain_order=True).agg(pl.col("attempt").n_unique().alias("na"), pl.col("event_id").n_unique().alias("ne"))
    assert (ae["na"] == ae["ne"]).all()
    attempts_hist = {int(k): int(v) for k, v in ae["na"].value_counts().iter_rows()}

    rows = []
    for (pid, att), g in sorted(trk.group_by(["nfl_id", "attempt"], maintain_order=True), key=lambda kv: kv[0]):
        f = attemptFeatures(g)
        rows.append({"nfl_id": pid, "attempt": att, **f})
    af = pl.DataFrame(rows)
    n_bad = int((~af["ok"]).sum())
    af_ok = af.filter(pl.col("ok"))
    meta = res.select("nfl_id", "combine_position", "forty", "ten_yd_split").join(
        ply.select("nfl_id", "draft_overall_pick"), on="nfl_id", how="left"
    ).with_columns(pl.col("draft_overall_pick").is_not_null().alias("drafted"))
    af_ok = af_ok.join(meta, on="nfl_id", how="left")

    # quality diagnostics
    diag = {
        "attempts_per_player_hist": attempts_hist,
        "attempt_rows": int(af.height), "attempts_unusable": n_bad,
        "attempts_started_moving": int(af_ok["started_moving"].sum()),
        "x_first_median": round(float(af_ok["x_first"].median()), 2), "x_last_min": round(float(af_ok["x_last"].min()), 2),
        "attempts_wrong_direction": int(af.filter(pl.col("wrong_direction").fill_null(False)).height) if "wrong_direction" in af.columns else 0,
        "t40_range": [round(float(af_ok["t40"].min()), 2), round(float(af_ok["t40"].max()), 2)],
        "players_missing_position": int(af_ok.filter(pl.col("combine_position").is_null())["nfl_id"].n_unique()),
        "frame_rate_hz": 10, "grid_snap_yd": 1 / 60,
    }

    # one row per player: attempt 1 vs 2 wide; best attempt (min time) for official comparison
    feats = ["t10", "t10_40", "t40", "top_speed", "peak_acc", "peak_acc_cd"]
    a1 = af_ok.filter(pl.col("attempt") == 1).select("nfl_id", *[pl.col(c).alias(f"{c}_1") for c in feats])
    a2 = af_ok.filter(pl.col("attempt") == 2).select("nfl_id", *[pl.col(c).alias(f"{c}_2") for c in feats])
    best = af_ok.group_by("nfl_id", maintain_order=True).agg(
        pl.col("t10").min().alias("t10_best"), pl.col("t10_40").min().alias("t10_40_best"),
        pl.col("t40").min().alias("t40_best"), pl.len().alias("n_att"),
    )
    pl_df = meta.join(best, on="nfl_id", how="inner").join(a1, on="nfl_id", how="left").join(a2, on="nfl_id", how="left").sort("nfl_id")

    rng = np.random.default_rng(SEED)
    out: dict = {}
    scopes = {"drafted": pl_df.filter(pl.col("drafted")), "all": pl_df}
    for sname, sdf in scopes.items():
        out[sname] = {}
        for grp in GROUPS + ["ALL"]:
            gd = sdf if grp == "ALL" else sdf.filter(pl.col("combine_position") == grp)
            r: dict = {"n_players_with_tracked_forty": int(gd.height),
                       "n_players_two_attempts": int(gd.drop_nulls(["t40_1", "t40_2"]).height)}
            # 1. agreement with official, best tracked attempt
            m = gd.drop_nulls(["t10_40_best", "forty"])
            offs = m["forty"].to_numpy()
            r["agree_10to40_vs_official_forty"] = boot(m["t10_40_best"].to_numpy(), offs, pearson, rng)
            m = gd.drop_nulls(["t40_best", "forty"])
            r["agree_tracked40_vs_official_forty"] = boot(m["t40_best"].to_numpy(), m["forty"].to_numpy(), pearson, rng)
            m = gd.drop_nulls(["t10_40_best", "forty", "ten_yd_split"])
            r["agree_10to40_vs_official_forty_minus_10"] = boot(
                m["t10_40_best"].to_numpy(), (m["forty"] - m["ten_yd_split"]).to_numpy(), pearson, rng)
            m = gd.drop_nulls(["t10_best", "ten_yd_split"])
            r["agree_first10_vs_official_ten_yd_split"] = boot(m["t10_best"].to_numpy(), m["ten_yd_split"].to_numpy(), pearson, rng)
            # 2-3. test-retest
            for key, col in [("top_speed", "top_speed"), ("peak_start_accel", "peak_acc"),
                             ("peak_start_accel_centraldiff", "peak_acc_cd"), ("first10_time", "t10"),
                             ("time_10to40", "t10_40")]:
                m = gd.drop_nulls([f"{col}_1", f"{col}_2"])
                r[f"retest_{key}"] = summarise(m[f"{col}_1"].to_numpy(), m[f"{col}_2"].to_numpy(), rng)
            out[sname][grp] = r

    n_any = int(pl_df.height)
    n_drafted = int(scopes["drafted"].height)
    payload = {
        "question": "Do Combine tracking features repeat across attempts, per position group?",
        "data": "Combine only: combine_tracking (FORTY_YARD_DASH), combine_results, players. No game tracking.",
        "leads": LEADS,
        "n_players_with_tracked_forty_all": n_any,
        "n_players_with_tracked_forty_drafted": n_drafted,
        "method": {
            "start": f"last frame with s<={START_S} before first s>={RUN_S}; frame 0 if already moving",
            "distance": "fixed lines x=20 and x=50 (start line x=10), 2025 x snapped to 1/60 yd, linear interpolation at 10 Hz",
            "acceleration": "ds/dt from s: 5-point local least-squares slope (0.5 s window); peak from start to x=20 (first 10 yd); central-difference sensitivity",
            "pairing": "attempt 1 vs attempt 2 (max 2 attempts per player; attempt and event_id 1:1)",
            "official_comparison": "player's best (minimum) tracked time across attempts vs official best",
            "icc": "ICC(2,1) absolute agreement", "bootstrap": f"{N_BOOT} player resamples, seed {SEED}, percentile 95%",
            "drafted": "players.draft_overall_pick not null",
        },
        "diagnostics": diag,
        "results": out,
    }
    path = writeResults("phase-c-audit-repro", payload)

    print(f"wrote {path}")
    print(f"tracked forty players: all={n_any}, drafted={n_drafted}; unusable attempts={n_bad}")
    for grp in GROUPS:
        r = out["drafted"][grp]
        print(grp, "n=", r["n_players_with_tracked_forty"], "| 10-40 vs forty r=", r["agree_10to40_vs_official_forty"]["est"],
              "| first10 r=", r["agree_first10_vs_official_ten_yd_split"]["est"],
              "| topspeed r=", r["retest_top_speed"]["pearson"]["est"],
              "| peakacc r=", r["retest_peak_start_accel"]["pearson"]["est"])


if __name__ == "__main__":
    main()
