"""Q-E3: what does the Combine half of the card add? Where do the pacer (C) and the room alone (G) disagree? POST-LOCK, EXPLORATORY, DESCRIPTIVE.

Implements, without tuning, "Rule for Q-E3" in docs/task-history/2026-11-20-phase-e-build.md (v2, approved by Tyler 2026-11-20).
Uses the 1,349 non-excused reps and the Q-E1 bins (queue_validity.versionBins: G and C, locked band +-1.0 yd/s):
  1  disagreement rate (C bin != G bin over scored cells), overall and by part of the route, 3 x 3 table, 95% player bootstrap (2,000, seed fq.SEED)
  2  Spearman rho of each player's disagreement share vs |Combine top speed z within position| (true by construction; a check, not a finding)
  3  the "where the pacer and the room disagree" card, by rule, plus the next five
  4  sensitivity: band scaled by part of the route; Q-E1's primary C reliability under it
and the coded wording branch (>= 15% vs < 15%). The card band stays +-1.0 yd/s (Tyler, before the run).
Reps come from film_meter.buildReps() (id-set hash check only; no requireLocked).
Run: PYTHONPATH=<worktree>/src BDB_DATA_DIR=<raw dir> python notebooks/qe3_disagreement.py   ->   results/qe3-disagreement.json
"""

import argparse
from typing import Any

import film_meter as fm
import film_queue as fq
import numpy as np
import queue_validity as qv

LABEL = "post-lock, exploratory"
OUT_NAME = "qe3-disagreement"
THRESHOLD = 0.15  # judgement made before computing
BAND_YPS = fm.BIN_YPS  # +-1.0, locked
PHASES = fm.PHASES
TIE_PHASE_ORDER = {"finish": 0, "stem": 1, "release": 2}  # ties among disagreement types go to the finish, then the stem
W_HIGH = ("The pacer and the room give different calls on {n}% [{lo}%, {hi}%] of scored parts of the route. "
          "They differ only by his forty, so by construction this concentrates on receivers far from their position's average (rho {rho:.2f} [{rlo:.2f}, {rhi:.2f}]). "
          "Disagreement shows the forty moves the call, not that it improves it. Which call is right is a film question; Figure X shows one typical case.")
W_LOW = ("The pacer and the room rarely disagree ({n}% [{lo}%, {hi}%]). "
         "The card is effectively scored against the room, with his forty drawn for reference.")
W_LOW_EXTRA = "All three deliverables then describe the card as \"room-relative, with his Combine forty as the reference line\"."
W_SCALED = ("The scaled band evens out each part's spread by construction, so a smaller finish behind-share under it is expected "
            "and says nothing about the artifact's cause.")
CAPTION = "a typical case, chosen by rule"


# ---------------------------------------------------------------------------------------------
# Pure functions
# ---------------------------------------------------------------------------------------------
def cellRows(meta: list[dict[str, Any]], binsC: list[dict[str, str | None]], binsG: list[dict[str, str | None]]) -> list[dict[str, Any]]:
    """One row per scored cell (a phase with both a C bin and a G bin) of every rep. meta[i] carries the rep's id fields (nfl_id, route, ...).

    G and C share cells by construction (same grid and phase masks); a cell present in only one raises."""
    rows: list[dict[str, Any]] = []
    for i, (m, bc, bg) in enumerate(zip(meta, binsC, binsG, strict=True)):
        for ph in PHASES:
            c, g = bc.get(ph), bg.get(ph)
            if (c is None) != (g is None):
                raise ValueError(f"C and G disagree on whether rep {i} has a {ph} cell")
            if c is not None:
                rows.append({**m, "rep": i, "phase": ph, "c": c, "g": g, "differs": c != g})
    return rows


