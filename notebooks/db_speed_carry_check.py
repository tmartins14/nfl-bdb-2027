"""DB Speed Carry viability check: can a DB arm be added to Speed Carry (test #11)? OUTCOME-BLIND.

HARD RULE: no Combine feature value ever sits in a table with a game speed value. The game side (parts 1-2)
loads only nfl_id / combine_position / drafted / draft_year from combine_results. The simulation (part 3)
joins REAL Combine forty top speeds to REAL rep COUNTS only; every game outcome there is simulated. The
gauntlet check (part 4) is Combine-only.

Estimand (DB arm): within-DB correlation of Combine forty top speed (>= 2 usable attempts, mean over attempts)
with the DB's mean peak speed (snap -> pass_arrived, or snap + 6 s; reframe's vmax_route) over the vertical
routes (GO/POST/CORNER/WHEEL) he is responsible for in MAN coverage, REG 2023-25, all routes not just targets.

Responsible-defender rule (pinned, = reframe_game_structure.bPairs R1 restricted to vertical routes):
- play: team_coverage_man_zone == MAN_COVERAGE, not nullified by penalty, REG;
- DB: Combine DB on defense, coverage_assignment == MAN, tracked >= 2 s after the snap, vmax_route defined;
- receiver: tracked Combine WR/TE on offense with route_ran in VERTICAL;
- pairing at the snap: DB and receiver are MUTUAL nearest (DB nearest tracked DB to the receiver, receiver
  nearest tracked route-running WR/TE to the DB), lateral |dy| <= 3 yd and depth |dx| <= 12 yd.
- one row per (play, DB). Game tracking only holds Combine players (2023-25 classes), so both players must
  be tracked; an untracked veteran receiver can never be the pair (limitation, reported).
- Count variants (counts only, not pinned): R1 + coverage_assignment_at_snap == MAN; lat <= 2 / dep <= 10;
  team-man label only (R3, any DB label); all route families.
Outcome per rep: z of vmax_route within season over all eligible-DB reps; player outcome = mean z, >= 10 reps.

Parts
1. Counts: reps, DBs, DBs with >= 2 forty attempts (attempt COUNT only), DBs with >= 10 / >= 5 reps, by class.
2. Game-only: route-level variance components, odd/even-week split-half Spearman-Brown reliability of the DB
   player outcome (>= 3 reps per half), deployment share with reframe_deployment_check.Cell (player-level
   adjusted R2 / reliability; random-intercept variance share), compact set = receiver route (GO, POST/CORNER
   vs WHEEL), DB alignment depth and lateral offset at the snap, coverage shell (COVER_0_MAN, COVER_2_MAN vs
   COVER_1_MAN), window length win_s and pass-arrived flag. Sensitivity set adds player_play cushion and a
   slot flag. No receiver speed (game or Combine) enters.
   Gates: reliability >= 0.3 (rule 6) and deployment share < 0.5 (both estimators, point).
3. Power simulation (speed_carry_sim DGP, same estimator as speed_carry_stage2.estimateCarry, copied here):
   real feature values + real counts, simulated outcomes at rho 0/.15/.3/.45/.6. Arms: DB alone (class FE);
   WR+TE alone (position + class FE, the 79-player primary); WR+TE+DB pooled (position + class FE); pooled with
   rho_DB = 0 (dilution). Outcome ICC per position = lower of (variance components ICC, ICC implied by the
   split-half reliability); WR/TE scalars from results/reframe-game-structure.json and
   reframe-deployment-check.json exactly as speed_carry_sim.outcomeIcc.
4. WR gauntlet peak deceleration (Combine only): per-class means, clip durations, ICC raw / class-centred /
   per class / excluding a truncated class (pinned flag: class median clip duration < 0.75 x the median of
   the other classes, or class mean > 1 pooled player SD from the other classes' mean).

Verdict (pre-written): DROP if any gate fails; ADD if gates pass and (DB-arm P(lower95 > 0) >= 0.6 at rho 0.3,
or the pooled 95% half-width at rho 0.3 is >= 15% narrower than WR+TE alone); otherwise DESCRIPTIVE ONLY.
"""

import os
import sys
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reframe_deployment_check as rdc  # noqa: E402
import reframe_game_structure as rgs  # noqa: E402
import viability_combine as vc  # noqa: E402
import viability_sg_check as vs  # noqa: E402

from bowl.paths import rawDataDir, resultsDir  # noqa: E402
from bowl.results import writeResults  # noqa: E402

