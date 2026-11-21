"""Q-E4 Step 1 (gates only): the carry on late-throw verticals. POST-LOCK, EXPLORATORY.

Implements "Rule for Q-E4" in docs/task-history/2026-11-20-phase-e-build.md (approved by Tyler 2026-11-21).
No Combine feature meets a real game outcome in this file.

STAGES
- `--stage tpos` (COMBINE-ONLY): T_pos = median, over all usable forty attempts of that position within the 79, of the time to
  fq.TOP_SPEED_FRAC (95%) of the attempt's own peak, + fq.STANCE_ALLOW_S (0.3 s). Population ids come from route COUNTS only
  (speed_carry_stage2.population). Writes results/qe4-tpos.json; it is committed before the gates run and never tuned.
- `--stage gates` (GAME-ONLY outcome, outcome-blind simulation):
  * Qualifying rep: a #11 pinned vertical rep of the 79 whose excuse is not no_pass and whose t_forward >= T_pos[position].
  * Population: players with >= MIN_QUAL (12) qualifying reps; counts by position reported.
  * Outcome: the #11 per-route z (speed_carry_stage2.zRoutes), averaged over his qualifying reps.
  * Gate 1, outcome reliability: odd vs even week means (players with >= fq.MIN_REPS_PER_HALF qualifying reps in each half),
    residualised on position FE (game-only), Pearson r, Spearman-Brown, 95% percentile player bootstrap. Below 0.3: not run.
  * Gate 2, outcome-blind power: real Combine feature (cbar, k) and class for the surviving players; latent Combine capacity by
    per-position regression calibration; true outcome with latent partial correlation rho given position + class FE; signal
    variance set so the mean player-level reliability equals the measured Spearman-Brown value; noise N(0, sigmaW2 / n_i) with
    sigmaW2 the pooled within-player variance of qualifying route z (one scalar). Estimator: speed_carry_stage2.estimateCarry.
    Reported: mean r-hat, 95% half-width and P(lower95 > 0) at rho 0.15 / 0.3 / 0.45. If P(lower > 0 | rho 0.3) < 0.5, Tyler decides.
Run: BDB_DATA_DIR=<raw dir> PYTHONPATH=src:notebooks python notebooks/qe4_late_throw.py --stage tpos|gates
"""

import argparse
import json
from typing import Any

import numpy as np

import film_queue as fq

LABEL = "post-lock, exploratory"
MIN_QUAL = 12
GATE_RELIABILITY = 0.3
POWER_RHOS = (0.15, 0.3, 0.45)
POWER_BAR = 0.5
N_SIM = 400
N_BOOT_SIM = 400
TPOS_NAME = "qe4-tpos"
GATES_NAME = "qe4-gates"


# ---------------------------------------------------------------------------------------------
# Pure helpers
# ---------------------------------------------------------------------------------------------
def timeToFrac(trace: np.ndarray, frac: float = fq.TOP_SPEED_FRAC, dt: float = fq.DT_S) -> float:
    """Seconds from the first frame to the first frame at >= frac of the trace's own peak."""
    return fq.ghostTimeToTop(np.asarray(trace, dtype=float), frac, dt)


def positionThresholds(attemptsByPos: dict[str, list[np.ndarray]], allow: float = fq.STANCE_ALLOW_S) -> dict[str, dict[str, float]]:
    """T_pos per position: median time to 95% of peak over all attempts of that position, plus the reaction allowance."""
    out = {}
    for p, atts in sorted(attemptsByPos.items()):
        t = np.array([timeToFrac(a) for a in atts])
        out[p] = {"median_time_to_95_s": float(np.median(t)), "T_pos_s": float(np.median(t) + allow), "n_attempts": int(len(t))}
    return out


def qualifies(tForward: float | None, excuse: str | None, tPos: float) -> bool:
    """Late-throw rep: a throw exists, the rep is not excused as no_pass, and the throw comes at or after T_pos."""
    return tForward is not None and excuse != "no_pass" and tForward >= tPos


def spearmanBrown(r: float) -> float:
    return 2 * r / (1 + r) if r > -1 else float("nan")


def positionResidual(y: np.ndarray, pos: np.ndarray) -> np.ndarray:
    """y minus its position mean (position FE only)."""
    y = np.asarray(y, dtype=float).copy()
    for p in np.unique(pos):
        m = pos == p
        y[m] -= y[m].mean()
    return y


def halfReliability(yOdd: np.ndarray, yEven: np.ndarray, pos: np.ndarray, nboot: int, seed: int) -> dict[str, Any]:
    """Spearman-Brown of the odd/even correlation after position FE, with a 95% percentile player bootstrap."""
    def sb(ix: np.ndarray) -> float:
        a, b = positionResidual(yOdd[ix], pos[ix]), positionResidual(yEven[ix], pos[ix])
        if a.std() == 0 or b.std() == 0:
            return float("nan")
        return spearmanBrown(float(np.corrcoef(a, b)[0, 1]))

    n = len(yOdd)
    rng = np.random.default_rng(seed)
    draws = np.array([sb(rng.integers(0, n, n)) for _ in range(nboot)])
    ok = draws[np.isfinite(draws)]
    point = sb(np.arange(n))
    return {"n_players": int(n), "reliability_SB": point, "r_half": point / (2 - point),
            "ci95_SB": [float(np.percentile(ok, 2.5)), float(np.percentile(ok, 97.5))]}


