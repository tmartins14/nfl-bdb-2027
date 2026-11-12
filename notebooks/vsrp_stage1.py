"""VSRP / Z-Range Stage 1: reliability and feature gates (no Combine-to-outcome link).

Spec: docs/task-history/2026-11-11-vsrp-zrange-prereg.md ("Shared rules", "R1 VSRP settings",
"Z-Range settings", Stage 1). HARD RULE: no game outcome (cushion, Z-Range) is joined to any Combine
feature (top speed, forty, braking, NGS, pick). Only counts of non-null covariates are taken for R1.
Z1 uses Combine data only. No R1/Z1 effect and no null-share-vs-speed check is computed here.

Helpers sb, dummies, olsResidual, splitReliability are copied from phase_c_vsp_outcome.py (that file
runs on import, so it cannot be imported). Population, line-of-scrimmage convention and forty
attempts come from vsrp_stage0.py.
"""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import polars as pl

from bowl.results import writeResults

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("vsrp_stage0", HERE / "vsrp_stage0.py")
_s0 = importlib.util.module_from_spec(_spec)
sys.modules["vsrp_stage0"] = _s0
_spec.loader.exec_module(_s0)
RAW, SEASONS, SLOT_OUT = _s0.RAW, _s0.SEASONS, _s0.SLOT_OUT
scan, r6, losX, attemptFeatures = _s0.scan, _s0.r6, _s0.losX, _s0.attemptFeatures

SEED = 20261111
N_BOOT = 2000
FLOOR, Z1_GATE = 0.3, 0.6
MIN_ROWS, MIN_HALF = 50, 20
MIN_Z, MIN_Z_HALF = 100, 40  # per-half minimum fixed before any Z-Range value was computed
MIN_ROOM = 20  # snaps for a room-mate to enter the team-season room mean (descriptive version only)
OFF_LINE_YD = 1.0
BUCKET = {"WR": "Outside", "SLOT_WR": "Slot", "TE": "Tight", "RB": "Tight", "FB": "Tight"}
BREAK_FRAC, SMOOTH_HALF, POST_FRAMES, DT = 0.8, 2, 10, 0.1
SIDES = ("LEFT", "RIGHT")


def sb(x):
    """Spearman-Brown step-up for a split-half correlation."""
    return 2 * x / (1 + x)


def dummies(df: pl.DataFrame, col: str) -> np.ndarray:
    """Treatment-coded dummies (first level dropped) as a float array."""
    d = df.select(pl.col(col).cast(pl.Utf8)).to_dummies()
    return d.select(d.columns[1:]).to_numpy().astype(float)


def olsResidual(y: np.ndarray, X: np.ndarray) -> tuple[np.ndarray, float]:
    """OLS with intercept via lstsq. Returns residuals and R^2."""
    A = np.column_stack([np.ones(len(y)), X])
    beta, *_ = np.linalg.lstsq(A, y, rcond=None)
    res = y - A @ beta
    return res, float(1 - res.var() / y.var())


def splitReliability(a: np.ndarray, b: np.ndarray, seed: int = SEED) -> dict:
    """Pearson r between halves, Spearman-Brown corrected, player-bootstrap CI."""
    rng = np.random.default_rng(seed)
    n = len(a)
    r = float(np.corrcoef(a, b)[0, 1])
    boots = np.empty(N_BOOT)
    for i in range(N_BOOT):
        idx = rng.integers(0, n, n)
        boots[i] = np.corrcoef(a[idx], b[idx])[0, 1]
    lo, hi = np.nanpercentile(sb(boots), [2.5, 97.5])
    return {"n_players": n, "raw_r": r, "spearman_brown_r": float(sb(r)),
            "spearman_brown_ci95": [float(lo), float(hi)], "n_boot_nan": int(np.isnan(boots).sum())}


def gateFields(rel: dict, floor: float) -> dict:
    """Add pass/fail fields (point estimate vs floor, plus whether the CI lower bound clears it)."""
    return {**rel, "floor": floor, "pass_at_floor": bool(rel["spearman_brown_r"] >= floor),
            "ci_lower_above_floor": bool(rel["spearman_brown_ci95"][0] >= floor)}


