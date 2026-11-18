"""H1 "Pull Burst" outcome-blind checks: pull3.top_speed artefacts, sample overlap, true r needed.

HARD RULE: no game value is joined to any Combine feature. The game side is read only to count
which player ids qualify under the ol_metrics.py rules (player_play null-ness and week parity); the
sets are intersected with Combine-side id sets and nothing else.

Run: uv run python notebooks/ol_pull_check.py

Fixed spec (critic, 2026-11-13)
- Feature: pull3.top_speed as in ol_inventory.py: mean of z-scored top speed (max centred 5-frame mean
  of s over the active window, first clip in time order per drill) across the three pull drills; all
  three required. No screen drill. Population: drafted OL (all OL for counts only).
- Baseline: the ol_inventory reliability design (forty, ten_yd_split, short_shuttle, three_cone,
  combine_weight, ngs_athleticism_score, missing indicators, draft-year dummies) plus log draft pick.
  k = number of design columns. Lean baseline (not deciding): forty, ten_yd_split, combine_weight,
  year dummies, log pick.
- Artefact check: partial r of top speed with clip path length (raw, whole clip) and clip duration,
  net of the baseline, per drill and for the composite (mean path / mean duration across the drills).
  Share of clips whose top-speed frame is within the last 2 frames of the clip (n - 1 - argmax <= 2).
  Residual reliability recomputed after also residualising on path length and duration: primary =
  mean path and mean duration across the three drills added to every drill; stricter = each drill's
  own path and duration. Two reliability methods: standardised alpha of the three residualised drill
  values (ol_inventory), and the mean of the three leave-one-drill-out split-half Spearman-Brown
  values (ol_open_field).
- Overlap: counts by draft year of players with all 3 pulls, intersected with the ol_metrics sets for
  adj_peak_prob (>= 100 pass-block snaps with non-null peak probability, >= 50 per odd/even week half)
  and pass_block_snaps_per_game (THR_GAMES: >= 4 games, >= 2 per half).
- True r needed = tanh(2.8016 / sqrt(n - k - 3)) / sqrt(rel_f * rel_o).

Bootstrap 2,000 player resamples, percentile 95% intervals, seed 20261111. Floats rounded to 6 dp.
"""

import sys
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ol_inventory as oi
import viability_combine as vc

from bowl.paths import rawDataDir, resultsDir
from bowl.results import writeResults

SEED = oi.SEED
N_BOOT = oi.N_BOOT
Z_POWER = 2.8016
REL_F_GIVEN = 0.654
THR_PEAK = (100, 50)
THR_GAMES = (4, 2)
PULLS = oi.PULLS
SHORT = ["fold", "deep", "long"]
BASE_COV = [*oi.RELI_COV, "log_pick"]
LEAN_COV = [*oi.LEAN_COV, "log_pick"]
END_FRAMES = 2


def rngFor(*key: int) -> np.random.Generator:
    return np.random.default_rng([SEED, *key])


def loadPlayers() -> pl.DataFrame:
    """OL from combine_results with draft pick, drafted flag and log pick. Sorted by nfl_id."""
    d = rawDataDir()
    res = pl.read_csv(d / "combine_results.csv", null_values=["NA"]).filter(
        pl.col("combine_position") == "OL"
    )
    ply = pl.read_csv(
        d / "players.csv", null_values=["NA"], columns=["nfl_id", "draft_overall_pick"]
    )
    return (
        res.join(ply, on="nfl_id", how="left")
        .with_columns(
            pl.col("draft_overall_pick").is_not_null().alias("drafted"),
            pl.col("draft_overall_pick").cast(pl.Float64).log().alias("log_pick"),
        )
        .sort("nfl_id")
    )


