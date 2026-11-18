"""OL open-field drills: outcome-blind measurement check (Combine side only).

Question: is "OL open-field speed" (top speed in the pull and screen drills) a measurable Combine
trait beyond the stopwatch? No game metric or performance value is joined to any Combine feature;
the only game-side output is a count of drafted OL with REG game-tracking rows.

Run: uv run python notebooks/ol_open_field.py

Features fixed before looking:
- Clip = one (nfl_id, drill, event_id, attempt). Top speed = max of the centred 5-frame moving mean
  of s over the whole clip (s is yards/s; mph = 3600/1760 x yd/s). Path length = sum of
  sqrt(dx^2 + dy^2) between consecutive frames (yards). Duration = (n frames - 1) x 0.1 s.
  "Peak at end" = the top-speed frame is within the last 2 frames (n - 1 - argmax <= 2).
- Player-drill value = mean top speed over all of the player's clips in that drill (forty: mean over
  attempts, no end-of-clip drop).
- Pull drills: OL_PULL_DRILL_FOLD_BLOCK_RIGHT, OL_PULL_DRILL_DEEP_SHORT_PULL_LEFT,
  OL_PULL_DRILL_LONG_PULL_RIGHT. Screen: SCREEN_DRILL. Population: combine_position OL; drafted and all.
- Composite pull speed = mean of available pull-drill top speeds, players with >= 2 pull drills.
  Standardised alpha = k r / (1 + (k - 1) r) with r = mean pairwise inter-drill Pearson r.
- Residualisation is OLS refit inside every bootstrap draw. Residual reliability: players with all
  three pull drills, split into halves (fold | long+deep, long | fold+deep, deep | fold+long), each
  half residualised separately, Pearson r of residuals stepped up by Spearman-Brown. Gate 0.6.
- Bootstrap: 2,000 draws over players, percentile 95% intervals, seed 20261111.
"""

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import viability_combine as vc

from bowl.paths import rawDataDir, resultsDir
from bowl.results import writeResults

SEED = 20261111
N_BOOT = 2000
DT = vc.DT
END_FRAMES = 2
MPH = 3600.0 / 1760.0
GATE = 0.6
MIN_MISS = 3
FORTY = vc.FORTY
PULL = [
    "OL_PULL_DRILL_FOLD_BLOCK_RIGHT",
    "OL_PULL_DRILL_DEEP_SHORT_PULL_LEFT",
    "OL_PULL_DRILL_LONG_PULL_RIGHT",
]
SCREEN = "SCREEN_DRILL"
DRILLS = [*PULL, SCREEN]
SPLITS = {
    "fold|long+deep": ([PULL[0]], [PULL[1], PULL[2]]),
    "deep|fold+long": ([PULL[1]], [PULL[0], PULL[2]]),
    "long|fold+deep": ([PULL[2]], [PULL[0], PULL[1]]),
}
FORTY_COV = ["forty", "ten_yd_split", "combine_weight"]
FULL_COV = ["forty", "ten_yd_split", "short_shuttle", "three_cone", "combine_weight"]
FULL_COV = [*FULL_COV, "ngs_athleticism_score"]


def r6(o: Any) -> Any:
    return vc.cleanValue(o)


def loadClips() -> pl.DataFrame:
    """One row per clip with top speed (mph), path length, duration, peak-at-end flag."""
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
        .filter(pl.col("drill_name").is_in([*DRILLS, FORTY]))
        .sort(["nfl_id", "drill_name", "event_id", "attempt", "time"])
    )
    rows = []
    for (pid, drill, ev, att), g in trk.group_by(
        ["nfl_id", "drill_name", "event_id", "attempt"], maintain_order=True
    ):
        s = g["s"].to_numpy().astype(float)
        x, y = g["x"].to_numpy().astype(float), g["y"].to_numpy().astype(float)
        if len(s) < 5 or np.isnan(s).any():
            continue
        sm = vc.movingMean5(s)
        k = int(np.argmax(sm))
        rows.append(
            {
                "nfl_id": pid,
                "drill_name": drill,
                "event_id": ev,
                "attempt": att,
                "top_mph": float(sm[k]) * MPH,
                "path_yd": float(np.hypot(np.diff(x), np.diff(y)).sum()),
                "dur_s": float((len(s) - 1) * DT),
                "peak_at_end": bool(len(s) - 1 - k <= END_FRAMES),
            }
        )
    return pl.DataFrame(rows).sort(["nfl_id", "drill_name", "event_id", "attempt"])