RAW = rawDataDir()
SEED = 20261119
KEY, PKEY, SEASONS, VERTICAL = rgs.KEY, rgs.PKEY, rgs.SEASONS, rgs.VERTICAL
NSIM = int(os.environ.get("DBSC_NSIM", "2000"))
NBOOT = int(os.environ.get("DBSC_NBOOT", "2000"))
NBOOT_DEPLOY = 1000
MIN_REPS, MIN_ATT, MIN_HALF = 10, 2, 3
USABLE = ["ok", "peak_at_end"]
RHOS = [0.0, 0.15, 0.3, 0.45, 0.6]
STRONG = 0.3
ROWS = ["R1_carries_strongly", "R2_carries_strength_open", "R3_carries_weakly", "R4_no_detectable_carry_open",
        "R5_no_strong_carry", "R6_negative"]
DEPLOY_CORE = ["f_go", "f_pc", "num:dep", "num:lat", "f_c0", "f_c2m", "num:win_s", "num:arrived_f"]
DEPLOY_FULL = DEPLOY_CORE + ["num:cushion", "f_slot"]


# ============================================================================ part 1: game side (no Combine values)
def loadLabels() -> pl.DataFrame:
    games = pl.scan_csv(RAW / "games.csv", null_values=["NA"]).filter(pl.col("season_type") == "REG").select(
        "game_id", "season", "week")
    return (
        pl.scan_csv(RAW / "player_play.csv", null_values=["NA"], infer_schema_length=20000)
        .filter(pl.col("play_nullified_by_penalty") != "Y")
        .select(*KEY, "team_abbr", "possession_team", "lined_up_position", "route_ran", "team_coverage_man_zone",
                "team_coverage_type", "coverage_assignment", "coverage_assignment_at_snap", "cushion")
        .join(games, on="game_id")
        .collect()
    )


def trackingTable() -> pl.DataFrame:
    """Per tracked player-play from the deployment-check cache: snap position, window, availability, peak."""
    return pl.concat([rdc.seasonDeploy(s).select(*KEY, "x0", "y0", "long_enough", "vmax_route", "win_s", "arrived")
                      for s in SEASONS])


def classTable() -> pl.DataFrame:
    """Combine ids only: nfl_id, combine_position, drafted, draft_year (no measurement)."""
    dy = pl.read_csv(RAW / "combine_results.csv", null_values=["NA"], columns=["nfl_id", "draft_year"])
    return rgs.loadPopulation().join(dy, on="nfl_id", how="left")


def buildReps(trk: pl.DataFrame, lab: pl.DataFrame, pop: pl.DataFrame) -> pl.DataFrame:
    """All mutual-nearest WR/TE-route x Combine-DB pairs at the snap with labels (game-only)."""
    s = trk.join(lab, on=KEY).join(pop.select("nfl_id", "combine_position"), on="nfl_id")
    off = s.filter(pl.col("combine_position").is_in(["WR", "TE"]) & pl.col("route_ran").is_not_null()
                   & (pl.col("team_abbr") == pl.col("possession_team")))
    de = s.filter((pl.col("combine_position") == "DB") & (pl.col("team_abbr") != pl.col("possession_team"))).select(
        *PKEY, pl.col("nfl_id").alias("db_id"), pl.col("x0").alias("dx0"), pl.col("y0").alias("dy0"),
        pl.col("coverage_assignment").alias("db_assign"), pl.col("coverage_assignment_at_snap").alias("db_assign_snap"),
        pl.col("cushion").alias("db_cushion"), pl.col("lined_up_position").alias("db_lined"),
        pl.col("long_enough").alias("db_long"), pl.col("vmax_route").alias("db_vmax_route"))
    j = off.select(*PKEY, "nfl_id", "x0", "y0", "route_ran", "team_coverage_man_zone", "team_coverage_type",
                   "season", "week", "win_s", "arrived").join(de, on=PKEY)
    j = j.with_columns((pl.col("dy0") - pl.col("y0")).abs().alias("lat"), (pl.col("dx0") - pl.col("x0")).abs().alias("dep"))
    j = j.with_columns((pl.col("lat") ** 2 + pl.col("dep") ** 2).sqrt().alias("dist"))
    j = j.with_columns(
        (pl.col("dist") == pl.col("dist").min().over(*PKEY, "nfl_id")).alias("db_nearest"),
        (pl.col("dist") == pl.col("dist").min().over(*PKEY, "db_id")).alias("wr_nearest"),
    )
    return j.filter(pl.col("db_nearest") & pl.col("wr_nearest"))


