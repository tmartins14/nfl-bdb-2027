"""Q-E1: does the film meter repeat from week to week, and is that repeatability just the Combine curve? POST-LOCK, EXPLORATORY.

Implements, without tuning, the rule written BEFORE any run in docs/task-history/2026-11-20-phase-e-build.md
("Pre-written rule for Q-E1", approved by Tyler 2026-11-20). Three versions of the meter on the same reps, phases and bins (+-1.0 yd/s):
  G   game-only (primary): phase mean game speed minus the position x phase median of that quantity over all non-excused reps.
  C   Combine-relative, as the cards show: film_meter.phaseGaps -> peerScores, unchanged.
  C'  as C, with both traces' distance 0 at their first frame at or above viability_combine.RUN_S (1.0 yd/s).
Outcome per player: share of his release and finish cells that are behind; odd vs even weeks; Spearman-Brown reliability with a
95% player bootstrap (2,000 draws, seed fq.SEED). Reps come from film_meter.buildReps() (id-set hash check only; no requireLocked).
Run: BDB_DATA_DIR=<raw dir> python notebooks/queue_validity.py   ->   results/queue-validity.json
"""

import argparse
import dataclasses
from typing import Any

import numpy as np

import film_meter as fm
import film_queue as fq

LABEL = "post-lock, exploratory"
OUT_NAME = "queue-validity"
RUN_S = 1.0  # viability_combine.RUN_S, locked (imported below at run time; mirrored here for the pure functions)
SCORED_PHASES = ("release", "finish")
VERSIONS = ("G", "C", "Cp")
POWER_NOTE = ("At about 35 players, an interval clearing 0 needs a reliability of about 0.5 (here n = {n} players).")
W_STABLE = "For the same player, the meter's flags are stable from week to week (reliability {x:.2f} [{lo:.2f}, {hi:.2f}], n = {n} players)."
W_COMBINE = ("The flags are stable, but much of that stability comes from his fixed Combine curve. "
             "Treat the meter as a review aid, not a description of the player.")
W_AID = "The meter is a review aid, not a diagnosis."
W_CLIP = "The flags partly track how his Combine clip started (rho {x:.2f} [{lo:.2f}, {hi:.2f}])."


# ---------------------------------------------------------------------------------------------
# Pure functions
# ---------------------------------------------------------------------------------------------
def phaseGameSpeeds(rep: fq.Rep) -> dict[str, float | None]:
    """Version G cells: mean GAME speed (yd/s) per phase, on exactly the grid points and phase masks of film_meter.phaseGaps.

    The grid is the film_queue distance grid up to the shorter of the game and ghost runs (so G and C have the same cells)."""
    out: dict[str, float | None] = dict.fromkeys(fm.phasesFor(rep.route))
    if not out:
        return out
    al = fq.alignTraces(rep.game_speed, rep.ghost_speed)
    if not len(al["dist"]):
        return out
    d, t, g = al["dist"], al["game_t"], al["game_speed"]
    tf = rep.t_forward if rep.t_forward is not None else (len(rep.game_speed) - 1) * fq.DT_S
    masks = {"release": (d >= fm.RELEASE_START_YD) & (d <= fm.RELEASE_END_YD), "stem": (d > fm.RELEASE_END_YD) & (t <= tf), "finish": t > tf}
    for ph in out:
        m = masks[ph]
        out[ph] = float(g[m].mean()) if int(m.sum()) >= fm.MIN_PHASE_POINTS else None
    return out


def trimToRun(rep: fq.Rep, runS: float = RUN_S) -> fq.Rep | None:
    """Version C': both traces start at their first frame at or above runS; t_forward moves with the game start. None if the game trace never reaches runS."""
    g = np.asarray(rep.game_speed, dtype=float)
    c = np.asarray(rep.ghost_speed, dtype=float)
    ig, ic = np.where(g >= runS)[0], np.where(c >= runS)[0]
    if not len(ig) or not len(ic):
        return None
    i0, j0 = int(ig[0]), int(ic[0])
    tf = None if rep.t_forward is None else rep.t_forward - i0 * fq.DT_S
    return dataclasses.replace(rep, game_speed=g[i0:], ghost_speed=c[j0:], t_forward=tf)


