"""Stopwatch mis-rank check: how far does tracked forty top speed sit from what the stopwatch implies?

Combine only. HARD RULE: reads combine_tracking.csv, combine_results.csv and players.csv (through
viability_sg_check.loadCombine). No game data is read; importing viability_sg_check only defines
functions and a path constant.

Run: uv run python notebooks/sg_misrank.py

Attempts: every forty attempt with a start, NO end-of-clip drop (statuses ok + peak_at_end), top speed
= max of the 5-frame smoothed s within the clip. Player tracked top speed = mean over his attempts.

Model (per group x population, players with official forty, ten_yd_split and >= 1 attempt):
  top ~ forty + ten_yd_split (+ position FE for WR+DB). Gap = residual (yd/s).
Noise: pooled within-player SD of attempts (players with >= 2 attempts; equals SD of attempt
  differences / sqrt 2 for pairs); noise SD of a mean = sigma / sqrt(n_attempts).
Real gap: |gap| > 1.96 x noise SD of that player's mean.
Equivalent forty: slope of forty on top holding ten fixed (forty ~ top + ten (+ position FE)); gap in
  seconds = slope x gap. Equivalent forty = official forty + slope x gap.
Tiers: within position, thirds by official forty (fast first) vs thirds by tracked top speed (fast
  first), stable ranks on nfl_id order. Noise-alone share by simulation, 2,000 draws:
  (a) null "no real gap": tracked = model fitted value + N(0, noise SD of mean);
  (b) literal: tracked = observed player mean + N(0, noise SD of mean).
Bootstrap: 2,000 player resamples, everything refit per draw (model, sigma, slope).
Kill rule (fixed in advance): dead if real-gap share < 0.15 OR median |equivalent gap| among real
  gaps < 0.02 s.
"""

import sys
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import viability_combine as vc
import viability_sg_check as sg

from bowl.results import writeResults

SEED = 20261111
N_BOOT = 2000
N_SIM = 2000
MPH = 2.04545
Z = 1.96
KILL_SHARE = 0.15
KILL_MEDIAN_S = 0.02
GROUPS: dict[str, list[str]] = {"WR": ["WR"], "DB": ["DB"], "WR+DB": ["WR", "DB"]}
POPS = ["drafted", "all"]


def design(base: np.ndarray, pos: np.ndarray, levels: list[str]) -> np.ndarray:
    """Intercept, base columns, position dummies (first level dropped)."""
    cols = [np.ones(len(base)), *[base[:, j] for j in range(base.shape[1])]]
    cols += [(pos == p).astype(float) for p in levels[1:]]
    return np.column_stack(cols)


def ols(y: np.ndarray, x: np.ndarray) -> np.ndarray:
    return np.linalg.lstsq(x, y, rcond=None)[0]


def tiers(key: np.ndarray, pos: np.ndarray) -> np.ndarray:
    """Thirds (0 fastest) within position by stable rank of key ascending."""
    t = np.zeros(len(key), dtype=int)
    for p in np.unique(pos):
        m = np.where(pos == p)[0]
        order = np.argsort(key[m], kind="stable")
        rank = np.empty(len(m), dtype=int)
        rank[order] = np.arange(len(m))
        t[m] = (rank * 3) // len(m)
    return t


def stats(d: dict[str, np.ndarray], idx: np.ndarray, levels: list[str]) -> dict[str, Any]:
    """All statistics for the players at idx (rows may repeat in a bootstrap draw)."""
    top, forty, ten, pos = d["top"][idx], d["forty"][idx], d["ten"][idx], d["pos"][idx]
    n_att, ss = d["n_att"][idx], d["ss"][idx]
    x = design(np.column_stack([forty, ten]), pos, levels)
    beta = ols(top, x)
    fitted = x @ beta
    gap = top - fitted
    dof = float((n_att - 1).sum())
    sigma = float(np.sqrt(ss.sum() / dof)) if dof > 0 else np.nan
    se_mean = sigma / np.sqrt(n_att)
    real = np.abs(gap) > Z * se_mean
    xf = design(np.column_stack([top, ten]), pos, levels)
    slope = float(ols(forty, xf)[1])
    eq = slope * gap
    ae = np.abs(eq[real])
    med = float(np.median(ae)) if real.any() else np.nan
    pct = np.percentile(ae, [80, 90]) if real.any() else [np.nan, np.nan]
    tf, ts = tiers(forty, pos), tiers(-top, pos)
    return {
        "gap": gap,
        "fitted": fitted,
        "sigma": sigma,
        "se_mean": se_mean,
        "real": real,
        "slope": slope,
        "eq": eq,
        "gap_sd": float(gap.std(ddof=x.shape[1])),
        "real_share": float(real.mean()),
        "med_eq_real": med,
        "p80_eq_real": float(pct[0]),
        "p90_eq_real": float(pct[1]),
        "share_eq_ge05_all": float((real & (np.abs(eq) >= 0.05)).mean()),
        "share_eq_ge10_all": float((real & (np.abs(eq) >= 0.10)).mean()),
        "share_eq_ge05_real": float((np.abs(eq[real]) >= 0.05).mean()) if real.any() else np.nan,
        "share_eq_ge10_real": float((np.abs(eq[real]) >= 0.10).mean()) if real.any() else np.nan,
        "tier_diff": float((tf != ts).mean()),
        "tf": tf,
    }