def ruleSets(base: pl.DataFrame) -> dict[str, pl.DataFrame]:
    ok = pl.col("db_long") & pl.col("db_vmax_route").is_not_null()
    man = (pl.col("team_coverage_man_zone") == "MAN_COVERAGE")
    vert = pl.col("route_ran").is_in(VERTICAL)
    r1 = man & (pl.col("db_assign") == "MAN") & (pl.col("lat") <= 3) & (pl.col("dep") <= 12)
    sets = {
        "R1_vertical_PRIMARY": base.filter(r1 & vert & ok),
        "R1_vertical_plus_assign_at_snap_MAN": base.filter(r1 & vert & ok & (pl.col("db_assign_snap") == "MAN")),
        "R1_vertical_tight_lat2_dep10": base.filter(r1 & vert & ok & (pl.col("lat") <= 2) & (pl.col("dep") <= 10)),
        "R3_vertical_team_man_any_db_label": base.filter(man & vert & ok & (pl.col("lat") <= 3) & (pl.col("dep") <= 12)),
        "R1_all_routes": base.filter(r1 & ok),
    }
    return {k: v.unique(subset=[*PKEY, "db_id"], keep="first") for k, v in sets.items()}


def fortyCounts() -> pl.DataFrame:
    """Usable forty attempt COUNT per player (top-speed values are computed inside vs.loadCombine but dropped)."""
    _, _, _, af = vs.loadCombine()
    return af.filter(pl.col("status").is_in(USABLE)).group_by("nfl_id").agg(pl.len().alias("k"))


def countBlock(r: pl.DataFrame, pop: pl.DataFrame, kTab: pl.DataFrame) -> dict[str, Any]:
    per = r.group_by("db_id").len().rename({"db_id": "nfl_id", "len": "reps"}).join(
        pop.select("nfl_id", "draft_year", "drafted"), on="nfl_id", how="left").join(kTab, on="nfl_id", how="left").with_columns(
        pl.col("k").fill_null(0))
    out: dict[str, Any] = {"reps": r.height, "dbs": per.height, "receivers": r["nfl_id"].n_unique(),
                           "median_reps_per_db": float(per["reps"].median() or 0),
                           "reps_by_season": dict(r.group_by("season").len().sort("season").rows()),
                           "reps_by_route": dict(r.group_by("route_ran").len().sort("route_ran").rows())}
    for att in (1, 2):
        for mr in (1, 5, 10):
            sub = per.filter((pl.col("k") >= att) & (pl.col("reps") >= mr))
            out[f"dbs_forty_ge{att}_reps_ge{mr}"] = {"total": sub.height, "drafted": int(sub["drafted"].sum()),
                                                    "by_class": dict(sub.group_by("draft_year").len().sort("draft_year").rows()),
                                                    "reps": int(sub["reps"].sum())}
    return out


# ============================================================================ part 2: reliability + deployment
def zOutcome(r: pl.DataFrame, eligIds: list[int]) -> pl.DataFrame:
    v = r.filter(pl.col("db_id").is_in(eligIds))
    return v.with_columns(
        ((pl.col("db_vmax_route") - pl.col("db_vmax_route").mean().over("season"))
         / pl.col("db_vmax_route").std().over("season")).alias("y"))


def deploymentCell(v: pl.DataFrame) -> rdc.Cell:
    tc = pl.col("team_coverage_type")
    d = v.rename({"nfl_id": "rec_id"}).rename({"db_id": "nfl_id"}).with_columns(
        (pl.col("route_ran") == "GO").cast(pl.Float64).alias("f_go"),
        pl.col("route_ran").is_in(["POST", "CORNER"]).cast(pl.Float64).alias("f_pc"),
        (tc == "COVER_0_MAN").cast(pl.Float64).alias("f_c0"),
        (tc == "COVER_2_MAN").cast(pl.Float64).alias("f_c2m"),
        pl.col("dep").alias("num:dep"), pl.col("lat").alias("num:lat"),
        pl.col("win_s").cast(pl.Float64).alias("num:win_s"),
        pl.col("arrived").cast(pl.Float64).alias("num:arrived_f"),
        pl.col("db_cushion").cast(pl.Float64).fill_null(pl.col("db_cushion").cast(pl.Float64).median()).alias("num:cushion"),
        (pl.col("db_lined") == "SLOT_CB").cast(pl.Float64).alias("f_slot"),
        (pl.col("week") % 2).alias("par"), pl.lit(1.0).alias("w"),
    )
    nh = d.group_by("nfl_id", "par").len().pivot(on="par", index="nfl_id", values="len").fill_null(0)
    for c in ("0", "1"):
        if c not in nh.columns:
            nh = nh.with_columns(pl.lit(0).alias(c))
    okIds = nh.filter((pl.col("0") >= MIN_HALF) & (pl.col("1") >= MIN_HALF))["nfl_id"].to_list()
    return rdc.Cell("DB-Vert", d, d.filter(pl.col("nfl_id").is_in(okIds)), {"core": DEPLOY_CORE, "full": DEPLOY_FULL})