def loadPullClips(ids: list[int]) -> pl.DataFrame:
    """Pull-drill clips with oi.clipFeatures plus the peak-at-end flag. Same ordering as oi."""
    import json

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
        .filter(pl.col("drill_name").is_in(PULLS) & pl.col("nfl_id").is_in(ids))
        .sort(["nfl_id", "drill_name", "event_id", "attempt", "time"])
    )
    rows: list[dict[str, Any]] = []
    for (pid, drill, ev, att), g in trk.group_by(
        ["nfl_id", "drill_name", "event_id", "attempt"], maintain_order=True
    ):
        s = g["s"].to_numpy().astype(float)
        bad = bool(np.isnan(s).any())
        f = None if bad else oi.clipFeatures(drill, g["x"].to_numpy(), g["y"].to_numpy(), s)
        row: dict[str, Any] = {
            "nfl_id": pid,
            "drill_name": drill,
            "event_id": ev,
            "attempt": att,
            "t0": g["time"][0],
            "ok": f is not None,
            "peak_at_end": None,
            "top_speed": float("nan"),
            "path_yd": float("nan"),
            "dur_s": float("nan"),
        }
        if f is not None:
            row.update(top_speed=f["top_speed"], path_yd=f["path_yd"], dur_s=f["dur_s"])
            row["peak_at_end"] = peakAtEnd(s)
        rows.append(row)
    df = pl.DataFrame(rows, infer_schema_length=None)
    df = df.sort(["nfl_id", "drill_name", "t0", "attempt", "event_id"], maintain_order=True)
    return df.with_columns((pl.int_range(pl.len()).over(["nfl_id", "drill_name"]) + 1).alias("ord"))


def peakAtEnd(s: np.ndarray) -> bool:
    """True when the top-speed frame (active window, as clipFeatures) is within the last 2 frames."""
    n = len(s)
    run = np.where(s >= oi.RUN_S)[0]
    pre = np.where(s[: run[0]] <= oi.START_S)[0]
    i0 = int(pre[-1]) if len(pre) else 0
    sm = vc.movingMean5(s)
    mv = np.where(sm[i0:] >= oi.END_S)[0]
    i1 = i0 + int(mv[-1]) if len(mv) else n - 1
    k = i0 + int(np.argmax(sm[i0 : i1 + 1]))
    return bool(n - 1 - k <= END_FRAMES)


def firstClipMatrix(clips: pl.DataFrame, ids: np.ndarray, feat: str) -> np.ndarray:
    """(N, 3) first-clip value per pull drill, NaN where absent or unusable."""
    return np.column_stack([oi.clipValue(clips, ids, d, feat, 1)[:, 0] for d in PULLS])


# ---------------------------------------------------------------- reliability and partial r


def residOf(y: np.ndarray, x: np.ndarray) -> np.ndarray:
    return oi.residBatch(y, x, np.arange(len(y))[None])[0]


def alphaRel(y: np.ndarray, x: np.ndarray, rng: np.random.Generator) -> dict[str, Any]:
    n = len(y)
    xx = oi.dropConst(x)
    est = float(oi.alphaBatch(oi.residBatch(y, xx, np.arange(n)[None]))[0])
    draws = oi.alphaBatch(oi.residBatch(y, xx, rng.integers(0, n, (N_BOOT, n))))
    return {"alpha": est, "ci95": oi.ciOf(draws), "n": n, "n_design_cols": int(xx.shape[1])}


def splitRel(y: np.ndarray, x: np.ndarray, rng: np.random.Generator) -> dict[str, Any]:
    """Mean over the three leave-one-drill-out splits of residual split-half Spearman-Brown."""
    n = len(y)
    xx = oi.dropConst(x)
    ix = rng.integers(0, n, (N_BOOT, n))
    full = np.arange(n)[None]
    out: dict[str, Any] = {}
    est, draws = [], []
    for j, nm in enumerate(SHORT):
        rest = [i for i in range(3) if i != j]
        h = np.column_stack([y[:, j], y[:, rest].mean(axis=1)])
        r0 = oi.corrBatch(oi.residBatch(h, xx, full))[0, 0, 1]
        rb = oi.corrBatch(oi.residBatch(h, xx, ix))[:, 0, 1]
        e = oi.sbUp(float(r0))
        d = np.array([oi.sbUp(float(v)) for v in rb])
        out[f"{nm}|rest"] = {"sb": e, "ci95": oi.ciOf(d)}
        est.append(e)
        draws.append(d)
    out["mean_sb"] = float(np.mean(est))
    out["mean_sb_ci95"] = oi.ciOf(np.mean(np.vstack(draws), axis=0))
    return out


def partialR(
    val: np.ndarray,
    other: np.ndarray,
    x: np.ndarray,
    extra: np.ndarray | None,
    rng: np.random.Generator,
) -> dict[str, Any]:
    """Partial r of val with other net of x (and optionally extra), refit per bootstrap draw."""
    n = len(val)
    xx = x if extra is None else np.column_stack([x, extra])
    xx = oi.dropConst(xx)
    y = np.column_stack([val, other])
    full = np.arange(n)[None]
    r0 = float(oi.corrBatch(oi.residBatch(y, xx, full))[0, 0, 1])
    rb = oi.corrBatch(oi.residBatch(y, xx, rng.integers(0, n, (N_BOOT, n))))[:, 0, 1]
    return {"partial_r": r0, "ci95": oi.ciOf(rb), "n": n}


