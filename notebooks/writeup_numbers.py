"""Writeup numbers (descriptive, no outcome claims). POST-LOCK, EXPLORATORY.

 a) Runway margin per vertical rep: yards run at pass_forward minus the yards his mean Combine forty needs to reach
    fq.TOP_SPEED_FRAC of its peak. The 'ball out before runway' excuse is TIME-based (t_forward < ghost time-to-top + 0.3 s);
    the time margin below reproduces it exactly, the yardage margin is the same idea in yards.
 b) The pacer: pace(d) = his mean Combine forty speed at distance d + the WR/TE position x phase median gap (meter sign:
    game minus Combine, negative = typical loss), i.e. his forty minus the typical loss for his position in that phase.
    pacerTrace() is pure. Yards ahead (+) or behind (-) the pacer at ball arrival for each non-excused rep.
 c) Hero-rep selection (Tyler-approved rule): selectHero() is pure.
Run: BDB_DATA_DIR=<raw dir> python notebooks/writeup_numbers.py   ->   results/writeup-numbers.json
Reps come from film_meter.buildReps() (id-set hash check only; requireLocked is not called).
"""

import argparse
from typing import Any

import numpy as np

import film_meter as fm
import film_queue as fq

LABEL = "post-lock, exploratory"
OUT_NAME = "writeup-numbers"
PACE_FLOOR_YPS = 0.5  # pace speed floor so time-to-distance stays finite near the line (viability_combine.START_S, locked)
HERO_N_NEXT = 5


# ---------------------------------------------------------------------------------------------
# a) runway margin (pure)
# ---------------------------------------------------------------------------------------------
def runwayMargins(game: np.ndarray, ghost: np.ndarray, tForward: float | None, dt: float = fq.DT_S,
                  allowS: float = fq.STANCE_ALLOW_S) -> dict[str, float | None]:
    """Margins at the throw. None values when there is no throw.

    time_margin_s = t_forward - (ghost time to TOP_SPEED_FRAC of peak + STANCE_ALLOW_S): negative is exactly the excuse test.
    yards_margin = yards run by the game trace at the throw - yards the ghost runs to reach TOP_SPEED_FRAC of its peak (no stance allowance).
    yards_margin_allow = same, with the ghost's distance taken STANCE_ALLOW_S later (the excuse's own allowance, in yards)."""
    if tForward is None:
        return {"time_margin_s": None, "yards_margin": None, "yards_margin_allow": None, "yards_at_throw": None, "ghost_yards_to_top": None}
    dg, dc = fq.cumDist(game, dt), fq.cumDist(ghost, dt)
    iTop = int(np.argmax(np.asarray(ghost) >= fq.TOP_SPEED_FRAC * np.max(ghost)))
    iAllow = min(iTop + int(round(allowS / dt)), len(dc) - 1)
    yThrow = float(dg[min(int(round(tForward / dt)), len(dg) - 1)])
    return {"time_margin_s": tForward - (iTop * dt + allowS), "yards_at_throw": yThrow, "ghost_yards_to_top": float(dc[iTop]),
            "yards_margin": yThrow - float(dc[iTop]), "yards_margin_allow": yThrow - float(dc[iAllow])}


def histogram01s(x: np.ndarray) -> dict[str, Any]:
    """Counts in 0.1 s bins [lo, lo+0.1), lo in tenths of a second (bin_lo_s = tenths / 10)."""
    k = np.floor(np.round(np.asarray(x) * 10, 6)).astype(int)
    lo = int(k.min())
    cnt = np.bincount(k - lo, minlength=int(k.max()) - lo + 1)
    return {"bin_lo_s": [round((lo + i) / 10, 1) for i in range(len(cnt))], "count": [int(c) for c in cnt]}


def histogram1yd(x: np.ndarray) -> dict[str, Any]:
    """Counts in 1-yd bins [lo, lo+1)."""
    lo = int(np.floor(np.min(x)))
    hi = int(np.floor(np.max(x)))
    cnt = np.bincount((np.floor(x).astype(int) - lo), minlength=hi - lo + 1)
    return {"bin_lo_yd": list(range(lo, hi + 1)), "count": [int(c) for c in cnt]}