def ci(v: np.ndarray) -> list[float]:
    v = v[np.isfinite(v)]
    return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] if len(v) else [np.nan] * 2


def cell(w: pl.DataFrame, comp: list[str], rng: np.random.Generator) -> dict[str, Any]:
    levels = sorted(comp)
    d = {
        "top": w["top"].to_numpy(),
        "forty": w["forty"].to_numpy(),
        "ten": w["ten_yd_split"].to_numpy(),
        "pos": w["combine_position"].to_numpy(),
        "n_att": w["n_att"].to_numpy().astype(float),
        "ss": w["ss"].to_numpy(),
    }
    n = w.height
    s = stats(d, np.arange(n), levels)
    keys = [
        "gap_sd",
        "sigma",
        "real_share",
        "med_eq_real",
        "p80_eq_real",
        "p90_eq_real",
        "share_eq_ge05_all",
        "share_eq_ge10_all",
        "share_eq_ge05_real",
        "share_eq_ge10_real",
        "tier_diff",
        "slope",
    ]
    boot = {k: np.empty(N_BOOT) for k in keys}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        for b in range(N_BOOT):
            sb = stats(d, rng.integers(0, n, n), levels)
            for k in keys:
                boot[k][b] = sb[k]
    # noise-alone tier share
    tf = s["tf"]
    sims = {"a_null_around_fitted": s["fitted"], "b_around_observed_mean": d["top"]}
    sim_out = {}
    for nm, centre in sims.items():
        sh = np.empty(N_SIM)
        for i in range(N_SIM):
            top_sim = centre + rng.standard_normal(n) * s["se_mean"]
            sh[i] = float((tf != tiers(-top_sim, d["pos"])).mean())
        sim_out[nm] = {"mean": float(sh.mean()), "ci95": ci(sh)}
    gap_sd, nr = s["gap_sd"], int(s["real"].sum())
    dead = bool(s["real_share"] < KILL_SHARE or not s["med_eq_real"] >= KILL_MEDIAN_S)
    two = w.filter(pl.col("n_att") >= 2).height
    return {
        "n_players": n,
        "n_players_ge2_attempts": two,
        "n_attempts": int(d["n_att"].sum()),
        "gap_sd_yd_s": gap_sd,
        "gap_sd_yd_s_ci95": ci(boot["gap_sd"]),
        "gap_sd_mph": gap_sd * MPH,
        "gap_sd_mph_ci95": [v * MPH for v in ci(boot["gap_sd"])],
        "attempt_noise_sd_yd_s": s["sigma"],
        "attempt_noise_sd_yd_s_ci95": ci(boot["sigma"]),
        "noise_sd_of_mean_median_yd_s": float(np.median(s["se_mean"])),
        "real_gap_share": s["real_share"],
        "real_gap_share_ci95": ci(boot["real_share"]),
        "n_real_gaps": nr,
        "forty_per_yd_s_slope_holding_ten": s["slope"],
        "forty_per_yd_s_slope_ci95": ci(boot["slope"]),
        "median_abs_eq_gap_s_real": s["med_eq_real"],
        "median_abs_eq_gap_s_real_ci95": ci(boot["med_eq_real"]),
        "p80_abs_eq_gap_s_real": s["p80_eq_real"],
        "p80_abs_eq_gap_s_real_ci95": ci(boot["p80_eq_real"]),
        "p90_abs_eq_gap_s_real": s["p90_eq_real"],
        "p90_abs_eq_gap_s_real_ci95": ci(boot["p90_eq_real"]),
        "share_all_real_and_eq_ge_0p05": s["share_eq_ge05_all"],
        "share_all_real_and_eq_ge_0p05_ci95": ci(boot["share_eq_ge05_all"]),
        "share_all_real_and_eq_ge_0p10": s["share_eq_ge10_all"],
        "share_all_real_and_eq_ge_0p10_ci95": ci(boot["share_eq_ge10_all"]),
        "share_of_real_eq_ge_0p05": s["share_eq_ge05_real"],
        "share_of_real_eq_ge_0p10": s["share_eq_ge10_real"],
        "tier_disagreement_share": s["tier_diff"],
        "tier_disagreement_share_ci95": ci(boot["tier_diff"]),
        "tier_disagreement_noise_alone": sim_out,
        "kill_rule_dead": dead,
        "extremes": extremes(w, s),
    }


