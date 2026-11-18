"""Lineman angles viability check: Kick-Slide (OL) and Get-Off (DL). Outcome-blind.

HARD RULE: no game metric or performance value is joined to any Combine feature. Game data is
read only to build the SET of player ids that qualify on each outcome (the same thresholds that
produced results/ol-metrics.json and results/viability-game.json); the values are discarded.
Outcome reliabilities are read from those two results files. Ids are intersected for counts.

Run: uv run python notebooks/lineman_angles_check.py

Clips and starts
- Combine tracking, entity_type PLAYER, drill names merged with results/phase-b-counts.json.
  Clip = (nfl_id, drill, event_id, attempt); attempts ordered by first timestamp (then attempt
  label, then event_id); "first two" = time order. Smoothed s = centred 5-frame mean; accel =
  np.gradient(smoothed s, 0.1 s).
- Start = last raw frame with s <= 0.5 before the first raw s >= 1.0 (frame 0 if none). No
  s >= 1.0 anywhere: no start, clip unusable. "Already moving" = raw s >= 1.0 at frame 0, so the
  start is not observed and the start frame is the clip edge.

Part 1, FORTY_YARD_DASH, OL and DL, drafted and all
- Feature: peak acceleration in the first 1.5 s after start (the Phase C Kick-Slide / Get-Off
  feature, viability_combine.attemptFeatures). Variants: all_clips (first two attempts, as
  Phase C); s0_lt_1 (the brief's observed-start set: clips with s < 1.0 at frame 0, first two of
  those); rest_start (clips whose start frame is a true rest frame, s <= 0.5, first two of those).
  NOTE the two "start observed" notions differ: the brief's (s >= 1.0 at frame 0) and the
  viability_combine one (start frame is the clip edge with s > 0.5, i.e. no rest frame precedes).
  Both shares are reported. rest_start is the one that really observes the start.
- Residual covariates: NGS athleticism, combine weight, ten-yard split, draft-year fixed effects.

Part 2, drill features (fixed list), OL PASS_RUSH_DROP and DL PASS_RUSH_DRILL, first two reps
- peak acceleration in the first 1.0 s after start; time from start to 1 yd and to 2 yd of
  straight-line displacement (NaN if never reached); peak smoothed speed in the first 1.5 s; OL
  only: peak speed along the dominant axis (x or y, whichever has the larger net displacement from
  the start frame to the end of the clip), first 1.5 s.
- Scopes: all_reps (first two reps, primary) and rest_start (first two reps whose start frame is
  a rest frame). Residual covariates: NGS, weight, ten split, short_shuttle, draft-year FE.
  "cc" (primary) drops
  players missing any covariate. "mi" keeps players missing short_shuttle (mean-filled plus a
  missing indicator when >= 3 are missing and >= 3 observed).
- Side of a rep = sign of net lateral (y) displacement (neg_y / pos_y). The brief infers a right
  3-point stance for one rep and a left 2-point stance for the other from direction; the mapping of
  neg_y / pos_y to right / left is NOT verified here (no side label in the data).

Reliability (all): ICC(2,1) of rep 1 vs rep 2, 2,000 player bootstrap draws, percentile 95%
intervals; residual ICC refits the regression in every draw (viability_combine helpers). Mean of 2
= Spearman-Brown step-up 2r / (1 + r) of the single-attempt ICC, applied to the point and the
interval ends. Gate: residual mean-of-2 >= 0.6 (point estimate), n >= 20.

Part 3, overlap: players in a feature's residual set who also qualify on an outcome, by draft class.
Part 4, true r needed = MDE / sqrt(feature rel x outcome rel). MDE = tanh((z_alpha + z_power) /
sqrt(n - k - 3)), 80% power, two-sided alpha 0.05 and 0.005, n = exact overlap, k = baseline
covariates (pick + the feature's covariate columns incl. year dummies and indicator). Sensitivity:
k = 3 as in viability_map.py. Feature rel = residual mean-of-2; outcome rel = split-half
Spearman-Brown from the results files; an outcome passes at >= 0.3.
"""

import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lineman_stock_tracking as lst
import ol_metrics as om
import viability_combine as vc
import viability_game as vg

