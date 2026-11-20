"""Film meter and follow-up checks on the Monday film queue. POST-LOCK, EXPLORATORY / DESCRIPTIVE.

Approved by Tyler 2026-11-20 after Stage 2 ran. Nothing here is an inferential claim and no cutoff is tuned: every
threshold is imported from the locked film_queue.py (GAP_THRESHOLD_YPS, PRESS_CUSHION_YD, LATE_GAP_DIST_YD,
STANCE_ALLOW_YD, repeatability halves) or fixed below BEFORE the first run. The locked scripts are imported, never edited.

LOCK NOTE. This script joins Combine traces to game traces after Stage 2 has run, so it does NOT call
prereg_lock.requireLocked() (that check refuses any change under notebooks/ after code_commit, which this file is).
It does check the rebuilt player id-set hash against the lock file's carry_idset_sha256.

Parts (names follow docs/task-history/2026-11-20-speed-carry-stage2.md and the scout review):
  A  meter: per non-excused vertical rep, three phase cells (Release / Stem / Finish) = mean (game - ghost) speed over
     the phase, then peer-relative to the position x phase median over ALL non-excused reps (computed once, stored, before any cell is built).
  B  Q1: does a player's late-to-speed share track his forty clip start speed?
  C  Q2: press and man coverage on flagged vs non-excused unflagged unique reps.
  D  Q3: unique-rep funnel (separate from queue-entry counts).
  E  Q4: share of vertical reps excused as ball_out_before_runway.
  F  forty time alone and ten split alone vs the #11 outcome (partial r, same FE and bootstrap as estimateCarry).

Meter labels (behind / on pace / ahead, Release / Stem / Finish) are distinct from the locked cause tags ("late to speed").
"""

import argparse
from typing import Any

import numpy as np

import film_queue as fq

LABEL = "post-lock, exploratory"
OUT_NAME = "film-meter"
SEED = 20261120  # this task's bootstrap seed (the F estimate uses speed_carry_stage2.SEED, as Stage 2 did)
N_BOOT = 2000
BIN_YPS = fq.GAP_THRESHOLD_YPS  # locked 1.0 yd/s; behind <= -BIN, ahead >= +BIN, else on pace
RELEASE_START_YD = fq.STANCE_ALLOW_YD  # 2 yd
RELEASE_END_YD = fq.LATE_GAP_DIST_YD  # 10 yd
MIN_PHASE_POINTS = 2  # >= 2 grid points (1 yd of travel) in the phase, else no cell
PHASES = ("release", "stem", "finish")
PHASES_BY_ROUTE = {"GO": PHASES, "POST": ("release", "finish"), "CORNER": ("release", "finish"), "WHEEL": ()}
BEHIND, ON_PACE, AHEAD = "behind", "on_pace", "ahead"
# Q1 interpretation rule, fixed before the first run.
Q1_MIN_ABS_RHO = 0.3
Q1_FIRED = "flags partly track the Combine clip start; soften 'describes the player'"
Q1_NOT_FIRED = "rule not fired: flags do not visibly track the Combine clip start at this sample"
EXCUSE_BALL_OUT = "ball_out_before_runway"


# ---------------------------------------------------------------------------------------------
# A. Meter (pure)
# ---------------------------------------------------------------------------------------------
def phasesFor(route: str) -> tuple[str, ...]:
    """Phases drawn for a route: GO all three, POST/CORNER release + finish, WHEEL none."""
    return PHASES_BY_ROUTE.get(route, ())


def phaseGaps(rep: fq.Rep) -> dict[str, float | None]:
    """Mean (game - ghost) speed (yd/s; negative = behind his Combine curve) per phase, on the film_queue distance grid.

    release = 2..10 yd run; stem = beyond 10 yd run until pass_forward; finish = pass_forward until the end of the
    trace (pass_arrived, or snap + 6 s). Only the phases of the rep's route are returned; a phase with fewer than
    MIN_PHASE_POINTS grid points is None."""
    out: dict[str, float | None] = dict.fromkeys(phasesFor(rep.route))
    if not out:
        return out
    al = fq.alignTraces(rep.game_speed, rep.ghost_speed)
    if not len(al["dist"]):
        return out
    d, t, g = al["dist"], al["game_t"], al["game_speed"] - al["ghost_speed"]
    tf = rep.t_forward if rep.t_forward is not None else (len(rep.game_speed) - 1) * fq.DT_S
    masks = {"release": (d >= RELEASE_START_YD) & (d <= RELEASE_END_YD),
             "stem": (d > RELEASE_END_YD) & (t <= tf), "finish": t > tf}
    for ph in out:
        m = masks[ph]
        out[ph] = float(g[m].mean()) if int(m.sum()) >= MIN_PHASE_POINTS else None
    return out


