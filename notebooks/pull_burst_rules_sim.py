"""Pull Burst alternative out-of-class rules: outcome-blind simulation of rules R0-R6 x primary interval.

No game outcome is read and PULL_BURST_LOCKED is never set. Same design as pull_burst_sim.py: real
50-player feature side (ids only from opc.qualifyingSets), simulated outcomes from
pull_burst_sim.simulateY with the same generator keys (so the simulated datasets match that run).
Per simulation, one set of bootstrap draws (player resamples, shared by every statistic) gives:

- primary partial r, percentile interval two-sided 95% and two-sided 90% (= one-sided 95%);
- leave-one-class-out delta RMSE (baseline + Pull Burst minus baseline) with the full baseline
  (pbs.BASE_COV), the lean baseline (pbs.LEAN_COV) and a ridge baseline (penalty by inner
  leave-one-out on the training players; baseline columns penalised; feature, year intercepts not);
- held-out partial r: per fold, baseline->feature and baseline->outcome fitted on the training
  classes (training-year intercepts; held-out class gets their mean), held-out residuals pooled over
  the folds and correlated; refit per draw.

Gain rules: R0 full, 95% interval < 0; R1 full, point < 0; R2 lean, interval < 0; R3 lean, point < 0;
R4 held-out r, 95% interval < 0; R5 held-out r, 90% interval < 0 (one-sided 95%); R6 ridge, interval < 0.
Wording row per (primary level, rule) from pbs.wordingRow (gain passed as a signed dummy bound).
Sensitivities and BH are not simulated (they cannot raise a row). Seed 20261111.

Run: uv run python notebooks/pull_burst_rules_sim.py [--n-sims 1000] [--n-boot 200] [--workers 7]
Output: results/pull-burst-rules-sim.json
"""

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import math
import sys
import time
from multiprocessing import get_context
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ol_inventory as oi
import ol_pull_check as opc
import pull_burst_sim as pbsim
import pull_burst_stage2 as pbs
import viability_combine as vc

from bowl.results import writeResults

RHOS = pbsim.RHOS
VARIANTS = pbsim.VARIANTS
RULES = ["R0", "R1", "R2", "R3", "R4", "R5", "R6"]
LEVELS = {"95": (2.5, 97.5), "90": (5.0, 95.0)}
RIDGE_GRID = np.logspace(-1, 3, 9)
_STATE: dict[str, Any] = {}


def ciPct(d: np.ndarray, n_boot: int, lo: float, hi: float) -> list[float | None]:
    """Percentile interval of the finite draws (None when under 90% finite), as pbs.ciOfDraws."""
    d = d[np.isfinite(d)]
    if len(d) < pbs.MIN_BOOT_SHARE * n_boot:
        return [None, None]
    return [float(np.percentile(d, lo)), float(np.percentile(d, hi))]


def foldStats(
    y: np.ndarray,
    xz: np.ndarray,
    pb: np.ndarray,
    year: np.ndarray,
    ix: np.ndarray,
    classes: list[int],
) -> tuple[float, float]:
    """Ridge delta RMSE and held-out partial r over resampled rows ix (one pass over the folds).

    Returns (ridge delta RMSE, held-out partial r); NaN when no fold is usable.
    """
    yb, xb, pbb, yrb = y[ix], xz[ix], pb[ix], year[ix]
    s0 = s1 = 0.0
    cnt = 0
    res_y: list[np.ndarray] = []
    res_f: list[np.ndarray] = []
    for c in classes:
        te = yrb == c
        tr = ~te
        if not te.any() or not tr.any():
            continue
        yrs = np.unique(yrb[tr])
        d_tr = (yrb[tr][:, None] == yrs[None, :]).astype(float)
        # held-out residuals: baseline -> feature and baseline -> outcome on the training classes
        a_tr = np.column_stack([xb[tr], d_tr])
        beta = np.linalg.lstsq(a_tr, np.column_stack([yb[tr], pbb[tr]]), rcond=None)[0]
        k = xb.shape[1]
        pred = xb[te] @ beta[:k] + beta[k:].mean(axis=0)
        res_y.append(yb[te] - pred[:, 0])
        res_f.append(pbb[te] - pred[:, 1])
        # ridge out-of-class fits, baseline only and baseline + feature (feature unpenalised)
        for with_f in (False, True):
            free_tr = np.column_stack([pbb[tr], d_tr]) if with_f else d_tr
            beta_r = ridgeBeta(xb[tr], free_tr, yb[tr])
            m = beta_r.shape[0] - len(yrs)
            ntr_pen = k
            if with_f:
                pr = xb[te] @ beta_r[:ntr_pen] + pbb[te] * beta_r[ntr_pen] + beta_r[m:].mean()
            else:
                pr = xb[te] @ beta_r[:ntr_pen] + beta_r[m:].mean()
            sse = float(((yb[te] - pr) ** 2).sum())
            if with_f:
                s1 += sse
            else:
                s0 += sse
        cnt += int(te.sum())
    if cnt == 0:
        return float("nan"), float("nan")
    ry, rf = np.concatenate(res_y), np.concatenate(res_f)
    if ry.std() < 1e-12 or rf.std() < 1e-12:
        r4 = float("nan")
    else:
        r4 = float(np.corrcoef(ry, rf)[0, 1])
    return math.sqrt(s1 / cnt) - math.sqrt(s0 / cnt), r4