from bowl.paths import rawDataDir, resultsDir
from bowl.results import writeResults

SEED = 20261111
N_BOOT = vc.N_BOOT
DT = vc.DT
MIN_N = vc.MIN_PLAYERS
GATE = 0.6
OUT_GATE = 0.3
FORTY = vc.FORTY
GROUPS = ("OL", "DL")
POPS = ("drafted", "all")
DRILL_OF = {"OL": "PASS_RUSH_DROP", "DL": "PASS_RUSH_DRILL"}
FORTY_COV = ["ngs_athleticism_score", "combine_weight", "ten_yd_split"]
DRILL_COV = [*FORTY_COV, "short_shuttle"]
DRILL_FEATS = {
    "OL": [
        "peak_accel_1p0s",
        "time_to_1yd",
        "time_to_2yd",
        "peak_speed_1p5s",
        "dom_axis_peak_speed",
    ],
    "DL": ["peak_accel_1p0s", "time_to_1yd", "time_to_2yd", "peak_speed_1p5s"],
}
FORTY_VARIANTS = ["all_clips", "s0_lt_1", "rest_start"]
DRILL_SCOPES = ["all_reps", "rest_start"]
Z_ALPHA = {"0.05": 1.960, "0.005": 2.807}
Z_POWER = 0.842
K_VIABILITY_MAP = 3
WIN_1P0 = 10  # frames after start (1.0 s)
WIN_1P5 = 15  # frames after start (1.5 s)


# ---------------------------------------------------------------------------------------------
# Clip features
# ---------------------------------------------------------------------------------------------
def startIndex(s: np.ndarray) -> int | None:
    """Start frame by the project rule, or None when the clip never reaches 1.0 yd/s."""
    run = np.where(s >= vc.RUN_S)[0]
    if len(s) < 5 or len(run) == 0:
        return None
    pre = np.where(s[: run[0]] <= vc.START_S)[0]
    return int(pre[-1]) if len(pre) else 0


def clipRow(g: pl.DataFrame, drill: str, group: str) -> dict[str, Any]:
    """Features for one clip. All drill-specific keys are absent when no start was found."""
    s, x, y = g["s"].to_numpy(), g["x"].to_numpy(), g["y"].to_numpy()
    i0 = startIndex(s)
    j0 = 0 if i0 is None else i0
    row: dict[str, Any] = {
        "ok": i0 is not None,
        "moving0": bool(s[0] >= vc.RUN_S),
        "s0": float(s[0]),
        "side": "pos_y" if y[-1] - y[j0] > 0 else "neg_y",
    }
    if i0 is None:
        return row
    row["i0_zero"] = bool(i0 == 0)
    row["rest_start"] = bool(s[i0] <= vc.START_S)
    if drill == FORTY:
        f = vc.attemptFeatures(s)
        assert f is not None and len(s) - int(f["frames_after_start"]) == i0
        row["peak_accel_1p5s"] = f["peak_accel_1p5s"]
        return row
    sm = vc.movingMean5(s)
    acc = np.gradient(sm, DT)
    win = acc[i0 : i0 + WIN_1P0 + 1]
    row["peak_accel_1p0s"] = float(win.max()) if len(win) >= 3 else float("nan")
    row["time_to_1yd"] = lst.timeToDistance(x, y, i0, 1.0)
    row["time_to_2yd"] = lst.timeToDistance(x, y, i0, 2.0)
    row["peak_speed_1p5s"] = float(sm[i0 : i0 + WIN_1P5 + 1].max())
    if group == "OL":
        ax_is_x = abs(x[-1] - x[i0]) >= abs(y[-1] - y[i0])
        ax = vc.movingMean5(x if ax_is_x else y)
        vel = np.abs(np.gradient(ax, DT))
        row["dom_axis"] = "x" if ax_is_x else "y"
        row["dom_axis_peak_speed"] = float(vel[i0 : i0 + WIN_1P5 + 1].max())
    return row


