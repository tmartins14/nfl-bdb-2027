"""VSRP / Z-Range Stage 0: counts and one outcome-blind cut.

Spec: docs/task-history/2026-11-11-vsrp-zrange-prereg.md, "Stages" item 1.
Reads `cushion` only for is-null and tracking x only at ball_snap. No cushion value, outcome,
reliability or Combine measurement is computed or joined to anything.
"""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import polars as pl

from bowl.paths import rawDataDir
from bowl.results import writeResults

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("phase_c_audit_repro", HERE / "phase_c_audit_repro.py")
_audit = importlib.util.module_from_spec(_spec)
sys.modules["phase_c_audit_repro"] = _audit
_spec.loader.exec_module(_audit)
attemptFeatures = _audit.attemptFeatures

RAW = rawDataDir()
SEASONS = (2023, 2024, 2025)
SLOT_OUT = ["WR", "SLOT_WR"]
MIN_CUSH, MIN_ATT, MIN_HALF, MIN_Z = 50, 2, 20, 100
KILL_N = 45
BIN, HIST_MAX = 0.1, 4.0
TROUGH_LO, TROUGH_HI, FALLBACK, CLEAR_FRAC = 0.5, 2.0, 1.0, 0.7
PAST_LINE_LIMIT = 0.05


def scan(name: str) -> pl.LazyFrame:
    """Lazy-scan a raw CSV, reading the string NA as null."""
    return pl.scan_csv(RAW / name, null_values=["NA"], infer_schema_length=20000)