def extremes(w: pl.DataFrame, s: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """10 largest positive and 10 largest negative real gaps (tracked faster / slower than implied)."""
    rows = []
    for i, r in enumerate(w.iter_rows(named=True)):
        if not s["real"][i]:
            continue
        rows.append(
            {
                "nfl_id": r["nfl_id"],
                "position": r["combine_position"],
                "draft_year": r["draft_year"],
                "official_forty": r["forty"],
                "n_attempts": r["n_att"],
                "tracked_top_mph": r["top"] * MPH,
                "gap_yd_s": float(s["gap"][i]),
                "eq_gap_s": float(s["eq"][i]),
                "equivalent_forty": r["forty"] + float(s["eq"][i]),
            }
        )
    rows.sort(key=lambda r: (-r["gap_yd_s"], r["nfl_id"]))
    pos = [r for r in rows if r["gap_yd_s"] > 0][:10]
    neg = sorted(
        (r for r in rows if r["gap_yd_s"] < 0), key=lambda r: (r["gap_yd_s"], r["nfl_id"])
    )[:10]
    return {"largest_positive": pos, "largest_negative": neg}


def main() -> None:
    meta, _pairs, _cnt, af = sg.loadCombine()
    a = af.filter(pl.col("status").is_in(["ok", "peak_at_end"]))
    pl_agg = (
        a.group_by("nfl_id")
        .agg(
            pl.col("top").mean().alias("top"),
            pl.len().alias("n_att"),
            ((pl.col("top") - pl.col("top").mean()) ** 2).sum().alias("ss"),
        )
        .sort("nfl_id")
    )
    out: dict[str, Any] = {}
    lines = []
    idx = 0
    for pop in POPS:
        mp = meta if pop == "all" else meta.filter(pl.col("drafted"))
        for g, comp in GROUPS.items():
            idx += 1
            w = (
                mp.filter(pl.col("combine_position").is_in(comp))
                .join(pl_agg, on="nfl_id")
                .drop_nulls(["forty", "ten_yd_split"])
                .sort("nfl_id")
            )
            res = cell(w, comp, np.random.default_rng([SEED, idx]))
            out[f"{g}|{pop}"] = res
            lines.append(
                f"{g:5s} {pop:7s} n={res['n_players']:3d} gapSD={res['gap_sd_mph']:.2f}mph "
                f"sig={res['attempt_noise_sd_yd_s']:.3f} real={res['real_gap_share']:.2f}"
                f"{res['real_gap_share_ci95'][0]:.2f}-{res['real_gap_share_ci95'][1]:.2f} "
                f"medEq={res['median_abs_eq_gap_s_real']:.3f}s tier={res['tier_disagreement_share']:.2f}"
                f"/noise {res['tier_disagreement_noise_alone']['a_null_around_fitted']['mean']:.2f} "
                f"dead={res['kill_rule_dead']}"
            )
    head = out["WR+DB|all"]
    payload = {
        "question": "How much does the stopwatch mis-rank top-end speed (combine only)?",
        "hard_rule": "combine_tracking, combine_results, players only; no game data",
        "seed": SEED,
        "n_boot": N_BOOT,
        "n_sim": N_SIM,
        "method": __doc__,
        "kill_rule": {
            "dead_if": "real_gap_share < 0.15 OR median |equivalent gap| among real gaps < 0.02 s",
            "real_share_min": KILL_SHARE,
            "median_eq_gap_min_s": KILL_MEDIAN_S,
        },
        "verdict_headline_WR+DB_all": "dead" if head["kill_rule_dead"] else "alive",
        "verdict_by_cell": {
            k: ("dead" if v["kill_rule_dead"] else "alive") for k, v in out.items()
        },
        "cells": out,
    }
    path = writeResults("sg-misrank", vc.cleanValue(payload))
    print(f"wrote {path.name}")
    print("\n".join(lines))
    print("headline WR+DB all:", payload["verdict_headline_WR+DB_all"])


if __name__ == "__main__":
    main()
