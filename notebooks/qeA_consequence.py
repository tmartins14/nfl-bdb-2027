"""Item A, Option 1: Combine top speed vs separation at the throw on T_pos verticals. POST-LOCK, EXPLORATORY.

Rule: docs/task-history/2026-11-21-rev-a-football-consequence.md, "Tyler: run Option 1 with the critic's fixes. Final rule,
locked before any join" (rule commit f98c59c). Option 2 is not run; no other outcome or rep set is tried.

ORDER (inside run())
1. Outcome check (game-only, before any Combine join): source of the column, and a 20-rep comparison of
   player_play.separation_at_pass_forward with the nearest-defender distance at the pass_forward frame from tracking.
2. T_pos rep set (qeA_gates cache: thrown and t_forward >= T_pos[position]); separation non-null; players with >= 8 reps.
3. Primary: speed_carry_stage2.runOne -> estimateCarry (mean Combine forty top speed 'cbar' vs the player's mean separation,
   position + class FE, 2,000 player-bootstrap draws, seed 20261118). Verdict table applied mechanically:
   P1 on r lower95; P2-P4 on rho upper95.
4. Sensitivities, reported only (never change the row).
Run: BDB_DATA_DIR=<raw> PYTHONPATH=src:notebooks python notebooks/qeA_gates.py --stage build   (once, writes the cache)
     BDB_DATA_DIR=<raw> PYTHONPATH=src:notebooks python notebooks/qeA_consequence.py
"""

from typing import Any

import numpy as np
import polars as pl

import qeA_gates as qg
import speed_carry_stage2 as sc
from bowl.paths import rawDataDir
from bowl.results import writeResults

LABEL = "post-lock, exploratory"
OUT_NAME = "football-consequence"
RULE_COMMIT = "f98c59c"
SEED = sc.SEED  # 20261118
NBOOT = sc.NBOOT  # 2000
MIN_REPS = 8
N_CHECK = 20
KEY = qg.KEY
SOURCE_NOTE = ("player_play.csv column separation_at_pass_forward (yd), the receiver's separation from the nearest defender "
               "at the pass_forward event, as supplied by the competition data; not recomputed. Missing for reps with no throw "
               "or no value; those reps are dropped and counted.")
SENTENCES = {
    "P1": ("On verticals thrown late enough for top speed to matter, receivers with faster Combine clips also had more "
           "separation at the throw: r {r} ({lo} to {hi}), {n} players. Exploratory; it re-tests a null we found on all "
           "deep verticals."),
    "P2": "Whether Combine top speed buys separation on those reps isn't settled at {n} players (r {r}, {lo} to {hi}).",
    "P3": ("On those reps Combine top speed is not shown to buy separation: r {r} ({lo} to {hi}); even corrected for noise, "
           "the upper bound is under 0.3."),
    "P4": "Unexpected sign: faster Combine clips came with less separation on those reps (r {r}, {lo} to {hi}). "
          "Check clear-out roles first.",
}


# ---------------------------------------------------------------------------------------------
# Pure helpers
# ---------------------------------------------------------------------------------------------
def verdictRow(rLo: float, rhoHi: float) -> str:
    """Mechanical verdict. P1: r lower95 > 0. P4: rho upper95 < 0. Otherwise P3 if rho upper95 < 0.3, else P2.

    P4 is checked before P3 (a rho upper bound below 0 also lies below 0.3)."""
    if rLo > 0:
        return "P1"
    if rhoHi < 0:
        return "P4"
    return "P3" if rhoHi < sc.STRONG else "P2"


def fillSentence(row: str, r: float, lo: float, hi: float, n: int) -> str:
    """The verdict sentence with numbers filled in (2 decimals)."""
    return SENTENCES[row].format(r=f"{r:.2f}", lo=f"{lo:.2f}", hi=f"{hi:.2f}", n=n)


def winsorise(y: np.ndarray, lo: float, hi: float) -> np.ndarray:
    """Clip y to [lo, hi]."""
    return np.clip(y, lo, hi)


def nearestDefenderDist(rx: float, ry: float, dx: np.ndarray, dy: np.ndarray) -> float:
    """Euclidean distance (yd) from the receiver to the nearest defender."""
    return float(np.min(np.hypot(dx - rx, dy - ry)))


