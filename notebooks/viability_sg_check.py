"""Stopwatch Gap settling check: can a Combine forty top-speed residual link to a game speed ceiling?

Outcome-blind. HARD RULE: no game metric is ever joined to a Combine feature. The game side and the
Combine side are computed separately; only sets of player ids are intersected, and only their counts
are kept.

Run: uv run python notebooks/viability_sg_check.py

Game side (reuses the play-level tracking table of viability_game.py, so the per-play max speed is
that file's definition, which is the max of raw s from ball_snap on):
- Season ceiling = 95th percentile of per-play max speed within player x season x odd/even week half
  (at least MIN_SEASON_HALF plays). Second metric: mean peak_accel_1p5s, same layout.
- z-scored within season x combine_position (odd and even half rows pooled, so both halves share a
  scale), then averaged over seasons within the half. Pooled WR+DB is therefore within-position.
- A player qualifies with >= 100 plays and >= 50 in each half (the viability_game.py rule).
- Reliability = odd/even split-half Pearson, Spearman-Brown, 2,000 player bootstrap (reliability()).

Combine side:
- Forty attempts: smoothed speed (centred 5-frame mean) from the start frame (viability_combine rule).
  Attempts with no start are dropped; attempts whose max-speed frame is within 2 frames of the last
  frame (n - 1 - argmax <= 2) are dropped and counted. First two surviving attempts by time order.
- Each attempt's top speed is residualised (pooled OLS over both attempts, refit per bootstrap draw)
  on forty, ten_yd_split, ngs_athleticism_score, draft pick (undrafted = 260) plus an undrafted flag
  (only when the population has undrafted players), combine_position FE and draft_year FE.
  Constant columns are dropped, so k is the number of columns actually fitted.
- Residual ICC(2,1), 2,000 player bootstrap.

Cross: n_overlap = size of the id intersection. True r needed = MDE(n_overlap, k) / sqrt(combine_rel
x game_rel), alpha 0.005 two-sided, 80% power (viability_map.py formula). Viable if <= 0.5.
"""

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import viability_combine as vc
import viability_game as vg
import viability_map as vm

from bowl.paths import rawDataDir, resultsDir
from bowl.results import writeResults

SEED = 20261111
N_BOOT = 2000
END_FRAMES = 2
UNDRAFTED_PICK = 260
FORTY_LINE_X = 50.0
MIN_SEASON_HALF = 10
VIABLE_R = 0.5
MIN_N = 20
GROUPS: dict[str, list[str]] = {"WR": ["WR"], "DB": ["DB"], "WR+DB": ["WR", "DB"]}
POPS = ["drafted", "all"]
COV = ["forty", "ten_yd_split", "ngs_athleticism_score", "pick"]


def fortyAttempt(s: np.ndarray) -> dict[str, Any]:
    """Top speed of one forty attempt and the flags used to drop it."""
    n = len(s)
    run = np.where(s >= vc.RUN_S)[0]
    if n < 5 or len(run) == 0:
        return {"status": "no_start", "top": np.nan}
    pre = np.where(s[: run[0]] <= vc.START_S)[0]
    i0 = int(pre[-1]) if len(pre) else 0
    sm = vc.movingMean5(s)[i0:]
    k = int(np.argmax(sm))
    if len(sm) - 1 - k <= END_FRAMES:
        return {"status": "peak_at_end", "top": float(sm[k])}
    return {"status": "ok", "top": float(sm[k])}