# ---------------------------------------------------------------------------------------------
# Population and forty attempts
# ---------------------------------------------------------------------------------------------
def population() -> tuple[pl.DataFrame, pl.DataFrame]:
    """Drafted Combine WRs (nfl_id, draft_year, covariates) and the games table."""
    games = (scan("games.csv").filter(pl.col("season_type") == "REG")
             .select("game_id", "season", "week", "home_team_abbr", "visitor_team_abbr").collect())
    cr = pl.read_csv(RAW / "combine_results.csv", null_values=["NA"],
                     columns=["nfl_id", "draft_year", "combine_position", "combine_height", "combine_weight",
                              "forty", "ngs_athleticism_score"])
    pk = pl.read_csv(RAW / "players.csv", null_values=["NA"], columns=["nfl_id", "draft_overall_pick"]).filter(
        pl.col("draft_overall_pick").is_not_null())
    wr = cr.join(pk, on="nfl_id").filter(pl.col("combine_position") == "WR").sort("nfl_id")
    return wr, games


def fortyIds(wr_ids: list[int]) -> set[int]:
    """Drafted WRs with >= 2 tracked forty attempts (same definition as Stage 0)."""
    trk = pl.read_csv(RAW / "combine_tracking.csv", null_values=["NA"]).filter(pl.col("drill_name") == "FORTY_YARD_DASH")
    rows = []
    for (pid, att), g in sorted(trk.group_by(["nfl_id", "attempt"], maintain_order=True), key=lambda kv: kv[0]):
        f = attemptFeatures(g)
        if f["ok"] and np.isfinite(f["top_speed"]):
            rows.append({"nfl_id": pid, "attempt": int(att)})
    af = pl.DataFrame(rows, schema={"nfl_id": pl.Int64, "attempt": pl.Int64})
    nat = af.group_by("nfl_id", maintain_order=True).len().filter(pl.col("len") >= _s0.MIN_ATT)
    return set(nat["nfl_id"].to_list()) & set(wr_ids)


# ---------------------------------------------------------------------------------------------
# Cushion reliability (R1 outcome gate)
# ---------------------------------------------------------------------------------------------
def cushionRows(games: pl.DataFrame) -> pl.DataFrame:
    """All players' REG, non-nullified, route, WR/SLOT_WR, non-null cushion rows with context columns."""
    pp = (
        scan("player_play.csv")
        .filter((pl.col("play_nullified_by_penalty") != "Y") & pl.col("route_ran").is_not_null()
                & pl.col("lined_up_position").is_in(SLOT_OUT) & pl.col("cushion").is_not_null())
        .select("game_id", "play_id", "nfl_id", "team_abbr", "lined_up_position", "cushion", "quarter", "down",
                "yards_to_go", "possession_team", "yardline_side", "yardline_number", "pre_snap_home_score",
                "pre_snap_visitor_score", "play_direction", "receiver_alignment", "team_coverage_man_zone",
                "team_coverage_type", "in_motion_at_ball_snap")
        .join(games.lazy(), on="game_id").collect().sort("game_id", "play_id", "nfl_id")
    )
    ev = pl.concat([
        pl.scan_csv(RAW / f"game_tracking_{s}.csv", null_values=["NA"])
        .filter(pl.col("event") == "ball_snap").select("game_id", "play_id", "nfl_id", "x").collect()
        for s in SEASONS
    ])
    ev = ev.group_by("game_id", "play_id", "nfl_id", maintain_order=True).agg(pl.col("x").first()).sort(
        "game_id", "play_id", "nfl_id")
    pp = pp.join(ev, on=["game_id", "play_id", "nfl_id"], how="left")
    pp = losX(pp).with_columns(
        pl.when(pl.col("x").is_not_null() & pl.col("yardline_number").is_not_null() & pl.col("play_direction").is_not_null())
        .then((pl.col("los_x") - pl.col("x")) * pl.col("sign")).otherwise(None).alias("depth"))
    home = pl.col("possession_team") == pl.col("home_team_abbr")
    yte = (pl.when(pl.col("yardline_side") == pl.col("possession_team")).then(100 - pl.col("yardline_number"))
           .when(pl.col("yardline_side").is_not_null()).then(pl.col("yardline_number"))
           .when(pl.col("yardline_number") == 50).then(50).otherwise(None))
    return pp.with_columns(
        pl.when(pl.col("depth").is_null()).then(pl.lit("unknown")).when(pl.col("depth") > OFF_LINE_YD)
        .then(pl.lit("off")).otherwise(pl.lit("on")).alias("line"),
        pl.col("receiver_alignment").fill_null("unknown").alias("align"),
        pl.when(yte.is_null()).then(pl.lit("unknown")).when(yte <= 10).then(pl.lit("1-10")).when(yte <= 20)
        .then(pl.lit("11-20")).when(yte <= 50).then(pl.lit("21-50")).otherwise(pl.lit("51+")).alias("yte_bin"),
        pl.when(home).then(pl.col("pre_snap_home_score") - pl.col("pre_snap_visitor_score"))
        .otherwise(pl.col("pre_snap_visitor_score") - pl.col("pre_snap_home_score")).alias("score_diff"),
        pl.when(home).then(pl.col("visitor_team_abbr")).otherwise(pl.col("home_team_abbr")).alias("def_team"),
        pl.col("in_motion_at_ball_snap").cast(pl.Utf8).fill_null("unknown").alias("motion"),
        pl.col("team_coverage_man_zone").fill_null("unknown").alias("cov_mz"),
        pl.col("team_coverage_type").fill_null("unknown").alias("cov_type"),
        (pl.col("week") % 2 == 1).alias("odd"),
    ).with_columns(
        ((pl.col("quarter") == 4) & (-pl.col("score_diff") >= 9)).cast(pl.Int8).alias("prevent"),
        (pl.col("def_team") + "_" + pl.col("season").cast(pl.Utf8)).alias("def_ts"),
    )