def loadMeta() -> pl.DataFrame:
    """OL and DL Combine players: covariates, draft year, drafted flag."""
    d = rawDataDir()
    cr = pl.read_csv(d / "combine_results.csv", null_values=["NA"]).select(
        "nfl_id", "combine_position", "draft_year", *DRILL_COV
    )
    ply = pl.read_csv(d / "players.csv", null_values=["NA"]).select("nfl_id", "draft_overall_pick")
    meta = (
        cr.filter(pl.col("combine_position").is_in(list(GROUPS)))
        .join(ply, on="nfl_id", how="left")
        .with_columns(pl.col("draft_overall_pick").is_not_null().alias("drafted"))
        .sort("nfl_id")
    )
    assert meta["nfl_id"].n_unique() == meta.height
    return meta


def loadClips(meta: pl.DataFrame) -> pl.DataFrame:
    """One row per clip with features, group, and time-order rank within player x drill."""
    merge = json.loads((resultsDir() / "phase-b-counts.json").read_text())["drill_merge_map"]
    grp = dict(zip(meta["nfl_id"].to_list(), meta["combine_position"].to_list(), strict=True))
    drills = [FORTY, *DRILL_OF.values()]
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
        .filter(pl.col("drill_name").is_in(drills) & pl.col("nfl_id").is_in(sorted(grp)))
        .sort(["nfl_id", "drill_name", "event_id", "attempt", "time"])
    )
    rows = []
    for (pid, drill, ev, att), g in trk.group_by(
        ["nfl_id", "drill_name", "event_id", "attempt"], maintain_order=True
    ):
        grpname = grp[pid]
        if drill != FORTY and DRILL_OF[grpname] != drill:
            continue
        rows.append(
            {
                "nfl_id": pid,
                "drill_name": drill,
                "event_id": ev,
                "attempt": att,
                "t0": g["time"][0],
                "n_frames": g.height,
                **clipRow(g, drill, grpname),
            }
        )
    cl = pl.DataFrame(rows, infer_schema_length=None)
    cl = cl.sort(["nfl_id", "drill_name", "t0", "attempt", "event_id"], maintain_order=True)
    return cl.with_columns(pl.col("t0").rank("ordinal").over(["nfl_id", "drill_name"]).alias("ord"))


# ---------------------------------------------------------------------------------------------
# Reliability helpers
# ---------------------------------------------------------------------------------------------
def stepUp(r: float | None, k: int = 2) -> float | None:
    """Spearman-Brown step-up for the mean of k attempts."""
    if r is None or 1 + (k - 1) * r <= 0:
        return None
    return k * r / (1 + (k - 1) * r)


def stepUpCi(ci: list[float] | None) -> list[float | None] | None:
    return None if ci is None else [stepUp(v) for v in ci]


def iccConsistencyBatch(y: np.ndarray) -> np.ndarray:
    """ICC(3,1) for y of shape (B, n, 2): consistency, ignores a constant shift between reps."""
    _, n, k = y.shape
    gm = y.mean(axis=(1, 2), keepdims=True)
    rm, cm = y.mean(axis=2, keepdims=True), y.mean(axis=1, keepdims=True)
    msr = k * np.sum((rm - gm) ** 2, axis=(1, 2)) / (n - 1)
    mse = np.sum((y - rm - cm + gm) ** 2, axis=(1, 2)) / ((n - 1) * (k - 1))
    with np.errstate(all="ignore"):
        return (msr - mse) / (msr + (k - 1) * mse)


def pct(v: np.ndarray) -> list[float]:
    return [float(q) for q in np.nanpercentile(v, [2.5, 97.5])]


def designMatrix(
    w: pl.DataFrame, cov: list[str], mode: str
) -> tuple[pl.DataFrame, np.ndarray, list[str]]:
    """Rows with usable covariates and the design (covariates + year dummies [+ indicator])."""
    hard = [c for c in cov if not (mode == "mi" and c == "short_shuttle")]
    wc = w.drop_nulls(hard)
    cols = [wc[c].to_numpy().astype(float) for c in hard]
    names = list(hard)
    if mode == "mi" and "short_shuttle" in cov:
        ss = wc["short_shuttle"].fill_null(float("nan")).to_numpy().astype(float)
        miss = np.isnan(ss)
        fill = ss[~miss].mean() if (~miss).any() else 0.0
        cols.append(np.where(miss, fill, ss))
        names.append("short_shuttle(mean-filled)")
        if 3 <= miss.sum() <= len(miss) - 3:
            cols.append(miss.astype(float))
            names.append("short_shuttle_missing")
    yrs = sorted(wc["draft_year"].unique().to_list())
    for yr in yrs[1:]:
        cols.append((wc["draft_year"].to_numpy() == yr).astype(float))
        names.append(f"draft_year_{yr}")
    return wc, np.column_stack(cols), names


