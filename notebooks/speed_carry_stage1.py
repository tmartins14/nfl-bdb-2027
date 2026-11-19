"""Speed Carry pre-registration, Stage 1 (pre-lock, game-only): outcome reliability and a usage look.

HARD RULE: no table here holds a Combine feature value next to a game outcome. Combine features are used
only for eligibility (usable-attempt counts), and population ids / rep-set ids are asserted against the
Stage-0 hashes before anything is computed. Outcome tables carry ids, position, week and outcome only.

1. #11 outcome reliability (pinned outcome of speed_carry_stage2: per-route peak speed snap -> pass_arrived /
   snap + 6 s, z within season x position on the fixed 102-player scale). For the 79 primary players: split the
   routes by week parity (odd / even NFL week, seasons pooled), take each player's mean z in each half,
   correlate across players, step up with Spearman-Brown 2r/(1+r). Per position, 95% percentile player
   bootstrap (NBOOT). Rules: STOP if WR < 0.3; RE-SIM flag if WR outside [0.72, 0.92] or TE outside [0.55, 0.85].
2. #12 outcome reliability on the H2H primary rep set: separation_at_pass_forward residualised on route FE
   (all primary reps, no Combine gap attached), odd/even-week half means per WR and per DB, split-half
   correlation across players, Spearman-Brown, player bootstrap. Report only.
3. Usage look (Combine side + eligibility, no outcome): forty top speed of Combine WR/TE with >= 2 usable
   attempts, included (>= 10 vertical routes, the 79) vs excluded (< 10, including none), per position:
   n, mean, SD, quartiles, standardised mean difference (included - excluded, pooled SD) with bootstrap CI.
"""

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import h2h_stage2 as h2h  # noqa: E402
import reframe_power_sim as ps  # noqa: E402
import speed_carry_stage2 as sc  # noqa: E402
from reframe_game_structure import KEY, r6  # noqa: E402

from bowl.paths import rawDataDir, resultsDir  # noqa: E402
from bowl.results import writeResults  # noqa: E402

SEED = 20261118
NBOOT = 1000
STOP_WR = 0.3
WR_BAND = (0.72, 0.92)
TE_BAND = (0.55, 0.85)


def spearmanBrown(r: float) -> float:
    return float(2 * r / (1 + r)) if r > -1 else float("nan")


def splitHalf(ids: np.ndarray, odd: np.ndarray, y: np.ndarray, rng: np.random.Generator, nboot: int) -> dict[str, Any]:
    """Odd/even split-half reliability of player means. ids: player per row; odd: bool per row; y: outcome per row.

    Players need >= 1 row in each half. Reports raw r, Spearman-Brown, 95% player-bootstrap CI of SB."""
    codes = np.unique(ids, return_inverse=True)[1].ravel()
    G = codes.max() + 1
    cnt = [np.bincount(codes, weights=m.astype(float), minlength=G) for m in (odd, ~odd)]
    sm = [np.bincount(codes, weights=y * m, minlength=G) for m in (odd, ~odd)]
    ok = (cnt[0] > 0) & (cnt[1] > 0)
    a, b = sm[0][ok] / cnt[0][ok], sm[1][ok] / cnt[1][ok]
    n = len(a)

    def sb(ix: np.ndarray) -> tuple[float, float]:
        r = float(np.corrcoef(a[ix], b[ix])[0, 1])
        return r, spearmanBrown(r)

    r0, s0 = sb(np.arange(n))
    bs = np.array([sb(rng.integers(0, n, n)) for _ in range(nboot)])
    return {"n_players": int(n), "n_players_dropped_one_half_empty": int(G - n), "r_halves": r0, "reliability_SB": s0,
            "ci95_SB": np.nanpercentile(bs[:, 1], [2.5, 97.5]).tolist(),
            "ci95_r_halves": np.nanpercentile(bs[:, 0], [2.5, 97.5]).tolist(),
            "median_rows_per_player_per_half": [float(np.median(c[ok])) for c in cnt]}