def contextDesign(df: pl.DataFrame, kind: str) -> np.ndarray:
    """Design matrix for the primary context ('primary') or a sensitivity ('plus_coverage', 'no_alignment')."""
    cats = ["line", "yte_bin", "quarter", "motion", "def_ts", "down"]
    if kind != "no_alignment":
        cats += ["lined_up_position", "align"]
    if kind == "plus_coverage":
        cats += ["cov_mz", "cov_type"]
    num = np.column_stack([df["yards_to_go"].to_numpy().astype(float), df["score_diff"].to_numpy().astype(float),
                           df["prevent"].to_numpy().astype(float)])
    return np.column_stack([num] + [dummies(df, c) for c in cats])


def playerHalves(df: pl.DataFrame, resid: np.ndarray) -> pl.DataFrame:
    """Per-player counts and mean residual overall / odd / even weeks, drafted Combine WRs only."""
    t = df.with_columns(pl.Series("resid", resid))
    return (t.group_by("nfl_id", maintain_order=True)
            .agg(pl.len().alias("n"), pl.col("odd").sum().alias("n_odd"), (~pl.col("odd")).sum().alias("n_even"),
                 pl.col("resid").filter(pl.col("odd")).mean().alias("m_odd"),
                 pl.col("resid").filter(~pl.col("odd")).mean().alias("m_even"))
            .sort("nfl_id"))


def cushionGate(rows: pl.DataFrame, wr_ids: list[int], r1_ids: list[int]) -> dict:
    """Context fits (primary + two sensitivities) and split-half reliability on both populations."""
    out: dict = {"n_rows_context_fit": rows.height, "n_players_context_fit": int(rows["nfl_id"].n_unique()),
                 "share_rows_with_line_unknown": float((rows["line"] == "unknown").mean()),
                 "share_rows_with_yte_unknown": float((rows["yte_bin"] == "unknown").mean()),
                 "n_defense_team_seasons": int(rows["def_ts"].n_unique())}
    isw = rows["nfl_id"].is_in(wr_ids).to_numpy()
    for kind in ("primary", "plus_coverage", "no_alignment"):
        res, r2 = olsResidual(rows["cushion"].to_numpy().astype(float), contextDesign(rows, kind))
        ph = playerHalves(rows.filter(pl.Series(isw)), res[isw])
        pop = ph.filter((pl.col("n") >= MIN_ROWS) & (pl.col("n_odd") >= MIN_HALF) & (pl.col("n_even") >= MIN_HALF))
        r1 = pop.filter(pl.col("nfl_id").is_in(r1_ids))
        entry = {"context_r2": r2, "n_wr_with_ge50_rows": int((ph["n"] >= MIN_ROWS).sum())}
        for name, p in (("drafted_wr", pop), ("r1_47", r1)):
            rel = splitReliability(p["m_odd"].to_numpy(), p["m_even"].to_numpy())
            rel["median_rows"] = float(p["n"].median())
            entry[name] = gateFields(rel, FLOOR) if kind == "primary" else rel
        out[kind] = entry
    return out