def gameSide(v: pl.DataFrame, rng: np.random.Generator) -> dict[str, Any]:
    vv = v.rename({"nfl_id": "rec_id"}).rename({"db_id": "nfl_id"})
    vcomp = rgs.oneWayVc(vv, "nfl_id", "y")
    sh = rgs.splitHalfSb(vv, "nfl_id", "y", MIN_HALF)
    cell = deploymentCell(v)
    prim = cell.analyse("primary", rng, NBOOT_DEPLOY)
    full = cell.analyse("full", rng, NBOOT_DEPLOY)
    # receiver concentration (game ids only): how many distinct receivers each DB faced
    rc = v.group_by("db_id").agg(pl.col("nfl_id").n_unique().alias("nr"), pl.len().alias("n"))
    return {"route_level_variance_components": vcomp, "split_half_week_parity": sh,
            "deployment_primary_compact": prim, "deployment_sensitivity_full": full,
            "distinct_receivers_per_db_median": float(rc["nr"].median()),
            "top_receiver_share_of_db_reps_median": float(
                v.group_by("db_id", "nfl_id").len().group_by("db_id").agg(pl.col("len").max() / pl.col("len").sum())["len"].median())}


# ============================================================================ part 3: estimator (copied from speed_carry_stage2)
def designMatrix(pos: np.ndarray, cls: np.ndarray) -> np.ndarray:
    cols = [np.ones(len(pos))]
    for lv in np.unique(pos)[1:]:
        cols.append((pos == lv).astype(float))
    for lv in np.unique(cls)[1:]:
        cols.append((cls == lv).astype(float))
    F = np.column_stack(cols)
    return F[:, [0] + [j for j in range(1, F.shape[1]) if F[:, j].std() > 0]]


def fitCarry(F: np.ndarray, x: np.ndarray, xErr: np.ndarray, Y: np.ndarray, yErr: np.ndarray) -> tuple[np.ndarray, ...]:
    B, _, rank, _ = np.linalg.lstsq(F, np.column_stack([x, Y]), rcond=None)
    R = np.column_stack([x, Y]) - F @ B
    xr, Yr = R[:, 0], R[:, 1:]
    dof = max(len(x) - rank, 2)
    sxx, syy = (xr**2).sum(), (Yr**2).sum(0)
    r = (xr @ Yr) / np.sqrt(sxx * syy)
    relx = np.clip(1 - xErr.mean() / (sxx / dof), 0.1, 1.0)
    rely = np.clip(1 - yErr.mean(0) / (syy / dof), 0.1, 1.0)
    return r, relx * np.ones_like(r), rely


def estimateCarry(x: np.ndarray, xErr: np.ndarray, Y: np.ndarray, yErr: np.ndarray, F: np.ndarray,
                  rng: np.random.Generator, nboot: int) -> dict[str, np.ndarray]:
    r, relx, rely = fitCarry(F, x, xErr, Y, yErr)
    n = len(x)
    rb = np.empty((nboot, Y.shape[1]))
    rhob = np.empty_like(rb)
    for b in range(nboot):
        ix = rng.integers(0, n, n)
        a, bx, by = fitCarry(F[ix], x[ix], xErr[ix], Y[ix], yErr[ix])
        rb[b], rhob[b] = a, a / np.sqrt(bx * by)
    q = lambda A, p: np.percentile(A, p, axis=0)  # noqa: E731
    return {"r": r, "r_lo95": q(rb, 2.5), "r_hi95": q(rb, 97.5), "rho": r / np.sqrt(relx * rely),
            "rho_lo95": q(rhob, 2.5), "rho_hi95": q(rhob, 97.5), "rel_y": rely}


def wordingRow(e: dict[str, np.ndarray]) -> np.ndarray:
    lo, hi, rhoHi = e["r_lo95"], e["r_hi95"], e["rho_hi95"]
    return np.where(lo > STRONG, 0, np.where(lo > 0, np.where(rhoHi < STRONG, 2, 1),
                    np.where(hi < 0, 5, np.where(rhoHi < STRONG, 4, 3)))).astype(int)