def reliabilityCell(
    w: pl.DataFrame, cov: list[str], mode: str, rng: np.random.Generator, drill_diag: bool
) -> tuple[dict[str, Any], list[int]]:
    """Raw and residual reliability for a player table with v1, v2, covariates, draft_year.

    Returns the result dict and the ids of the residual set (players in the residual model).
    """
    out: dict[str, Any] = {"n_two_attempts": w.height}
    if w.height >= MIN_N:
        y = w.select("v1", "v2").to_numpy().astype(float)
        out["raw_icc21"], out["raw_icc21_ci95"] = vc.rawIcc(y, rng)
        out["raw_mean_of_2"] = stepUp(out["raw_icc21"])
        out["raw_mean_of_2_ci95"] = stepUpCi(out["raw_icc21_ci95"])
        if drill_diag:
            n = len(y)
            ix = rng.integers(0, n, (N_BOOT, n))
            out["raw_icc31_consistency"] = float(iccConsistencyBatch(y[None])[0])
            out["raw_icc31_consistency_ci95"] = pct(iccConsistencyBatch(y[ix]))
            diff = y[:, 0] - y[:, 1]
            out["rep1_minus_rep2_mean"] = float(diff.mean())
            out["rep1_minus_rep2_mean_ci95"] = pct(diff[ix].mean(axis=1))
            out["rep_sd_pooled"] = float(np.sqrt((y[:, 0].var(ddof=1) + y[:, 1].var(ddof=1)) / 2))
    wc, x, names = designMatrix(w, cov, mode)
    out["n_resid"] = wc.height
    out["n_dropped_missing_cov"] = w.height - wc.height
    out["design_columns"] = names
    ids: list[int] = []
    if wc.height >= MIN_N:
        y = wc.select("v1", "v2").to_numpy().astype(float)
        out["raw_icc21_on_resid_set"] = float(vc.iccBatch(y[None])[0])
        out["resid_icc21"], out["resid_icc21_ci95"] = vc.resIcc(y, x, rng)
        out["resid_mean_of_2"] = stepUp(out["resid_icc21"])
        out["resid_mean_of_2_ci95"] = stepUpCi(out["resid_icc21_ci95"])
        m2 = out["resid_mean_of_2"]
        ci = out["resid_mean_of_2_ci95"]
        out["passes_gate"] = bool(m2 is not None and m2 >= GATE)
        out["passes_gate_ci_lower"] = bool(ci[0] is not None and ci[0] >= GATE)
        ids = sorted(wc["nfl_id"].to_list())
    else:
        out["passes_gate"] = False
        out["passes_gate_ci_lower"] = False
    return out, ids


def subsetRerank(clips: pl.DataFrame, keep: pl.Expr) -> pl.DataFrame:
    """Keep clips meeting `keep`, then re-rank them in time order within player (column ord2)."""
    return clips.filter(keep).with_columns(
        pl.col("t0").rank("ordinal").over(["nfl_id", "drill_name"]).alias("ord2")
    )


def pairWide(clips: pl.DataFrame, feat: str, ord_col: str) -> pl.DataFrame:
    """Players with both usable reps among ord_col <= 2: nfl_id, v1, v2."""
    u = clips.filter(
        (pl.col(ord_col) <= 2) & pl.col("ok") & pl.col(feat).is_not_nan() & pl.col(feat).is_finite()
    ).select("nfl_id", ord_col, feat)
    w1 = u.filter(pl.col(ord_col) == 1).select("nfl_id", pl.col(feat).alias("v1"))
    w2 = u.filter(pl.col(ord_col) == 2).select("nfl_id", pl.col(feat).alias("v2"))
    return w1.join(w2, on="nfl_id").sort("nfl_id")