def medianBy(rows: list[tuple[str, str, float]]) -> dict[str, dict[str, float | int]]:
    """Position x phase median of any per-cell quantity (same layout as film_meter.referenceMedians)."""
    return fm.referenceMedians(rows)


def binCells(position: str, vals: dict[str, float | None], ref: dict[str, dict[str, float | int]]) -> dict[str, str | None]:
    """Value minus the stored position x phase median, binned at +-fm.BIN_YPS."""
    return {ph: fm.binGap(s) for ph, s in fm.peerScores(position, vals, ref).items()}


def cellValues(reps: list[fq.Rep], version: str) -> list[dict[str, float | None]]:
    """Per-rep phase cell values for one version: G (game speed), C (game minus Combine gap) or Cp (C on traces trimmed to the run start)."""
    if version == "G":
        return [phaseGameSpeeds(r) for r in reps]
    if version == "C":
        return [fm.phaseGaps(r) for r in reps]
    if version == "Cp":
        trimmed = [trimToRun(r) for r in reps]
        return [fm.phaseGaps(t) if t is not None else dict.fromkeys(fm.phasesFor(r.route)) for r, t in zip(reps, trimmed, strict=True)]
    raise ValueError(f"unknown version {version!r}")


def versionBins(reps: list[fq.Rep], version: str, thr: float = fm.BIN_YPS) -> tuple[list[dict[str, float | None]], dict[str, dict[str, float | int]], list[dict[str, str | None]]]:
    """Pure: (cell values, position x phase reference medians over all the given reps' cells, per-rep bins) for one version.

    The reference is computed once over every cell of the given reps (pass the non-excused reps) before any binning, as Q-E1 does."""
    vals = cellValues(reps, version)
    ref = medianBy([(reps[i].position, ph, x) for i in range(len(reps)) for ph, x in vals[i].items() if x is not None])
    bins = [{ph: fm.binGap(s, thr) for ph, s in fm.peerScores(reps[i].position, vals[i], ref).items()} for i in range(len(reps))]
    return vals, ref, bins


def scoredCounts(bins: dict[str, str | None]) -> tuple[int, int]:
    """(behind cells, cells) over the release and finish phases of one rep; (0, 0) means the rep is not scored."""
    cells = [bins.get(ph) for ph in SCORED_PHASES if bins.get(ph) is not None]
    return sum(b == fm.BEHIND for b in cells), len(cells)


def halfMask(weeks: np.ndarray, split: str) -> np.ndarray:
    """True for the first half: odd weeks ('oddEven') or weeks <= fq.EARLY_LATE_SPLIT_WEEK ('earlyLate')."""
    weeks = np.asarray(weeks)
    return (weeks % 2 == 1) if split == "oddEven" else (weeks <= fq.EARLY_LATE_SPLIT_WEEK)


def halfShares(ids: np.ndarray, weeks: np.ndarray, hit: np.ndarray, base: np.ndarray, split: str = "oddEven",
               minReps: int = fq.MIN_REPS_PER_HALF) -> dict[int, tuple[float, float]]:
    """Per-player (half-1 share, half-2 share) of sum(hit)/sum(base) over his reps; reps with base 0 are not scored.

    Players need >= minReps scored reps in each half. ids, weeks, hit, base are aligned per rep."""
    ids, weeks, hit, base = np.asarray(ids), np.asarray(weeks), np.asarray(hit, dtype=float), np.asarray(base, dtype=float)
    scored = base > 0
    h1 = halfMask(weeks, split)
    out: dict[int, tuple[float, float]] = {}
    for p in np.unique(ids):
        m = (ids == p) & scored
        a, b = m & h1, m & ~h1
        if a.sum() >= minReps and b.sum() >= minReps:
            out[int(p)] = (float(hit[a].sum() / base[a].sum()), float(hit[b].sum() / base[b].sum()))
    return out


def _sb(a: np.ndarray, b: np.ndarray, ix: np.ndarray) -> float:
    if len(ix) < 3 or np.std(a[ix]) == 0 or np.std(b[ix]) == 0:
        return float("nan")
    return fq.spearmanBrown(float(np.corrcoef(a[ix], b[ix])[0, 1]))