# ---------------------------------------------------------------- game-side id sets (counts only)


def qualifyingSets(ol_ids: list[int]) -> dict[str, set[int]]:
    """ids meeting the ol_metrics.py thresholds, rebuilt from player_play null-ness and weeks."""
    raw = rawDataDir()
    games = (
        pl.scan_csv(raw / "games.csv", null_values=["NA"], infer_schema_length=20000)
        .filter(pl.col("season_type") == "REG")
        .select("game_id", "week")
    )
    pp = (
        pl.scan_csv(raw / "player_play.csv", null_values=["NA"], infer_schema_length=20000)
        .filter(pl.col("play_nullified_by_penalty") != "Y")
        .select(
            "game_id",
            "play_id",
            "nfl_id",
            "pressure_allowed",
            "dropback_duration",
            "pass_rushers_encountered",
            "peak_pressure_probability_allowed",
            "unblocked_pressure",
        )
        .join(games, on="game_id")
        .collect()
        .sort("game_id", "play_id", "nfl_id")
        .with_columns((pl.col("week") % 2 == 1).alias("odd"))
    )
    ub = pp.filter(pl.col("unblocked_pressure") == True).select("game_id", "play_id").unique()
    blk = pp.filter(
        pl.col("pressure_allowed").is_not_null()
        & pl.col("dropback_duration").is_not_null()
        & pl.col("pass_rushers_encountered").is_not_null()
    ).join(ub, on=["game_id", "play_id"], how="anti")
    pk = blk.filter(pl.col("peak_pressure_probability_allowed").is_not_null())
    t = pk.group_by("nfl_id").agg(
        pl.len().alias("n"), pl.col("odd").sum().alias("a"), (~pl.col("odd")).sum().alias("b")
    )
    peak = set(
        t.filter(
            (pl.col("n") >= THR_PEAK[0])
            & (pl.col("a") >= THR_PEAK[1])
            & (pl.col("b") >= THR_PEAK[1])
        )["nfl_id"].to_list()
    )
    gm = (
        pp.filter(pl.col("nfl_id").is_in(ol_ids))
        .group_by("nfl_id", "game_id", "odd")
        .agg(pl.len().alias("rows"))
        .group_by("nfl_id")
        .agg(
            pl.len().alias("n"),
            pl.col("odd").sum().alias("a"),
            (~pl.col("odd")).sum().alias("b"),
        )
    )
    snaps = set(
        gm.filter(
            (pl.col("n") >= THR_GAMES[0])
            & (pl.col("a") >= THR_GAMES[1])
            & (pl.col("b") >= THR_GAMES[1])
        )["nfl_id"].to_list()
    )
    return {"adj_peak_prob": peak & set(ol_ids), "pass_block_snaps_per_game": snaps}


def byClass(t: pl.DataFrame, ids: set[int]) -> dict[str, int]:
    s = t.filter(pl.col("nfl_id").is_in(sorted(ids)))
    out = {str(int(y)): int((s["draft_year"] == y).sum()) for y in sorted(t["draft_year"].unique())}
    out["total"] = s.height
    return out


def trueR(n: int, k: int, rel_f: float, rel_o: float) -> float:
    if n - k - 3 <= 0:
        return float("nan")
    return float(np.tanh(Z_POWER / np.sqrt(n - k - 3)) / np.sqrt(rel_f * rel_o))


# ---------------------------------------------------------------- main