# ---------------------------------------------------------------------------------------------
# Outcome id sets (ids only; values discarded)
# ---------------------------------------------------------------------------------------------
def olOutcomeIds() -> dict[str, dict[str, list[int]]]:
    """metric -> population -> sorted ids of OL players qualifying as in results/ol-metrics.json."""
    pop = om.loadOlPopulation()
    ol_ids = pop["nfl_id"].to_list()
    blk_all, _ = om.passBlockSnaps(om.loadRows())
    blk = blk_all.filter(pl.col("nfl_id").is_in(ol_ids))
    tabs = {
        "pressure_rate": om.playerTable(blk, pl.col("pa")),
        "adj_peak_prob": om.playerTable(blk.filter(pl.col("pk").is_not_null()), pl.col("res_pk")),
    }
    sets = {"drafted": pop.filter(pl.col("drafted"))["nfl_id"].to_list(), "all": ol_ids}
    return {
        m: {
            p: sorted(
                om.passes(t.filter(pl.col("nfl_id").is_in(s)), om.THR_ALL)["nfl_id"].to_list()
            )
            for p, s in sets.items()
        }
        for m, t in tabs.items()
    }


def dlOutcomeIds() -> dict[str, dict[str, list[int]]]:
    """metric -> population -> sorted ids of DL players qualifying as in results/viability-game.json."""
    pop = vg.loadPopulation().filter(pl.col("combine_position") == "DL")
    tabs, _ = vg.playerPlayMetrics(vg.loadPlayerPlay(vg.loadGames()))
    sets = {
        "drafted": pop.filter(pl.col("drafted"))["nfl_id"].to_list(),
        "all": pop["nfl_id"].to_list(),
    }
    out: dict[str, dict[str, list[int]]] = {}
    for name in ("player_get_off", "pressure_rate"):
        m = vg.METRICS[name]
        out[name] = {}
        for p, s in sets.items():
            t = tabs[name].filter(pl.col("nfl_id").is_in(s))
            t = t.filter(
                (pl.col("n") >= m["n"])
                & (pl.col("n_odd") >= m["half"])
                & (pl.col("n_even") >= m["half"])
                & pl.col("m_odd").is_not_null()
                & pl.col("m_even").is_not_null()
            )
            out[name][p] = sorted(t["nfl_id"].to_list())
    return out


def outcomeTable() -> dict[tuple[str, str, str], dict[str, Any]]:
    """(group, population, metric) -> ids, reliability (from results files), count check."""
    res = resultsDir()
    olj = json.loads((res / "ol-metrics.json").read_text())["cells"]
    vgj = json.loads((res / "viability-game.json").read_text())["cells"]
    out: dict[tuple[str, str, str], dict[str, Any]] = {}
    for group, ids_by, cells in (
        ("OL", olOutcomeIds(), olj),
        ("DL", dlOutcomeIds(), [c for c in vgj if c["group"] == "DL"]),
    ):
        for metric, by_pop in ids_by.items():
            for pop, ids in by_pop.items():
                c = next(c for c in cells if c["metric"] == metric and c["population"] == pop)
                out[(group, pop, metric)] = {
                    "ids": ids,
                    "n_ids": len(ids),
                    "n_in_results_file": c["n_players"],
                    "count_matches_results_file": len(ids) == c["n_players"],
                    "sb": c["sb"],
                    "sb_ci95": c["sb_ci95"],
                }
    return out


# ---------------------------------------------------------------------------------------------
# Power
# ---------------------------------------------------------------------------------------------
def mdePartialR(n: int, k: int, z_alpha: float) -> float | None:
    df = n - k - 3
    if df <= 0:
        return None
    return math.tanh((z_alpha + Z_POWER) / math.sqrt(df))


def trueRNeeded(n: int, k: int, rel_f: float | None, rel_o: float) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for a, za in Z_ALPHA.items():
        mde = mdePartialR(n, k, za)
        ok = mde is not None and rel_f is not None and rel_f > 0 and rel_o > 0
        out[f"mde_observed_r_alpha_{a}"] = mde
        out[f"true_r_needed_alpha_{a}"] = mde / math.sqrt(rel_f * rel_o) if ok else None
    return out


