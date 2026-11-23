"""The Combine clip's top-speed edge in yards. POST-LOCK, EXPLORATORY; DESCRIPTIVE.

Question (Round 3, Fix 3): how many yards is a top-speed edge worth on a deep ball where the ball waited?
Rule (approved 2026-11-23, docs/task-history/2026-11-23-r3-clip-yards.md): see RULE below.
READING: this measures distance, not separation, because defenders are untracked.
Run: BDB_DATA_DIR=<raw> PYTHONPATH=src:notebooks python notebooks/clip_edge_yards.py
"""

import json
from typing import Any

import numpy as np
import polars as pl

LABEL = "post-lock, exploratory; descriptive"
OUT_NAME = "clip-edge-yards"
TOP_FRAC = 0.95
DT_S = 0.1
STANCE_ALLOW_S = 0.3
RULE = (
    "1 Reps: own_curve late-throw reps (qeA_gates; thrown and t_forward >= his mean-ghost time to 95% of peak + 0.3 s), "
    "kept if tracked through the ball's arrival. "
    "2 T = seconds from the first frame at >= 95% of that rep's vmax_route to the ball's arrival frame; median and IQR over reps, "
    "plus the median of player medians. "
    "3 Combine-gap yards = gap x T at T's Q1, median, Q3 for gaps 0.15 (median same-forty), 0.63 (max same-forty) and the McMillan-Thrash gap. "
    "4 Sunday b = OLS slope of player-mean raw-centred Sunday vertical peak (yd/s) on mean tracked Combine top speed (yd/s), position and "
    "class fixed effects, 79 primary players; 95% player bootstrap (speed_carry_stage2.SEED, NBOOT). Report b x gap and b x gap x median T. "
    "5 Reading: distance, not separation, because defenders are untracked; if yards < 1 the writeup says so plainly (tiebreaker between same-forty receivers)."
    " Amended ccdf8e4, before the re-run: official forty (s) added as a covariate to b."
)


def timeAtSpeed(speed: np.ndarray, frac: float = TOP_FRAC, dt: float = DT_S) -> float:
    """Seconds from the first frame at >= frac x the trace's peak to the last frame (the ball's arrival frame)."""
    s = np.asarray(speed, dtype=float)
    if len(s) == 0 or not np.isfinite(s).any():
        return float("nan")
    first = int(np.argmax(s >= frac * np.nanmax(s)))
    return float((len(s) - 1 - first) * dt)


def quartiles(x: np.ndarray) -> dict[str, float]:
    a = np.asarray(x, dtype=float)
    return {"q1": float(np.percentile(a, 25)), "median": float(np.percentile(a, 50)), "q3": float(np.percentile(a, 75))}


def gapYards(gap: float, t: dict[str, float]) -> dict[str, float]:
    """Yards = gap (yd/s) x T (s), at T's Q1, median and Q3."""
    return {k: float(gap * t[k]) for k in ("q1", "median", "q3")}


def olsSlope(pos: np.ndarray, cls: np.ndarray, x: np.ndarray, y: np.ndarray, cov: np.ndarray | None = None) -> float:
    """Slope on x from OLS of y on intercept + position FE + class FE (+ cov column) + x (constant FE columns dropped)."""
    import speed_carry_stage2 as sc

    cols = [np.asarray(x, dtype=float)] if cov is None else [np.asarray(cov, dtype=float), np.asarray(x, dtype=float)]
    F = sc.designMatrix(pos, cls, np.column_stack(cols))
    beta, *_ = np.linalg.lstsq(F, np.asarray(y, dtype=float), rcond=None)
    return float(beta[-1])


def bootSlope(pos: np.ndarray, cls: np.ndarray, x: np.ndarray, y: np.ndarray, seed: int, nboot: int,
              cov: np.ndarray | None = None) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = len(x)
    out = np.empty(nboot)
    for i in range(nboot):
        ix = rng.integers(0, n, n)
        out[i] = olsSlope(pos[ix], cls[ix], x[ix], y[ix], None if cov is None else cov[ix])
    return out


def sundayYards(b: float, bBoot: np.ndarray, gap: float, tMedian: float) -> dict[str, Any]:
    lo, hi = (float(v) for v in np.percentile(bBoot, [2.5, 97.5]))
    return {"gap_ydps": gap, "sunday_peak_diff_ydps": b * gap, "sunday_peak_diff_ci95": [lo * gap, hi * gap],
            "yards_at_median_T": b * gap * tMedian, "yards_at_median_T_ci95": [lo * gap * tMedian, hi * gap * tMedian]}