def loadCombine() -> tuple[pl.DataFrame, pl.DataFrame, dict[str, Any], pl.DataFrame]:
    """Player meta (covariates) and the first two surviving forty attempts, plus drop counts."""
    d = rawDataDir()
    merge = json.loads((resultsDir() / "phase-b-counts.json").read_text())["drill_merge_map"]
    res = pl.read_csv(d / "combine_results.csv", null_values=["NA"]).select(
        "nfl_id", "draft_year", "combine_position", "forty", "ten_yd_split", "ngs_athleticism_score"
    )
    ply = pl.read_csv(d / "players.csv", null_values=["NA"]).select("nfl_id", "draft_overall_pick")
    meta = (
        res.join(ply, on="nfl_id", how="left")
        .with_columns(
            pl.col("draft_overall_pick").is_not_null().alias("drafted"),
            pl.col("draft_overall_pick").fill_null(UNDRAFTED_PICK).cast(pl.Float64).alias("pick"),
        )
        .drop_nulls("combine_position")
        .sort("nfl_id")
    )
    trk = (
        pl.read_csv(
            d / "combine_tracking.csv",
            null_values=["NA"],
            columns=[
                "nfl_id",
                "entity_type",
                "drill_name",
                "attempt",
                "event_id",
                "time",
                "s",
                "x",
            ],
        )
        .filter(pl.col("entity_type") == "PLAYER")
        .with_columns(pl.col("drill_name").replace(merge))
        .filter(pl.col("drill_name") == vc.FORTY)
        .sort(["nfl_id", "event_id", "attempt", "time"])
    )
    rows = []
    for (pid, ev, att), g in trk.group_by(["nfl_id", "event_id", "attempt"], maintain_order=True):
        f = fortyAttempt(g.sort("time")["s"].to_numpy())
        g = g.sort("time")
        rows.append(
            {
                "nfl_id": pid,
                "event_id": ev,
                "attempt": att,
                "t0": g["time"].min(),
                "x_end": float(g["x"][-1]),
                **f,
            }
        )
    af = pl.DataFrame(rows, infer_schema_length=None).sort(
        ["nfl_id", "t0", "attempt", "event_id"], maintain_order=True
    )
    counts = {
        "attempts_total": af.height,
        "dropped_no_start": int((af["status"] == "no_start").sum()),
        "dropped_peak_within_2_frames_of_end": int((af["status"] == "peak_at_end").sum()),
    }
    ok = af.filter(pl.col("status") == "ok").with_columns(
        pl.col("t0").rank("ordinal").over("nfl_id").alias("ord")
    )
    counts["attempts_kept"] = ok.height
    counts["players_with_any_attempt"] = af["nfl_id"].n_unique()
    counts["players_with_ge2_kept"] = int(
        ok.group_by("nfl_id").len().filter(pl.col("len") >= 2).height
    )
    # players who would have had >= 2 attempts but lose one to the end-of-clip drop
    lost = (
        af.filter(pl.col("status") != "no_start")
        .group_by("nfl_id")
        .len()
        .filter(pl.col("len") >= 2)["nfl_id"]
        .n_unique()
        - counts["players_with_ge2_kept"]
    )
    counts["players_lost_to_drops_vs_no_end_rule_approx"] = int(lost)
    first2 = ok.filter(pl.col("ord") <= 2)
    w1 = first2.filter(pl.col("ord") == 1).select("nfl_id", pl.col("top").alias("v1"))
    w2 = first2.filter(pl.col("ord") == 2).select("nfl_id", pl.col("top").alias("v2"))
    return meta, w1.join(w2, on="nfl_id").sort("nfl_id"), counts, af


def endOfClipSplit(af: pl.DataFrame) -> dict[str, Any]:
    """Dropped attempts: clip ends before the 40-yard line (x < 50) vs reaches it."""
    dr = af.filter(pl.col("status") == "peak_at_end")
    return {
        "n_dropped": dr.height,
        "n_clip_ends_before_x50": int((dr["x_end"] < FORTY_LINE_X).sum()),
        "n_clip_reaches_x50": int((dr["x_end"] >= FORTY_LINE_X).sum()),
        "x_end_min_max_dropped": [float(dr["x_end"].min()), float(dr["x_end"].max())],
        "x_end_min_max_all_attempts": [float(af["x_end"].min()), float(af["x_end"].max())],
        "note": "forty clips start near x=10.7 (min 9.1) so x=50 is the 40-yard line",
    }


def pairsOf(af: pl.DataFrame, statuses: list[str]) -> pl.DataFrame:
    """First two attempts (by time) among the given statuses, one row per player with both."""
    a = af.filter(pl.col("status").is_in(statuses)).with_columns(
        pl.col("t0").rank("ordinal").over("nfl_id").alias("ord")
    )
    w1 = a.filter(pl.col("ord") == 1).select("nfl_id", pl.col("top").alias("v1"))
    w2 = a.filter(pl.col("ord") == 2).select("nfl_id", pl.col("top").alias("v2"))
    return w1.join(w2, on="nfl_id").sort("nfl_id")


def designMatrix(w: pl.DataFrame, pop: str) -> tuple[np.ndarray, list[str]]:
    """Covariate matrix with FE dummies; constant columns dropped. Returns (x, names)."""
    cols = {c: w[c].to_numpy().astype(float) for c in COV}
    if pop == "all":
        cols["undrafted"] = (~w["drafted"]).to_numpy().astype(float)
    for p in sorted(w["combine_position"].unique())[1:]:
        cols[f"pos_{p}"] = (w["combine_position"] == p).to_numpy().astype(float)
    for yr in sorted(w["draft_year"].unique())[1:]:
        cols[f"year_{yr}"] = (w["draft_year"] == yr).to_numpy().astype(float)
    keep = {k: v for k, v in cols.items() if v.std() > 0}
    return np.column_stack(list(keep.values())), list(keep)


