"""Pull Burst power simulation: outcome-blind, the full Stage-2 core on simulated outcomes.

No game outcome is read. The feature side is real: the design matrix, Pull Burst and draft classes of
the 50 drafted OL with all three pulls who meet the primary outcome's snap thresholds (ids from the
ol_metrics opportunity rules, as in ol_pull_check.py; no outcome value). Outcomes are generated:

- True trait: a draw of the true Pull Burst trait given the observed residual (reliability 0.654 net of
  the baseline), so the observed feature is the trait plus measurement error.
- True outcome (net of baseline) = -rho * true trait + sqrt(1 - rho^2) * noise, so the true partial r
  is -rho (the hypothesised direction is negative; rho is quoted as a magnitude).
- Baseline signal: a random linear combination of the real baseline columns carrying base_share of the
  outcome variance (0.10), so the baseline model has something to fit, as in the real data.
- Measurement noise: split-half design. Odd and even halves are true value + independent noise; the
  observed outcome is their mean. Variant "raw": the raw split-half reliability is 0.611 (the observed
  ol-metrics value), so the reliability net of baseline is (0.611 - 0.10) / 0.90 = 0.568. Variant
  "net": the reliability net of baseline is 0.611 (the convention behind results/ol-pull-check.json).

Each simulation then runs the Stage-2 core: outcome gate (split-half Spearman-Brown >= 0.3; the
feature gate is the real 0.654 and passes), primary partial r with a percentile player bootstrap
(refit per draw), the leave-one-class-out delta-RMSE bootstrap (whole run redone per draw), and the
wording row from wordingRow(). Bootstrap draws inside each simulation: 200 (the real run uses 2,000),
so intervals are slightly noisier than the real ones. Sensitivities and BH do not affect the row
(a sensitivity sign flip would only lower it), so they are not simulated: reported rows are the
primary-decides rows.

Run: uv run python notebooks/pull_burst_sim.py [--n-sims 1000] [--n-boot 200] [--workers 8]
Output: results/pull-burst-sim.json. Seed 20261111, one generator per (variant, rho, sim).
"""

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import math
import sys
from multiprocessing import get_context
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ol_inventory as oi
import ol_pull_check as opc
import pull_burst_stage2 as pbs
import viability_combine as vc

from bowl.results import writeResults

RHOS = [0.0, 0.1, 0.2, 0.3]
REL_F, REL_O, BASE_SHARE = 0.654, 0.611, 0.10
VARIANTS = ["raw", "net"]
_STATE: dict[str, Any] = {}


