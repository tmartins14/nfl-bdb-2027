"""Test #12 pre-registration: outcome-blind simulation of the head-to-head estimator (SAME code as Stage 2).

HARD RULE: no game outcome value is read. The rep structure (who met whom, route, season) and the
Combine feature (WR - DB forty top-speed gap, real attempt means) are REAL; separation is SIMULATED
from scalar variance components in results/reframe-game-structure.json (sep_at_fwd_all). The estimator
is h2h_stage2.Design.fit, the function Stage 2 will run on the real outcome. joinOutcome is never called.

Data-generating process (as reframe_power_sim.simB): y = delta * (C_wr - C_db) + u_wr + v_db + e, with
true capacities C drawn given each player's real attempt mean (measurement model of loadCombineSpeed),
u and v sized to the game variance components minus the part the speed effect already explains, e iid
with the pooled within SD. Route FE are in the estimator; the DGP has no route effect (FE absorb it).

Two steps:
1. method_selection: null coverage (delta = 0) of every inference method; the method with coverage
   >= 0.94 and the narrowest mean half-width is chosen (rule fixed before the full run; ties within
   0.01 yd go to the jackknife).
2. by_delta: for delta in 0, 0.1, 0.2, 0.3, 0.5: mean CI half-width, coverage of the true delta, and the
   probability of each pre-written conclusion row, for the chosen method (all methods are also stored).
"""

import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import h2h_stage2 as h2  # noqa: E402
import reframe_power_sim as ps  # noqa: E402

from bowl.paths import resultsDir  # noqa: E402
from bowl.results import writeResults  # noqa: E402

import os  # noqa: E402

SEED = 20261118
NSIM = int(os.environ.get("H2H_NSIM", "1000"))
DELTAS = [0.0, 0.1, 0.2, 0.3, 0.5]
COVER_MIN = 0.94
ROWS = ["negative", "uninformative", "bounded", "positive_and_bounded", "positive"]


def rowProbs(lo: np.ndarray, hi: np.ndarray, hiU: np.ndarray) -> dict[str, float]:
    """Probability of each mutually exclusive conclusion row (same order as h2h_stage2.rowOf)."""
    neg = hi < 0
    pos, bnd = (lo > 0) & ~neg, (hiU < h2.UPPER_BOUND) & ~neg
    return {"negative": float(neg.mean()), "positive_and_bounded": float((pos & bnd).mean()),
            "positive": float((pos & ~bnd).mean()), "bounded": float((~pos & bnd).mean()),
            "uninformative": float((~neg & ~pos & ~bnd).mean())}


def simulate(reps: pl.DataFrame, cf: pl.DataFrame, gs: dict[str, Any], nsim: int, methods: tuple[str, ...],
             calMethod: str | None = None) -> dict[str, Any]:
    """Run nsim replicates at every delta; summarise every method."""
    vc = gs["designB_game_variance_components"]["sep_at_fwd_all"]
    sdbW, sdbD = vc["by_off"]["sd_between"], vc["by_db"]["sd_between"]
    sdw = 0.5 * (vc["by_off"]["sd_within"] + vc["by_db"]["sd_within"])
    des = h2.makeDesign(reps, "gap")
    desCal = h2.makeDesign(reps, "gap_cal") if calMethod else None
    wi, di = des.wi, des.di
    # player-level frames in the design's cluster order (codes are sorted nfl_id / db_id)
    wp = reps.group_by("nfl_id").agg(pl.col("x_wr").first().alias("xcal"), pl.col("pv_wr").first().alias("postvar")).sort("nfl_id")
    dp = reps.group_by("db_id").agg(pl.col("x_db").first().alias("xcal"), pl.col("pv_db").first().alias("postvar")).sort("db_id")
    tauW, tauD = float(ps.loadCombineSpeed()[1]["WR"]["tau"]), float(ps.loadCombineSpeed()[1]["DB"]["tau"])
    rng = np.random.default_rng(SEED)
    out: dict[str, Any] = {}
    for delta in DELTAS:
        CW = ps.drawTrue(wp, rng, nsim)
        CD = ps.drawTrue(dp, rng, nsim)
        vW = max(sdbW**2 - (delta * tauW) ** 2, 0.0)
        vD = max(sdbD**2 - (delta * tauD) ** 2, 0.0)
        uW = np.sqrt(vW) * rng.standard_normal((des.Gw, nsim))
        uD = np.sqrt(vD) * rng.standard_normal((des.Gd, nsim))
        eps = sdw * rng.standard_normal((des.N, nsim))
        Y = delta * (CW[wi] - CD[di]) + uW[wi] + uD[di] + eps
        res = {m: {"lo": np.empty(nsim), "hi": np.empty(nsim)} for m in methods}
        est = np.empty(nsim)
        hiCal = np.empty(nsim)
        t0 = time.time()
        for s in range(nsim):
            r = des.fit(Y[:, s], methods)
            est[s] = r["est"]
            if calMethod:
                hiCal[s] = desCal.fit(Y[:, s], (calMethod,))[calMethod][1]
            for m in methods:
                res[m]["lo"][s], res[m]["hi"][s] = r[m]
        cell: dict[str, Any] = {"mean_est": float(est.mean()), "sd_est": float(est.std()),
                                "attenuation_mean_est_over_delta": (float(est.mean() / delta) if delta else None),
                                "seconds": round(time.time() - t0, 1), "methods": {}}
        for m in methods:
            lo, hi = res[m]["lo"], res[m]["hi"]
            bounded, positive = hi < h2.UPPER_BOUND, lo > 0
            cell["methods"][m] = {
                "mean_ci95_halfwidth": float(((hi - lo) / 2).mean()),
                "coverage95": float(((lo <= delta) & (delta <= hi)).mean()),
                "p_upper_lt_0p5": float(bounded.mean()),
                "p_lower_gt_0": float(positive.mean()),
                "p_row_raw_upper": rowProbs(lo, hi, hi),
            }
            if m == calMethod:
                cell["methods"][m]["p_upper_U_lt_0p5"] = float((np.maximum(hi, hiCal) < h2.UPPER_BOUND).mean())
                cell["methods"][m]["p_row"] = rowProbs(lo, hi, np.maximum(hi, hiCal))
                cell["methods"][m]["mean_ci95_halfwidth_calibrated"] = float(((hiCal - lo) / 2).mean())
        out[f"delta={delta}"] = cell
        print(f"delta {delta}: {cell['seconds']}s  " + "  ".join(
            f"{m} cov {cell['methods'][m]['coverage95']:.3f} hw {cell['methods'][m]['mean_ci95_halfwidth']:.3f}"
            for m in methods), flush=True)
    return out