# ---------------------------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------------------------
def startShares(clips: pl.DataFrame, drill: str, ids: list[int]) -> dict[str, Any]:
    """Start-observed diagnostics for the clips of a drill among the given players."""
    c = clips.filter((pl.col("drill_name") == drill) & pl.col("nfl_id").is_in(ids))
    ok = c.filter(pl.col("ok"))
    f2 = ok.filter(pl.col("ord") <= 2)
    mv, ob = ok.filter(pl.col("moving0")), ok.filter(~pl.col("moving0"))
    s_mid = ok.filter((pl.col("s0") > vc.START_S) & (pl.col("s0") < vc.RUN_S))
    out: dict[str, Any] = {
        "n_players_with_clips": c["nfl_id"].n_unique(),
        "n_clips": c.height,
        "n_clips_with_start": ok.height,
        "share_already_moving_s0_ge_1": float(ok["moving0"].mean()) if ok.height else None,
        "n_first2_clips_with_start": f2.height,
        "share_already_moving_first2": float(f2["moving0"].mean()) if f2.height else None,
        "share_start_at_clip_edge_i0_zero": float(ok["i0_zero"].mean()) if ok.height else None,
        "share_start_not_rest_frame_all_clips": float(1 - ok["rest_start"].mean())
        if ok.height
        else None,
        "share_start_not_rest_frame_first2": float(1 - f2["rest_start"].mean())
        if f2.height
        else None,
        "share_s0_between_0p5_and_1p0": float(s_mid.height / ok.height) if ok.height else None,
        "median_frame0_speed_moving": float(mv["s0"].median()) if mv.height else None,
        "median_frame0_speed_observed": float(ob["s0"].median()) if ob.height else None,
    }
    both = (
        f2.group_by("nfl_id")
        .agg(pl.len().alias("k"), (~pl.col("moving0")).sum().alias("obs"))
        .filter(pl.col("k") >= 2)
    )
    out["n_players_two_clips_with_start"] = both.height
    out["n_players_both_observed"] = int((both["obs"] == 2).sum())
    out["n_players_one_observed"] = int((both["obs"] == 1).sum())
    out["n_players_none_observed"] = int((both["obs"] == 0).sum())
    rest = (
        f2.group_by("nfl_id")
        .agg(pl.len().alias("k"), pl.col("rest_start").sum().alias("r"))
        .filter(pl.col("k") >= 2)
    )
    out["n_players_both_rest_start"] = int((rest["r"] == 2).sum())
    out["n_players_one_rest_start"] = int((rest["r"] == 1).sum())
    out["n_players_none_rest_start"] = int((rest["r"] == 0).sum())
    return out