def binGap(x: float | None, thr: float = BIN_YPS) -> str | None:
    """behind if x <= -thr, ahead if x >= +thr, else on pace."""
    if x is None:
        return None
    return BEHIND if x <= -thr else AHEAD if x >= thr else ON_PACE


def referenceMedians(rows: list[tuple[str, str, float]]) -> dict[str, dict[str, float | int]]:
    """Position x phase median gap over (position, phase, gap) rows; keyed 'POS|phase' with the row count."""
    by: dict[str, list[float]] = {}
    for pos, ph, g in rows:
        by.setdefault(f"{pos}|{ph}", []).append(g)
    return {k: {"median": float(np.median(v)), "n": len(v)} for k, v in sorted(by.items())}


def peerScores(position: str, gaps: dict[str, float | None], ref: dict[str, dict[str, float | int]]) -> dict[str, float | None]:
    """gap minus the stored position x phase median (None stays None)."""
    return {ph: (None if g is None else g - float(ref[f"{position}|{ph}"]["median"])) for ph, g in gaps.items()}


def focusPhase(scores: dict[str, float | None]) -> str | None:
    """The most-behind phase (lowest peer score; phase order breaks ties), or None when no phase has a score."""
    have = [(s, i, ph) for i, (ph, s) in enumerate(scores.items()) if s is not None]
    return min(have)[2] if have else None


# ---------------------------------------------------------------------------------------------
# B. Spearman with player bootstrap (pure)
# ---------------------------------------------------------------------------------------------
def avgRanks(x: np.ndarray) -> np.ndarray:
    """Ranks 1..n with ties averaged."""
    x = np.asarray(x, dtype=float)
    order = np.argsort(x, kind="mergesort")
    r = np.empty(len(x))
    r[order] = np.arange(1, len(x) + 1)
    for v in np.unique(x):
        m = x == v
        if m.sum() > 1:
            r[m] = r[m].mean()
    return r


def spearman(x: np.ndarray, y: np.ndarray) -> float:
    """Spearman rho (Pearson on average ranks); nan when either side is constant or n < 3."""
    if len(x) < 3:
        return float("nan")
    a, b = avgRanks(x), avgRanks(y)
    if a.std() == 0 or b.std() == 0:
        return float("nan")
    return float(np.corrcoef(a, b)[0, 1])


def spearmanBoot(x: np.ndarray, y: np.ndarray, seed: int = SEED, nboot: int = N_BOOT) -> dict[str, Any]:
    """rho with a 95% percentile player bootstrap interval (draws with a constant side are skipped and counted)."""
    n = len(x)
    rng = np.random.default_rng(seed)
    bs = np.array([spearman(x[ix], y[ix]) for ix in (rng.integers(0, n, n) for _ in range(nboot))])
    ok = bs[np.isfinite(bs)]
    lo, hi = (float(np.percentile(ok, 2.5)), float(np.percentile(ok, 97.5))) if len(ok) else (float("nan"),) * 2
    return {"n_players": int(n), "rho": spearman(x, y), "ci95": [lo, hi], "n_boot_used": int(len(ok))}


def q1Rule(rho: float, ci: list[float]) -> dict[str, Any]:
    """Pre-written: |rho| >= Q1_MIN_ABS_RHO and the 95% interval excludes 0 -> soften 'describes the player'."""
    ok = bool(np.isfinite(rho) and np.isfinite(ci[0]) and np.isfinite(ci[1]) and abs(rho) >= Q1_MIN_ABS_RHO and (ci[0] > 0 or ci[1] < 0))
    return {"fired": ok, "wording": Q1_FIRED if ok else Q1_NOT_FIRED}