# ---------------------------------------------------------------------------------------------
# Z-Range reliability
# ---------------------------------------------------------------------------------------------
def entropy3(counts: np.ndarray) -> float:
    """Normalised Shannon entropy over 3 buckets (log base 3); 0 if only one bucket is used."""
    n = counts.sum()
    p = counts[counts > 0] / n
    return 0.0 if len(p) <= 1 else float(-(p * np.log(p)).sum() / np.log(3))


def zRows(games: pl.DataFrame, wr_ids: list[int]) -> tuple[pl.DataFrame, dict]:
    """Drafted Combine WR non-motion route snaps with a bucket; counts of drops."""
    pp = (
        scan("player_play.csv")
        .filter(pl.col("nfl_id").is_in(wr_ids) & (pl.col("play_nullified_by_penalty") != "Y")
                & pl.col("route_ran").is_not_null())
        .select("game_id", "play_id", "nfl_id", "team_abbr", "lined_up_position", "in_motion_at_ball_snap")
        .join(games.lazy(), on="game_id").collect().sort("game_id", "play_id", "nfl_id")
    )
    z = pp.filter(pl.col("in_motion_at_ball_snap").fill_null(True).not_())
    other = z.filter(~pl.col("lined_up_position").is_in(list(BUCKET)) | pl.col("lined_up_position").is_null())
    z = z.filter(pl.col("lined_up_position").is_in(list(BUCKET))).with_columns(
        pl.col("lined_up_position").replace_strict(BUCKET).alias("bucket"), (pl.col("week") % 2 == 1).alias("odd"))
    info = {"route_snaps": pp.height, "dropped_motion_true_or_null": pp.height - z.height - other.height,
            "dropped_other_label": other.height,
            "other_labels": {str(k): int(v) for k, v in other.group_by("lined_up_position").len().sort("lined_up_position").rows()}}
    return z, info


def bucketCounts(df: pl.DataFrame) -> np.ndarray:
    """Counts in the fixed bucket order (Outside, Slot, Tight)."""
    vc = dict(df.group_by("bucket").len().rows())
    return np.array([vc.get(b, 0) for b in ("Outside", "Slot", "Tight")], dtype=float)


def zPlayers(z: pl.DataFrame) -> pl.DataFrame:
    """Per-player snap counts and Z-Range overall / odd / even."""
    rows = []
    for pid, g in sorted(z.group_by("nfl_id", maintain_order=True), key=lambda kv: kv[0][0]):
        o, e = g.filter(pl.col("odd")), g.filter(~pl.col("odd"))
        rows.append({"nfl_id": pid[0], "n": g.height, "n_odd": o.height, "n_even": e.height,
                     "z": entropy3(bucketCounts(g)),
                     "z_odd": entropy3(bucketCounts(o)) if o.height else float("nan"),
                     "z_even": entropy3(bucketCounts(e)) if e.height else float("nan")})
    return pl.DataFrame(rows).sort("nfl_id")