def signalVar(nReps: np.ndarray, sigmaW2: float, target: float) -> float:
    """Between-player signal variance s2 with mean_i s2 / (s2 + sigmaW2 / n_i) = target (bisection)."""
    lo, hi = 1e-8, 100.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if np.mean(mid / (mid + sigmaW2 / nReps)) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def combineLatent(pos: np.ndarray, x: np.ndarray, k: np.ndarray, pooled: dict[str, float], nsim: int,
                  rng: np.random.Generator) -> np.ndarray:
    """Draws of latent Combine capacity C | cbar (per-position regression calibration, as qe2_gates / speed_carry_sim)."""
    mu, lam, xe = np.empty(len(x)), np.empty(len(x)), np.empty(len(x))
    for p in np.unique(pos):
        mm = pos == p
        xe[mm] = pooled[p] / k[mm]
        t2 = x[mm].var(ddof=1) - xe[mm].mean()
        mu[mm], lam[mm] = x[mm].mean(), t2 / (t2 + xe[mm])
    return (mu + lam * (x - mu))[:, None] + np.sqrt(lam * xe)[:, None] * rng.standard_normal((len(x), nsim))


def latentPartial(F: np.ndarray, L: np.ndarray, r: float, rng: np.random.Generator) -> np.ndarray:
    """Unit-variance latent outcome with partial correlation r to each column of L given F."""
    B, *_ = np.linalg.lstsq(F, L, rcond=None)
    Z = L - F @ B
    Z = (Z - Z.mean(0)) / Z.std(0)
    return r * Z + np.sqrt(1 - r**2) * rng.standard_normal(Z.shape)


# ---------------------------------------------------------------------------------------------
# Stages
# ---------------------------------------------------------------------------------------------
def primaryPopulation() -> tuple[Any, Any, Any]:
    """The 79 (ids, positions, class, feature) from Combine data and route COUNTS only; id-set hash checked against the lock."""
    import prereg_lock as pls
    import speed_carry_stage2 as sc

    ft = sc.featureTable()
    prim = sc.population(ft, sc.routeCounts(sc.verticalRoutes(withValues=False)))
    pls.requireHash(pls.readLock(), "carry_idset_sha256", sc.idsetSha(prim["nfl_id"].to_list()))
    return prim, ft, sc


def stageTpos() -> None:
    from bowl.results import writeResults

    prim, _, _ = primaryPopulation()
    pos = dict(zip(prim["nfl_id"].to_list(), prim["combine_position"].to_list(), strict=True))
    attempts = fq.usableForty(set(pos))
    byPos: dict[str, list[np.ndarray]] = {}
    for pid, atts in attempts.items():
        byPos.setdefault(pos[pid], []).extend(atts)
    th = positionThresholds(byPos)
    payload = {"label": LABEL, "question": "Q-E4 T_pos (Combine-only, written before any game join)",
               "method": positionThresholds.__doc__, "n_players": len(attempts), "thresholds": th}
    print("T_pos:", {p: round(v["T_pos_s"], 2) for p, v in th.items()})
    print("wrote", writeResults(TPOS_NAME, payload).name)