def featureSide(kTabIds: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, float]]:
    """Per WR/TE/DB with >= 1 usable forty: k, cbar, s2; pooled attempt variance per position."""
    meta, _, _, af = vs.loadCombine()
    per = af.filter(pl.col("status").is_in(USABLE)).group_by("nfl_id").agg(
        pl.len().alias("k"), pl.col("top").mean().alias("cbar"), pl.col("top").var(ddof=1).alias("s2"))
    ft = meta.filter(pl.col("combine_position").is_in(["WR", "TE", "DB"])).join(per, on="nfl_id").select(
        "nfl_id", "combine_position", "draft_year", "k", "cbar", "s2")
    pooled = {}
    for p in ["WR", "TE", "DB"]:
        d = ft.filter((pl.col("combine_position") == p) & (pl.col("k") >= 2))
        pooled[p] = float(((d["k"] - 1) * d["s2"]).sum() / (d["k"] - 1).sum())
    return ft, pooled


def wrteRouteCounts(trk: pl.DataFrame, lab: pl.DataFrame, pop: pl.DataFrame) -> pl.DataFrame:
    """speed_carry_stage2.routeCounts: pinned WR/TE vertical-route counts (counts only)."""
    v = (trk.filter(pl.col("long_enough") & pl.col("vmax_route").is_not_null()).select(KEY)
         .join(lab.select(*KEY, "route_ran"), on=KEY).join(pop.select("nfl_id", "combine_position"), on="nfl_id")
         .filter(pl.col("combine_position").is_in(["WR", "TE"]) & pl.col("route_ran").is_in(VERTICAL)))
    return v.group_by("nfl_id").agg(pl.len().alias("n"))


def featureReliability(d: pl.DataFrame, pooled: float) -> dict[str, float]:
    cb, k = d["cbar"].to_numpy(), d["k"].to_numpy().astype(float)
    tau2 = float(cb.var(ddof=1) - (pooled / k).mean())
    icc = tau2 / (tau2 + pooled)
    kh = len(k) / (1 / k).sum()
    return {"n": d.height, "icc_single_attempt": icc, "k_harmonic": kh, "reliability_as_used_SB": kh * icc / (1 + (kh - 1) * icc)}


def simulateArm(d: pl.DataFrame, pooled: dict[str, float], icc: dict[str, float], rhoFor: dict[str, float],
                rng: np.random.Generator) -> dict[str, Any]:
    pos = d["combine_position"].to_numpy()
    n, k, x = d["n"].to_numpy().astype(float), d["k"].to_numpy().astype(float), d["cbar"].to_numpy()
    xErr = np.array([pooled[p] for p in pos]) / k
    F = designMatrix(pos, d["draft_year"].to_numpy())
    mu, tau, lam = np.empty(len(x)), np.empty(len(x)), np.empty(len(x))
    for p in np.unique(pos):
        m = pos == p
        t2 = x[m].var(ddof=1) - (pooled[p] / k[m]).mean()
        mu[m], tau[m], lam[m] = x[m].mean(), np.sqrt(t2), t2 / (t2 + pooled[p] / k[m])
    ic = np.array([icc[p] for p in pos])
    rho = np.array([rhoFor[p] for p in pos])[:, None]
    C = (mu + lam * (x - mu))[:, None] + np.sqrt(lam * xErr)[:, None] * rng.standard_normal((len(x), NSIM))
    T = rho * (C - mu[:, None]) / tau[:, None] + np.sqrt(1 - rho**2) * rng.standard_normal((len(x), NSIM))
    Y = np.sqrt(ic)[:, None] * T + np.sqrt((1 - ic) / n)[:, None] * rng.standard_normal((len(x), NSIM))
    s2 = (1 - ic)[:, None] * rng.chisquare((n - 1)[:, None] * np.ones((1, NSIM))) / (n - 1)[:, None]
    e = estimateCarry(x, xErr, Y, s2 / n[:, None], F, rng, NBOOT)
    row = wordingRow(e)
    return {"n": len(x), "by_position": {str(a): int(b) for a, b in zip(*np.unique(pos, return_counts=True))},
            "rho_by_position": {str(p): float(rhoFor[p]) for p in np.unique(pos)},
            "mean_r": float(e["r"].mean()), "r_ci95_halfwidth": float(((e["r_hi95"] - e["r_lo95"]) / 2).mean()),
            "p_r_lower95_gt0": float((e["r_lo95"] > 0).mean()), "mean_rel_y": float(e["rel_y"].mean()),
            "p_wording_row": {ROWS[i]: float((row == i).mean()) for i in range(len(ROWS))}}


def iccFromScalars(iccVc: float, relSh: float, n: np.ndarray) -> dict[str, float]:
    m = float((1 / n).mean())
    iccSh = relSh * m / (1 - relSh + relSh * m) if np.isfinite(relSh) and relSh > 0 else 0.0
    used = max(min(iccVc, iccSh), 1e-4)
    return {"icc_variance_components": iccVc, "split_half_reliability": relSh, "icc_matching_split_half": iccSh,
            "icc_used": used, "player_reliability_used": used / (used + (1 - used) * m), "mean_inverse_reps": m}