def combineSide(meta: pl.DataFrame, pairs: pl.DataFrame) -> dict[tuple[str, str], dict[str, Any]]:
    """Residual ICC and qualifying ids per group x population."""
    out: dict[tuple[str, str], dict[str, Any]] = {}
    idx = 0
    for pop in POPS:
        mp = meta if pop == "all" else meta.filter(pl.col("drafted"))
        for g, comp in GROUPS.items():
            idx += 1
            gm = mp.filter(pl.col("combine_position").is_in(comp))
            w = gm.join(pairs, on="nfl_id").sort("nfl_id")
            wc = w.drop_nulls(["forty", "ten_yd_split", "ngs_athleticism_score"])
            cell: dict[str, Any] = {
                "n_group_players": gm.height,
                "n_two_attempts": w.height,
                "n_complete_covariates": wc.height,
                "ids": wc["nfl_id"].to_list(),
                "ids_ge2_raw": w["nfl_id"].to_list(),
                "years": wc["draft_year"].to_list(),
            }
            if wc.height >= MIN_N:
                x, names = designMatrix(wc, pop)
                y = wc.select("v1", "v2").to_numpy().astype(float)
                rng = np.random.default_rng([SEED, idx])
                est, ci = vc.resIcc(y, x, rng)
                cell.update(resid_icc=est, resid_icc_ci95=ci, k=x.shape[1], covariates=names)
            out[(g, pop)] = cell
    return out


def zHalves(d: pl.DataFrame, col: str) -> pl.DataFrame:
    """z-score season-half values within season x position, average over seasons per half."""
    z = d.with_columns(
        (
            (pl.col(col) - pl.col(col).mean().over(["season", "combine_position"]))
            / pl.col(col).std().over(["season", "combine_position"])
        ).alias("z")
    )
    return (
        z.group_by("nfl_id", "odd")
        .agg(pl.col("z").mean())
        .pivot(on="odd", index="nfl_id", values="z")
        .rename({"true": "m_odd", "false": "m_even"})
        .sort("nfl_id")
    )


def gameSide() -> dict[str, Any]:
    """Standardised odd/even tables for the season ceiling and peak acceleration."""
    pop = vg.loadPopulation()
    games = vg.loadGames()
    pp = vg.loadPlayerPlay(games)
    p, _ = vg.playTracking(pp)
    p = p.join(games.select("game_id", "season"), on="game_id").join(
        pop.select("nfl_id", "combine_position"), on="nfl_id"
    )
    counts = p.group_by("nfl_id").agg(
        pl.len().alias("n"),
        pl.col("odd").sum().alias("n_odd"),
        (~pl.col("odd")).sum().alias("n_even"),
    )
    qual = counts.filter((pl.col("n") >= 100) & (pl.col("n_odd") >= 50) & (pl.col("n_even") >= 50))
    tabs = {}
    for name, agg in {
        "season_ceiling_p95_speed": pl.col("vmax").quantile(vg.CEILING_Q, interpolation="linear"),
        "peak_accel_1p5s": pl.col("acc15").mean(),
    }.items():
        base = p.filter(pl.col("acc15").is_not_null()) if name == "peak_accel_1p5s" else p
        sh = (
            base.group_by("nfl_id", "season", "odd", "combine_position")
            .agg(agg.alias("val"), pl.len().alias("m"))
            .filter(pl.col("m") >= MIN_SEASON_HALF)
        )
        t = zHalves(sh, "val").join(qual.select("nfl_id"), on="nfl_id").drop_nulls()
        tabs[name] = t
    return {"pop": pop, "tabs": tabs, "n_plays": p.height}