def r6(x):
    """Round floats (recursively) to 6 decimals."""
    if isinstance(x, float):
        return round(x, 6)
    if isinstance(x, dict):
        return {k: r6(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [r6(v) for v in x]
    return x


def byClass(df: pl.DataFrame) -> dict:
    """Player counts per draft class (df has draft_year, one row per player)."""
    rows = df.group_by("draft_year", maintain_order=True).len().sort("draft_year").rows()
    return {str(int(k)): int(v) for k, v in rows}


def losX(df: pl.DataFrame) -> pl.DataFrame:
    """Add los_x (line of scrimmage on the 0-120 tracking axis) and the offence's direction sign.

    Offence moving right: own goal line at x=10, so own half -> 10 + yardline_number and
    opponent half -> 110 - yardline_number. Offence moving left mirrors this around 60.
    yardline_side == possession_team means the ball is in the offence's own half.
    """
    own = pl.col("yardline_side") == pl.col("possession_team")
    right = pl.col("play_direction") == "right"
    yl = pl.col("yardline_number").cast(pl.Float64)
    los_right = pl.when(own).then(10 + yl).otherwise(110 - yl)
    los_left = pl.when(own).then(110 - yl).otherwise(10 + yl)
    return df.with_columns(
        pl.when(right).then(los_right).otherwise(los_left).alias("los_x"),
        pl.when(right).then(1.0).otherwise(-1.0).alias("sign"),
    )


def chooseCut(counts: np.ndarray, centers: np.ndarray) -> dict:
    """Trough between the two peaks of the depth histogram (see CLEAR rule in the output)."""
    sm = np.convolve(counts.astype(float), np.ones(3) / 3, mode="same")  # 3-bin moving mean
    win = np.where((centers >= TROUGH_LO) & (centers <= TROUGH_HI))[0]
    t = int(win[np.argmin(sm[win])])
    left, right = sm[:t], sm[t + 1:]
    pk_l, pk_r = (float(left.max()) if len(left) else np.nan), (float(right.max()) if len(right) else np.nan)
    at_edge = bool(t in (win[0], win[-1]))
    smaller = min(pk_l, pk_r)
    clear = bool((not at_edge) and sm[t] < CLEAR_FRAC * smaller)
    return {
        "trough_center_yd": float(centers[t]), "trough_smoothed_count": float(sm[t]),
        "trough_raw_count": int(counts[t]),
        "left_peak_smoothed": pk_l, "left_peak_center_yd": float(centers[int(np.argmax(left))]) if len(left) else None,
        "right_peak_smoothed": pk_r,
        "right_peak_center_yd": float(centers[t + 1 + int(np.argmax(right))]) if len(right) else None,
        "trough_at_window_edge": at_edge, "trough_over_smaller_peak": float(sm[t] / smaller) if smaller else None,
        "clear": clear, "cut_yd": float(centers[t]) if clear else FALLBACK,
    }


def main() -> None:
    """Run Stage 0 and write results/vsrp-stage0.json."""
    games = scan("games.csv").filter(pl.col("season_type") == "REG").select("game_id", "season", "week").collect()
    cr = pl.read_csv(RAW / "combine_results.csv", null_values=["NA"], columns=["nfl_id", "draft_year", "combine_position"])
    drafted = (
        pl.read_csv(RAW / "players.csv", null_values=["NA"], columns=["nfl_id", "draft_overall_pick"])
        .filter(pl.col("draft_overall_pick").is_not_null()).select("nfl_id")
    )
    pop = cr.join(drafted, on="nfl_id").sort("nfl_id")
    wr = pop.filter(pl.col("combine_position") == "WR")
    wr_ids = sorted(wr["nfl_id"].to_list())
    db_ids = sorted(pop.filter(pl.col("combine_position") == "DB")["nfl_id"].to_list())
    out: dict = {"stage": 0, "season_type": "REG", "population_drafted_combine_wr": len(wr_ids)}

    # ---- player_play rows for drafted WR + DB, REG, not nullified
    pp = (
        scan("player_play.csv")
        .filter(pl.col("nfl_id").is_in(wr_ids + db_ids) & (pl.col("play_nullified_by_penalty") != "Y"))
        .select("game_id", "play_id", "nfl_id", "lined_up_position", "route_ran", "cushion", "in_motion_at_ball_snap",
                "possession_team", "yardline_side", "yardline_number", "play_direction")
        .join(games.lazy(), on="game_id")
        .collect()
    )
    # DB info only: non-null cushion row counts
    dbc = (pp.filter(pl.col("nfl_id").is_in(db_ids) & pl.col("cushion").is_not_null())
           .group_by("nfl_id", maintain_order=True).len())
    out["db_info"] = {"drafted_combine_db": len(db_ids), "db_ge50_nonnull_cushion_rows": int((dbc["len"] >= MIN_CUSH).sum())}

    w = pp.filter(pl.col("nfl_id").is_in(wr_ids) & pl.col("route_ran").is_not_null())
    out["wr_route_snaps"] = w.height
    w = w.with_columns((pl.col("week") % 2 == 1).alias("odd")).join(wr.select("nfl_id", "draft_year"), on="nfl_id")

    # ---- forty attempts (same definition as phase_c_angle_vsp.py)
    trk = pl.read_csv(RAW / "combine_tracking.csv", null_values=["NA"])
    forty = trk.filter(pl.col("drill_name") == "FORTY_YARD_DASH")
    arows = []
    for (pid, att), g in sorted(forty.group_by(["nfl_id", "attempt"], maintain_order=True), key=lambda kv: kv[0]):
        f = attemptFeatures(g)
        if f["ok"] and np.isfinite(f["top_speed"]):
            arows.append({"nfl_id": pid, "attempt": int(att)})
    af = pl.DataFrame(arows, schema={"nfl_id": pl.Int64, "attempt": pl.Int64})
    nat = af.group_by("nfl_id", maintain_order=True).len().filter(pl.col("len") >= MIN_ATT)
    forty_ids = set(nat["nfl_id"].to_list()) & set(wr_ids)

    # ---- 1. R1
    c = w.filter(pl.col("lined_up_position").is_in(SLOT_OUT) & pl.col("cushion").is_not_null())
    pc = (
        c.group_by("nfl_id", maintain_order=True)
        .agg(pl.len().alias("n"), pl.col("odd").sum().alias("n_odd"), (~pl.col("odd")).sum().alias("n_even"))
        .sort("nfl_id").join(wr.select("nfl_id", "draft_year"), on="nfl_id")
    )
    a = pc.filter(pl.col("n") >= MIN_CUSH)
    b = wr.filter(pl.col("nfl_id").is_in(sorted(forty_ids)))
    both = a.filter(pl.col("nfl_id").is_in(sorted(forty_ids)))
    halves = both.filter((pl.col("n_odd") >= MIN_HALF) & (pl.col("n_even") >= MIN_HALF))
    out["r1"] = {
        "ge50_cushion_snaps": a.height, "ge50_cushion_snaps_by_class": byClass(a),
        "ge2_tracked_forty_attempts": b.height, "ge2_tracked_forty_by_class": byClass(b),
        "both": both.height, "both_by_class": byClass(both), "kill_n": KILL_N, "dead_if_below_kill_n": bool(both.height < KILL_N),
        "both_and_ge20_each_oddeven_half": halves.height,
        "snaps_used_by_both_players": int(both["n"].sum()),
        "median_snaps_both_players": float(both["n"].median()),
        "note": "forty attempts = attemptFeatures ok and finite top_speed, per (nfl_id, attempt); no official-forty/pick/NGS filter applied",
    }

    # ---- 2. Z-Range
    z = w.filter(pl.col("in_motion_at_ball_snap").fill_null(True).not_())
    zc = (z.group_by("nfl_id", maintain_order=True).len().sort("nfl_id")
          .join(wr.select("nfl_id", "draft_year"), on="nfl_id").filter(pl.col("len") >= MIN_Z))
    out["z_range"] = {
        "route_snaps_after_motion_drop": z.height, "dropped_motion_true_or_null": w.height - z.height,
        "ge100_route_snaps": zc.height, "ge100_by_class": byClass(zc),
    }

    # ---- 3. Z1
    pcr = trk.filter(pl.col("drill_name").is_in(["POST_CORNER_ROUTE_LEFT", "POST_CORNER_ROUTE_RIGHT"])
                     & pl.col("nfl_id").is_in(wr_ids))
    per = (
        pcr.with_columns(pl.col("time").str.to_datetime().alias("t"))
        .group_by("nfl_id", "drill_name", maintain_order=True)
        .agg(pl.col("attempt").n_unique().alias("n_att"), pl.col("t").min().alias("t0"))
        .sort("nfl_id", "drill_name")
    )
    lft = per.filter(pl.col("drill_name").str.ends_with("LEFT")).select("nfl_id", pl.col("n_att").alias("nl"), pl.col("t0").alias("tl"))
    rgt = per.filter(pl.col("drill_name").str.ends_with("RIGHT")).select("nfl_id", pl.col("n_att").alias("nr"), pl.col("t0").alias("tr"))
    lr = lft.join(rgt, on="nfl_id").sort("nfl_id")
    clips = pcr.group_by("drill_name", maintain_order=True).agg(pl.struct("nfl_id", "attempt").n_unique().alias("c")).sort("drill_name")
    out["z1"] = {
        "wr_with_left": lft.height, "wr_with_right": rgt.height, "wr_with_both": lr.height,
        "attempts_per_side_left": {str(int(k)): int(v) for k, v in lr["nl"].value_counts().sort("nl").rows()},
        "attempts_per_side_right": {str(int(k)): int(v) for k, v in lr["nr"].value_counts().sort("nr").rows()},
        "clips_total_by_side_drafted_wr": {k: int(v) for k, v in clips.rows()},
        "clips_total_both_sides_players": int(lr["nl"].sum() + lr["nr"].sum()),
        "share_left_first": float((lr["tl"] < lr["tr"]).mean()),
        "n_left_first": int((lr["tl"] < lr["tr"]).sum()), "n_right_first": int((lr["tl"] > lr["tr"]).sum()),
        "n_same_first_timestamp": int((lr["tl"] == lr["tr"]).sum()),
    }

    # ---- 4. ball_snap frames
    ev = []
    for s in SEASONS:
        ev.append(
            pl.scan_csv(RAW / f"game_tracking_{s}.csv", null_values=["NA"])
            .filter((pl.col("event") == "ball_snap") & pl.col("nfl_id").is_in(wr_ids))
            .select("game_id", "play_id", "nfl_id", "x").collect()
        )
    ev = pl.concat(ev).group_by("game_id", "play_id", "nfl_id", maintain_order=True).agg(
        pl.col("x").first(), pl.len().alias("n_frames")).sort("game_id", "play_id", "nfl_id")
    wk = w.join(ev, on=["game_id", "play_id", "nfl_id"], how="left")
    have = wk.filter(pl.col("x").is_not_null())
    r1rows = wk.filter(pl.col("lined_up_position").is_in(SLOT_OUT))
    out["snap_frames"] = {
        "wr_route_snaps": wk.height, "with_ball_snap_frame": have.height,
        "share_with_ball_snap_frame": have.height / wk.height,
        "r1_alignment_snaps_share_with_frame": float(r1rows["x"].is_not_null().mean()),
        "multi_frame_snaps": int((ev["n_frames"] > 1).sum()),
        "share_by_lined_up_position": {k: float(v) for k, v in
                                       wk.group_by("lined_up_position", maintain_order=True).agg(pl.col("x").is_not_null().mean())
                                       .sort("lined_up_position").rows()},
    }

    # ---- 5. snap depth
    d = losX(have.filter(pl.col("play_direction").is_not_null() & pl.col("yardline_number").is_not_null()
                         & pl.col("yardline_side").is_not_null()))
    d = d.with_columns(((pl.col("los_x") - pl.col("x")) * pl.col("sign")).alias("depth"))
    sl = d.filter(pl.col("lined_up_position").is_in(SLOT_OUT))
    san = {"n_snaps_depth": d.height, "n_dropped_missing_line_inputs": have.height - d.height}
    for pos in SLOT_OUT:
        s = d.filter(pl.col("lined_up_position") == pos)["depth"]
        san[f"median_depth_{pos}"] = float(s.median())
        san[f"share_depth_lt_minus1_{pos}"] = float((s < -1).mean())
    past = float((sl["depth"] < -1).mean())
    san["share_depth_lt_minus1_wr_slot"] = past
    san["convention"] = "right: own goal x=10, left: own goal x=110; own half iff yardline_side == possession_team; depth=(los_x-x)*sign"
    out["snap_depth_sanity"] = san
    if past > PAST_LINE_LIMIT:
        out["stopped"] = f"share past line {past:.3f} > {PAST_LINE_LIMIT}; convention suspect; no histogram or cut"
        path = writeResults("vsrp-stage0", r6(out))
        print("STOP wrote", path, "share past line", round(past, 3))
        return

    wd = d.filter(pl.col("lined_up_position") == "WR")["depth"].to_numpy()
    edges = np.round(np.arange(0, HIST_MAX + BIN / 2, BIN), 6)
    counts, _ = np.histogram(wd, bins=edges)
    centers = (edges[:-1] + edges[1:]) / 2
    cut = chooseCut(counts, centers)
    out["snap_depth_cut"] = {
        "population": "lined_up_position == WR route snaps with ball_snap frame, depth in [0, 4) yd",
        "n_outside_wr_snaps": len(wd), "n_in_hist_range": int(counts.sum()),
        "n_below_0": int((wd < 0).sum()), "n_at_or_above_4": int((wd >= HIST_MAX).sum()),
        "bin_width_yd": BIN, "bin_left_edges": edges[:-1].tolist(), "counts": counts.tolist(),
        "rule": "3-bin moving mean of counts; trough = argmin over bin centres in [0.5, 2.0]; peaks = max smoothed count on each side of trough",
        "clear_definition": f"trough not at a window edge AND smoothed trough count < {CLEAR_FRAC} * smaller peak; else fall back to {FALLBACK} yd",
        **cut,
    }
    path = writeResults("vsrp-stage0", r6(out))
    print("wrote", path)
    r1, z1, sf, sc = out["r1"], out["z1"], out["snap_frames"], out["snap_depth_cut"]
    print("R1 cush>=50:", r1["ge50_cushion_snaps"], "| forty>=2:", r1["ge2_tracked_forty_attempts"], "| both:", r1["both"], "| halves>=20:", r1["both_and_ge20_each_oddeven_half"])
    print("Z-Range >=100:", out["z_range"]["ge100_route_snaps"], out["z_range"]["ge100_by_class"])
    print("Z1 both sides:", z1["wr_with_both"], "| left first:", round(z1["share_left_first"], 3))
    print("snap frame share:", round(sf["share_with_ball_snap_frame"], 4), "| past line:", round(past, 4),
          "| median depth WR/SLOT:", round(san["median_depth_WR"], 2), round(san["median_depth_SLOT_WR"], 2))
    print("cut:", sc["cut_yd"], "clear:", sc["clear"], "| DB>=50:", out["db_info"]["db_ge50_nonnull_cushion_rows"])


if __name__ == "__main__":
    main()