def weekTable() -> pl.DataFrame:
    games = pl.read_csv(rawDataDir() / "games.csv", null_values=["NA"], columns=["game_id", "week"])
    return games


# ---------------------------------------------------------------------------------------------
def outcomeReliability11(rng: np.random.Generator) -> tuple[dict[str, Any], list[int]]:
    ft = sc.featureTable()
    counts = sc.routeCounts(sc.verticalRoutes(withValues=False))
    prim = sc.population(ft, counts)  # ids defined from attempt counts and route counts only
    stage0 = json.loads((resultsDir() / "speed-carry-stage0.json").read_text())
    got = sc.idsetSha(prim["nfl_id"].to_list())
    assert got == stage0["carry_idset_sha256"], "carry id set hash mismatch"
    ids = prim.select("nfl_id", "combine_position")  # no feature column kept
    del ft, prim
    z = (sc.zRoutes().join(weekTable(), on="game_id").join(ids.select("nfl_id"), on="nfl_id", how="semi")
         .select("nfl_id", pl.col("combine_position").alias("pos"), "week", "z"))
    out: dict[str, Any] = {"id_set_hash_matches_stage0": True, "n_players": ids.height, "n_routes": z.height}
    rule: dict[str, Any] = {}
    for p in sc.POSITIONS:
        d = z.filter(pl.col("pos") == p)
        res = splitHalf(d["nfl_id"].to_numpy(), (d["week"].to_numpy() % 2 == 1), d["z"].to_numpy(), rng, NBOOT)
        res["n_routes"] = d.height
        out[p] = res
    wr, te = out["WR"]["reliability_SB"], out["TE"]["reliability_SB"]
    rule = {
        "stop_WR_below_0.3": bool(wr < STOP_WR),
        "resim_flag_WR_outside_0.72_0.92": bool(not WR_BAND[0] <= wr <= WR_BAND[1]),
        "resim_flag_TE_outside_0.55_0.85": bool(not TE_BAND[0] <= te <= TE_BAND[1]),
        "simulated_values": {"WR": 0.82, "TE": 0.70},
    }
    rule["resim_flag"] = rule["resim_flag_WR_outside_0.72_0.92"] or rule["resim_flag_TE_outside_0.55_0.85"]
    out["rules"] = rule
    return out, ids["nfl_id"].to_list()


def outcomeReliability12(rng: np.random.Generator) -> dict[str, Any]:
    cf, _ = ps.loadCombineSpeed()
    allReps = h2h.attachFeatures(h2h.buildReps(), cf)
    reps = h2h.primaryReps(allReps)
    stage0 = json.loads((resultsDir() / "h2h-stage0.json").read_text())
    assert h2h.repSetSha(reps) == stage0["h2h_rep_set_sha256"], "rep set hash mismatch"
    ids = reps.select(*KEY, "db_id", "route_ran", "season", "week")  # features dropped
    del allReps, reps, cf
    sep = pl.read_csv(rawDataDir() / "player_play.csv", null_values=["NA"], infer_schema_length=20000,
                      columns=[*KEY, "separation_at_pass_forward"])
    t = ids.join(sep, on=KEY, how="left")
    n_missing = int(t["separation_at_pass_forward"].null_count())
    t = t.drop_nulls("separation_at_pass_forward")
    y = t["separation_at_pass_forward"].to_numpy().astype(float)
    route = t["route_ran"].to_numpy()
    mu = {r: y[route == r].mean() for r in np.unique(route)}
    res = y - np.array([mu[r] for r in route])
    odd = t["week"].to_numpy() % 2 == 1
    out: dict[str, Any] = {"id_set_hash_matches_stage0": True, "n_reps": t.height, "n_reps_missing_separation": n_missing,
                           "residual_sd_yd": float(res.std()), "raw_sd_yd": float(y.std()),
                           "n_routes_FE": len(mu), "n_reps_by_half_odd_even": [int(odd.sum()), int((~odd).sum())]}
    out["WR_level"] = splitHalf(t["nfl_id"].to_numpy(), odd, res, rng, NBOOT)
    out["DB_level"] = splitHalf(t["db_id"].to_numpy(), odd, res, rng, NBOOT)
    out["note"] = "report only; residual = separation minus route mean over the primary reps; plain means per player"
    return out