def main() -> None:
    meta, pairs, ccounts, af = loadCombine()
    comb = combineSide(meta, pairs)
    comb_nodrop = combineSide(meta, pairsOf(af, ["ok", "peak_at_end"]))
    ids_any = set(af["nfl_id"])
    ids_ge1_kept = set(af.filter(pl.col("status") == "ok")["nfl_id"])
    covc = ["forty", "ten_yd_split", "ngs_athleticism_score"]
    meta_cc = set(meta.drop_nulls(covc)["nfl_id"])
    overlap_variants = []
    gs = gameSide()
    pop = gs["pop"]
    year = meta.select("nfl_id", "draft_year")
    cells, ready = [], []
    for popn in POPS:
        for g, comp in GROUPS.items():
            gp = pop.filter(pl.col("combine_position").is_in(comp))
            if popn == "drafted":
                gp = gp.filter(pl.col("drafted"))
            gids = set(gp["nfl_id"])
            for metric, tab in gs["tabs"].items():
                t = tab.filter(pl.col("nfl_id").is_in(sorted(gids)))
                rel = vg.reliability(t["m_odd"].to_numpy(), t["m_even"].to_numpy())
                if metric == "peak_accel_1p5s":
                    if g == "WR+DB":
                        ready.append(
                            {
                                "population": popn,
                                "n_game": t.height,
                                "sb": rel["sb"],
                                "sb_ci95": rel["sb_ci95"],
                            }
                        )
                    continue
                c = comb[(g, popn)]
                both = sorted(set(c["ids"]) & set(t["nfl_id"]))
                by_year = (
                    year.filter(pl.col("nfl_id").is_in(both))
                    .group_by("draft_year")
                    .len()
                    .sort("draft_year")
                )
                n = len(both)
                crel, grel, k = c.get("resid_icc"), rel["sb"], c.get("k")
                mde = vm.mdePartialR(n, k) if k is not None else None
                ok = mde is not None and crel is not None and crel > 0 and grel > 0
                need = mde / float(np.sqrt(crel * grel)) if ok else None
                if metric == "season_ceiling_p95_speed":
                    gq = set(t["nfl_id"])
                    gm_ids = set(
                        meta.filter(pl.col("combine_position").is_in(comp)).filter(
                            pl.col("drafted") if popn == "drafted" else pl.lit(True)
                        )["nfl_id"]
                    )
                    cn = comb_nodrop[(g, popn)]
                    sets = {
                        "a_ge1_attempt_any": ids_any,
                        "b_ge1_attempt_after_drop": ids_ge1_kept,
                        "c_ge2_attempts_no_end_drop": set(cn["ids_ge2_raw"]),
                    }
                    v: dict[str, Any] = {"group": g, "population": popn}
                    for nm, st in sets.items():
                        raw = gq & gm_ids & st
                        cc = raw & meta_cc
                        v[nm] = {
                            "n_overlap_ids": len(raw),
                            "n_overlap_complete_covariates": len(cc),
                        }
                    k_a = cn.get("k")
                    n_a = v["a_ge1_attempt_any"]["n_overlap_complete_covariates"]
                    ic = cn.get("resid_icc")
                    m_a = vm.mdePartialR(n_a, k_a) if k_a is not None else None
                    ok_a = m_a is not None and ic is not None and ic > 0 and grel > 0
                    v["a_true_r_needed"] = m_a / float(np.sqrt(ic * grel)) if ok_a else None
                    v["a_k"] = k_a
                    v["a_icc_used"] = ic
                    v["a_icc_ci95"] = cn.get("resid_icc_ci95")
                    v["a_icc_note"] = (
                        "residual ICC of first two attempts with no end-of-clip drop (variant c set); "
                        "no ICC exists for players with one attempt"
                    )
                    v["a_game_sb"] = grel
                    overlap_variants.append(v)
                cells.append(
                    {
                        "group": g,
                        "population": popn,
                        "n_game_qualified": t.height,
                        "n_combine_qualified": len(c["ids"]),
                        "n_combine_group_players": c["n_group_players"],
                        "n_combine_two_attempts": c["n_two_attempts"],
                        "n_overlap": n,
                        "n_overlap_by_draft_year": {str(a): b for a, b in by_year.iter_rows()},
                        "combine_resid_icc": crel,
                        "combine_resid_icc_ci95": c.get("resid_icc_ci95"),
                        "combine_covariates": c.get("covariates"),
                        "k": k,
                        "game_sb": grel,
                        "game_sb_ci95": rel["sb_ci95"],
                        "mde_observed_partial_r": mde,
                        "true_r_needed": need,
                        "viable": bool(need is not None and need <= VIABLE_R),
                    }
                )
    payload = {
        "end_of_clip_drops": endOfClipSplit(af),
        "overlap_variants": overlap_variants,
        "question": "Stopwatch Gap settling check: reliability and power for forty top-speed residual vs game speed ceiling.",
        "hard_rule": "no game metric joined to a Combine feature; only id sets intersected, counts kept",
        "seed": SEED,
        "n_boot": N_BOOT,
        "method": __doc__,
        "game_max_speed_definition": "max of raw s from ball_snap (viability_game.playTracking), not smoothed",
        "combine_attempt_counts": ccounts,
        "n_tracked_game_plays": gs["n_plays"],
        "cells": cells,
        "two_gears_readiness_peak_accel_1p5s_WR_DB": ready,
        "viable_threshold_true_r": VIABLE_R,
    }
    path = writeResults("viability-sg-check", vc.cleanValue(payload))
    print(f"wrote {path.name}; combine attempts {ccounts}")
    for c in cells:
        cr = c["combine_resid_icc"]
        tr = c["true_r_needed"]
        print(
            f"{c['group']:5s} {c['population']:7s} n={c['n_overlap']:3d} cICC={cr if cr is None else round(cr, 2)} "
            f"gSB={c['game_sb']:.2f} k={c['k']} r={tr if tr is None else round(tr, 2)} viable={c['viable']}"
        )
    print("two gears:", [(r["population"], r["n_game"], round(r["sb"], 2)) for r in ready])


if __name__ == "__main__":
    main()