# ---------------------------------------------------------------------------------------------
# b) pacer (pure)
# ---------------------------------------------------------------------------------------------
def pacerTrace(rep: fq.Rep, ref: dict[str, dict[str, float | int]], floor: float = PACE_FLOOR_YPS, offsetBeforeStart: bool = True) -> dict[str, Any]:
    """The pacer for one rep, on the film_queue distance grid of the GHOST (0 .. min(ghost reach, MAX_ALIGN_YD)).

    Phase by distance: d <= 10 yd release (before 2 yd uses the release median too; offsetBeforeStart=False leaves d < 2 at his raw forty speed),
    10 yd < d <= game yards at the throw stem, beyond that finish. pace = ghost speed + ref[position|phase].median, floored at `floor`.
    Returns dist, pace (yd/s), pacer_t (seconds to reach each distance = his forty's own time to that distance plus the extra time the offset costs, integral of (1/pace - 1/forty speed) dd; both speeds floored) and n_floored."""
    gh = np.asarray(rep.ghost_speed, dtype=float)
    reach = min(float(fq.cumDist(gh)[-1]), fq.MAX_ALIGN_YD)
    grid = np.arange(0.0, reach + 1e-9, fq.GRID_YD)
    gs, gt = fq._onGrid(gh, grid, fq.DT_S)
    dg = fq.cumDist(rep.game_speed)
    tf = rep.t_forward
    dThrow = float(dg[min(int(round(tf / fq.DT_S)), len(dg) - 1)]) if tf is not None else float(dg[-1])
    off = np.empty(len(grid))
    for i, d in enumerate(grid):
        ph = "release" if d <= fm.RELEASE_END_YD else "stem" if d <= dThrow else "finish"
        off[i] = 0.0 if (not offsetBeforeStart and d < fm.RELEASE_START_YD) else float(ref[f"{rep.position}|{ph}"]["median"])
    raw = gs + off
    pace = np.maximum(raw, floor)
    delta = 1.0 / pace - 1.0 / np.maximum(gs, floor)  # extra seconds per yard from the offset (0 where the offset is 0), so a zero offset returns his own forty
    t = gt + np.concatenate([[0.0], np.cumsum(0.5 * (delta[1:] + delta[:-1]) * np.diff(grid))])
    return {"dist": grid, "pace": pace, "pacer_t": t, "n_floored": int((raw < floor).sum())}


def pacerDistanceAt(tr: dict[str, Any], t: float) -> tuple[float, bool]:
    """Pacer distance (yd) at time t after the snap; beyond the end of his forty trace continues at the last pace speed (flag True)."""
    if t <= tr["pacer_t"][-1]:
        return float(np.interp(t, tr["pacer_t"], tr["dist"])), False
    return float(tr["dist"][-1] + tr["pace"][-1] * (t - tr["pacer_t"][-1])), True


def arrivalMargin(rep: fq.Rep, tr: dict[str, Any]) -> dict[str, Any]:
    """Game yards at the end of the trace (ball arrival, or snap + 6 s) minus pacer yards at that time. Positive = ahead of the pacer."""
    T = (len(rep.game_speed) - 1) * fq.DT_S
    dp, extr = pacerDistanceAt(tr, T)
    dgame = float(fq.cumDist(rep.game_speed)[-1])
    return {"margin_yd": dgame - dp, "game_yd": dgame, "pacer_yd": dp, "t_s": T, "extrapolated": extr}