# ---------------------------------------------------------------------------------------------
# Stage pieces
# ---------------------------------------------------------------------------------------------
def outcomeCheck(df: pl.DataFrame, keys: pl.DataFrame) -> dict[str, Any]:
    """Game-only: 20 random T_pos reps with a separation value, compare with tracking nearest-defender distance."""
    rng = np.random.default_rng(SEED)
    d = df.filter(pl.col("sep").is_not_null()).join(keys.select(*KEY, "season"), on=KEY, how="left").sort(KEY)
    pick = d[rng.choice(d.height, N_CHECK, replace=False).tolist()]
    pp = pl.read_csv(rawDataDir() / "player_play.csv", null_values=["NA"], infer_schema_length=20000,
                     columns=["game_id", "play_id", "nfl_id", "team_abbr", "possession_team"])
    diffs, rows = [], []
    for r in pick.iter_rows(named=True):
        trk = (pl.scan_csv(rawDataDir() / f"game_tracking_{r['season']}.csv", null_values=["NA"])
               .filter((pl.col("game_id") == r["game_id"]) & (pl.col("play_id") == r["play_id"])).collect())
        t0 = trk.filter(pl.col("event") == "pass_forward")["time"].unique()
        if t0.len() != 1:
            rows.append({"status": "no_unique_pass_forward_frame"})
            continue
        fr = trk.filter(pl.col("time") == t0[0]).join(
            pp.filter((pl.col("game_id") == r["game_id"]) & (pl.col("play_id") == r["play_id"])), on=KEY, how="inner")
        rec = fr.filter(pl.col("nfl_id") == r["nfl_id"])
        dfn = fr.filter(pl.col("team_abbr") != pl.col("possession_team"))
        if rec.height != 1 or dfn.height == 0:
            rows.append({"status": "receiver_or_defenders_missing"})
            continue
        dist = nearestDefenderDist(rec["x"][0], rec["y"][0], dfn["x"].to_numpy(), dfn["y"].to_numpy())
        diffs.append(abs(dist - r["sep"]))
        rows.append({"status": "tracked_defender_only", "column": float(r["sep"]), "tracking": dist})
    a = np.array(diffs)
    ge = sum(1 for r_ in rows if "tracking" in r_ and r_["tracking"] >= r_["column"] - 0.05)
    return {"source": SOURCE_NOTE, "computable": False,
            "reason": "game_tracking holds only the Combine-matched player(s) per play, so the nearest defender cannot be computed "
                      "from tracking. Where another tracked player on the other side of the ball exists (a matched DB), its distance "
                      "is only an upper bound on the nearest-defender distance; the difference below is NOT a validation.",
            "n_sampled": N_CHECK, "n_reps_with_a_tracked_other_side_player": int(a.size),
            "n_tracked_dist_ge_column_minus_0p05": int(ge),
            "median_abs_diff_yd_vs_tracked_upper_bound": float(np.median(a)) if a.size else None,
            "sample_seed": SEED, "reps": rows}


def playerTable(df: pl.DataFrame, col: str = "sep") -> pl.DataFrame:
    """Per-player n, mean and within-player variance of ``col`` over non-null reps."""
    return (df.filter(pl.col(col).is_not_null()).group_by("nfl_id")
            .agg(pl.len().alias("n"), pl.col(col).mean().alias("ybar"), pl.col(col).var(ddof=1).alias("ys2"),
                 pl.col("t_forward").mean().alias("tbar"))
            .filter(pl.col("n") >= MIN_REPS))


def carry(d: pl.DataFrame, out: pl.DataFrame, pooled: dict[str, float], extra: list[str] | None = None,
          xCol: str = "cbar") -> dict[str, Any]:
    """One estimate through speed_carry_stage2.runOne with a fresh generator on the analysis seed."""
    res = sc.runOne(d, out, pooled, np.random.default_rng(SEED), extra, xCol)
    res.pop("wording_row", None)
    res["verdict_row"] = verdictRow(res["r_lo95"], res["rho_hi95"])
    return res