def loadPlayers() -> pl.DataFrame:
    d = rawDataDir()
    res = pl.read_csv(d / "combine_results.csv", null_values=["NA"]).filter(
        pl.col("combine_position") == "OL"
    )
    ply = pl.read_csv(
        d / "players.csv", null_values=["NA"], columns=["nfl_id", "draft_overall_pick"]
    )
    return (
        res.join(ply, on="nfl_id", how="left")
        .with_columns(pl.col("draft_overall_pick").is_not_null().alias("drafted"))
        .sort("nfl_id")
    )


def playerTable(clips: pl.DataFrame, players: pl.DataFrame) -> pl.DataFrame:
    """Wide table: one row per OL, mean top speed per drill (NaN when no clip), plus covariates."""
    w = (
        clips.group_by("nfl_id", "drill_name")
        .agg(pl.col("top_mph").mean())
        .pivot(on="drill_name", index="nfl_id", values="top_mph")
    )
    for c in [*DRILLS, FORTY]:
        if c not in w.columns:
            w = w.with_columns(pl.lit(None, dtype=pl.Float64).alias(c))
    t = players.join(w.select("nfl_id", *DRILLS, FORTY), on="nfl_id", how="left").sort("nfl_id")
    return t


def arr(t: pl.DataFrame, c: str) -> np.ndarray:
    return t[c].cast(pl.Float64).fill_null(float("nan")).to_numpy()


def ci(draws: np.ndarray) -> list[float | None]:
    d = draws[np.isfinite(draws)]
    if len(d) < 200:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def pearson(a: np.ndarray, b: np.ndarray) -> float:
    ok = np.isfinite(a) & np.isfinite(b)
    if ok.sum() < 3 or a[ok].std() == 0 or b[ok].std() == 0:
        return float("nan")
    return float(np.corrcoef(a[ok], b[ok])[0, 1])


def sb(r: float) -> float:
    return 2 * r / (1 + r) if np.isfinite(r) and r > -1 else float("nan")


def alphaStd(r: float, k: float) -> float:
    return k * r / (1 + (k - 1) * r) if np.isfinite(r) else float("nan")


def resid(y: np.ndarray, x: np.ndarray) -> np.ndarray:
    xx = np.column_stack([np.ones(len(y)), x])
    beta = np.linalg.lstsq(xx, y, rcond=None)[0]
    return y - xx @ beta


def descr(clips: pl.DataFrame, wide: pl.DataFrame, ids: set[int], drill: str) -> dict[str, Any]:
    c = clips.filter((pl.col("drill_name") == drill) & pl.col("nfl_id").is_in(sorted(ids)))
    if c.height == 0:
        return {"n_players": 0, "n_clips": 0}
    top = arr(wide.filter(pl.col("nfl_id").is_in(sorted(ids))), drill)
    top = top[np.isfinite(top)]

    def q(col: str) -> list[float]:
        v = c[col].to_numpy()
        return [float(np.percentile(v, p)) for p in (25, 50, 75)]

    return {
        "n_players": int(c["nfl_id"].n_unique()),
        "n_clips": c.height,
        "duration_s_q25_med_q75": q("dur_s"),
        "path_yd_q25_med_q75": q("path_yd"),
        "median_player_top_speed_mph": float(np.median(top)),
        "clip_top_speed_mph_q25_med_q75": q("top_mph"),
        "share_clips_peak_in_last_2_frames": float(c["peak_at_end"].mean()),
    }


