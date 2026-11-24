"""Rule B (approved 2026-11-24, written before it ran): does faster pre-throw speed go with completions? POST-LOCK, EXPLORATORY.

Reps: all targeted verticals in the Speed Carry set (thrown, targeted, no sack/scramble): 1,154 reps from 75 players (power-change1 D4).
Exposure: his peak speed from the snap to the pass_forward frame (yd/s). Primary outcome: completion (pass_result == C). Secondary: air
yards (pass_length), reported with NO verdict. Model: linear probability model with player fixed effects and controls for t_forward,
man/zone (a missing coverage label gets its own flag) and route type; CR1 standard errors clustered by team-season (stands in for the QB;
player_play has no passer id), 95% CI from t(G - 1). Same design as power_change1.designs D2 / D4, same estimator (power_change1.clusterSlope).
Verdicts, mechanical from the completion interval (rows written in advance, see verdictRows):
  "faster goes with completions" if the low end > 0;  "any effect is small" if the high end < +5 pp per yd/s;  otherwise "not settled".
It runs once and is reported whatever it shows. Test 14 enters the BH family (the m = 13 list in results/bh-family.json, earlier entries unchanged).
The writeup chain: Combine to game speed (test 11), then game speed to completion (this test); Combine is not linked directly to completion.
Run: BDB_DATA_DIR=<raw> PYTHONPATH=src:notebooks PC1_CACHE=<dir> python notebooks/speed_to_result.py
"""

import json
import math

import numpy as np
import polars as pl

LABEL = "post-lock, exploratory; rule approved before it ran"
OUT_NAME = "speed-to-result"
SMALL_PP = 0.05  # completion probability per 1 yd/s: "small" means the interval excludes +5 pp on the high side
EXPECT_REPS, EXPECT_PLAYERS = 1154, 75
KEY = ["game_id", "play_id", "nfl_id"]
ROW_FASTER = "faster goes with completions"
ROW_SMALL = "any effect is small"
ROW_UNSETTLED = "not settled"


def verdictRows(lo: float, hi: float, small: float = SMALL_PP) -> list[str]:
    """The pre-written rows that fire for a completion interval [lo, hi] (probability per yd/s).

    faster goes with completions: lo > 0.  any effect is small: hi < small.  Neither: not settled.
    Both can fire together (a positive but small effect); the list then holds both, in that order."""
    rows = []
    if lo > 0:
        rows.append(ROW_FASTER)
    if hi < small:
        rows.append(ROW_SMALL)
    return rows or [ROW_UNSETTLED]


def betaCf(a: float, b: float, x: float) -> float:
    """Continued fraction for the incomplete beta function (modified Lentz, Numerical Recipes betacf)."""
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-14:
            break
    return h


def twoSidedP(b: float, se: float, G: int) -> float:
    """Two-sided p from t = b / se on G - 1 df: p = I_x(df/2, 1/2) with x = df / (df + t^2). scipy is not in the venv."""
    df = G - 1.0
    t2 = (b / se) ** 2
    x = df / (df + t2)
    if t2 == 0:
        return 1.0
    a, bb = df / 2.0, 0.5
    lnBeta = math.lgamma(a) + math.lgamma(bb) - math.lgamma(a + bb)
    front = math.exp(a * math.log(x) + bb * math.log1p(-x) - lnBeta)
    return float(front * betaCf(a, bb, x) / a if x < (a + 1) / (a + bb + 2) else 1.0 - front * betaCf(bb, a, 1.0 - x) / bb)


def buildFrame() -> pl.DataFrame:
    """Targeted-vertical reps with exposure and outcomes; the build is power_change1's (keys / expo / outc frames) joined here."""
    import power_change1 as pc

    c = pc.cacheDir()
    if not all((c / f"{n}.parquet").exists() for n in ("keys", "expo", "outc")):
        pc.stageBuild()
    keys, expo, outc = (pl.read_parquet(c / f"{n}.parquet") for n in ("keys", "expo", "outc"))
    k = keys.filter(pl.col("thrown") & pl.col("target") & ~pl.col("sack_or_scramble"))
    return (k.join(expo.select(*KEY, "peak_prethrow"), on=KEY, how="inner").filter(pl.col("peak_prethrow").is_not_null())
            .join(outc, on=KEY, how="left").sort(KEY))