def stageGates() -> None:
    import polars as pl

    import film_meter as fm
    from bowl.paths import resultsDir
    from bowl.results import writeResults

    th = json.loads((resultsDir() / f"{TPOS_NAME}.json").read_text())["thresholds"]
    reps, prim, ft, sc, _ = fm.buildReps()
    rows = []
    for r in reps:
        ex = fq.excuseReason(r)
        rows.append((r.play[0], r.play[1], r.nfl_id, r.week, r.position, r.t_forward,
                     qualifies(r.t_forward, ex, th[r.position]["T_pos_s"]), ex == "no_pass"))
    rep = pl.DataFrame(rows, orient="row", schema={
        "game_id": pl.Int64, "play_id": pl.Int64, "nfl_id": pl.Int64, "week": pl.Int64, "pos": pl.Utf8,
        "t_forward": pl.Float64, "qual": pl.Boolean, "no_pass": pl.Boolean})
    z = sc.zRoutes().select("game_id", "play_id", "nfl_id", "z")
    q = rep.filter(pl.col("qual")).join(z, on=["game_id", "play_id", "nfl_id"], how="inner")
    assert q.height == rep["qual"].sum(), "every qualifying rep must have a #11 route z"

    per = q.group_by("nfl_id", "pos").agg(pl.len().alias("n"), pl.col("z").mean().alias("ybar"))
    keep = per.filter(pl.col("n") >= MIN_QUAL)
    sigmaW2 = float(q.join(keep.select("nfl_id"), on="nfl_id").with_columns(
        (pl.col("z") - pl.col("z").mean().over("nfl_id")).alias("w")).select(
        (pl.col("w") ** 2).sum() / (pl.len() - keep.height)).item())

    halves = (q.join(keep.select("nfl_id"), on="nfl_id").with_columns((pl.col("week") % 2 == 1).alias("odd"))
              .group_by("nfl_id", "pos").agg(
                  pl.col("z").filter(pl.col("odd")).mean().alias("yo"), pl.col("odd").sum().alias("no"),
                  pl.col("z").filter(~pl.col("odd")).mean().alias("ye"), (~pl.col("odd")).sum().alias("ne"))
              .filter((pl.col("no") >= fq.MIN_REPS_PER_HALF) & (pl.col("ne") >= fq.MIN_REPS_PER_HALF)).sort("nfl_id"))
    rel = halfReliability(halves["yo"].to_numpy(), halves["ye"].to_numpy(), halves["pos"].to_numpy(), fq.N_BOOT, fq.SEED)
    gate1 = rel["reliability_SB"] >= GATE_RELIABILITY

    counts = {
        "n_vertical_reps": rep.height, "n_no_pass": int(rep["no_pass"].sum()), "n_qualifying": int(rep["qual"].sum()),
        "share_qualifying_of_thrown_not_no_pass": float(rep["qual"].sum() / rep.filter(~pl.col("no_pass")).height),
        "qualifying_reps_per_player_median": float(per["n"].median()),
        "n_players_with_any": per.height, "n_players_min_qual": keep.height,
        "players_min_qual_by_position": dict(keep.group_by("pos").len().sort("pos").rows()),
        "n_players_in_population_79": prim.height, "pooled_within_player_var_z": sigmaW2,
    }
    out: dict[str, Any] = {"label": LABEL, "question": "Q-E4 Step 1 gates (game-only outcome, outcome-blind power)",
                           "method": __doc__, "T_pos": {p: v["T_pos_s"] for p, v in th.items()}, "counts": counts,
                           "gate1_outcome_reliability": rel | {"bar": GATE_RELIABILITY, "passes": bool(gate1)}}
    print("qualifying reps:", counts["n_qualifying"], "players >= 12:", keep.height, counts["players_min_qual_by_position"])
    print("gate 1 reliability:", round(rel["reliability_SB"], 3), [round(v, 3) for v in rel["ci95_SB"]], "n", rel["n_players"])

    if gate1:
        d = keep.join(ft.select("nfl_id", "cbar", "k", "draft_year", "combine_position"), on="nfl_id").sort("nfl_id")
        posA, cls = d["combine_position"].to_numpy(), d["draft_year"].to_numpy()
        x, k, nR = d["cbar"].to_numpy(), d["k"].to_numpy().astype(float), d["n"].to_numpy().astype(float)
        pooled = sc.pooledAttemptVar(ft)
        F = sc.designMatrix(posA, cls)
        s2 = signalVar(nR, sigmaW2, rel["reliability_SB"])
        xErr = sc.featureErrorVar(d, pooled)
        yErr = sigmaW2 / nR
        rng = np.random.default_rng(fq.SEED + 4)
        power = {}
        for rho in POWER_RHOS:
            L = combineLatent(posA, x, k, pooled, N_SIM, rng)
            Y = np.sqrt(s2) * latentPartial(F, L, rho, rng) + np.sqrt(yErr)[:, None] * rng.standard_normal((len(x), N_SIM))
            e = sc.estimateCarry(x, xErr, Y, np.repeat(yErr[:, None], N_SIM, axis=1), F, rng, nboot=N_BOOT_SIM)
            power[f"rho={rho}"] = {"mean_r_hat": float(e["r"].mean()), "ci95_halfwidth": float(((e["r_hi95"] - e["r_lo95"]) / 2).mean()),
                                   "p_lower95_gt0": float((e["r_lo95"] > 0).mean())}
            print(f"power rho {rho}: P(lower>0) {power[f'rho={rho}']['p_lower95_gt0']:.2f}, half-width {power[f'rho={rho}']['ci95_halfwidth']:.2f}")
        p03 = power["rho=0.3"]["p_lower95_gt0"]
        out["gate2_power"] = {"n_players": d.height, "signal_var": s2, "n_sim": N_SIM, "n_boot_per_sim": N_BOOT_SIM,
                              "by_rho": power, "bar_p_lower_gt0_at_rho_0.3": POWER_BAR, "passes": bool(p03 >= POWER_BAR)}
        out["decision"] = "gates pass: Step 2 may run" if p03 >= POWER_BAR else "power below bar: Tyler decides"
    else:
        out["decision"] = "not run: too noisy on late-throw reps"
    print("decision:", out["decision"])
    print("wrote", writeResults(GATES_NAME, out).name)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stage", choices=["tpos", "gates"], required=True)
    a = ap.parse_args()
    stageTpos() if a.stage == "tpos" else stageGates()


if __name__ == "__main__":
    main()