def corrMatrix(w: np.ndarray, names: list[str], rng: np.random.Generator) -> dict[str, Any]:
    n = len(w)
    out: dict[str, Any] = {}
    idx = rng.integers(0, n, (N_BOOT, n))
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            ok = np.isfinite(w[:, i]) & np.isfinite(w[:, j])
            key = f"{names[i]} x {names[j]}"
            if ok.sum() < 10:
                out[key] = {"r": None, "n": int(ok.sum()), "ci95": [None, None]}
                continue
            dr = np.array([pearson(w[b, i], w[b, j]) for b in idx])
            out[key] = {"r": pearson(w[:, i], w[:, j]), "n": int(ok.sum()), "ci95": ci(dr)}
    return out


def meanPairR(w: np.ndarray) -> float:
    rs = [pearson(w[:, i], w[:, j]) for i in range(w.shape[1]) for j in range(i + 1, w.shape[1])]
    rs = [r for r in rs if np.isfinite(r)]
    return float(np.mean(rs)) if rs else float("nan")


def composite(w: np.ndarray) -> np.ndarray:
    with np.errstate(all="ignore"):
        return np.nanmean(w, axis=1)


def reliability(pull: np.ndarray, rng: np.random.Generator) -> dict[str, Any]:
    have = np.isfinite(pull).sum(axis=1)
    keep = have >= 2
    w = pull[keep]
    n = len(w)
    out: dict[str, Any] = {"n_ge2_pull_drills": int(n), "n_all3": int((have == 3).sum())}
    if n < 20:
        return out
    kbar = float(np.isfinite(w).sum(axis=1).mean())
    idx = rng.integers(0, n, (N_BOOT, n))
    rbar = meanPairR(w)
    rb = np.array([meanPairR(w[b]) for b in idx])
    kb = np.array([np.isfinite(w[b]).sum(axis=1).mean() for b in idx])
    out.update(
        {
            "mean_k": kbar,
            "mean_interdrill_r": rbar,
            "mean_interdrill_r_ci95": ci(rb),
            "alpha_std_at_mean_k": alphaStd(rbar, kbar),
            "alpha_std_at_mean_k_ci95": ci(np.array([alphaStd(r, k) for r, k in zip(rb, kb)])),
            "alpha_std_k3": alphaStd(rbar, 3.0),
            "alpha_std_k3_ci95": ci(np.array([alphaStd(r, 3.0) for r in rb])),
            "alpha_std_k2": alphaStd(rbar, 2.0),
        }
    )
    return out