def simulateY(
    an: dict[str, Any], rho: float, variant: str, rng: np.random.Generator
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Observed outcome and its odd/even halves for one simulation (see module docstring)."""
    x, pb = an["x"], an["pb"]
    n = len(pb)
    rf = oi.residBatch(pb[:, None], x, np.arange(n)[None])[0, :, 0]
    z = (rf - rf.mean()) / rf.std()
    tf = math.sqrt(REL_F) * z + math.sqrt(1 - REL_F) * rng.standard_normal(n)
    to = -rho * tf + math.sqrt(1 - rho**2) * rng.standard_normal(n)
    base = x @ rng.standard_normal(x.shape[1])
    base = (base - base.mean()) / base.std()
    if variant == "raw":
        true = math.sqrt(BASE_SHARE) * base + math.sqrt(REL_O - BASE_SHARE) * to
        noise_var = 1 - REL_O
    else:
        true = math.sqrt(BASE_SHARE) * base + math.sqrt((1 - BASE_SHARE) * REL_O) * to
        noise_var = (1 - BASE_SHARE) * (1 - REL_O)
    e = math.sqrt(2 * noise_var)
    ha = true + e * rng.standard_normal(n)
    hb = true + e * rng.standard_normal(n)
    return (ha + hb) / 2, ha, hb


def oneSim(task: tuple[str, int, int]) -> dict[str, Any]:
    """One simulated Stage-2 core run; returns the row and the numbers behind it."""
    variant, ri, sim = task
    an = _STATE["an"]
    n_boot = _STATE["n_boot"]
    vi = VARIANTS.index(variant)
    y, ha, hb = simulateY(an, RHOS[ri], variant, pbs.rngFor(1000 + vi, ri, sim))
    sb = oi.sbUp(float(np.corrcoef(ha, hb)[0, 1]))
    gate_ok = bool(np.isfinite(sb) and sb >= pbs.GATE_OUTCOME)
    if not gate_ok:
        return {"row": 0, "r": None, "half": None, "d_hi": None, "d_half": None}
    a = dict(an)
    a["y"] = (y - y.mean()) / y.std(ddof=1)
    core = pbs.primaryCore(a, n_boot, key=(2000 + vi, ri, sim))
    ci, d_ci = core["ci95"], core["loco"]["delta_rmse_ci95"]
    try:
        row = pbs.wordingRow(False, core["partial_r"], ci, d_ci)
    except ValueError:
        return {"row": -1, "r": core["partial_r"], "half": None, "d_hi": None, "d_half": None}
    return {
        "row": row,
        "r": core["partial_r"],
        "half": (ci[1] - ci[0]) / 2,
        "d_hi": d_ci[1],
        "d_half": (d_ci[1] - d_ci[0]) / 2,
    }


def initWorker(an: dict[str, Any], n_boot: int) -> None:
    """Share the real feature matrices with each worker process."""
    _STATE["an"], _STATE["n_boot"] = an, n_boot


def summarise(res: list[dict[str, Any]]) -> dict[str, Any]:
    """Row frequencies, medians and Monte Carlo standard errors for one (variant, rho) cell."""
    n = len(res)
    rows = np.array([r["row"] for r in res])
    counts = {str(k): int((rows == k).sum()) for k in [-1, 0, 1, 2, 3, 4, 5, 6]}
    share = {k: v / n for k, v in counts.items()}
    mcse = {k: math.sqrt(p * (1 - p) / n) for k, p in share.items()}
    ok = [r for r in res if r["r"] is not None]
    r = np.array([x["r"] for x in ok])
    hw = np.array([x["half"] for x in ok if x["half"] is not None])
    dh = np.array([x["d_half"] for x in ok if x["d_half"] is not None])
    d_hi = np.array([x["d_hi"] for x in ok if x["d_hi"] is not None])
    uv = share["1"] + share["3"]
    return {
        "n_sims": n,
        "row_counts": counts,
        "row_share": share,
        "row_share_mc_se": mcse,
        "share_under_valued_sentence_rows_1_or_3": uv,
        "share_primary_interval_excludes_0_negative_rows_1_or_2": share["1"] + share["2"],
        "share_delta_rmse_interval_below_0": float((d_hi < 0).mean()) if len(d_hi) else None,
        "median_observed_partial_r": float(np.median(r)),
        "median_ci_half_width": float(np.median(hw)),
        "median_delta_rmse_ci_half_width": float(np.median(dh)),
    }


def main() -> None:
    """Build the real 50-player feature side, run the simulations, write the JSON."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-sims", type=int, default=1000)
    ap.add_argument("--n-boot", type=int, default=200)
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = ap.parse_args()

    players = opc.loadPlayers()
    mats = pbs.firstClipMats(players)
    ol_ids = [int(i) for i in players["nfl_id"].to_list()]
    q = opc.qualifyingSets(ol_ids)  # opportunity id sets only, no outcome value
    fr = pbs.buildFrame(players, mats, "drafted", pbs.BASE_COV)
    gate_f = pbs.featureGate(fr, 2000, pbs.rngFor(1))
    dummy = {
        i: float(j) for j, i in enumerate(sorted(q["adj_peak_prob"]))
    }  # ids only, not outcomes
    an = pbs.analysisSet(fr, dummy)
    n, k = an["n"], an["k"]

    tasks = [(v, ri, s) for v in VARIANTS for ri in range(len(RHOS)) for s in range(args.n_sims)]
    ctx = get_context("spawn")
    with ctx.Pool(args.workers, initializer=initWorker, initargs=(an, args.n_boot)) as pool:
        res = pool.map(oneSim, tasks, chunksize=25)
    out: dict[str, Any] = {
        "meta": {
            "seed": pbs.SEED,
            "outcome_blind": True,
            "simulated_outcomes_only": True,
            "n_players": n,
            "k_realised": k,
            "n_by_class": {
                str(int(c)): int((an["year"] == c).sum()) for c in np.unique(an["year"])
            },
            "n_sims_per_cell": args.n_sims,
            "n_boot_inside_each_sim": args.n_boot,
            "n_boot_real_run": pbs.N_BOOT,
            "rel_feature_net_of_baseline": REL_F,
            "rel_outcome_split_half_raw": REL_O,
            "baseline_share_of_outcome_variance": BASE_SHARE,
            "rho_definition": "true partial r between true trait and true outcome is -rho (negative = hypothesised)",
            "feature_gate_real": gate_f,
            "variants": {
                "raw": "raw outcome reliability 0.611; reliability net of baseline (0.611-0.10)/0.90 = 0.568",
                "net": "outcome reliability net of baseline 0.611 (the ol-pull-check true-r convention)",
            },
            "expected_observed_r_over_rho": {
                "raw": math.sqrt(REL_F * (REL_O - BASE_SHARE) / (1 - BASE_SHARE)),
                "net": math.sqrt(REL_F * REL_O),
            },
            "wording_rows": {str(k_): v[0] for k_, v in pbs.WORDING.items()},
            "row_minus_1": "interval could not be formed (under 90% finite bootstrap draws)",
            "not_simulated": "sensitivities and BH: the row is decided by the primary alone",
        },
        "cells": {},
    }
    i = 0
    for v in VARIANTS:
        out["cells"][v] = {}
        for ri, rho in enumerate(RHOS):
            cell = res[i : i + args.n_sims]
            i += args.n_sims
            out["cells"][v][f"rho_{rho}"] = summarise(cell)
    path = writeResults("pull-burst-sim", vc.cleanValue(out))
    print(f"wrote {path.name}; n {n}, k {k}, {args.n_sims} sims per cell, {args.n_boot} boot draws")
    for v in VARIANTS:
        for rho in RHOS:
            c = out["cells"][v][f"rho_{rho}"]
            print(
                f"[{v}] rho {rho}: rows",
                {k_: round(s, 3) for k_, s in c["row_share"].items() if s > 0},
                f"median r {c['median_observed_partial_r']:.3f} half {c['median_ci_half_width']:.3f}",
            )


if __name__ == "__main__":
    main()