# ---------------------------------------------------------------------------------------------
def smd(a: np.ndarray, b: np.ndarray) -> float:
    sp = np.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2))
    return float((a.mean() - b.mean()) / sp)


def usageLook(prim_ids: list[int], rng: np.random.Generator) -> dict[str, Any]:
    ft = sc.featureTable().filter(pl.col("k") >= sc.MIN_ATT).drop_nulls("cbar")
    counts = sc.routeCounts(sc.verticalRoutes(withValues=False)).select("nfl_id", "n_vert")
    d = ft.join(counts, on="nfl_id", how="left").with_columns(pl.col("n_vert").fill_null(0))
    d = d.with_columns(pl.col("nfl_id").is_in(prim_ids).alias("inc"))
    assert int((d["inc"]).sum()) == len(prim_ids), "included set != primary ids"
    assert bool((d["inc"] == (d["n_vert"] >= sc.MIN_VERT)).all()), "inclusion != >=10 vertical routes"
    out: dict[str, Any] = {"definition": "Combine WR/TE with >= 2 usable forty attempts; included = >= 10 vertical routes (the 79)"}
    for p in sc.POSITIONS:
        m = d.filter(pl.col("combine_position") == p)
        a, b = m.filter(pl.col("inc"))["cbar"].to_numpy(), m.filter(~pl.col("inc"))["cbar"].to_numpy()
        bs = np.array([smd(rng.choice(a, len(a)), rng.choice(b, len(b))) for _ in range(NBOOT)])
        summ = lambda v: {"n": len(v), "mean": float(v.mean()), "sd": float(v.std(ddof=1)),  # noqa: E731
                          "q25": float(np.percentile(v, 25)), "median": float(np.median(v)), "q75": float(np.percentile(v, 75))}
        out[p] = {"included": summ(a), "excluded": summ(b),
                  "excluded_zero_game_appearance_vert": int((m.filter(~pl.col("inc"))["n_vert"] == 0).sum()),
                  "smd_included_minus_excluded": smd(a, b), "smd_ci95": np.percentile(bs, [2.5, 97.5]).tolist(),
                  "mean_diff_ydps": float(a.mean() - b.mean())}
    return out


def main() -> None:
    rng = np.random.default_rng(SEED)
    r11, ids = outcomeReliability11(rng)
    print("#11", {p: (r11[p]["n_players"], round(r11[p]["reliability_SB"], 3), [round(x, 3) for x in r11[p]["ci95_SB"]]) for p in sc.POSITIONS}, r11["rules"])
    usage = usageLook(ids, rng)
    print("usage", {p: (usage[p]["included"]["n"], usage[p]["excluded"]["n"], round(usage[p]["smd_included_minus_excluded"], 2)) for p in sc.POSITIONS})
    r12 = outcomeReliability12(rng)
    print("#12", {k: (r12[k]["n_players"], round(r12[k]["reliability_SB"], 3), [round(x, 3) for x in r12[k]["ci95_SB"]]) for k in ("WR_level", "DB_level")})
    payload = {"question": "Speed Carry Stage 1 (game-only, pre-lock): outcome reliability for #11 and #12, usage look",
               "hard_rule": "no Combine feature value alongside a game outcome; Combine used for eligibility only",
               "method": __doc__, "seed": SEED, "nboot": NBOOT,
               "split": "odd vs even NFL week, seasons pooled; Spearman-Brown 2r/(1+r)",
               "test_11_outcome_reliability": r11, "test_12_outcome_reliability": r12, "usage_look_combine_side": usage}
    print("wrote", writeResults("speed-carry-stage1", r6(payload)).name)


if __name__ == "__main__":
    main()