def roomAdjusted(z: pl.DataFrame, pop_ids: list[int]) -> tuple[np.ndarray, np.ndarray, list[int], int]:
    """Odd/even Z-Range minus the snap-weighted mean Z-Range of other Combine WRs in the same team-seasons."""
    ts = z.with_columns((pl.col("team_abbr") + "_" + pl.col("season").cast(pl.Utf8)).alias("ts"))
    pz = {}  # (ts, nfl_id) -> (n, Z) over the whole season
    for (t, pid), g in ts.group_by("ts", "nfl_id", maintain_order=True):
        if g.height >= MIN_ROOM:
            pz[(t, pid)] = entropy3(bucketCounts(g))
    a_o, a_e, kept, dropped = [], [], [], 0
    for pid in pop_ids:
        res = {}
        for half, flag in (("o", True), ("e", False)):
            g = ts.filter((pl.col("nfl_id") == pid) & (pl.col("odd") == flag))
            num = den = 0.0
            for t, n in g.group_by("ts").len().sort("ts").rows():
                others = [v for (tt, p), v in pz.items() if tt == t and p != pid]
                if others:
                    num += n * float(np.mean(others))
                    den += n
            res[half] = (bucketCounts(g), num / den if den else None)
        zo, zeh = entropy3(res["o"][0]), entropy3(res["e"][0])
        if res["o"][1] is None or res["e"][1] is None:
            dropped += 1
            continue
        a_o.append(zo - res["o"][1])
        a_e.append(zeh - res["e"][1])
        kept.append(pid)
    return np.array(a_o), np.array(a_e), kept, dropped


def zGate(games: pl.DataFrame, wr_ids: list[int]) -> dict:
    """Z-Range split-half reliability (primary) and team-season-room-adjusted version (descriptive)."""
    z, info = zRows(games, wr_ids)
    pz = zPlayers(z)
    ge100 = pz.filter(pl.col("n") >= MIN_Z)
    pop = ge100.filter((pl.col("n_odd") >= MIN_Z_HALF) & (pl.col("n_even") >= MIN_Z_HALF))
    rel = splitReliability(pop["z_odd"].to_numpy(), pop["z_even"].to_numpy())
    rel.update(median_snaps=float(pop["n"].median()))
    ao, ae, _kept, dropped = roomAdjusted(z, sorted(pop["nfl_id"].to_list()))
    adj = splitReliability(ao, ae)
    adj["n_dropped_no_room_mates"] = dropped
    return {
        "per_half_minimum_note": f"per-half minimum of {MIN_Z_HALF} snaps was fixed before any Z-Range value was computed; "
                                 "the pre-registration did not lock it",
        **info, "players_ge100_snaps": ge100.height, "players_ge100_and_ge40_each_half": pop.height,
        "bucket_share_all_snaps": {b: float((z["bucket"] == b).mean()) for b in ("Outside", "Slot", "Tight")},
        "primary": gateFields(rel, FLOOR),
        "room_adjusted_descriptive": {**adj, "room_rule": f"mean Z-Range of other drafted Combine WRs with >= {MIN_ROOM} "
                                      "non-motion snaps in the same team-season, snap-weighted over the player's team-seasons "
                                      "in that half; room Z uses the whole season; player dropped if he has no room-mate"},
    }


# ---------------------------------------------------------------------------------------------
# Z1 braking feature gate (Combine only)
# ---------------------------------------------------------------------------------------------
def smooth(s: np.ndarray) -> np.ndarray:
    """Centred 5-frame moving mean (shrunken windows at the clip edges)."""
    n = len(s)
    return np.array([s[max(0, i - SMOOTH_HALF): min(n, i + SMOOTH_HALF + 1)].mean() for i in range(n)])


def clipBraking(s: np.ndarray) -> dict:
    """Locked Z1 rule on one clip's speed series. Returns entry speed and braking, or ok=False."""
    sm = smooth(s)
    acc = np.gradient(sm, DT)
    peak = sm.max()
    for i in range(1, len(sm) - 1):
        if sm[i] > sm[i - 1] and sm[i] >= sm[i + 1] and sm[i] >= BREAK_FRAC * peak:
            win = acc[i + 1: i + 1 + POST_FRAMES]
            if len(win) == 0:
                return {"ok": False, "reason": "no_frames_after_break"}
            return {"ok": True, "entry": float(sm[i]), "braking": float(win.min()), "truncated": bool(len(win) < POST_FRAMES)}
    return {"ok": False, "reason": "no_break"}


def pooledFisher(rs: list[float], ns: list[int]) -> float:
    """n-weighted (n-3) Fisher-z pooled correlation."""
    w = np.array([n - 3 for n in ns], float)
    z = np.arctanh(np.clip(np.array(rs), -0.999999, 0.999999))
    return float(np.tanh((w * z).sum() / w.sum()))