def pairedReliability(halves: dict[str, tuple[np.ndarray, np.ndarray]], pairs: tuple[tuple[str, str], ...] = (("C", "G"),),
                      seed: int = fq.SEED, nboot: int = fq.N_BOOT) -> dict[str, Any]:
    """Spearman-Brown reliability of each version's half shares (same players, row-aligned), a 95% percentile player
    bootstrap, and for each (x, y) in pairs the difference SB_x - SB_y on the SAME resamples. Draws where a side is constant are skipped and counted."""
    names = list(halves)
    n = len(halves[names[0]][0])
    full = np.arange(n)
    out: dict[str, Any] = {"n_players": int(n)}
    point = {k: _sb(halves[k][0], halves[k][1], full) for k in names}
    draws = {k: np.full(nboot, np.nan) for k in names}
    if n >= 3:
        rng = np.random.default_rng(seed)
        for i in range(nboot):
            ix = rng.integers(0, n, n)
            for k in names:
                draws[k][i] = _sb(halves[k][0], halves[k][1], ix)

    def ci(v: np.ndarray) -> list[float]:
        ok = v[np.isfinite(v)]
        return [float(np.percentile(ok, 2.5)), float(np.percentile(ok, 97.5))] if len(ok) else [float("nan")] * 2

    for k in names:
        out[k] = {"reliability_SB": point[k], "ci95_SB": ci(draws[k]), "n_boot_used": int(np.isfinite(draws[k]).sum())}
    for x, y in pairs:
        if x in draws and y in draws:
            out[f"{x}_minus_{y}"] = {"diff": point[x] - point[y], "ci95": ci(draws[x] - draws[y])}
    return out


def passesBar(sb: float, lo: float) -> bool:
    """Pre-written bar: reliability >= fq.REPEAT_STRONG and the lower bound > 0."""
    return bool(np.isfinite(sb) and np.isfinite(lo) and sb >= fq.REPEAT_STRONG and lo > 0)


def queueWording(g: tuple[float, float, float], c: tuple[float, float, float], n: int,
                 rho: float, rhoCi: list[float]) -> dict[str, Any]:
    """The coded Q-E1 wording. g, c = (reliability, lo, hi) for G and C. Chooses one of three statements, appends the clip-start
    sentence when the rho interval excludes 0, and always appends the power note."""
    gOk, cOk = passesBar(g[0], g[1]), passesBar(c[0], c[1])
    if gOk and cOk:
        key, main = "G_and_C_pass", W_STABLE.format(x=c[0], lo=c[1], hi=c[2], n=n)
    elif cOk:
        key, main = "C_passes_G_fails", W_COMBINE
    else:
        key, main = "otherwise", W_AID
    clip = bool(np.isfinite(rho) and np.isfinite(rhoCi[0]) and np.isfinite(rhoCi[1]) and (rhoCi[0] > 0 or rhoCi[1] < 0))
    parts = [main] + ([W_CLIP.format(x=rho, lo=rhoCi[0], hi=rhoCi[1])] if clip else []) + [POWER_NOTE.format(n=n)]
    return {"branch": key, "G_passes": gOk, "C_passes": cOk, "clip_start_interval_excludes_0": clip,
            "cut_describes_the_player_sentences": key != "G_and_C_pass", "final_wording": " ".join(parts)}