# ---------------------------------------------------------------------------------------------
# c) hero selection (pure)
# ---------------------------------------------------------------------------------------------
def selectHero(rows: list[dict[str, Any]], nNext: int = HERO_N_NEXT) -> dict[str, Any]:
    """Tyler-approved rule. rows = one dict per NON-EXCUSED rep: id (str), nfl_id, season, week, game, play, rookie, position, route,
    bin {release, stem, finish}, peer {release, stem, finish}.
    1 rookie WR (rookie and position WR) with the most non-excused reps (ties: lowest nfl_id).
    2 league-wide GO patterns (release, stem, finish bins, all three present, at least one cell not on pace), most common first (ties: pattern text).
    3 among his GO reps with the pattern: Euclidean distance on the three peer scores to the pattern's league median peer scores.
    4 ties: earliest (season, week, game, play).
    Fallback: no GO rep with that pattern -> next most common pattern with one of his reps. The next `nNext` picks continue the same ordering."""
    ph = fm.PHASES
    n: dict[int, int] = {}
    for r in rows:
        if r["rookie"] and r["position"] == "WR":
            n[r["nfl_id"]] = n.get(r["nfl_id"], 0) + 1
    wr = sorted(n, key=lambda p: (-n[p], p))[0]
    go = [r for r in rows if r["route"] == "GO" and all(r["bin"].get(p) for p in ph)]
    pats: dict[tuple, list[dict[str, Any]]] = {}
    for r in go:
        pat = tuple(r["bin"][p] for p in ph)
        if any(b != fm.ON_PACE for b in pat):
            pats.setdefault(pat, []).append(r)
    order = sorted(pats, key=lambda k: (-len(pats[k]), str(k)))
    ranked: list[dict[str, Any]] = []
    skipped = []
    for rank, pat in enumerate(order):
        med = np.array([np.median([r["peer"][p] for r in pats[pat]]) for p in ph])
        mine = [r for r in pats[pat] if r["nfl_id"] == wr]
        if not mine and not ranked:
            skipped.append({"pattern": list(pat), "league_count": len(pats[pat])})
        for r in sorted(mine, key=lambda r: (round(float(np.linalg.norm(np.array([r["peer"][p] for p in ph]) - med)), 9), r["season"], r["week"], r["game"], r["play"])):
            ranked.append({"id": r["id"], "season": r["season"], "week": r["week"], "pattern_rank": rank, "pattern": list(pat),
                           "dist_to_pattern_median": float(np.linalg.norm(np.array([r["peer"][p] for p in ph]) - med)),
                           "peer": {p: r["peer"][p] for p in ph}})
        if len(ranked) > nNext:
            break
    return {"rookie_wr_nfl_id": int(wr), "rookie_wr_non_excused_reps": n[wr], "n_rookie_wr_candidates": len(n),
            "patterns_top5": [{"pattern": list(k), "league_count": len(pats[k])} for k in order[:5]],
            "fell_back": bool(ranked and ranked[0]["pattern_rank"] > 0), "skipped_patterns_without_his_rep": skipped,
            "pick": ranked[0] if ranked else None, "next": ranked[1 : 1 + nNext]}