def buildDesign(
    t: pl.DataFrame, cov: list[str], rows: np.ndarray, mode: str
) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Design columns for the given rows. mode 'cc' keeps only rows observed on all covariates;
    'mi' mean-fills a covariate with >= 3 missing and adds an indicator (rows missing a covariate
    with < 3 missing are dropped). Returns (design, kept row positions into rows, names)."""
    cols = {c: arr(t, c)[rows] for c in cov}
    keep = np.ones(len(rows), dtype=bool)
    names: list[str] = []
    mats: list[np.ndarray] = []
    for c, v in cols.items():
        miss = np.isnan(v)
        if mode == "cc" or miss.sum() < MIN_MISS:
            keep &= ~miss
    for c, v in cols.items():
        miss = np.isnan(v)
        if mode == "mi" and MIN_MISS <= miss.sum() <= len(v) - MIN_MISS:
            fill = v[~miss].mean()
            mats.append(np.where(miss, fill, v))
            mats.append(miss.astype(float))
            names += [c, f"{c}_missing"]
        elif mode == "mi" and miss.sum() > len(v) - MIN_MISS:
            continue
        else:
            mats.append(v)
            names.append(c)
    x = np.column_stack(mats)
    return x[keep], np.where(keep)[0], names


def halfStat(ha: np.ndarray, hb: np.ndarray, x: np.ndarray, ii: np.ndarray, on: bool) -> float:
    if not on:
        return sb(pearson(ha[ii], hb[ii]))
    return sb(pearson(resid(ha[ii], x[ii]), resid(hb[ii], x[ii])))


def residReliability(
    t: pl.DataFrame,
    cov: list[str],
    mode: str,
    rows: np.ndarray,
    pull: np.ndarray,
    rng: np.random.Generator,
) -> dict[str, Any]:
    """Split-half reliability of pull speed, raw and residualised, for players with all 3 drills."""
    r3 = rows[np.isfinite(pull[rows]).all(axis=1)]
    x, kept, names = buildDesign(t, cov, r3, mode)
    sel = r3[kept]
    out: dict[str, Any] = {"n": len(sel), "covariates": names}
    if len(sel) < 20:
        return out
    # drop constant design columns once
    x = x[:, x.std(axis=0) > 0]
    n = len(sel)
    idx = rng.integers(0, n, (N_BOOT, n))
    di = {d: i for i, d in enumerate(PULL)}
    for name, (a, b) in SPLITS.items():
        ha = pull[sel][:, [di[d] for d in a]].mean(axis=1)
        hb = pull[sel][:, [di[d] for d in b]].mean(axis=1)

        full_idx = np.arange(n)
        raw = halfStat(ha, hb, x, full_idx, False)
        res = halfStat(ha, hb, x, full_idx, True)
        out[name] = {
            "raw_split_half_sb": raw,
            "raw_ci95": ci(np.array([halfStat(ha, hb, x, b_, False) for b_ in idx])),
            "residual_split_half_sb": res,
            "residual_ci95": ci(np.array([halfStat(ha, hb, x, b_, True) for b_ in idx])),
        }
    res_vals = [out[k]["residual_split_half_sb"] for k in SPLITS]
    out["mean_residual_sb_over_splits"] = float(np.nanmean(res_vals))
    out["gate"] = GATE
    return out


def linkForty(t: pl.DataFrame, pull: np.ndarray, rng: np.random.Generator) -> dict[str, Any]:
    comp = composite(pull)
    f = arr(t, FORTY)
    cov = np.column_stack([arr(t, c) for c in FORTY_COV])
    ok = (np.isfinite(pull).sum(axis=1) >= 2) & np.isfinite(f) & np.isfinite(cov).all(axis=1)
    rows = np.where(ok)[0]
    n = len(rows)
    out: dict[str, Any] = {"n": int(n)}
    if n < 20:
        return out
    c, y, x = comp[rows], f[rows], cov[rows]

    def raw(ii: np.ndarray) -> float:
        return pearson(c[ii], y[ii])

    def vsResid(ii: np.ndarray) -> float:
        return pearson(c[ii], resid(y[ii], x[ii]))

    def partial(ii: np.ndarray) -> float:
        return pearson(resid(c[ii], x[ii]), resid(y[ii], x[ii]))

    idx = rng.integers(0, n, (N_BOOT, n))
    full = np.arange(n)
    for key, fn in {
        "pull_vs_forty_top_raw": raw,
        "pull_vs_forty_top_resid_on_official_forty_ten_weight": vsResid,
        "partial_both_resid_on_forty_ten_weight": partial,
    }.items():
        out[key] = {"r": fn(full), "ci95": ci(np.array([fn(b) for b in idx]))}
    return out


def gameCounts(ids: list[int]) -> dict[str, Any]:
    """Counts only: drafted OL with REG game-tracking rows and plays per player."""
    d = rawDataDir()
    reg = (
        pl.read_csv(d / "games.csv", null_values=["NA"], columns=["game_id", "season_type"])
        .filter(pl.col("season_type") == "REG")["game_id"]
        .to_list()
    )
    parts = []
    for season in (2023, 2024, 2025):
        parts.append(
            pl.scan_csv(d / f"game_tracking_{season}.csv", null_values=["NA"])
            .select("game_id", "play_id", "nfl_id")
            .filter(pl.col("game_id").is_in(reg) & pl.col("nfl_id").is_in(ids))
            .unique()
            .collect()
        )
    plays = pl.concat(parts).unique().group_by("nfl_id").len().sort("nfl_id")
    v = plays["len"].to_numpy()
    return {
        "n_drafted_ol": len(ids),
        "n_with_reg_tracking_rows": int(plays.height),
        "median_plays_per_player": float(np.median(v)) if len(v) else None,
        "q25_q75_plays": [float(np.percentile(v, 25)), float(np.percentile(v, 75))]
        if len(v)
        else None,
        "n_players_ge_100_plays": int((v >= 100).sum()),
        "note": "play = distinct (game_id, play_id) with any tracking row for the player; REG only; counts only",
    }


def runPop(clips: pl.DataFrame, t: pl.DataFrame, label: str, seed_off: int) -> dict[str, Any]:
    ids = set(t["nfl_id"].to_list())
    wide = t
    rng = np.random.default_rng([SEED, seed_off])
    out: dict[str, Any] = {"n_ol": t.height}
    out["step1_per_drill"] = {d: descr(clips, wide, ids, d) for d in [*DRILLS, FORTY]}
    four = np.column_stack([arr(t, d) for d in DRILLS])
    have4 = np.isfinite(four).any(axis=1)
    out["step2_corr_matrix_top_speed"] = corrMatrix(four[have4], DRILLS, rng)
    pull = np.column_stack([arr(t, d) for d in PULL])
    out["step2_composite_reliability"] = reliability(pull, rng)
    out["step3_link_to_forty"] = linkForty(t, pull, rng)
    rows_all = np.arange(t.height)
    out["step4_beyond_stopwatch"] = {
        "complete_case": residReliability(t, FULL_COV, "cc", rows_all, pull, rng),
        "missing_indicator": residReliability(t, FULL_COV, "mi", rows_all, pull, rng),
        "stopwatch_only_forty_ten_weight": residReliability(
            t, FORTY_COV, "cc", rows_all, pull, rng
        ),
    }
    return out


def main() -> None:
    clips = loadClips()
    players = loadPlayers()
    t = playerTable(clips, players)
    drafted = t.filter(pl.col("drafted"))
    res: dict[str, Any] = {
        "meta": {
            "seed": SEED,
            "n_boot": N_BOOT,
            "units": "top speed in mph (yd/s x 3600/1760)",
            "outcome_blind": True,
            "gate_residual_reliability": GATE,
            "speed_feature": "max centred 5-frame moving mean of s over whole clip; player value = mean over clips",
        },
        "drafted": runPop(clips, drafted, "drafted", 1),
        "all": runPop(clips, t, "all", 2),
        "step5_game_side_counts": gameCounts(drafted["nfl_id"].to_list()),
    }
    path = writeResults("ol-open-field", r6(res))
    d = res["drafted"]
    rel = d["step2_composite_reliability"]
    lk = d["step3_link_to_forty"]
    bs = d["step4_beyond_stopwatch"]["missing_indicator"]
    print(f"wrote {path.name}; OL {res['all']['n_ol']} (drafted {d['n_ol']})")
    for k, v in d["step1_per_drill"].items():
        print(
            f"{k[:28]:28s} n={v['n_players']} med mph={v.get('median_player_top_speed_mph', 0):.2f} "
            f"end={v.get('share_clips_peak_in_last_2_frames', 0):.2f}"
        )
    print("alpha k-mean", rel.get("alpha_std_at_mean_k"), "n", rel.get("n_ge2_pull_drills"))
    print("pull~forty raw", lk.get("pull_vs_forty_top_raw"))
    print("resid reliab (mi)", bs.get("mean_residual_sb_over_splits"), "n", bs.get("n"))
    print("game", res["step5_game_side_counts"]["n_with_reg_tracking_rows"])


if __name__ == "__main__":
    main()