# ============================================================================ part 4: WR gauntlet decel (Combine only)
def gauntletCheck(rng: np.random.Generator) -> dict[str, Any]:
    af, meta, _ = vc.loadAttempts()
    dy = pl.read_csv(RAW / "combine_results.csv", null_values=["NA"], columns=["nfl_id", "draft_year"])
    g = (af.filter((pl.col("drill_name") == "GAUNTLET_DRILL") & pl.col("ok") & (pl.col("ord") <= 2))
         .join(meta.select("nfl_id", "combine_position", *vc.FULL_COV), on="nfl_id").join(dy, on="nfl_id"))
    out: dict[str, Any] = {}
    for grp, positions in {"WR": ["WR"], "WR+TE": ["WR", "TE"]}.items():
        a = g.filter(pl.col("combine_position").is_in(positions) & pl.col("peak_decel").is_finite())
        w = a.filter(pl.col("ord") == 1).join(a.filter(pl.col("ord") == 2).select("nfl_id", pl.col("peak_decel").alias("v2"),
                                                                                    pl.col("duration").alias("dur2")), on="nfl_id")
        w = w.with_columns(((pl.col("peak_decel") + pl.col("v2")) / 2).alias("pm"))
        cls = (w.group_by("draft_year").agg(pl.len().alias("n_pairs"), pl.col("pm").mean().alias("mean_peak_decel"),
                                           pl.col("pm").std().alias("sd_peak_decel"), pl.col("duration").median().alias("median_clip_s"),
                                           pl.col("frames_after_start").median().alias("median_frames"),
                                           pl.col("top_speed").mean().alias("mean_top_speed"))
               .sort("draft_year"))
        sdAll = float(w["pm"].std())
        flags = {}
        for yr in cls["draft_year"].to_list():
            me, ot = w.filter(pl.col("draft_year") == yr), w.filter(pl.col("draft_year") != yr)
            durRatio = float(me["duration"].median() / ot["duration"].median())
            gap = float((me["pm"].mean() - ot["pm"].mean()) / sdAll)
            flags[str(yr)] = {"duration_ratio_vs_others": durRatio, "mean_gap_player_sd": gap,
                              "truncated_flag": bool(durRatio < 0.75 or abs(gap) > 1.0)}
        y = w.select("peak_decel", "v2").to_numpy().astype(float)
        yr = w["draft_year"].to_numpy()
        res: dict[str, Any] = {"per_class": cls.to_dicts(), "class_flags": flags, "n_pairs": w.height}
        res["raw_icc21"] = vc.rawIcc(y, rng)
        cm = np.array([y[yr == c].mean() for c in yr])
        res["class_centred_icc21"] = vc.rawIcc(y - cm[:, None], rng)
        res["per_class_icc21"] = {str(c): (vc.rawIcc(y[yr == c], rng) if (yr == c).sum() >= 10 else None) for c in np.unique(yr)}
        bad = [int(c) for c, f in flags.items() if f["truncated_flag"]]
        keep = ~np.isin(yr, bad)
        res["excluded_classes"] = bad
        res["icc21_excluding_flagged"] = vc.rawIcc(y[keep], rng) if keep.sum() >= 20 else None
        for nm, cov in (("full_cov", vc.FULL_COV), ("core_cov", vc.CORE_COV)):
            wc = w.drop_nulls(cov)
            yc, xc, ycl = wc.select("peak_decel", "v2").to_numpy().astype(float), wc.select(cov).to_numpy().astype(float), wc["draft_year"].to_numpy()
            dummies = np.column_stack([(ycl == c).astype(float) for c in np.unique(ycl)[1:]]) if len(np.unique(ycl)) > 1 else np.zeros((len(ycl), 0))
            kc = ~np.isin(ycl, bad)
            res[f"resid_{nm}"] = {
                "n": wc.height, "resid_icc21": vc.resIcc(yc, xc, rng) if wc.height >= 20 else None,
                "resid_icc21_plus_class_fe": vc.resIcc(yc, np.column_stack([xc, dummies]), rng) if wc.height >= 20 else None,
                "n_excluding_flagged": int(kc.sum()),
                "resid_icc21_excluding_flagged": vc.resIcc(yc[kc], xc[kc], rng) if kc.sum() >= 20 else None,
                "by_class_n": {str(c): int((ycl == c).sum()) for c in np.unique(ycl)}}
        out[grp] = res
    return out