def ridgeBeta(x_pen: np.ndarray, x_free: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Ridge coefficients [penalised block, free block] with the penalty chosen by inner LOO."""
    a = np.column_stack([x_pen, x_free])
    npen = x_pen.shape[1]
    p = a.shape[1]
    g = a.T @ a
    pen = np.zeros(p)
    pen[:npen] = 1.0
    mats = g[None] + RIDGE_GRID[:, None, None] * np.diag(pen)[None]
    minv = np.linalg.inv(mats)
    w = minv @ (a.T @ y)
    h = np.einsum("ip,lpq,iq->li", a, minv, a)
    loo = (y[None] - w @ a.T) / np.maximum(1 - h, 1e-6)
    return w[int(np.argmin((loo**2).mean(axis=1)))]


def drawStats(
    an: dict[str, Any], xz_lean: np.ndarray, ix: np.ndarray, classes: list[int]
) -> np.ndarray:
    """Four statistics on resampled rows ix: delta RMSE full, lean, ridge; held-out partial r."""
    y, pb, year = an["y"], an["pb"], an["year"]
    try:
        out = []
        for xz in (an["xz"], xz_lean):
            s0, c0 = pbs.locoSse(y, xz, None, year, ix, classes)
            s1, c1 = pbs.locoSse(y, xz, pb, year, ix, classes)
            out.append(math.sqrt(s1 / c1) - math.sqrt(s0 / c0))
        d_ridge, r4 = foldStats(y, an["xz"], pb, year, ix, classes)
        return np.array([out[0], out[1], d_ridge, r4])
    except (ZeroDivisionError, np.linalg.LinAlgError):
        return np.full(4, np.nan)


def upperBelow0(ci: list[float | None]) -> bool:
    """True when an interval exists and its upper end is below 0."""
    return ci[1] is not None and ci[1] < 0


def oneSim(task: tuple[str, int, int]) -> dict[str, Any]:
    """One simulated dataset: every rule and both primary levels on shared bootstrap draws."""
    variant, ri, sim = task
    an, xz_lean, n_boot = _STATE["an"], _STATE["xz_lean"], _STATE["n_boot"]
    vi = VARIANTS.index(variant)
    y, ha, hb = pbsim.simulateY(an, RHOS[ri], variant, pbs.rngFor(1000 + vi, ri, sim))
    sb = oi.sbUp(float(np.corrcoef(ha, hb)[0, 1]))
    if not bool(np.isfinite(sb) and sb >= pbs.GATE_OUTCOME):
        return {"gate": False, "rows": {}, "gain": {}}
    a = dict(an)
    a["y"] = (y - y.mean()) / y.std(ddof=1)
    n = a["n"]
    classes = sorted(int(c) for c in np.unique(a["year"]))
    rng = pbs.rngFor(4000 + vi, ri, sim)
    ixs = rng.integers(0, n, (n_boot, n))
    yy = np.column_stack([a["y"], a["pb"]])
    r0 = float(np.corrcoef(*oi.residBatch(yy, a["x"], np.arange(n)[None])[0].T)[0, 1])
    rb = oi.corrBatch(oi.residBatch(yy, a["x"], ixs))[:, 0, 1]
    cis = {lv: ciPct(rb, n_boot, *LEVELS[lv]) for lv in LEVELS}
    full = np.arange(n)
    point = drawStats(a, xz_lean, full, classes)
    boot = np.array([drawStats(a, xz_lean, ix, classes) for ix in ixs])  # (B, 4)
    c95 = {j: ciPct(boot[:, j], n_boot, 2.5, 97.5) for j in range(4)}
    c90_r4 = ciPct(boot[:, 3], n_boot, 5.0, 95.0)
    gain = {
        "R0": upperBelow0(c95[0]),
        "R1": bool(point[0] < 0),
        "R2": upperBelow0(c95[1]),
        "R3": bool(point[1] < 0),
        "R4": upperBelow0(c95[3]),
        "R5": upperBelow0(c90_r4),
        "R6": upperBelow0(c95[2]),
    }
    rows: dict[str, dict[str, int]] = {}
    for lv, ci in cis.items():
        rows[lv] = {}
        for rule in RULES:
            try:
                rows[lv][rule] = pbs.wordingRow(False, r0, ci, [0.0, -1.0 if gain[rule] else 1.0])
            except ValueError:
                rows[lv][rule] = -1
    return {"gate": True, "rows": rows, "gain": gain}


def initWorker(an: dict[str, Any], xz_lean: np.ndarray, n_boot: int) -> None:
    """Share the real feature matrices with each worker process."""
    _STATE.update(an=an, xz_lean=xz_lean, n_boot=n_boot)


def share(k: int, n: int) -> tuple[float, float]:
    """Proportion and its Monte Carlo SE."""
    p = k / n
    return p, math.sqrt(p * (1 - p) / n)


def summariseCell(res: list[dict[str, Any]]) -> dict[str, Any]:
    """Per (level, rule): shares of row 1, row 3, rows 1-or-3, with Monte Carlo SEs; gain shares."""
    n = len(res)
    out: dict[str, Any] = {"n_sims": n, "gate_fail_share": sum(not r["gate"] for r in res) / n}
    for lv in LEVELS:
        for rule in RULES:
            rows = np.array([r["rows"][lv][rule] if r["gate"] else 0 for r in res])
            c1, c3 = int((rows == 1).sum()), int((rows == 3).sum())
            p13, se13 = share(c1 + c3, n)
            p1, se1 = share(c1, n)
            p3, se3 = share(c3, n)
            gains = [r["gain"][rule] for r in res if r["gate"]]
            out[f"P{lv}_{rule}"] = {
                "share_rows_1_or_3": p13,
                "mc_se_rows_1_or_3": se13,
                "share_row_1": p1,
                "mc_se_row_1": se1,
                "share_row_3": p3,
                "mc_se_row_3": se3,
                "share_gain_rule_true": float(np.mean(gains)) if gains else None,
            }
    return out


def verdicts(cells: dict[str, Any]) -> dict[str, Any]:
    """Pre-fixed rule: rows 1-or-3 <= 0.10 at r 0, >= 0.30 at r 0.3, ratio >= 3, in both variants."""
    out: dict[str, Any] = {}
    for lv in LEVELS:
        for rule in RULES:
            key = f"P{lv}_{rule}"
            entry: dict[str, Any] = {}
            ok = True
            for v in VARIANTS:
                r0 = cells[v]["rho_0.0"][key]["share_rows_1_or_3"]
                r3 = cells[v]["rho_0.3"][key]["share_rows_1_or_3"]
                ratio = (r3 / r0) if r0 > 0 else None  # None = rate at 0 is exactly 0
                p = bool(r0 <= 0.10 and r3 >= 0.30 and (ratio is None or ratio >= 3))
                entry[v] = {"rate_rho_0": r0, "rate_rho_0.3": r3, "ratio": ratio, "pass": p}
                ok = ok and p
            entry["pass_both_variants"] = ok
            out[key] = entry
    passing = [k for k, e in out.items() if e["pass_both_variants"]]
    best = (
        min(passing, key=lambda k: max(out[k][v]["rate_rho_0"] for v in VARIANTS))
        if passing
        else None
    )
    return {
        "by_combination": out,
        "passing": passing,
        "lowest_rate_at_rho_0_among_passing": best,
        "tie_break": "lowest max over variants of the rate at true r 0",
    }


def main() -> None:
    """Build the real feature side (full and lean baselines), simulate, write the JSON."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-sims", type=int, default=1000)
    ap.add_argument("--n-boot", type=int, default=200)
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--out-name", default="pull-burst-rules-sim")
    args = ap.parse_args()
    t0 = time.time()

    players = opc.loadPlayers()
    mats = pbs.firstClipMats(players)
    ol_ids = [int(i) for i in players["nfl_id"].to_list()]
    q = opc.qualifyingSets(ol_ids)  # opportunity id sets only, no outcome value
    dummy = {i: float(j) for j, i in enumerate(sorted(q["adj_peak_prob"]))}  # ids only
    fr = pbs.buildFrame(players, mats, "drafted", pbs.BASE_COV)
    an = pbs.analysisSet(fr, dummy)
    fr_l = pbs.buildFrame(players, mats, "drafted", pbs.LEAN_COV)
    an_l = pbs.analysisSet(fr_l, dummy)
    if not np.array_equal(an["ids"], an_l["ids"]):
        raise RuntimeError("lean and full baselines select different players")
    xz_lean = an_l["xz"]

    tasks = [(v, ri, s) for v in VARIANTS for ri in range(len(RHOS)) for s in range(args.n_sims)]
    ctx = get_context("spawn")
    with ctx.Pool(
        args.workers, initializer=initWorker, initargs=(an, xz_lean, args.n_boot)
    ) as pool:
        res = pool.map(oneSim, tasks, chunksize=10)
    cells: dict[str, Any] = {}
    i = 0
    for v in VARIANTS:
        cells[v] = {}
        for rho in RHOS:
            cells[v][f"rho_{rho}"] = summariseCell(res[i : i + args.n_sims])
            i += args.n_sims
    ver = verdicts(cells)
    out: dict[str, Any] = {
        "meta": {
            "seed": pbs.SEED,
            "outcome_blind": True,
            "simulated_outcomes_only": True,
            "n_players": an["n"],
            "k_full_baseline": an["k"],
            "k_lean_baseline": an_l["k"],
            "n_by_class": {
                str(int(c)): int((an["year"] == c).sum()) for c in np.unique(an["year"])
            },
            "n_sims_per_cell": args.n_sims,
            "n_boot_inside_each_sim": args.n_boot,
            "ridge_penalty_grid": [float(v) for v in RIDGE_GRID],
            "simulate_y_keys": "same as pull_burst_sim (1000+variant, rho index, sim)",
            "bootstrap_keys": "(4000+variant, rho index, sim); one set of draws shared by all statistics",
            "rules": {
                "R0": "LOCO delta RMSE 95% interval < 0, full baseline",
                "R1": "point delta RMSE < 0, full baseline",
                "R2": "LOCO delta RMSE 95% interval < 0, lean baseline",
                "R3": "point delta RMSE < 0, lean baseline",
                "R4": "held-out partial r, 95% player-bootstrap interval < 0",
                "R5": "held-out partial r, 90% interval upper bound < 0 (one-sided 95%)",
                "R6": "ridge baseline (inner LOO penalty), delta RMSE 95% interval < 0",
            },
            "primary_levels": {"95": "two-sided 95%", "90": "two-sided 90% (one-sided 95%)"},
            "verdict_rule": "rows 1-or-3 <= 0.10 at r 0, >= 0.30 at r 0.3, ratio >= 3, both variants",
        },
        "cells": cells,
        "verdict": ver,
    }
    path = writeResults(args.out_name, vc.cleanValue(out))
    print(
        f"wrote {path.name}; n {an['n']}, {args.n_sims} sims/cell, {args.n_boot} boot, {time.time() - t0:.0f}s"
    )
    print("passing:", ver["passing"], "| lowest at r0:", ver["lowest_rate_at_rho_0_among_passing"])


if __name__ == "__main__":
    main()