def run() -> None:
    c = qg.cacheDir()
    keys, outc = pl.read_parquet(c / "keys.parquet"), pl.read_parquet(c / "outc.parquet")
    player0 = pl.read_parquet(c / "player.parquet")
    sets = {s: qg.outcomeFrame(keys, outc, s) for s in qg.SETS}
    tpos = sets["tpos"]
    nThrown, nSep = tpos.height, int(tpos["sep"].is_not_null().sum())

    # 1. outcome check (game-only; no Combine value touched yet)
    chk = outcomeCheck(tpos, keys)
    print("outcome check: not computable from tracking; reps with a tracked other-side player:",
          chk["n_reps_with_a_tracked_other_side_player"], "of", N_CHECK)

    # 2-3. join the feature side
    ft = sc.featureTable()
    pooled = sc.pooledAttemptVar(ft)
    ftL = ft.select("nfl_id", "pick", "drafted", "ngs_athleticism_score").with_columns(
        pl.col("pick").log().alias("log_pick"), (~pl.col("drafted")).cast(pl.Float64).alias("undrafted")).drop("pick", "drafted")
    pl0 = player0.rename({}).select("nfl_id", "combine_position", "draft_year", "cbar", "k").join(ftL, on="nfl_id", how="left")

    def build(df: pl.DataFrame, col: str = "sep") -> tuple[pl.DataFrame, pl.DataFrame]:
        out = playerTable(df, col)
        return pl0.join(out.select("nfl_id"), on="nfl_id", how="inner").sort("nfl_id"), out.sort("nfl_id")

    d, out = build(tpos)
    primary = carry(d, out, pooled)
    row = primary["verdict_row"]
    sentence = fillSentence(row, primary["r"], primary["r_lo95"], primary["r_hi95"], primary["n"])
    print(f"PRIMARY n {primary['n']} r {primary['r']:.3f} [{primary['r_lo95']:.3f}, {primary['r_hi95']:.3f}] "
          f"rho {primary['rho']:.3f} [{primary['rho_lo95']:.3f}, {primary['rho_hi95']:.3f}] row {row}")
    print("SENTENCE:", sentence)

    # 4. sensitivities (reported only)
    sens: dict[str, Any] = {}
    dO, oO = build(sets["own_curve"])
    sens["own_curve_set"] = carry(dO, oO, pooled) | {"n_reps": sets["own_curve"].height}
    dW, oW = d.filter(pl.col("combine_position") == "WR"), out.join(
        d.filter(pl.col("combine_position") == "WR").select("nfl_id"), on="nfl_id")
    sens["wr_only"] = carry(dW, oW, pooled)
    sens["plus_log_pick_undrafted_and_ngs"] = carry(d, out, pooled, ["log_pick", "undrafted", "ngs_athleticism_score"])
    # UNPLANNED (not in the locked rule): the two comparators alone, rule-1 style. Reported in the JSON only, never in prose.
    sens["rule1_log_pick_given_undrafted"] = carry(d, out, pooled, ["undrafted"], "log_pick")
    sens["rule1_ngs_athleticism_score"] = carry(d, out, pooled, None, "ngs_athleticism_score")
    ws = tpos.filter(pl.col("sep").is_not_null())
    bounds = {p: (float(np.percentile(g, 5)), float(np.percentile(g, 95)))
              for p in ("WR", "TE") for g in [ws.filter(pl.col("pos") == p)["sep"].to_numpy()]}
    wins = ws.with_columns(pl.struct("pos", "sep").map_elements(
        lambda s: float(winsorise(np.array([s["sep"]]), *bounds[s["pos"]])[0]), return_dtype=pl.Float64).alias("sepw"))
    dZ, oZ = build(wins, "sepw")
    sens["winsorised_pos_p5_p95"] = carry(dZ, oZ, pooled) | {"bounds_yd_by_position": bounds}

    # Q-E4 selection checks: same estimator, outcome = share of his thrown reps that qualify / mean t_forward on the set
    thrown = keys.filter(pl.col("thrown")).group_by("nfl_id").agg(pl.len().alias("n_thrown"), pl.col("tpos").sum().alias("n_q"))
    share = (out.select("nfl_id", "n", "tbar").join(thrown, on="nfl_id")
             .with_columns((pl.col("n_q") / pl.col("n_thrown")).alias("ybar")))
    share = share.with_columns(pl.lit(0.0).alias("ys2"))
    n_t = share["n_thrown"].to_numpy().astype(float)
    pShare = share["ybar"].to_numpy()
    share = share.with_columns(pl.Series("ys2", pShare * (1 - pShare) * n_t / np.maximum(n_t - 1, 1)),
                               pl.Series("n", n_t.astype(int)))
    dS = pl0.join(share.select("nfl_id"), on="nfl_id").sort("nfl_id")
    tOut = out.select("nfl_id", "n", pl.col("tbar").alias("ybar"), "ys2")  # ys2 replaced below by the t_forward variance
    tVar = tpos.filter(pl.col("sep").is_not_null()).group_by("nfl_id").agg(pl.col("t_forward").var(ddof=1).alias("ys2"))
    tOut = tOut.drop("ys2").join(tVar, on="nfl_id").sort("nfl_id")
    sens["selection_check_share_of_thrown_reps_qualifying"] = carry(dS, share.sort("nfl_id"), pooled)
    sens["selection_check_mean_t_forward"] = carry(d, tOut, pooled)

    payload = {
        "label": LABEL, "rule_commit": RULE_COMMIT, "option": "Option 1 (between players); Option 2 not run",
        "question": "On T_pos verticals, does mean Combine forty top speed relate to mean separation at the throw?",
        "method": __doc__, "seed": SEED, "nboot": NBOOT, "family": "12th test, outside the BH family (m stays 11); disclose "
        "#11 adjusted p at m = 12 (0.012, results/bh-family.json)",
        "counts": {"tpos_thrown_reps": nThrown, "with_separation": nSep, "dropped_missing_separation": nThrown - nSep,
                   "n_players_ge8_reps": primary["n"], "by_position": primary["by_position"]},
        "outcome_check": chk,
        "primary": primary,
        "verdict": {"row": row, "keys": "P1 on r_lo95; P2-P4 on rho_hi95", "sentence": sentence,
                    "table": SENTENCES},
        "sensitivities": sens,
        "sensitivities_note": "reported only; they never change the verdict row",
    }
    print("wrote", writeResults(OUT_NAME, sc.r6(payload)).name)
    for k, v in sens.items():
        print(f"  {k}: n {v['n']} r {v['r']:.3f} [{v['r_lo95']:.3f}, {v['r_hi95']:.3f}] rho [{v['rho_lo95']:.3f}, {v['rho_hi95']:.3f}]")


if __name__ == "__main__":
    run()