def confusion(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """3 x 3 counts, rows = C bin, columns = G bin, bins in behind / on_pace / ahead order."""
    order = (fm.BEHIND, fm.ON_PACE, fm.AHEAD)
    tab = {c: dict.fromkeys(order, 0) for c in order}
    for r in rows:
        tab[r["c"]][r["g"]] += 1
    n = len(rows)
    return {"rows_are": "C bin (the pacer)", "columns_are": "G bin (the room alone)", "counts": tab, "n_cells": n,
            "shares": {c: {g: (v / n if n else None) for g, v in d.items()} for c, d in tab.items()}}


def playerGroupCounts(rows: list[dict[str, Any]], players: list[int]) -> np.ndarray:
    """(n_players, 2 x 5) counts: for groups all, release, stem, finish, release+finish: cells then disagreeing cells."""
    pos = {p: i for i, p in enumerate(players)}
    out = np.zeros((len(players), 10))
    for r in rows:
        i = pos.get(r["nfl_id"])
        if i is None:
            continue
        idx = [0] + ([1] if r["phase"] == "release" else [2] if r["phase"] == "stem" else [3]) + ([4] if r["phase"] != "stem" else [])
        for j in idx:
            out[i, j] += 1
            out[i, 5 + j] += int(r["differs"])
    return out


GROUP_NAMES = ("all_cells", "release", "stem", "finish", "release_and_finish_only")


def bootRates(counts: np.ndarray, seed: int = fq.SEED, nboot: int = fq.N_BOOT) -> dict[str, Any]:
    """Pooled disagreement rate per group with a 95% percentile player bootstrap (same resamples for every group)."""
    n = counts.shape[0]
    rng = np.random.default_rng(seed)
    point = counts.sum(0)
    draws = np.array([counts[rng.integers(0, n, n)].sum(0) for _ in range(nboot)])
    out: dict[str, Any] = {"n_players": int(n)}
    for j, g in enumerate(GROUP_NAMES):
        with np.errstate(invalid="ignore", divide="ignore"):
            d = draws[:, 5 + j] / draws[:, j]
        ok = d[np.isfinite(d)]
        out[g] = {"rate": float(point[5 + j] / point[j]) if point[j] else None, "n_cells": int(point[j]), "n_differ": int(point[5 + j]),
                  "ci95": [float(np.percentile(ok, 2.5)), float(np.percentile(ok, 97.5))] if len(ok) else [None, None], "n_boot_used": len(ok)}
    return out


def disagreementTypes(rows: list[dict[str, Any]], route: str = "GO") -> list[dict[str, Any]]:
    """Disagreement types (phase, G bin -> C bin) among cells of `route`, most common first; ties go to a type involving the finish, then the stem, then text."""
    cnt: dict[tuple[str, str, str], int] = {}
    for r in rows:
        if r["route"] == route and r["differs"]:
            k = (r["phase"], r["g"], r["c"])
            cnt[k] = cnt.get(k, 0) + 1
    order = sorted(cnt, key=lambda k: (-cnt[k], TIE_PHASE_ORDER[k[0]], k))
    return [{"phase": k[0], "g_bin": k[1], "c_bin": k[2], "n_cells": cnt[k]} for k in order]


def cardPicks(rows: list[dict[str, Any]], absZ: dict[int, float], typ: dict[str, Any], nNext: int = 5) -> dict[str, Any]:
    """The card, by rule. typ = the most common GO disagreement type.
    2 among players with a GO cell of that type, the one whose |z| is closest to the median |z| of those players (ties: lowest nfl_id);
    3 his rep of that type earliest in the season (season, week), then the lowest play id (then game id).
    Returns the pick, the next five picks (continuing the same ordering: his other reps of the type, then the next-closest players, each by the same step 3),
    and the next five distinct players' earliest reps (a supplement for when a rep does not render)."""
    hit = [r for r in rows if r["route"] == "GO" and r["differs"] and (r["phase"], r["g"], r["c"]) == (typ["phase"], typ["g_bin"], typ["c_bin"])]
    byPlayer: dict[int, list[dict[str, Any]]] = {}
    for r in hit:
        byPlayer.setdefault(r["nfl_id"], []).append(r)
    med = float(np.median([absZ[p] for p in byPlayer]))
    players = sorted(byPlayer, key=lambda p: (round(abs(absZ[p] - med), 9), p))
    key = lambda r: (r["season"], r["week"], r["play"], r["game"])
    flat = [r for p in players for r in sorted(byPlayer[p], key=key)]
    firstPer = [sorted(byPlayer[p], key=key)[0] for p in players]

    def out(r: dict[str, Any]) -> dict[str, Any]:
        return {"rep_key": r["key"], "nfl_id": r["nfl_id"], "season": r["season"], "week": r["week"], "route": r["route"], "phase": r["phase"],
                "abs_combine_z": absZ[r["nfl_id"]], "C_bins": r["bins_c"], "G_bins": r["bins_g"]}

    return {"type": typ, "n_players_with_type": len(players), "median_abs_z_of_those_players": med,
            "pick": out(flat[0]), "next_five": [out(r) for r in flat[1 : 1 + nNext]],
            "next_five_other_players_earliest_rep": [out(r) for r in firstPer[1 : 1 + nNext]], "caption": CAPTION}


def mad(x: np.ndarray) -> float:
    """Median absolute deviation about the median (unscaled)."""
    x = np.asarray(x, dtype=float)
    return float(np.median(np.abs(x - np.median(x))))


def scaledBands(peerCells: list[tuple[str, str, float]], base: float = BAND_YPS) -> dict[str, dict[str, float | int]]:
    """band[pos|phase] = base x MAD(C peer scores of that position x phase) / MAD(that position's release scores). The release band is base itself.

    peerCells = (position, phase, C peer score). Returns band, mad and n per key."""
    by: dict[str, list[float]] = {}
    for pos, ph, x in peerCells:
        by.setdefault(f"{pos}|{ph}", []).append(x)
    out: dict[str, dict[str, float | int]] = {}
    for k, v in sorted(by.items()):
        pos = k.split("|")[0]
        rel = by[f"{pos}|release"]
        out[k] = {"mad": mad(np.array(v)), "n": len(v), "release_mad": mad(np.array(rel)), "band": base * mad(np.array(v)) / mad(np.array(rel))}
    return out


def scaledBinCells(position: str, peer: dict[str, float | None], bands: dict[str, dict[str, float | int]]) -> dict[str, str | None]:
    """Bin each peer score at its own position x phase band."""
    return {ph: fm.binGap(s, float(bands[f"{position}|{ph}"]["band"])) for ph, s in peer.items()}


def binDistribution(items: list[tuple[str, str | None]]) -> dict[str, Any]:
    """Counts and shares of behind / on_pace / ahead over (key, bin) items, by key."""
    out: dict[str, Any] = {}
    for k in sorted({k for k, _ in items}):
        c = {b: sum(1 for kk, bb in items if kk == k and bb == b) for b in (fm.BEHIND, fm.ON_PACE, fm.AHEAD)}
        n = sum(c.values())
        out[k] = {"counts": c, "n": n, "shares": {b: (v / n if n else None) for b, v in c.items()}}
    return out


def qe3Wording(rate: float, ci: list[float], rho: float, rhoCi: list[float], thr: float = THRESHOLD) -> dict[str, Any]:
    """Coded wording: the high-disagreement text when the point rate >= thr, else the low-disagreement text. Percentages rounded to whole numbers."""
    pct = lambda x: int(round(100 * x))
    high = bool(rate >= thr)
    if high:
        text = W_HIGH.format(n=pct(rate), lo=pct(ci[0]), hi=pct(ci[1]), rho=rho, rlo=rhoCi[0], rhi=rhoCi[1])
    else:
        text = W_LOW.format(n=pct(rate), lo=pct(ci[0]), hi=pct(ci[1]))
    return {"branch": "disagreement_at_least_15pct" if high else "disagreement_below_15pct", "threshold": thr, "rate": rate,
            "final_wording": text, "if_low_all_deliverables_say": None if high else W_LOW_EXTRA,
            "never_say": "the pacer's call is more accurate than the room's; the forty improves the card"}


# ---------------------------------------------------------------------------------------------
# Data side
# ---------------------------------------------------------------------------------------------
def run() -> None:
    import json

    from bowl.paths import resultsDir
    from bowl.results import writeResults

    reps, prim, _ft, sc, _attempts = fm.buildReps()
    key = lambda r: f"{r.play[0]}-{r.play[1]}-{r.nfl_id}"
    excuse = [fq.excuseReason(r) for r in reps]
    R = [r for r, e in zip(reps, excuse, strict=True) if e is None]
    n = len(R)
    valsC, refC, binsC = qv.versionBins(R, "C")
    valsG, refG, binsG = qv.versionBins(R, "G")
    stored = json.loads((resultsDir() / "film-meter.json").read_text())["A_meter"]["cells_by_rep"]
    cMatch = int(sum(stored[key(R[i])]["bin"] == binsC[i] for i in range(n)))
    meta = [{"key": key(r), "nfl_id": r.nfl_id, "route": r.route, "position": r.position, "season": r.season, "week": r.week,
             "game": r.play[0], "play": r.play[1]} for r in R]
    rows = cellRows(meta, binsC, binsG)
    for r in rows:
        r["bins_c"], r["bins_g"] = binsC[r["rep"]], binsG[r["rep"]]

    # Combine z within position (the Speed Carry definition: standardised cbar over the primary population)
    outAll = sc.routeOutcomes()
    metric = sc.speedCarry(prim.join(outAll, on="nfl_id"))
    absZ = {int(p): abs(float(z)) for p, z in zip(metric["nfl_id"].to_list(), metric["zc"].to_list(), strict=True)}
    players = sorted({r["nfl_id"] for r in rows})
    assert all(p in absZ for p in players)

    # 1. disagreement
    counts = playerGroupCounts(rows, players)
    q1 = bootRates(counts)
    q1["confusion_all_cells"] = confusion(rows)
    q1["confusion_by_phase"] = {ph: confusion([r for r in rows if r["phase"] == ph]) for ph in PHASES}
    q1["n_reps"] = n
    q1["n_scored_cells"] = len(rows)
    q1["by_route_all_cells"] = {rt: {"n_cells": sum(r["route"] == rt for r in rows), "rate": float(np.mean([r["differs"] for r in rows if r["route"] == rt]))}
                                for rt in sorted({r["route"] for r in rows})}

    # 2. who drives it
    share = counts[:, 5] / counts[:, 0]
    x = np.array([absZ[p] for p in players])
    q2 = fm.spearmanBoot(x, share, seed=fq.SEED, nboot=fq.N_BOOT)
    q2["note"] = "holds by construction (the two scores differ only by his forty); a check, not a finding"
    q2["x"] = "|Combine top speed z within position| (Speed Carry's zc over the primary population)"
    q2["y"] = "his pooled share of scored cells where C bin != G bin"

    # 3. the card
    types = disagreementTypes(rows)
    q3 = cardPicks(rows, absZ, types[0])
    q3["top_types_GO_cells"] = types[:6]
    q3["n_GO_disagreement_cells"] = int(sum(t["n_cells"] for t in types))

    # wording
    wording = qe3Wording(q1["all_cells"]["rate"], q1["all_cells"]["ci95"], q2["rho"], q2["ci95"])

    # 4. scaled band (sensitivity)
    peerCells = [(R[i].position, ph, s) for i in range(n) for ph, s in fm.peerScores(R[i].position, valsC[i], refC).items() if s is not None]
    bands = scaledBands(peerCells)
    peerReps = [fm.peerScores(R[i].position, valsC[i], refC) for i in range(n)]
    binsS = [scaledBinCells(R[i].position, peerReps[i], bands) for i in range(n)]
    dist = {"locked_band_by_phase": binDistribution([(ph, b) for bb in binsC for ph, b in bb.items()]),
            "scaled_band_by_phase": binDistribution([(ph, b) for bb in binsS for ph, b in bb.items()]),
            "locked_band_by_position_phase": binDistribution([(f"{R[i].position}|{ph}", b) for i, bb in enumerate(binsC) for ph, b in bb.items()]),
            "scaled_band_by_position_phase": binDistribution([(f"{R[i].position}|{ph}", b) for i, bb in enumerate(binsS) for ph, b in bb.items()])}
    # Q-E1 primary C reliability (odd/even, same players as Q-E1: those with >= 5 scored reps per half under G, C and C') under both bands
    ids = np.array([r.nfl_id for r in R])
    weeks = np.array([r.week for r in R])
    _vp, _rp, binsP = qv.versionBins(R, "Cp")
    base = {}
    hitOf = {}
    for nm, bb in (("G", binsG), ("C", binsC), ("Cp", binsP), ("C_scaled", binsS)):
        a = np.array([qv.scoredCounts(b) for b in bb], dtype=float)
        hitOf[nm], base[nm] = a[:, 0], a[:, 1]
    sh = {nm: qv.halfShares(ids, weeks, hitOf[nm], base[nm], "oddEven") for nm in hitOf}
    common = sorted(set.intersection(*(set(sh[v]) for v in ("G", "C", "Cp"))))
    halvesOf = lambda nm: (np.array([sh[nm][p][0] for p in common]), np.array([sh[nm][p][1] for p in common]))
    rel = qv.pairedReliability({"C_locked": halvesOf("C"), "C_scaled": halvesOf("C_scaled")}, pairs=(("C_scaled", "C_locked"),))
    qe1 = json.loads((resultsDir() / "queue-validity.json").read_text())["primary_oddEven_scored_cells_behind_share"]["C"]
    q4 = {"bands_yd_per_s": bands, "bin_distribution": dist,
          "finish_behind_share_locked_vs_scaled": {ph_: {"locked": dist["locked_band_by_phase"][ph_]["shares"][fm.BEHIND], "scaled": dist["scaled_band_by_phase"][ph_]["shares"][fm.BEHIND]} for ph_ in PHASES},
          "qe1_primary_C_reliability_under_scaled_band": rel, "n_players_same_set_as_qe1": len(common),
          "check_locked_matches_queue_validity_json": {"here": rel["C_locked"]["reliability_SB"], "queue_validity_json": qe1["reliability_SB"]},
          "fixed_text": W_SCALED, "never_upgrades_qe1_wording": True}
    choices = [
        "Scored cell = any release, stem or finish cell present under both C and G (they share cells by construction, asserted). The overall rate uses all three parts. Also reported: release+finish only (Q-E1's scored parts). The wording branch uses the all-parts rate.",
        "3 x 3 table: rows C bin, columns G bin, over all scored cells; also by phase.",
        "Player bootstrap resamples the players with at least one scored cell; the rate is pooled cells over pooled cells; every group (overall, release, stem, finish, release+finish) uses the same resamples (2,000, seed fq.SEED).",
        "|Combine z| is Speed Carry's zc (cbar standardised within position over the 79-player primary population) from speed_carry_stage2.speedCarry. The 76 players with non-excused reps are a subset. Player disagreement share = pooled differing cells / pooled cells over all his non-excused reps. rho uses film_meter.spearmanBoot with seed fq.SEED.",
        "Card type = (phase, G bin -> C bin) among GO reps' cells only; most common first; ties go to the type involving the finish, then the stem, then the release, then text order. 'Players with that type' = players with at least one GO cell of that type.",
        "Step 2 ties: lowest nfl_id. Step 3 'earliest in the season' = (season, week), then lowest play id, then game id.",
        "'Next five': continue the same ordering, i.e. his other reps of the type (step-3 order), then the next-closest players each by step 3. A supplement lists the next five distinct players' earliest reps.",
        "Scaled band: band[pos|part] = 1.0 x MAD(C peer scores of that position x part) / MAD(that position's release C peer scores). So the release band stays +-1.0 for both positions (the release MAD is the same position's, not pooled over WR and TE). MAD is unscaled (median |x - median|). n per MAD is reported (stem exists for GO reps only).",
        "Scaled-band C reliability uses Q-E1's primary design on Q-E1's same-player set (>= 5 scored reps per half under G, C and C'), odd/even weeks, Spearman-Brown, 95% player bootstrap (2,000, seed fq.SEED), difference vs locked-band C on the same resamples. Scored-rep eligibility depends on cell existence, not bins, so the set is the same.",
        "Wording percentages and rho are rounded for the text (whole percent, 2 decimals); the branch is decided on the unrounded point rate vs 0.15.",
        "queue_validity.versionBins (pure, new) builds the cell values, the position x phase reference over all non-excused reps, and the bins for G, C and C'; run() there now calls it and its output was checked byte-identical before and after."]
    payload = {"label": LABEL, "question": "Q-E3 (pre-written rule, 2026-11-20; nothing tuned)", "band_yps_cards": BAND_YPS, "seed": fq.SEED, "nboot": fq.N_BOOT,
               "n_non_excused_reps": n, "n_players_with_cells": len(players),
               "checks": {"C_bins_match_film_meter_json": f"{cMatch}/{n}"},
               "Q1_disagreement": q1, "Q2_who_drives_it": q2, "Q3_card": q3, "wording": wording, "Q4_scaled_band_sensitivity": q4, "implementation_choices": choices}
    print("wrote", writeResults(OUT_NAME, fq._round(payload)).name, "| C bins match", f"{cMatch}/{n}")
    a = q1["all_cells"]
    print("disagreement", round(a["rate"], 3), [round(v, 3) for v in a["ci95"]], "cells", a["n_cells"], "players", q1["n_players"],
          "| rho", round(q2["rho"], 3), [round(v, 3) for v in q2["ci95"]], "n", q2["n_players"])
    print("branch:", wording["branch"], "| card", q3["pick"]["rep_key"], q3["type"])
    print("scaled C reliability", {k: (round(v["reliability_SB"], 3), [round(t, 3) for t in v["ci95_SB"]]) for k, v in rel.items() if isinstance(v, dict) and "reliability_SB" in v}, "n", len(common))


def main() -> None:
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    run()


if __name__ == "__main__":
    main()