# ---------------------------------------------------------------------------------------------
# C. Share difference with player-cluster bootstrap (pure)
# ---------------------------------------------------------------------------------------------
def clusterShareDiff(ids: np.ndarray, flag: np.ndarray, hit: np.ndarray, seed: int = SEED, nboot: int = N_BOOT) -> dict[str, Any]:
    """Share of `hit` among flagged reps minus share among unflagged reps, with a player-cluster bootstrap 95% interval.

    ids: player id per rep; flag, hit: boolean per rep (reps with unknown `hit` are dropped by the caller).
    Shares are pooled over reps; each draw resamples players with replacement."""
    ids, flag, hit = np.asarray(ids), np.asarray(flag, dtype=bool), np.asarray(hit, dtype=bool)
    pl_ids = np.unique(ids)
    cnt = np.array([[(flag & (ids == p)).sum(), (flag & hit & (ids == p)).sum(), (~flag & (ids == p)).sum(),
                     (~flag & hit & (ids == p)).sum()] for p in pl_ids], dtype=float)

    def diff(c: np.ndarray) -> float:
        s = c.sum(0)
        return float(s[1] / s[0] - s[3] / s[2]) if s[0] > 0 and s[2] > 0 else float("nan")

    rng = np.random.default_rng(seed)
    n = len(pl_ids)
    bs = np.array([diff(cnt[rng.integers(0, n, n)]) for _ in range(nboot)])
    ok = bs[np.isfinite(bs)]
    s = cnt.sum(0)
    return {"n_flagged": int(s[0]), "n_unflagged": int(s[2]), "n_players": int(n),
            "share_flagged": float(s[1] / s[0]) if s[0] else None, "share_unflagged": float(s[3] / s[2]) if s[2] else None,
            "diff": diff(cnt), "ci95": [float(np.percentile(ok, 2.5)), float(np.percentile(ok, 97.5))] if len(ok) else [None, None]}


def funnelCounts(excuses: list[str | None], causes: list[str | None]) -> dict[str, Any]:
    """Unique-rep funnel: all reps -> excused by reason -> non-excused -> flagged by cause (causes aligned with excuses)."""
    n = len(excuses)
    ex: dict[str, int] = {}
    for e in excuses:
        if e:
            ex[e] = ex.get(e, 0) + 1
    nonEx = sum(1 for e in excuses if not e)
    fl: dict[str, int] = {}
    for e, c in zip(excuses, causes, strict=True):
        if not e and c:
            fl[c] = fl.get(c, 0) + 1
    nFl = sum(fl.values())
    return {"vertical_reps": n, "excused": sum(ex.values()), "excused_by_reason": ex,
            "excused_share_of_reps": {k: v / n for k, v in ex.items()}, "non_excused": nonEx,
            "flagged": nFl, "flagged_share_of_non_excused": (nFl / nonEx) if nonEx else None, "flagged_by_cause": fl,
            "flagged_cause_share_of_flagged": {k: v / nFl for k, v in fl.items()} if nFl else {},
            "flagged_cause_share_of_non_excused": {k: v / nonEx for k, v in fl.items()} if nonEx else {}}


# ---------------------------------------------------------------------------------------------
# Data side (post-lock; reads game and Combine). Nothing below is imported by the tests.
# ---------------------------------------------------------------------------------------------
def buildReps() -> tuple[list[fq.Rep], Any, Any, Any, dict[int, list[np.ndarray]]]:
    """Reps with ghosts attached (as film_queue.runPostLock), after checking the id-set hash against the lock file."""
    import polars as pl
    import prereg_lock as pls
    import speed_carry_stage2 as sc

    ft = sc.featureTable()
    v = sc.verticalRoutes(withValues=False)
    prim = sc.population(ft, sc.routeCounts(v))
    pls.requireHash(pls.readLock(), "carry_idset_sha256", sc.idsetSha(prim["nfl_id"].to_list()))
    ids = set(prim["nfl_id"].to_list())
    keys = v.filter(pl.col("nfl_id").is_in(list(ids)) & pl.col("long_enough") & pl.col("vr_ok")).select(
        "game_id", "play_id", "nfl_id", "season", "route_ran")
    positions = dict(zip(prim["nfl_id"].to_list(), prim["combine_position"].to_list(), strict=True))
    rookieYear = dict(zip(v["nfl_id"].to_list(), v["draft_year"].to_list(), strict=True))
    reps = fq.gameReps(keys, positions, rookieYear)
    attempts = fq.usableForty(ids)
    reps = [r for r in reps if r.nfl_id in attempts]
    ghosts = {p: fq.meanGhost(a) for p, a in attempts.items()}
    for r in reps:
        r.ghost_speed = ghosts[r.nfl_id]
    return reps, prim, ft, sc, attempts