def classRs(L: np.ndarray, R: np.ndarray, cls: np.ndarray) -> tuple[list[float], list[int]]:
    """Per-class correlations (classes with n > 3)."""
    rs, ns = [], []
    for c in sorted(set(cls.tolist())):
        m = cls == c
        if m.sum() > 3:
            rs.append(float(np.corrcoef(L[m], R[m])[0, 1]))
            ns.append(int(m.sum()))
    return rs, ns


def residualisedPooled(d: dict) -> tuple[float, float, float]:
    """Return (raw pooled r, residualised pooled r, pooled raw Pearson ignoring class) for arrays in d."""
    cov = np.column_stack([d["pick"], d["ngs"], d["h"], d["w"]])
    rl, _ = olsResidual(d["bl"], np.column_stack([cov, d["el"]]))
    rr, _ = olsResidual(d["br"], np.column_stack([cov, d["er"]]))
    rs, ns = classRs(rl, rr, d["cls"])
    rs0, ns0 = classRs(d["bl"], d["br"], d["cls"])
    return pooledFisher(rs0, ns0), pooledFisher(rs, ns), float(np.corrcoef(d["bl"], d["br"])[0, 1])


def z1Gate(wr: pl.DataFrame) -> dict:
    """Left-right reliability of braking, residualised on baseline + side entry speed, pooled across classes."""
    wr_ids = wr["nfl_id"].to_list()
    trk = (pl.read_csv(RAW / "combine_tracking.csv", null_values=["NA"])
           .filter((pl.col("entity_type") == "PLAYER") & pl.col("nfl_id").is_in(wr_ids)
                   & pl.col("drill_name").is_in([f"POST_CORNER_ROUTE_{s}" for s in SIDES])))
    clips, bad, trunc, n_clips = [], {}, 0, 0
    for (pid, drill, att), g in sorted(trk.group_by(["nfl_id", "drill_name", "attempt"], maintain_order=True), key=lambda kv: kv[0]):
        n_clips += 1
        f = clipBraking(g.sort("time")["s"].to_numpy().astype(float))
        if f["ok"]:
            trunc += int(f["truncated"])
            clips.append({"nfl_id": pid, "side": drill.split("_")[-1], "entry": f["entry"], "braking": f["braking"]})
        else:
            bad[f["reason"]] = bad.get(f["reason"], 0) + 1
    cl = pl.DataFrame(clips, schema={"nfl_id": pl.Int64, "side": pl.Utf8, "entry": pl.Float64, "braking": pl.Float64})
    ps = cl.group_by("nfl_id", "side", maintain_order=True).agg(
        pl.col("entry").mean(), pl.col("braking").mean(), pl.len().alias("k")).sort("nfl_id", "side")
    lft = ps.filter(pl.col("side") == "LEFT").select("nfl_id", pl.col("entry").alias("el"), pl.col("braking").alias("bl"))
    rgt = ps.filter(pl.col("side") == "RIGHT").select("nfl_id", pl.col("entry").alias("er"), pl.col("braking").alias("br"))
    both = lft.join(rgt, on="nfl_id").join(wr.select("nfl_id", "draft_year", "draft_overall_pick", "ngs_athleticism_score",
                                                    "combine_height", "combine_weight"), on="nfl_id").sort("nfl_id")
    cc = both.drop_nulls()
    d = {"pick": cc["draft_overall_pick"].to_numpy().astype(float), "ngs": cc["ngs_athleticism_score"].to_numpy(),
         "h": cc["combine_height"].to_numpy(), "w": cc["combine_weight"].to_numpy(),
         "el": cc["el"].to_numpy(), "er": cc["er"].to_numpy(), "bl": cc["bl"].to_numpy(), "br": cc["br"].to_numpy(),
         "cls": cc["draft_year"].to_numpy()}
    raw_pooled, res_pooled, raw_plain = residualisedPooled(d)
    rl, rr = _resid(d)
    rs, ns = classRs(rl, rr, d["cls"])
    rs0, ns0 = classRs(d["bl"], d["br"], d["cls"])

    rng = np.random.default_rng(SEED)
    classes = sorted(set(d["cls"].tolist()))
    idx_by = {c: np.where(d["cls"] == c)[0] for c in classes}
    boots, boots_raw = np.empty(N_BOOT), np.empty(N_BOOT)
    for i in range(N_BOOT):
        ix = np.concatenate([rng.choice(idx_by[c], len(idx_by[c]), replace=True) for c in classes])
        bd = {k: v[ix] for k, v in d.items()}
        try:
            with np.errstate(all="ignore"):
                r0, r1, _ = residualisedPooled(bd)
        except np.linalg.LinAlgError:
            r0 = r1 = np.nan
        boots_raw[i], boots[i] = sb(r0), sb(r1)
    nan_draws = int(np.isnan(boots).sum())
    lo, hi = np.nanpercentile(boots, [2.5, 97.5])
    lo0, hi0 = np.nanpercentile(boots_raw, [2.5, 97.5])
    sides = {s: {"clips": int(trk.filter(pl.col("drill_name") == f"POST_CORNER_ROUTE_{s}")
                                .select(pl.struct("nfl_id", "attempt").n_unique()).item())} for s in SIDES}
    return {
        "rule": "centred 5-frame moving mean of s (shrunken windows at clip edges); ds/dt = np.gradient(smoothed, 0.1); "
                "break = first interior local max (>prev, >=next) of smoothed s with s >= 0.8 * max smoothed s of the clip; "
                "entry = smoothed s at break; braking = min ds/dt over the 10 frames after break (fewer if clip ends); "
                "mean over attempts within side",
        "choices_not_fixed_by_prereg": [
            "clip peak = max of the smoothed series", "local max = strictly above previous frame, >= next frame",
            "edge frames of the smoothing window use the available frames",
            "braking window truncated at clip end is kept (counted)",
            "residualisation fit pooled over classes on the complete-case drafted WR set; the bootstrap refits it in each draw",
            "classes with n <= 3 would be excluded from pooling (none expected)"],
        "clips_total": n_clips, "clips_per_side": sides, "clips_ok": len(clips), "clips_dropped": bad,
        "clips_ok_with_truncated_post_window": trunc,
        "players_with_both_sides": both.height, "players_complete_covariates": cc.height,
        "players_dropped_missing_covariates": both.height - cc.height,
        "n_by_class": {str(int(c)): len(idx_by[c]) for c in classes},
        "attempts_per_side_in_complete_set_hist": {
            s: {str(int(k)): int(v) for k, v in ps.filter((pl.col("side") == s) & pl.col("nfl_id").is_in(cc["nfl_id"].implode()))["k"]
                .value_counts().sort("k").rows()} for s in SIDES},
        "residualised": {
            "per_class_r": {str(int(c)): float(r) for c, r in zip(sorted(c for c in classes if (d["cls"] == c).sum() > 3), rs)},
            "per_class_n": ns, "pooled_fisher_r": res_pooled, "spearman_brown_r": float(sb(res_pooled)),
            "spearman_brown_ci95": [float(lo), float(hi)], "n_boot_nan": nan_draws,
            "n_players": cc.height, "floor": Z1_GATE, "pass_at_floor": bool(sb(res_pooled) >= Z1_GATE),
            "ci_lower_above_floor": bool(lo >= Z1_GATE)},
        "raw_context_not_gated": {
            "per_class_r": {str(int(c)): float(r) for c, r in zip(sorted(c for c in classes if (d["cls"] == c).sum() > 3), rs0)},
            "per_class_n": ns0, "pooled_fisher_r": raw_pooled, "spearman_brown_r": float(sb(raw_pooled)),
            "spearman_brown_ci95": [float(lo0), float(hi0)], "pearson_ignoring_class": raw_plain},
    }