def fitOutcomes(d: pl.DataFrame) -> dict[str, dict]:
    """Slope of each outcome on the pre-throw peak under the D2 / D4 design; completion uses all rows, air yards its non-missing rows."""
    import power_change1 as pc

    out = {}
    for o in ("completion", "air_yards"):
        dd = d.filter(pl.col(o).is_not_null() & pl.col(o).is_not_nan())
        D, cl = pc.designs(dd)["D2_playerFE_controls_clusterTeamSeason"]
        f = pc.clusterSlope(dd["peak_prethrow"].to_numpy(), D, dd[o].to_numpy()[:, None], cl)
        withinSd = dd.with_columns((pl.col("peak_prethrow") - pl.col("peak_prethrow").mean().over("nfl_id")).alias("w"))["w"].std()
        b, se, G = float(f["b"][0]), float(f["se"][0]), int(f["G"])
        out[o] = {"n_reps": dd.height, "n_players": int(dd["nfl_id"].n_unique()), "n_team_seasons": G, "b": b, "se": se,
                  "lo": float(f["lo"][0]), "hi": float(f["hi"][0]), "t_crit": float(f["t"]), "p_two_sided": twoSidedP(b, se, G),
                  "mean_outcome": float(dd[o].mean()), "sd_exposure_within_player": float(withinSd)}
    return out


def crossCheckBruteForce(d: pl.DataFrame) -> dict[str, float]:
    """The completion slope and CR1 SE re-derived without the FWL shortcut: one OLS on [x, D], sandwich built by hand."""
    import power_change1 as pc

    D, cl = pc.designs(d)["D2_playerFE_controls_clusterTeamSeason"]
    X = np.column_stack([d["peak_prethrow"].to_numpy(), D])
    y = d["completion"].to_numpy()
    XtXi = np.linalg.pinv(X.T @ X)
    beta = XtXi @ X.T @ y
    e = y - X @ beta
    ug, inv = np.unique(cl, return_inverse=True)
    meat = np.zeros((X.shape[1], X.shape[1]))
    for g in range(len(ug)):
        sg = X[inv == g].T @ e[inv == g]
        meat += np.outer(sg, sg)
    G, N, K = len(ug), len(y), np.linalg.matrix_rank(X)
    V = XtXi @ meat @ XtXi * G / (G - 1) * (N - 1) / (N - K)
    return {"b": float(beta[0]), "se": float(np.sqrt(V[0, 0]))}


def main() -> None:
    import bh_family as bh
    import film_queue as fq
    from bowl.paths import resultsDir
    from bowl.results import writeResults

    d = buildFrame()
    nReps, nPlayers = d.height, int(d["nfl_id"].n_unique())
    fits = fitOutcomes(d)
    comp, air = fits["completion"], fits["air_yards"]
    rows = verdictRows(comp["lo"], comp["hi"])
    chk = crossCheckBruteForce(d.filter(pl.col("completion").is_not_null()))
    prior = json.loads((resultsDir() / "bh-family.json").read_text())["alongside_m13"]["tests"]
    tests = [(t["test"], float(t["p"])) for t in prior] + [("Speed to completion #14 (revision, post-lock exploratory)", comp["p_two_sided"])]
    fam = bh.family(tests)
    p14 = fam["tests"][-1]["bh_adjusted_p"]
    pp = lambda v: round(100 * v, 2)  # noqa: E731
    out = {
        "label": LABEL, "method": __doc__,
        "question": "Within a player, does a faster pre-throw peak go with a completion on a targeted vertical?",
        "n_reps": nReps, "n_players": nPlayers, "reproduces_1154_reps_75_players": nReps == EXPECT_REPS and nPlayers == EXPECT_PLAYERS,
        "n_team_seasons": comp["n_team_seasons"],
        "primary_completion": {**comp, "estimate_pp_per_ydps": pp(comp["b"]), "ci95_pp": [pp(comp["lo"]), pp(comp["hi"])],
                               "verdict_rows_fired": rows, "verdict": " and ".join(rows), "small_threshold_pp": 100 * SMALL_PP},
        "secondary_air_yards": {**air, "estimate_yd_per_ydps": air["b"], "ci95_yd": [air["lo"], air["hi"]], "verdict": "none (reported only)"},
        "brute_force_cross_check_completion": chk,
        "bh": {"family": fam, "test_14_bh_adjusted_p": p14, "m": fam["m"],
               "note": "earlier 13 entries copied from results/bh-family.json alongside_m13, unchanged; #14 appended"},
        "chain": "Combine to game speed is test 11 (r 0.42); game speed to completion is this test. Combine is not linked directly to completion.",
    }
    path = writeResults(OUT_NAME, fq._round(out, 4))
    print(f"wrote {path.name}: reps {nReps}, players {nPlayers}, team-seasons {comp['n_team_seasons']}")
    print(f"  completion {pp(comp['b'])} pp per yd/s, 95% CI [{pp(comp['lo'])}, {pp(comp['hi'])}], p {comp['p_two_sided']:.3f}; verdict: {out['primary_completion']['verdict']}")
    print(f"  air yards {air['b']:.3f} yd per yd/s, 95% CI [{air['lo']:.3f}, {air['hi']:.3f}] (n {air['n_reps']}); BH p #14 = {p14}; brute-force check b {chk['b']:.5f} se {chk['se']:.5f}")


if __name__ == "__main__":
    main()