def main() -> None:
    meta = loadMeta()
    clips = loadClips(meta)
    outcomes = outcomeTable()
    cls_of = dict(zip(meta["nfl_id"].to_list(), meta["draft_year"].to_list(), strict=True))
    years = sorted(set(cls_of.values()))

    evals: list[dict[str, Any]] = []
    ids_of: dict[int, list[int]] = {}
    shares: dict[str, Any] = {}
    side_pairing: dict[str, Any] = {}
    idx = 0

    for pop in POPS:
        for group in GROUPS:
            gm = meta.filter(pl.col("combine_position") == group)
            if pop == "drafted":
                gm = gm.filter(pl.col("drafted"))
            gids = gm["nfl_id"].to_list()
            gmeta = gm.select("nfl_id", "draft_year", *DRILL_COV)
            tag = f"{pop}|{group}"
            shares[f"{tag}|{FORTY}"] = startShares(clips, FORTY, gids)
            shares[f"{tag}|{DRILL_OF[group]}"] = startShares(clips, DRILL_OF[group], gids)

            # Part 1: forty
            fc = clips.filter((pl.col("drill_name") == FORTY) & pl.col("nfl_id").is_in(gids))
            ok_fc = fc.filter(pl.col("ok"))
            diag = {
                "median_peak_accel_s0_ge_1": float(
                    ok_fc.filter(pl.col("moving0"))["peak_accel_1p5s"].median()
                ),
                "median_peak_accel_s0_lt_1": float(
                    ok_fc.filter(~pl.col("moving0"))["peak_accel_1p5s"].median()
                ),
                "median_peak_accel_rest_start": float(
                    ok_fc.filter(pl.col("rest_start"))["peak_accel_1p5s"].median()
                ),
                "median_peak_accel_not_rest_start": float(
                    ok_fc.filter(~pl.col("rest_start"))["peak_accel_1p5s"].median()
                ),
            }
            shares[f"{tag}|{FORTY}"].update(diag)
            variants = {
                "all_clips": pairWide(fc, "peak_accel_1p5s", "ord"),
                "s0_lt_1": pairWide(
                    subsetRerank(fc, ~pl.col("moving0")), "peak_accel_1p5s", "ord2"
                ),
                "rest_start": pairWide(
                    subsetRerank(fc.filter(pl.col("ok")), pl.col("rest_start")),
                    "peak_accel_1p5s",
                    "ord2",
                ),
            }
            for var in FORTY_VARIANTS:
                idx += 1
                rng = np.random.default_rng([SEED, idx])
                w = variants[var].join(gmeta, on="nfl_id")
                cell, ids = reliabilityCell(w, FORTY_COV, "cc", rng, False)
                ids_of[len(evals)] = ids
                evals.append(
                    {
                        "part": "forty",
                        "population": pop,
                        "group": group,
                        "drill": FORTY,
                        "feature": "peak_accel_1p5s",
                        "variant": var,
                        "covariates": FORTY_COV,
                        **cell,
                    }
                )

            # Part 2: position drill
            drill = DRILL_OF[group]
            dc = clips.filter((pl.col("drill_name") == drill) & pl.col("nfl_id").is_in(gids))
            f2 = dc.filter(pl.col("ord") <= 2)
            if group == "OL":
                shares[f"{tag}|{drill}"]["share_x_dominant_axis_first2"] = float(
                    (f2.filter(pl.col("ok"))["dom_axis"] == "x").mean()
                )
            sp = f2.group_by("nfl_id").agg(pl.col("side").sort_by("ord").alias("sd"))
            both = sp.filter(pl.col("sd").list.len() == 2)
            neg_then_pos = both.filter(
                (pl.col("sd").list.get(0) == "neg_y") & (pl.col("sd").list.get(1) == "pos_y")
            ).height
            opposite = both.filter(pl.col("sd").list.get(0) != pl.col("sd").list.get(1)).height
            side_pairing[tag] = {
                "drill": drill,
                "n_players_two_reps": both.height,
                "n_opposite_sides": opposite,
                "n_rep1_neg_y_rep2_pos_y": neg_then_pos,
                "share_rep1_neg_y": float(
                    (f2.filter(pl.col("ord") == 1)["side"] == "neg_y").mean()
                ),
                "share_rep2_pos_y": float(
                    (f2.filter(pl.col("ord") == 2)["side"] == "pos_y").mean()
                ),
            }
            for feat in DRILL_FEATS[group]:
                for scope in DRILL_SCOPES:
                    if scope == "all_reps":
                        wide = pairWide(dc, feat, "ord")
                    else:
                        wide = pairWide(
                            subsetRerank(dc.filter(pl.col("ok")), pl.col("rest_start")),
                            feat,
                            "ord2",
                        )
                    wide = wide.join(gmeta, on="nfl_id")
                    for mode in ("cc", "mi"):
                        idx += 1
                        rng = np.random.default_rng([SEED, idx])
                        cell, ids = reliabilityCell(wide, DRILL_COV, mode, rng, True)
                        ids_of[len(evals)] = ids
                        evals.append(
                            {
                                "part": "drill",
                                "population": pop,
                                "group": group,
                                "drill": drill,
                                "feature": feat,
                                "variant": f"{scope}_{mode}",
                                "covariates": DRILL_COV,
                                **cell,
                            }
                        )

    # Part 3 and 4: overlap and true r needed
    pairs: list[dict[str, Any]] = []
    for i, e in enumerate(evals):
        ids = set(ids_of[i])
        e["n_players_by_class"] = {str(y): sum(cls_of[p] == y for p in ids) for y in years}
        if not ids:
            continue
        for (grp, pop, metric), o in sorted(outcomes.items()):
            if grp != e["group"] or pop != e["population"]:
                continue
            both = sorted(ids & set(o["ids"]))
            n = len(both)
            k_full = 1 + len(e["design_columns"])
            rel_f = e.get("resid_mean_of_2")
            ci_f = e.get("resid_mean_of_2_ci95") or [None, None]
            row: dict[str, Any] = {
                "population": pop,
                "group": grp,
                "part": e["part"],
                "drill": e["drill"],
                "feature": e["feature"],
                "variant": e["variant"],
                "feature_passes_gate": e["passes_gate"],
                "feature_rel_mean_of_2": rel_f,
                "outcome": metric,
                "outcome_rel": o["sb"],
                "outcome_rel_ci95": o["sb_ci95"],
                "outcome_passes_gate": bool(o["sb"] >= OUT_GATE),
                "n_feature_set": len(ids),
                "n_outcome_set": o["n_ids"],
                "n_overlap": n,
                "n_overlap_by_class": {str(y): sum(cls_of[p] == y for p in both) for y in years},
                "k_baseline_covariates": k_full,
            }
            row.update(trueRNeeded(n, k_full, rel_f, o["sb"]))
            for a in Z_ALPHA:
                lo = trueRNeeded(n, k_full, ci_f[1], o["sb"])[f"true_r_needed_alpha_{a}"]
                hi = trueRNeeded(n, k_full, ci_f[0], o["sb"])[f"true_r_needed_alpha_{a}"]
                row[f"true_r_needed_alpha_{a}_over_feature_rel_ci"] = [lo, hi]
            k3 = trueRNeeded(n, K_VIABILITY_MAP, rel_f, o["sb"])
            row["true_r_needed_alpha_0.05_k3"] = k3["true_r_needed_alpha_0.05"]
            row["true_r_needed_alpha_0.005_k3"] = k3["true_r_needed_alpha_0.005"]
            row["pair_passes_both_gates"] = bool(e["passes_gate"] and row["outcome_passes_gate"])
            pairs.append(row)

    out_meta = {
        f"{g}|{p}|{m}": {k: v for k, v in o.items() if k != "ids"}
        for (g, p, m), o in sorted(outcomes.items())
    }
    n_pass = sum(e["passes_gate"] for e in evals)
    payload = {
        "question": (
            "Do the Kick-Slide (OL) and Get-Off (DL) Combine features, and the real position "
            "drills, repeat beyond the stopwatch as used, and could they be linked to a game outcome?"
        ),
        "hard_rule": (
            "No game metric or performance value is joined to any Combine feature. Game data gives "
            "id sets only; outcome reliabilities are read from results/ol-metrics.json and "
            "results/viability-game.json."
        ),
        "seed": SEED,
        "n_boot": N_BOOT,
        "gate": {"feature_mean_of_2_resid_icc": GATE, "outcome_split_half_sb": OUT_GATE},
        "method": __doc__,
        "outcome_id_sets": out_meta,
        "start_shares": shares,
        "drill_side_pairing": side_pairing,
        "evaluations": evals,
        "pairs": pairs,
        "counts": {
            "evaluations": len(evals),
            "evaluations_passing_gate": n_pass,
            "pairs": len(pairs),
            "pairs_passing_both_gates": sum(p["pair_passes_both_gates"] for p in pairs),
        },
    }
    path = writeResults("lineman-angles-check", vc.cleanValue(payload))
    print(f"wrote {path.name}: {len(evals)} evaluations, {n_pass} pass, {len(pairs)} pairs")
    bad = [k for k, v in out_meta.items() if not v["count_matches_results_file"]]
    print("outcome id counts match results files:", not bad, bad)
    for e in evals:
        if e["population"] != "drafted" or not (
            e["variant"] in ("all_clips", "s0_lt_1", "rest_start", "all_reps_cc")
        ):
            continue
        r = e.get("resid_mean_of_2")
        print(
            f"{e['group']} {e['feature']}/{e['variant']} n2={e['n_two_attempts']} nr={e['n_resid']} "
            f"raw={e.get('raw_icc21', float('nan')):.2f} res={e.get('resid_icc21', float('nan')):.2f} "
            f"m2={'NA' if r is None else f'{r:.2f}'} pass={e['passes_gate']}"
        )
    print("pairs passing both gates:", payload["counts"]["pairs_passing_both_gates"])


if __name__ == "__main__":
    main()