def _resid(d: dict) -> tuple[np.ndarray, np.ndarray]:
    """Residualised left and right braking for the point estimate."""
    cov = np.column_stack([d["pick"], d["ngs"], d["h"], d["w"]])
    rl, _ = olsResidual(d["bl"], np.column_stack([cov, d["el"]]))
    rr, _ = olsResidual(d["br"], np.column_stack([cov, d["er"]]))
    return rl, rr


# ---------------------------------------------------------------------------------------------
def main() -> None:
    """Run Stage 1 and write results/vsrp-stage1.json."""
    wr, games = population()
    wr_ids = wr["nfl_id"].to_list()
    out: dict = {"stage": 1, "season_type": "REG", "seed": SEED, "n_boot": N_BOOT,
                 "hard_rule": "no cushion or Z-Range value is joined to any Combine feature in this stage",
                 "population_drafted_combine_wr": len(wr_ids)}

    # ---- cushion rows and the 47
    rows = cushionRows(games)
    cw = rows.filter(pl.col("nfl_id").is_in(wr_ids)).group_by("nfl_id", maintain_order=True).len().filter(
        pl.col("len") >= MIN_ROWS)
    r1_ids = sorted(set(cw["nfl_id"].to_list()) & fortyIds(wr_ids))

    # ---- 1. complete cases (counts only)
    r1 = wr.filter(pl.col("nfl_id").is_in(r1_ids))
    cc = {"r1_players": r1.height, "has_draft_overall_pick": int(r1["draft_overall_pick"].is_not_null().sum()),
          "has_ngs_athleticism_score": int(r1["ngs_athleticism_score"].is_not_null().sum()),
          "has_official_forty": int(r1["forty"].is_not_null().sum()),
          "complete_all_three": int(r1.select(["draft_overall_pick", "ngs_athleticism_score", "forty"]).drop_nulls().height)}
    cc["kill_n"] = _s0.KILL_N
    cc["r1_dead"] = bool(cc["complete_all_three"] < _s0.KILL_N)
    out["r1_complete_cases"] = cc

    # ---- 2. cushion gate, 3. Z-Range gate, 4. Z1 gate
    out["cushion_gate"] = cushionGate(rows, wr_ids, r1_ids)
    out["z_range_gate"] = zGate(games, wr_ids)
    out["z1_gate"] = z1Gate(wr)
    out["sensitivity_choices_not_fixed_by_prereg"] = [
        "no_alignment context drops lined_up_position and receiver_alignment; on/off line is kept",
        "down is categorical", "yards-to-end-zone null (side and number unknown) gets an 'unknown' bin",
        "missing coverage fields in the plus_coverage context get an 'unknown' level",
        "r1_47 reliability also requires >= 20 rows in each half, like the full drafted-WR population"]

    path = writeResults("vsrp-stage1", r6(out))
    cg, zg, z1 = out["cushion_gate"], out["z_range_gate"], out["z1_gate"]
    print("wrote", path)
    print("R1 complete cases:", cc["complete_all_three"], "of", cc["r1_players"], "| dead:", cc["r1_dead"])
    p, q = cg["primary"], cg["primary"]["r1_47"]
    print(f"cushion ctx R2={p['context_r2']:.3f} | drafted WR n={p['drafted_wr']['n_players']} SB={p['drafted_wr']['spearman_brown_r']:.3f} "
          f"CI={[round(v, 3) for v in p['drafted_wr']['spearman_brown_ci95']]} pass={p['drafted_wr']['pass_at_floor']}")
    print(f"cushion r1_47 n={q['n_players']} SB={q['spearman_brown_r']:.3f} CI={[round(v, 3) for v in q['spearman_brown_ci95']]}")
    print(f"cushion sens: +cov SB={cg['plus_coverage']['drafted_wr']['spearman_brown_r']:.3f} "
          f"no-align SB={cg['no_alignment']['drafted_wr']['spearman_brown_r']:.3f}")
    zp = zg["primary"]
    print(f"Z-Range n={zp['n_players']} SB={zp['spearman_brown_r']:.3f} CI={[round(v, 3) for v in zp['spearman_brown_ci95']]} "
          f"pass={zp['pass_at_floor']} | adj SB={zg['room_adjusted_descriptive']['spearman_brown_r']:.3f}")
    zr = z1["residualised"]
    print(f"Z1 n={zr['n_players']} clips ok {z1['clips_ok']}/{z1['clips_total']} resid SB={zr['spearman_brown_r']:.3f} "
          f"CI={[round(v, 3) for v in zr['spearman_brown_ci95']]} pass={zr['pass_at_floor']} | raw SB={z1['raw_context_not_gated']['spearman_brown_r']:.3f}")


if __name__ == "__main__":
    main()