def main() -> None:
    gs = json.loads((resultsDir() / "reframe-game-structure.json").read_text())
    cf, _ = ps.loadCombineSpeed()
    reps = h2.primaryReps(h2.attachFeatures(h2.buildReps(), cf))
    stage0 = json.loads((resultsDir() / "h2h-stage0.json").read_text())
    assert h2.repSetSha(reps) == stage0["h2h_rep_set_sha256"], "sim rep set differs from stage 0"
    print(f"reps {reps.height}, nsim {NSIM}", flush=True)
    methods = h2.Design.METHODS
    allm = simulate(reps, cf, gs, NSIM, methods, calMethod=h2.INFERENCE)
    null = allm["delta=0.0"]["methods"]
    eligible = [m for m in methods if null[m]["coverage95"] >= COVER_MIN]
    chosen = min(eligible, key=lambda m: null[m]["mean_ci95_halfwidth"]) if eligible else max(methods, key=lambda m: null[m]["coverage95"])
    # tie rule (fixed before the full run): within 0.01 yd of the narrowest, prefer the deterministic jackknife
    if eligible and "jack_cgm_t" in eligible and null["jack_cgm_t"]["mean_ci95_halfwidth"] - null[chosen]["mean_ci95_halfwidth"] <= 0.01:
        chosen = "jack_cgm_t"
    selection = {
        "rule": f"null coverage >= {COVER_MIN}; narrowest mean half-width among those (within 0.01 yd: prefer the deterministic jackknife); else highest coverage",
        "null_coverage": {m: null[m]["coverage95"] for m in methods},
        "null_halfwidth": {m: null[m]["mean_ci95_halfwidth"] for m in methods},
        "eligible": eligible,
        "chosen": chosen,
        "stage2_constant_INFERENCE": h2.INFERENCE,
        "stage2_constant_matches": chosen == h2.INFERENCE,
        "mc_se_of_coverage": float(np.sqrt(0.95 * 0.05 / NSIM)),
    }
    print("selection:", {k: selection[k] for k in ("chosen", "eligible", "stage2_constant_matches")}, flush=True)
    use = h2.INFERENCE
    table = {d: {"mean_ci95_halfwidth": c["methods"][use]["mean_ci95_halfwidth"],
                 "coverage95": c["methods"][use]["coverage95"],
                 "p_upper_U_lt_0p5": c["methods"][use]["p_upper_U_lt_0p5"],
                 "p_upper_raw_lt_0p5": c["methods"][use]["p_upper_lt_0p5"],
                 "p_lower_gt_0": c["methods"][use]["p_lower_gt_0"],
                 "p_row": c["methods"][use]["p_row"],
                 "mean_est": c["mean_est"]} for d, c in allm.items()}
    payload = {
        "question": "Test #12 Speed Exchange Rate: precision, null coverage and conclusion probabilities of the Stage 2 estimator.",
        "hard_rule": "no game outcome value read; real rep structure and Combine feature, simulated separation",
        "method": __doc__,
        "seed": SEED,
        "nsim": NSIM,
        "bootstrap_reps": h2.BOOT_B,
        "primary_definition": "both players >= 2 usable forty attempts",
        "h2h_rep_set_sha256": h2.repSetSha(reps),
        "n_reps": reps.height,
        "n_wr": int(reps["nfl_id"].n_unique()),
        "n_db": int(reps["db_id"].n_unique()),
        "inputs": ["results/reframe-game-structure.json (designB_game_variance_components.sep_at_fwd_all)",
                   "raw tracking via h2h_stage2.buildReps (ids/labels)", "combine forty attempts via reframe_power_sim.loadCombineSpeed"],
        "chosen_method": use,
        "method_selection": selection,
        "by_delta": table,
        "row_definitions": "negative: upper95<0; positive: lower95(raw gap)>0; bounded: U=max(upper95 raw, upper95 calibrated gap)<0.5; rows mutually exclusive in this order",
        "all_methods_by_delta": allm,
        "caveats": ["DGP has no pair-level, play-level or game-level random effect and normal errors",
                    "separation_at_pass_forward is receiver-to-nearest-defender, which may not be the matched DB; the sim treats it as the matched-pair outcome",
                    "variance components come from the full rep set with separation, not only reps with a Combine feature"],
    }
    path = writeResults("h2h-sim", ps.r6(payload))
    print(f"wrote {path.name}")


if __name__ == "__main__":
    main()