# ---------------------------------------------------------------------------------------------
# Data side
# ---------------------------------------------------------------------------------------------
def run() -> None:
    from bowl.paths import resultsDir
    from bowl.results import writeResults
    import json

    import viability_combine as vc

    assert vc.RUN_S == RUN_S
    reps, _prim, _ft, _sc, attempts = fm.buildReps()
    key = lambda r: f"{r.play[0]}-{r.play[1]}-{r.nfl_id}"  # noqa: E731
    excuse = [fq.excuseReason(r) for r in reps]
    nonIx = [i for i, e in enumerate(excuse) if e is None]
    R = [reps[i] for i in nonIx]
    n = len(R)

    # cell values per version, then ONE reference per version (all non-excused reps) before any binning
    trimmed = [trimToRun(r) for r in R]
    vals, refs, bins = {}, {}, {}
    for v in VERSIONS:
        vals[v], refs[v], bins[v] = versionBins(R, v)
    # sanity: C reproduces the stored meter
    stored = json.loads((resultsDir() / "film-meter.json").read_text())["A_meter"]["cells_by_rep"]
    c_match = int(sum(stored[key(R[i])]["bin"] == bins["C"][i] for i in range(n)))

    ids = np.array([r.nfl_id for r in R])
    weeks = np.array([r.week for r in R])
    isGo = np.array([r.route == "GO" for r in R], dtype=float)
    isTgt = np.array([r.target for r in R], dtype=float)
    hit, base = {}, {}
    for v in VERSIONS:
        sc_ = np.array([scoredCounts(b) for b in bins[v]], dtype=float)
        hit[v], base[v] = sc_[:, 0], sc_[:, 1]
    relHit, relBase, finHit, finBase = {}, {}, {}, {}
    for v in VERSIONS:
        relHit[v] = np.array([b.get("release") == fm.BEHIND for b in bins[v]], dtype=float)
        relBase[v] = np.array([b.get("release") is not None for b in bins[v]], dtype=float)
        finHit[v] = np.array([b.get("finish") == fm.BEHIND for b in bins[v]], dtype=float)
        finBase[v] = np.array([b.get("finish") is not None for b in bins[v]], dtype=float)

    def rel(hitD: dict, baseD: dict, split: str) -> tuple[dict[str, Any], list[int], dict[str, tuple[np.ndarray, np.ndarray]]]:
        sh = {v: halfShares(ids, weeks, hitD[v], baseD[v], split) for v in VERSIONS}
        common = sorted(set.intersection(*(set(s) for s in sh.values())))
        halves = {v: (np.array([sh[v][p][0] for p in common]), np.array([sh[v][p][1] for p in common])) for v in VERSIONS}
        res = pairedReliability(halves)
        res["n_players_eligible_by_version"] = {v: len(sh[v]) for v in VERSIONS}
        return res, common, halves

    primary, common, _h = rel(hit, base, "oddEven")
    sec_el, common_el, _ = rel(hit, base, "earlyLate")
    secondary = {"release_only_oddEven": rel(relHit, relBase, "oddEven")[0], "finish_only_oddEven": rel(finHit, finBase, "oddEven")[0],
                 "weeks_1_8_vs_9_18": sec_el}

    # role stability on the same players as each split's primary set (non-excused reps; share target, share GO)
    def roleRows(players: list[int], split: str) -> dict[str, Any]:
        h1 = halfMask(weeks, split)
        out = {}
        for nm, x in (("target_share", isTgt), ("GO_share", isGo)):
            a = np.array([x[(ids == p) & h1].mean() for p in players])
            b = np.array([x[(ids == p) & ~h1].mean() for p in players])
            out[nm] = pairedReliability({"role": (a, b)}, pairs=())["role"] | {"n_players": len(players)}
        return out

    role = {"oddEven": roleRows(common, "oddEven"), "weeks_1_8_vs_9_18": roleRows(common_el, "earlyLate")}

    # what the queue filters: share of non-excused reps with any behind cell (every phase, stem included)
    anyBehind: dict[str, Any] = {}
    for v in ("G", "C"):
        flags = np.array([any(b == fm.BEHIND for b in bb.values()) for bb in bins[v]])
        hasCell = np.array([any(b is not None for b in bb.values()) for bb in bins[v]])
        anyBehind[v] = {"share_of_all_non_excused": float(flags.mean()), "n_any_behind": int(flags.sum()), "n_non_excused": n,
                        "share_of_reps_with_a_cell": float(flags[hasCell].mean()), "n_reps_with_a_cell": int(hasCell.sum())}

    # clip-start check: C share (pooled release + finish cells, all weeks) vs his mean clip-start speed, all players with non-excused reps
    clipStart = {int(p): float(np.mean([a[0] for a in attempts[p]])) for p in attempts}
    pl, share = [], []
    for p in np.unique(ids):
        m = (ids == p) & (base["C"] > 0)
        if m.sum():
            pl.append(int(p))
            share.append(float(hit["C"][m].sum() / base["C"][m].sum()))
    clip = fm.spearmanBoot(np.array([clipStart[p] for p in pl]), np.array(share), seed=fq.SEED, nboot=fq.N_BOOT)
    clip["x"] = "mean over usable forty attempts of speed at the first frame of the trimmed attempt"
    clip["y"] = "his C share of release and finish cells behind, pooled over all his scored reps"
    clip["n_players_with_non_excused_reps"] = int(len(np.unique(ids)))

    wording = queueWording((primary["G"]["reliability_SB"], *primary["G"]["ci95_SB"]), (primary["C"]["reliability_SB"], *primary["C"]["ci95_SB"]),
                           primary["n_players"], clip["rho"], clip["ci95"])
    choices = [
        "G cells use the same distance grid, phase masks and minimum-points rule as film_meter.phaseGaps (grid ends at the shorter of the game and ghost runs), so G and C have the same cells; G only drops the ghost from the value.",
        "Every version's position x phase median is over all non-excused reps and cells of that version, computed once before binning (C's is the stored film-meter.json reference; checked).",
        "C' trims each trace at its first frame >= 1.0 yd/s (game from the snap frame; ghost from its trimmed-forty start) and moves t_forward by the game trim; a rep whose game trace never reaches 1.0 yd/s has no C' cells. C' phases and bins use film_meter.phaseGaps/binGap on the trimmed traces.",
        "Player outcome = behind cells / (release + finish cells) pooled over his scored reps in a half (not a mean of per-rep shares). Scored rep = at least one release or finish cell under that version.",
        "'Same players' = intersection of the players meeting >= 5 scored reps per half under G, C and C'. The per-version eligible counts are given next to each result.",
        "Release-only / finish-only: >= 5 reps with that cell in each half (odd/even). Weeks 1-8 vs 9-18 uses fq.EARLY_LATE_SPLIT_WEEK and its own eligible set.",
        "Role stability (target share, GO share): share of his non-excused reps that are targeted / GO, same players as the matching split's primary set.",
        "C minus G is the Spearman-Brown difference with a 95% interval from the same player resamples (2,000 draws, seed fq.SEED).",
        "Any-behind share counts any phase cell (release, stem or finish) behind; reported over all non-excused reps and over reps with at least one cell.",
        "Clip-start rho: C share (all weeks, pooled cells), Spearman with film_meter.spearmanBoot, 2,000 draws, seed fq.SEED (the rule gives that seed for reliabilities; used for rho too).",
        "Wording slots in the C reliability [CI] and n of the primary (odd/even, same-player) set. The power-note sentence is the rule's text with the actual n added in brackets.",
        "Bootstrap draws with a constant half-share vector are skipped and counted (n_boot_used)."]
    payload = {"label": LABEL, "question": "Q-E1 queue validity (pre-written rule, 2026-11-20; nothing tuned)", "seed": fq.SEED, "nboot": fq.N_BOOT,
               "n_non_excused_reps": n, "n_players_with_non_excused_reps": int(len(np.unique(ids))), "bin_yps": fm.BIN_YPS,
               "checks": {"C_bins_match_film_meter_json": f"{c_match}/{n}", "n_reps_with_C_prime_cells": int(sum(t is not None for t in trimmed))},
               "primary_oddEven_scored_cells_behind_share": primary, "secondary": secondary, "role_stability": role,
               "any_behind_share_of_non_excused_reps": anyBehind, "clip_start_rho": clip, "wording": wording,
               "reference_medians": refs, "implementation_choices": choices}
    print("wrote", writeResults(OUT_NAME, fq._round(payload)).name)
    for v in VERSIONS:
        print(v, round(primary[v]["reliability_SB"], 3), [round(x, 3) for x in primary[v]["ci95_SB"]], "n", primary["n_players"])
    print("C-G", primary["C_minus_G"], "| clip rho", round(clip["rho"], 3), [round(x, 3) for x in clip["ci95"]], "n", clip["n_players"])
    print(wording["final_wording"])


def main() -> None:
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    run()


if __name__ == "__main__":
    main()