def main() -> None:
    t = loadPlayers()
    ids_all = t["nfl_id"].to_numpy()
    clips = loadPullClips(ids_all.tolist())
    ts = firstClipMatrix(clips, ids_all, "top_speed")
    pa = firstClipMatrix(clips, ids_all, "path_yd")
    du = firstClipMatrix(clips, ids_all, "dur_s")
    have3 = np.isfinite(ts).all(axis=1)
    dr = t["drafted"].to_numpy()

    # Composite value as in oi.asUsed (z-score over players with all 3 drills, drafted population)
    sel = have3 & dr
    mu, sd = ts[sel].mean(axis=0), ts[sel].std(axis=0)
    comp = np.where(sel, ((ts - mu) / sd).mean(axis=1), np.nan)

    td = t.filter(pl.col("drafted"))
    xb, kb, names_b = oi.buildDesign(td, BASE_COV)
    _xl, _kl, names_l = oi.buildDesign(td, LEAN_COV)
    x0, _k0, _names_0 = oi.buildDesign(td, oi.RELI_COV)
    d_ids = td["nfl_id"].to_numpy()
    pos = {int(i): j for j, i in enumerate(ids_all)}
    di = np.array([pos[int(i)] for i in d_ids])
    h3 = have3[di] & kb
    ts_d, pa_d, du_d, comp_d = ts[di][h3], pa[di][h3], du[di][h3], comp[di][h3]
    xb_d, x0_d = xb[h3], x0[h3]
    n = int(h3.sum())
    out: dict[str, Any] = {
        "meta": {
            "seed": SEED,
            "n_boot": N_BOOT,
            "outcome_blind": True,
            "game_side": "player_play null-ness and week parity only, for id sets; no value joined",
            "feature": "pull3.top_speed, drafted OL, all three pulls, first clip per drill",
        }
    }
    k_full = len(names_b)
    k_lean = len(names_l)
    out["baseline"] = {
        "design_columns": names_b,
        "k_built": k_full,
        "k_after_dropConst_on_pull3_rows": int(oi.dropConst(xb_d).shape[1]),
        "lean_design_columns": names_l,
        "k_lean_built": k_lean,
        "n_pull3_drafted": n,
    }

    # 1a. artefact partial correlations
    art: dict[str, Any] = {}
    pm, dm = pa_d.mean(axis=1), du_d.mean(axis=1)
    units = [(SHORT[j], ts_d[:, j], pa_d[:, j], du_d[:, j]) for j in range(3)]
    units.append(("composite", comp_d, pm, dm))
    for ui, (nm, v, p, d) in enumerate(units):
        r = rngFor(1, ui)
        art[nm] = {
            "r_top_speed_path_raw": oi.pearson(v, p),
            "r_top_speed_duration_raw": oi.pearson(v, d),
            "r_path_duration_raw": oi.pearson(p, d),
            "partial_path_net_baseline": partialR(v, p, xb_d, None, r),
            "partial_duration_net_baseline": partialR(v, d, xb_d, None, r),
            "partial_path_net_baseline_and_duration": partialR(v, p, xb_d, d, r),
            "partial_duration_net_baseline_and_path": partialR(v, d, xb_d, p, r),
        }
    out["artefact_partial_correlations"] = art

    # 1b. peak at end of clip
    pc = clips.filter(pl.col("nfl_id").is_in(d_ids.tolist()) & pl.col("ok"))
    used_ids = set(d_ids[h3].astype(int).tolist())
    pe: dict[str, Any] = {}
    for nm, d in zip(SHORT, PULLS, strict=True):
        a = pc.filter(pl.col("drill_name") == d)
        u = a.filter((pl.col("ord") == 1) & pl.col("nfl_id").is_in(sorted(used_ids)))
        pe[nm] = {
            "share_used_clips": float(u["peak_at_end"].mean()),
            "n_used_clips": u.height,
            "share_all_ok_clips": float(a["peak_at_end"].mean()),
            "n_all_ok_clips": a.height,
        }
    u = pc.filter((pl.col("ord") == 1) & pl.col("nfl_id").is_in(sorted(used_ids)))
    pe["all_drills"] = {
        "share_used_clips": float(u["peak_at_end"].mean()),
        "n_used_clips": u.height,
        "share_all_ok_clips": float(pc["peak_at_end"].mean()),
        "n_all_ok_clips": pc.height,
    }
    out["peak_in_last_2_frames"] = pe

    # 1c. reliability, step by step
    cov_mean = np.column_stack([pm, dm])
    cov_own = np.column_stack([pa_d, du_d])
    steps = {
        "A_inventory_baseline_no_pick": x0_d,
        "B_baseline_plus_log_pick": xb_d,
        "C_plus_mean_path_duration_primary": np.column_stack([xb_d, cov_mean]),
        "D_plus_own_path_duration_stricter": np.column_stack([xb_d, cov_own]),
    }
    rel: dict[str, Any] = {}
    for si, (nm, x) in enumerate(steps.items()):
        rel[nm] = {
            "alpha_inventory_method": alphaRel(ts_d, x, rngFor(2, si)),
            "leave_one_drill_split_method": splitRel(ts_d, x, rngFor(3, si)),
        }
    out["residual_reliability"] = rel
    rel_c = rel["C_plus_mean_path_duration_primary"]["alpha_inventory_method"]["alpha"]
    rel_d = rel["D_plus_own_path_duration_stricter"]["alpha_inventory_method"]["alpha"]
    split_c = rel["C_plus_mean_path_duration_primary"]["leave_one_drill_split_method"]["mean_sb"]
    out["residual_reliability_gate_0p6"] = {
        "primary_alpha_pass": bool(rel_c >= 0.6),
        "primary_split_pass": bool(split_c >= 0.6),
        "stricter_alpha_pass": bool(rel_d >= 0.6),
    }

    # 2. overlap counts (id sets only)
    q = qualifyingSets(ids_all.tolist())
    p3_all = set(ids_all[have3].astype(int).tolist())
    p3_dr = set(ids_all[have3 & dr].astype(int).tolist())
    dr_set = set(ids_all[dr].astype(int).tolist())
    overlap: dict[str, Any] = {}
    for pop, p3, popset in (
        ("drafted", p3_dr, dr_set),
        ("all_ol", p3_all, set(ids_all.astype(int).tolist())),
    ):
        tt = t.filter(pl.col("nfl_id").is_in(sorted(popset)))
        blk: dict[str, Any] = {
            "population_size": byClass(tt, popset),
            "all_3_pulls": byClass(tt, p3),
        }
        for nm, s in q.items():
            blk[f"qualifying_{nm}"] = byClass(tt, s & popset)
            blk[f"all_3_pulls_and_{nm}"] = byClass(tt, p3 & s)
        overlap[pop] = blk
    out["overlap_counts"] = overlap

    # 3. true r needed
    rel_o = {"adj_peak_prob": 0.611255, "pass_block_snaps_per_game": 0.95279}
    n_ov = {nm: overlap["drafted"][f"all_3_pulls_and_{nm}"]["total"] for nm in rel_o}
    tr: dict[str, Any] = {"rel_f_given": REL_F_GIVEN, "rel_f_adjusted_alpha_primary": rel_c}
    rel_f_used = min(REL_F_GIVEN, rel_c)
    tr["rel_f_used"] = rel_f_used
    for nm, ro in rel_o.items():
        nn = n_ov[nm]
        tr[nm] = {
            "n": nn,
            "rel_o": ro,
            "k_full": k_full,
            "true_r_full_k_rel_f_used": trueR(nn, k_full, rel_f_used, ro),
            "true_r_full_k_rel_f_0p654": trueR(nn, k_full, REL_F_GIVEN, ro),
            "true_r_full_k_rel_f_stricter_D": trueR(nn, k_full, min(REL_F_GIVEN, rel_d), ro),
            "k_lean_NOT_DECIDING": k_lean,
            "true_r_lean_k_rel_f_used_NOT_DECIDING": trueR(nn, k_lean, rel_f_used, ro),
            "true_r_lean_k_rel_f_0p654_NOT_DECIDING": trueR(nn, k_lean, REL_F_GIVEN, ro),
            "meets_le_0p50_full_k": bool(trueR(nn, k_full, rel_f_used, ro) <= 0.5),
        }
    out["true_r_needed"] = tr
    out["rel_o_check"] = (
        "0.611255 and 0.95279 are the drafted split-half SB values in results/ol-metrics.json"
    )
    writeResults("ol-pull-check", vc.cleanValue(out))

    p = art["composite"]
    print(f"n pull3 drafted {n}; k_full {k_full}; k_lean {k_lean}")
    print(
        "composite partial r path/dur net baseline:",
        round(p["partial_path_net_baseline"]["partial_r"], 3),
        round(p["partial_duration_net_baseline"]["partial_r"], 3),
    )
    print(
        "peak in last 2 frames (used, all drills):", round(pe["all_drills"]["share_used_clips"], 3)
    )
    print(
        "rel alpha A/B/C/D:",
        *(round(rel[k]["alpha_inventory_method"]["alpha"], 3) for k in steps),
    )
    print("rel split C:", round(split_c, 3))
    for nm in rel_o:
        print(nm, "n", n_ov[nm], "true r", round(tr[nm]["true_r_full_k_rel_f_used"], 3))


if __name__ == "__main__":
    main()