# ---------------------------------------------------------------------------------------------
# Data side
# ---------------------------------------------------------------------------------------------
def run() -> None:
    import json

    from bowl.paths import resultsDir
    from bowl.results import writeResults

    reps, *_ = fm.buildReps()
    key = lambda r: f"{r.play[0]}-{r.play[1]}-{r.nfl_id}"  # noqa: E731
    excuse = [fq.excuseReason(r) for r in reps]
    N = len(reps)

    # ---- a) runway
    M = [runwayMargins(r.game_speed, r.ghost_speed, r.t_forward) for r in reps]
    thrown = np.array([m["yards_margin"] is not None for m in M])
    ym = np.array([m["yards_margin"] for m in M if m["yards_margin"] is not None])
    ya = np.array([m["yards_margin_allow"] for m in M if m["yards_margin_allow"] is not None])
    tm = np.array([m["time_margin_s"] if m["time_margin_s"] is not None else np.nan for m in M])
    ballOut = np.array([e == "ball_out_before_runway" for e in excuse])
    notNoPass = np.array([e != "no_pass" for e in excuse])
    negTime = np.isfinite(tm) & (tm < 0)
    q = lambda x: [float(v) for v in np.percentile(x, [5, 25, 50, 75, 95])]  # noqa: E731
    runway = {
        "n_vertical_reps": N, "n_with_throw": int(thrown.sum()), "n_no_throw": int((~thrown).sum()),
        "excuse_ball_out_before_runway_count": int(ballOut.sum()),
        "time_margin_negative_count_all_throws": int(negTime.sum()),
        "time_margin_negative_count_excluding_no_pass_excuse": int((negTime & notNoPass).sum()),
        "reproduces_7803": bool(int((negTime & notNoPass).sum()) == 7803 and int(ballOut.sum()) == 7803),
        "time_margin_negative_but_no_pass_excused": int((negTime & ~notNoPass).sum()),
        "yards_margin_negative_count": int((ym < 0).sum()), "yards_margin_allow_negative_count": int((ya < 0).sum()),
        "yards_margin_negative_count_among_time_negative": int(sum(1 for m, t in zip(M, tm, strict=True) if np.isfinite(t) and t < 0 and m["yards_margin"] < 0)),
        "yards_margin_percentiles_5_25_50_75_95": q(ym), "time_margin_percentiles_s_5_25_50_75_95": q(tm[np.isfinite(tm)]),
        "time_hist": {"quantity": "t_forward - (ghost time to 95% of peak + STANCE_ALLOW_S), seconds; negative = the excuse's test",
                      "n_with_throw": int(thrown.sum()), "negative_all_throws": int(negTime.sum()),
                      "negative_excluding_no_pass_first": int((negTime & notNoPass).sum()), **histogram01s(tm[np.isfinite(tm)])},
        "yards_margin_histogram_1yd": histogram1yd(ym), "yards_margin_allow_histogram_1yd": histogram1yd(ya),
        "definition": "yards run by the game trace at pass_forward minus the yards his mean Combine forty needs to reach 95% of its peak; the excuse itself is the time test t_forward < ghost time-to-top + 0.3 s"}

    # ---- b) pacer: reference medians over all non-excused reps (same as film-meter.json)
    nonIx = [i for i, e in enumerate(excuse) if e is None]
    ref = fm.referenceMedians([(reps[i].position, p, g) for i in nonIx for p, g in fm.phaseGaps(reps[i]).items() if g is not None])
    stored = json.loads((resultsDir() / "film-meter.json").read_text())["A_meter"]["reference_medians_all_non_excused"]
    refOk = all(abs(ref[k]["median"] - stored[k]["median"]) < 1e-3 for k in stored)
    arr, floored, extr, alt = {}, 0, 0, []
    reachMin = []
    for i in nonIx:
        r = reps[i]
        tr = pacerTrace(r, ref)
        a = arrivalMargin(r, tr)
        arr[key(r)] = round(a["margin_yd"], 2)
        floored += int(tr["n_floored"] > 0)
        extr += int(a["extrapolated"])
        alt.append(arrivalMargin(r, pacerTrace(r, ref, offsetBeforeStart=False))["margin_yd"])
        reachMin.append(float(tr["dist"][-1]))
    v = np.array(list(arr.values()))
    byPos = {p: {"n": int(sum(reps[i].position == p for i in nonIx)),
                 "median": float(np.median([arr[key(reps[i])] for i in nonIx if reps[i].position == p]))} for p in ("WR", "TE")}
    ex = reps[nonIx[0]]
    pacer = {"n_non_excused_reps": len(nonIx), "reference_medians_match_film_meter_json": bool(refOk), "reference_medians": ref,
             "sign": "pace = his mean Combine forty speed at d + position x phase median of (game - Combine) gap; margin = game yards at arrival minus pacer yards at the same time; positive = ahead",
             "pace_floor_yps": PACE_FLOOR_YPS, "n_reps_with_floored_points": floored, "n_reps_pacer_time_extrapolated_past_forty_trace": extr,
             "margin_yd_summary": {"mean": float(v.mean()), "median": float(np.median(v)), "p5_p25_p75_p95": [float(x) for x in np.percentile(v, [5, 25, 75, 95])],
                                   "share_behind_pacer": float((v < 0).mean()), "by_position": byPos},
             "sensitivity_no_offset_before_2yd": {"median": float(np.median(alt)), "share_behind_pacer": float((np.array(alt) < 0).mean())},
             "arrival_margin_yd_by_rep": arr}

    # ---- c) hero
    cells = json.loads((resultsDir() / "film-meter.json").read_text())["A_meter"]["cells_by_rep"]
    rows = []
    for i in nonIx:
        r = reps[i]
        c = cells[key(r)]
        rows.append({"id": key(r), "nfl_id": r.nfl_id, "season": r.season, "week": r.week, "game": r.play[0], "play": r.play[1], "rookie": r.rookie,
                     "position": r.position, "route": r.route, "bin": c["bin"], "peer": c["peer"]})
    hero = selectHero(rows)
    hero["rule"] = "docs/task-history/2026-11-20-phase-e-build.md, Key decisions (ideator's rule); version C bins from results/film-meter.json cells_by_rep"
    hero["choices"] = ["pattern = (release, stem, finish) bins; only GO reps with all three present; all-on-pace excluded",
                       "pattern ties: text order of the tuple; rookie-WR ties: lowest nfl_id",
                       "next five continue the same ordering (his reps for the pattern by distance, then the next most common pattern he has a rep for)"]

    payload = {"label": LABEL, "question": "descriptive writeup numbers: runway margin, pacer arrival margin, hero rep", "runway_margin": runway, "pacer": pacer, "hero": hero}
    print("wrote", writeResults(OUT_NAME, fq._round(payload)).name)
    print("runway: negative time-margin", runway["time_margin_negative_count_excluding_no_pass_excuse"], "excuse", runway["excuse_ball_out_before_runway_count"],
          "yards negative", runway["yards_margin_negative_count"], "| pacer median", round(float(np.median(v)), 2), "behind", round(float((v < 0).mean()), 3),
          "| hero", hero["pick"]["id"] if hero["pick"] else None, hero["pick"]["pattern"] if hero["pick"] else None)


def main() -> None:
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    run()


if __name__ == "__main__":
    main()