def isPress(rep: fq.Rep) -> bool:
    """Man coverage with a cornerback within PRESS_CUSHION_YD (<=) at the snap; a missing cushion is not press."""
    return bool(rep.man) and rep.cushion is not None and rep.cushion <= fq.PRESS_CUSHION_YD


def _r4(o: Any, nd: int = 4) -> Any:
    return fq._round(o, nd)


def run() -> None:
    import json

    import polars as pl

    from bowl.paths import resultsDir
    from bowl.results import writeResults

    reps, prim, ft, sc, attempts = buildReps()
    key = lambda r: f"{r.play[0]}-{r.play[1]}-{r.nfl_id}"  # noqa: E731
    assert len({key(r) for r in reps}) == len(reps), "reps are not unique on (game, play, nfl_id)"
    excuse = [fq.excuseReason(r) for r in reps]
    cause = [None if e else fq.causeTag(r) for r, e in zip(reps, excuse, strict=True)]
    queue = json.loads((resultsDir() / "film-queue.json").read_text())
    checks = {"n_reps_matches_film_queue": len(reps) == queue["n_reps"]}
    cnt: dict[str, int] = {}
    for e in excuse:
        cnt[e or "none"] = cnt.get(e or "none", 0) + 1
    checks["excuse_counts_match_film_queue"] = cnt == queue["reps_by_excuse_reason"]

    # ---- A. meter. The reference is fixed FIRST, from all non-excused reps, then cells are built.
    nonIx = [i for i, e in enumerate(excuse) if e is None]
    gaps = {i: phaseGaps(reps[i]) for i in nonIx}
    ref = referenceMedians([(reps[i].position, ph, g) for i in nonIx for ph, g in gaps[i].items() if g is not None])
    cells: dict[str, dict[str, Any]] = {}
    dist = {ph: {"peer": dict.fromkeys((BEHIND, ON_PACE, AHEAD), 0), "raw": dict.fromkeys((BEHIND, ON_PACE, AHEAD), 0)} for ph in PHASES}
    byRoute: dict[str, int] = {}
    for i in nonIx:
        r = reps[i]
        peer = peerScores(r.position, gaps[i], ref)
        fp = focusPhase(peer)
        byRoute[r.route] = byRoute.get(r.route, 0) + 1
        for ph in gaps[i]:
            if gaps[i][ph] is not None:
                dist[ph]["peer"][binGap(peer[ph])] += 1  # type: ignore[index]
                dist[ph]["raw"][binGap(gaps[i][ph])] += 1  # type: ignore[index]
        cells[key(r)] = {"route": r.route, "position": r.position, "season": r.season, "week": r.week, "cause": cause[i],
                         "gap": gaps[i], "peer": peer, "bin": {ph: binGap(s) for ph, s in peer.items()},
                         "focus": fp, "focus_is_behind": bool(fp and binGap(peer[fp]) == BEHIND),
                         "context": fq.contextChips(r)}
    weekly: dict[str, dict[str, Any]] = {}
    for i, r in enumerate(reps):
        w = weekly.setdefault(str(r.nfl_id), {}).setdefault(f"{r.season}-{r.week:02d}", {
            "n_reps": 0, "n_excused": 0, "n_flagged": 0, "behind_cells": 0, "cells": {ph: dict.fromkeys((BEHIND, ON_PACE, AHEAD), 0) for ph in PHASES}})
        w["n_reps"] += 1
        if excuse[i]:
            w["n_excused"] += 1
            continue
        w["n_flagged"] += int(cause[i] is not None)
        for ph, b in cells[key(r)]["bin"].items():
            if b:
                w["cells"][ph][b] += 1
                w["behind_cells"] += int(b == BEHIND)
    meter: dict[str, Any] = {
        "label": LABEL, "bin_yps": BIN_YPS, "binned_on": "peer-relative score (gap minus position x phase median)",
        "reference_medians_all_non_excused": ref, "n_non_excused_reps": len(nonIx), "non_excused_reps_by_route": byRoute,
        "bin_distribution_by_phase": dist,
        "share_on_pace_peer": {ph: dist[ph]["peer"][ON_PACE] / max(1, sum(dist[ph]["peer"].values())) for ph in PHASES},
        "focus_is_behind_share_of_cells_with_a_phase": float(np.mean([c["focus_is_behind"] for c in cells.values() if c["focus"]])),
        "cells_by_rep": cells, "player_weekly_strip": weekly,
        "note": "labels behind / on pace / ahead and Release / Stem / Finish are separate from the locked 'late to speed' cause tag"}

    # ---- player table
    pid = np.array(sorted(attempts))
    clipStart = {p: float(np.mean([a[0] for a in attempts[p]])) for p in pid}  # first frame of each trimmed usable attempt
    nonIds = np.array([reps[i].nfl_id for i in nonIx])
    nonWeek = np.array([reps[i].week for i in nonIx])
    isLate = np.array([cause[i] == fq.LATE for i in nonIx])
    relScore = np.array([np.nan if cells[key(reps[i])]["peer"].get("release") is None else cells[key(reps[i])]["peer"]["release"] for i in nonIx], dtype=float)
    elig, share, rel, n_non = [], {}, {}, {}
    for p in pid:
        m = nonIds == p
        n_non[p] = int(m.sum())
        if m.sum() == 0:
            continue
        share[p] = float(isLate[m].mean())
        if np.isfinite(relScore[m]).any():
            rel[p] = float(np.nanmean(relScore[m]))
        odd = nonWeek % 2 == 1
        if (m & odd).sum() >= fq.MIN_REPS_PER_HALF and (m & ~odd).sum() >= fq.MIN_REPS_PER_HALF:
            elig.append(int(p))
    q1: dict[str, Any] = {"label": LABEL, "x": "mean over usable forty attempts of speed at the first frame of the trimmed attempt (yd/s)",
                          "rule": f"|rho| >= {Q1_MIN_ABS_RHO} with the 95% interval excluding 0 -> '{Q1_FIRED}'",
                          "n_repeatability_eligible_found": len(elig), "n_players_with_non_excused_reps": len(share),
                          "clip_start_speed_summary": {"median": float(np.median(list(clipStart.values()))), "min": min(clipStart.values()), "max": max(clipStart.values()),
                                                      "share_players_start_above_0.5": float(np.mean([v > 0.5 for v in clipStart.values()]))},
                          "results": {}}
    for yname, ymap in (("late_to_speed_share", share), ("meter_release_peer_score", rel)):
        for gname, grp in (("repeatability_eligible", [p for p in elig if p in ymap]), ("all_with_reps", sorted(ymap))):
            x = np.array([clipStart[p] for p in grp])
            y = np.array([ymap[p] for p in grp])
            res = spearmanBoot(x, y)
            res["rule"] = q1Rule(res["rho"], res["ci95"])
            q1["results"][f"{yname}__{gname}"] = res
    q1["rule_fired_primary_late_share_eligible"] = q1["results"]["late_to_speed_share__repeatability_eligible"]["rule"]["fired"]

    # ---- C. Q2
    q2: dict[str, Any] = {"label": LABEL, "press_definition": f"man coverage and cushion <= {fq.PRESS_CUSHION_YD} yd (locked chip uses <)",
                          "unflagged_means": "non-excused reps with no cause tag"}
    flagAny = np.array([cause[i] is not None for i in nonIx])
    nonReps = [reps[i] for i in nonIx]
    manKnown = np.array([r.man is not None for r in nonReps])
    q2["n_man_unknown_dropped"] = int((~manKnown).sum())
    q2["n_man_with_missing_cushion"] = int(sum(1 for r in nonReps if r.man and r.cushion is None))
    for cname, flag in (("flagged_any_cause", flagAny), ("flagged_late_to_speed_only", isLate)):
        sel = manKnown & (~flagAny | flag)  # late-only compares late-flagged with unflagged and drops the other causes
        for hname, hit in (("man", np.array([bool(r.man) for r in nonReps])), ("press", np.array([isPress(r) for r in nonReps]))):
            q2.setdefault(cname, {})[hname] = clusterShareDiff(nonIds[sel], flag[sel], hit[sel])

    # Supplement (added after seeing that only a handful of non-excused reps are unflagged): non-excused vs excused, all unique reps.
    allIds = np.array([r.nfl_id for r in reps])
    nonMask = np.array([e is None for e in excuse])
    known = np.array([r.man is not None for r in reps])
    q2["supplement_non_excused_vs_excused_all_reps"] = {
        "note": "flag = non-excused (first group), compared with excused reps; not the requested contrast, shown because the unflagged group is tiny",
        **{h: clusterShareDiff(allIds[known], nonMask[known], hv[known]) for h, hv in
           (("man", np.array([bool(r.man) for r in reps])), ("press", np.array([isPress(r) for r in reps])))}}
    # ---- D, E
    funnel = funnelCounts(excuse, cause)
    q3 = {"label": LABEL, "unique_rep_funnel": funnel,
          "queue_entry_counts_for_contrast": {"entries_by_kind": queue["queue_entries_by_kind"], "flagged_entries_by_cause": queue["queue_flagged_by_cause"],
                                              "note": "queue entries repeat reps in rolling cut-ups; not the same unit as unique reps"}}
    nb = funnel["excused_by_reason"].get(EXCUSE_BALL_OUT, 0)
    q4 = {"label": LABEL, "ball_out_before_runway_reps": nb, "vertical_reps": len(reps), "share": nb / len(reps),
          "matches_film_queue_json": nb == queue["reps_by_excuse_reason"][EXCUSE_BALL_OUT]}

    # ---- F. forty time alone / ten split alone vs the #11 outcome (same FE and bootstrap as estimateCarry via runOne)
    pooled = sc.pooledAttemptVar(ft)
    outAll = sc.routeOutcomes()
    primN = prim.with_columns((-pl.col("forty")).alias("neg_forty"), (-pl.col("ten_yd_split")).alias("neg_ten_yd_split"))
    fres: dict[str, Any] = {"label": LABEL, "outcome": "#11 game outcome (mean route z within season x position)",
                            "x_sign": "official time negated, so faster = higher", "method": "sc.runOne: position + class FE, partial r, 95% player bootstrap (2000, seed sc.SEED); x treated as error-free",
                            "primary_for_reference": json.loads((resultsDir() / "speed-carry.json").read_text())["results"]["primary"]["r"]}
    for nm, col in (("forty_alone", "neg_forty"), ("ten_split_alone", "neg_ten_yd_split")):
        e = sc.runOne(primN, outAll, pooled, np.random.default_rng(sc.SEED), xCol=col)
        fres[nm] = {k: e[k] for k in ("r", "r_lo95", "r_hi95", "n", "by_position")}
    fres["comparison_pick_ngs_from_stage2"] = {k: json.loads((resultsDir() / "speed-carry.json").read_text())["results"]["rule1_reported_not_partialled"][k]["r"]
                                               for k in ("log_pick_given_undrafted_flag", "ngs_athleticism_score")}

    payload = {"label": LABEL, "question": "Film meter and follow-up checks (descriptive; no new inferential claim; no cutoff tuned)",
               "seed": SEED, "nboot": N_BOOT, "n_players": int(len(pid)), "n_reps": len(reps), "checks_against_film_queue_json": checks,
               "A_meter": meter, "B_Q1_clip_start": q1, "C_Q2_press_man": q2, "D_Q3_funnel": q3, "E_Q4_runway": q4, "F_forty_alone": fres}
    print("wrote", writeResults(OUT_NAME, _r4(payload)).name, "checks", checks)


def main() -> None:
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    run()


if __name__ == "__main__":
    main()