# ============================================================================ main
def main() -> None:
    rng = np.random.default_rng(SEED)
    pop = classTable()
    lab = loadLabels()
    trk = trackingTable()
    kTab = fortyCounts()
    base = buildReps(trk, lab, pop)
    sets = ruleSets(base)
    out: dict[str, Any] = {"question": "Can a DB arm of Speed Carry clear the gates? Outcome-blind viability check.",
                           "method": __doc__, "seed": SEED, "nsim": NSIM, "nboot": NBOOT,
                           "counts": {k: countBlock(v, pop, kTab) for k, v in sets.items()}}
    prim = sets["R1_vertical_PRIMARY"]
    print("counts:", {k: (c["reps"], c["dbs"], c["dbs_forty_ge2_reps_ge10"]["total"]) for k, c in out["counts"].items()})
    # ---- part 2: game side on DBs with >= 2 forty attempts (ids only) and >= MIN_REPS reps
    perDb = prim.group_by("db_id").len().rename({"db_id": "nfl_id", "len": "n"}).join(kTab, on="nfl_id", how="left").with_columns(pl.col("k").fill_null(0))
    game: dict[str, Any] = {}
    for minR in (MIN_REPS, 5):
        ids = perDb.filter((pl.col("k") >= MIN_ATT) & (pl.col("n") >= minR))["nfl_id"].to_list()
        game[f"reps_ge{minR}"] = gameSide(zOutcome(prim, ids), rng)
    out["game_side"] = game
    g10 = game[f"reps_ge{MIN_REPS}"]
    rel = g10["split_half_week_parity"].get("sb", float("nan"))
    shA = g10["deployment_primary_compact"]["a_player_level"]["share"]
    shB = g10["deployment_primary_compact"]["b_random_intercept"]["share"]
    print(f"DB outcome: SB {rel}, deploy share a {shA}, b {shB}, vc icc {g10['route_level_variance_components'].get('icc_single')}")
    # ---- part 3: power simulation (feature values meet COUNTS only)
    ft, pooled = featureSide(kTab)
    wrN = wrteRouteCounts(trk, lab, pop)
    wrte = ft.join(wrN, on="nfl_id").filter((pl.col("k") >= MIN_ATT) & (pl.col("n") >= MIN_REPS)).filter(pl.col("combine_position").is_in(["WR", "TE"]))
    dbs = {minR: ft.join(perDb.select("nfl_id", "n"), on="nfl_id").filter((pl.col("combine_position") == "DB") & (pl.col("k") >= MIN_ATT) & (pl.col("n") >= minR))
           for minR in (MIN_REPS, 5)}
    gs = readResultsJson("reframe-game-structure.json")
    dc = readResultsJson("reframe-deployment-check.json")
    icc, iccInfo = {}, {}
    for p in ["WR", "TE"]:
        iccInfo[p] = iccFromScalars(float(gs["designA_game_variance_components"]["WR_TE_vertical_vmax_route"][p]["icc_single"]),
                                    float(dc["cells"][f"T-Vert/{p}"]["sets"]["primary"]["reliability_outcome_split_half_SB"]),
                                    wrte.filter(pl.col("combine_position") == p)["n"].to_numpy().astype(float))
        icc[p] = iccInfo[p]["icc_used"]
    for minR in (MIN_REPS, 5):
        gg = game[f"reps_ge{minR}"]
        iccInfo[f"DB_reps_ge{minR}"] = iccFromScalars(float(gg["route_level_variance_components"].get("icc_single", 0.0)),
                                                      float(gg["split_half_week_parity"].get("sb", float("nan"))),
                                                      dbs[minR]["n"].to_numpy().astype(float))
    out["simulation_inputs"] = {"outcome_icc": iccInfo, "pooled_attempt_sd": {p: float(np.sqrt(v)) for p, v in pooled.items()},
                                "feature_reliability_DB_arm": featureReliability(dbs[MIN_REPS], pooled["DB"]),
                                "wrte_n": wrte.height, "wrte_by_position": dict(wrte.group_by("combine_position").len().sort("combine_position").rows()),
                                "db_n": {str(k): v.height for k, v in dbs.items()},
                                "db_by_class": {str(k): dict(v.group_by("draft_year").len().sort("draft_year").rows()) for k, v in dbs.items()}}
    print("sim n: WR/TE", wrte.height, out["simulation_inputs"]["wrte_by_position"], "DB", out["simulation_inputs"]["db_n"])
    sim: dict[str, Any] = {}
    for rho in RHOS:
        cell: dict[str, Any] = {}
        for minR in (MIN_REPS, 5):
            iD = {"DB": iccInfo[f"DB_reps_ge{minR}"]["icc_used"]}
            dd = dbs[minR].select("nfl_id", "combine_position", "draft_year", "k", "cbar", "n")
            cell[f"DB_alone_reps_ge{minR}"] = simulateArm(dd, pooled, iD, {"DB": rho}, rng) if dd.height >= 8 else None
        cell["WRTE_alone"] = simulateArm(wrte.select("nfl_id", "combine_position", "draft_year", "k", "cbar", "n"), pooled, icc, {"WR": rho, "TE": rho}, rng)
        pooledD = pl.concat([wrte.select("nfl_id", "combine_position", "draft_year", "k", "cbar", "n"),
                             dbs[MIN_REPS].select("nfl_id", "combine_position", "draft_year", "k", "cbar", "n")])
        iAll = {**icc, "DB": iccInfo[f"DB_reps_ge{MIN_REPS}"]["icc_used"]}
        cell["pooled_WRTE_DB"] = simulateArm(pooledD, pooled, iAll, {"WR": rho, "TE": rho, "DB": rho}, rng)
        cell["pooled_WRTE_DB_rhoDB0"] = simulateArm(pooledD, pooled, iAll, {"WR": rho, "TE": rho, "DB": 0.0}, rng)
        cell["pooled_tightening_vs_WRTE"] = 1 - cell["pooled_WRTE_DB"]["r_ci95_halfwidth"] / cell["WRTE_alone"]["r_ci95_halfwidth"]
        sim[f"rho={rho}"] = cell
        print(f"rho {rho}: DB hw {cell[f'DB_alone_reps_ge{MIN_REPS}'] and round(cell[f'DB_alone_reps_ge{MIN_REPS}']['r_ci95_halfwidth'], 3)} "
              f"P {cell[f'DB_alone_reps_ge{MIN_REPS}'] and round(cell[f'DB_alone_reps_ge{MIN_REPS}']['p_r_lower95_gt0'], 2)} | WRTE hw "
              f"{cell['WRTE_alone']['r_ci95_halfwidth']:.3f} P {cell['WRTE_alone']['p_r_lower95_gt0']:.2f} | pooled hw "
              f"{cell['pooled_WRTE_DB']['r_ci95_halfwidth']:.3f} P {cell['pooled_WRTE_DB']['p_r_lower95_gt0']:.2f} "
              f"tighten {cell['pooled_tightening_vs_WRTE']:.3f} | rhoDB0 P {cell['pooled_WRTE_DB_rhoDB0']['p_r_lower95_gt0']:.2f}", flush=True)
    out["simulation"] = sim
    # ---- verdict
    gates = {"reliability_ge_0p3": bool(np.isfinite(rel) and rel >= 0.3),
             "deployment_share_a_lt_0p5": bool(np.isfinite(shA) and shA < 0.5),
             "deployment_share_b_lt_0p5": bool(np.isfinite(shB) and shB < 0.5)}
    s3 = sim["rho=0.3"]
    dbArm = s3[f"DB_alone_reps_ge{MIN_REPS}"]
    power = {"db_arm_p_lower_gt0_at_rho0p3": dbArm["p_r_lower95_gt0"] if dbArm else None,
             "pooled_tightening_at_rho0p3": s3["pooled_tightening_vs_WRTE"]}
    if not all(gates.values()):
        verdict = "DROP"
    elif (dbArm and dbArm["p_r_lower95_gt0"] >= 0.6) or s3["pooled_tightening_vs_WRTE"] >= 0.15:
        verdict = "ADD"
    else:
        verdict = "DESCRIPTIVE ONLY"
    out["verdict"] = {"gates": gates, "power": power, "verdict": verdict,
                      "rule": "DROP if any gate fails; ADD if gates pass and (DB P(lower>0) >= 0.6 at rho 0.3 or pooled half-width >= 15% narrower); else DESCRIPTIVE ONLY"}
    print("verdict:", verdict, gates, power)
    # ---- part 4
    out["gauntlet_peak_decel_class_check"] = gauntletCheck(rng)
    for grp, r in out["gauntlet_peak_decel_class_check"].items():
        print(grp, "raw", np.round(r["raw_icc21"][0], 3), "class-centred", np.round(r["class_centred_icc21"][0], 3),
              "flags", {k: v["truncated_flag"] for k, v in r["class_flags"].items()},
              "resid full", r["resid_full_cov"]["resid_icc21"] and round(r["resid_full_cov"]["resid_icc21"][0], 3),
              "resid+classFE", r["resid_full_cov"]["resid_icc21_plus_class_fe"] and round(r["resid_full_cov"]["resid_icc21_plus_class_fe"][0], 3))
    print("wrote", writeResults("db-speed-carry-check", rgs.r6(out)).name)


def readResultsJson(name: str) -> dict[str, Any]:
    import json
    return json.loads((resultsDir() / name).read_text())


if __name__ == "__main__":
    main()