def main() -> None:
    import film_meter as fm
    import film_queue as fq
    import speed_carry_stage2 as sc
    from bowl.paths import resultsDir
    from bowl.results import writeResults

    reps, prim, _ft, _sc, _att = fm.buildReps()
    ttt: dict[int, float] = {}
    rows, noArrival, shortTrace = [], 0, 0
    for r in reps:
        if r.nfl_id not in ttt:
            ttt[r.nfl_id] = fq.ghostTimeToTop(r.ghost_speed)
        if r.t_forward is not None and r.t_forward >= ttt[r.nfl_id] + STANCE_ALLOW_S:
            rows.append(r)
    nOwn = len(rows)
    tvals, pids = [], []
    for r in rows:
        if r.t_arrived is None:
            noArrival += 1
            continue
        if abs((len(r.game_speed) - 1) * DT_S - r.t_arrived) > DT_S / 2 + 1e-9:
            shortTrace += 1
            continue
        tvals.append(timeAtSpeed(r.game_speed))
        pids.append(r.nfl_id)
    t = np.array(tvals)
    df = pl.DataFrame({"nfl_id": pids, "T": t})
    pm = df.group_by("nfl_id").agg(pl.col("T").median().alias("m"))["m"].to_numpy()
    tq = quartiles(t)
    tBlock = {**tq, "iqr": tq["q3"] - tq["q1"], "median_of_player_medians": float(np.median(pm)), "n_reps": int(len(t)),
              "n_players": int(len(pm)), "n_T_zero": int((t == 0).sum()), "min": float(t.min()), "max": float(t.max())}

    fvc = json.loads((resultsDir() / "forty-vs-clip.json").read_text())["same_forty_pairs"]
    sfp = json.loads((resultsDir() / "same-forty-pair.json").read_text())["pick"]
    gaps = {"median_same_forty": float(fvc["median_gap_ydps"]), "max_same_forty": float(fvc["max_gap_ydps"]),
            "mcmillan_thrash": float(sfp["top_speed_gap_ydps"])}
    yards = {k: {"gap_ydps": g, **gapYards(g, tq)} for k, g in gaps.items()}

    # Sunday slope on the 79 primary players (id-set hash already checked inside buildReps)
    zr = sc.zRoutes().group_by("nfl_id").agg(pl.col("raw_c").mean().alias("rbar"), pl.len().alias("n"))
    j = prim.select("nfl_id", "combine_position", "draft_year", "cbar", "forty").join(zr, on="nfl_id", how="inner").drop_nulls().sort("nfl_id")
    assert j.height == prim.height, f"player set {j.height} != primary {prim.height}"
    pos, cls = j["combine_position"].to_numpy(), j["draft_year"].to_numpy()
    x, y = j["cbar"].to_numpy().astype(float), j["rbar"].to_numpy().astype(float)
    forty = j["forty"].to_numpy().astype(float)
    b0 = olsSlope(pos, cls, x, y)
    bb0 = bootSlope(pos, cls, x, y, sc.SEED, sc.NBOOT)
    b = olsSlope(pos, cls, x, y, forty)
    bb = bootSlope(pos, cls, x, y, sc.SEED, sc.NBOOT, forty)
    bci = [float(v) for v in np.percentile(bb, [2.5, 97.5])]
    bci0 = [float(v) for v in np.percentile(bb0, [2.5, 97.5])]
    sunday = {k: sundayYards(b, bb, g, tq["median"]) for k, g in gaps.items()}
    sunday0 = {k: sundayYards(b0, bb0, g, tq["median"]) for k, g in gaps.items()}
    payload = {
        "label": LABEL, "rule": RULE,
        "reading": "Distance, not separation: defenders are untracked, so this is yards of ground covered at top speed, not yards of separation.",
        "reps": {"n_own_curve_late_throw": nOwn, "n_no_arrival_event": noArrival, "n_trace_not_through_arrival": shortTrace, "n_used": int(len(t))},
        "T_definition": "seconds from first reaching 95% of the rep's peak to the ball's arrival", "T_seconds": tBlock,
        "intervals": "slope uncertainty only, T at its median",
        "b_without_forty_superseded": {"b_ydps_per_ydps": b0, "ci95": bci0, "sunday_yards": sunday0,
                                       "note": "superseded by the amendment (official forty added as covariate)"}, "combine_gap_yards": yards,
        "sunday_slope": {"b_ydps_per_ydps": b, "ci95": bci, "model": "position FE + class FE + official forty (s) + mean tracked top speed", "n_players": int(j.height), "seed": sc.SEED, "nboot": sc.NBOOT,
                         "by_position": dict(j.group_by("combine_position").len().sort("combine_position").rows()),
                         "idset_sha256": sc.idsetSha(j["nfl_id"].to_list()),
                         "yards_note": "yards = b x gap x median T; interval from b's bootstrap interval only (T held at its median)"},
        "sunday_yards": sunday,
        "baseline_note": "Descriptive conversion; no pick + NGS baseline comparison is made here (slope not partialled for pick or NGS).",
    }
    print("wrote", writeResults(OUT_NAME, fq._round(payload, 5)).name)
    print("reps", nOwn, "used", len(t), "players", len(pm), "T med/IQR", round(tq["median"], 2), round(tq["q1"], 2), round(tq["q3"], 2))
    print("b", round(b, 4), [round(v, 4) for v in bci], "n", j.height)


if __name__ == "__main__":
    main()
