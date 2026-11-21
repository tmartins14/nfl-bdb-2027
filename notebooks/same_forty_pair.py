"""Same forty, different clip: STAGE 1, picking the pair (Combine data only).

Rule: docs/task-history/2026-11-20-phase-e-build.md, section 'Rule for the "same forty, different clip" pair',
subsection "Picking the pair (Combine data only)". Implemented as written.

HARD STOP: `--stage pick` reads no game-side quantity. The #11 population (79 players) comes from
speed_carry_stage2.population, which uses vertical-route COUNTS only for the >= 10 routes filter; no route
outcome, game speed, player_play value beyond what that function reads, or results/speed-carry.json value
is read, joined or stored. Everything else comes from Combine files (combine_results, combine_tracking,
players.csv names and draft slot).

Definitions (where the rule leaves a detail open, the choice made here):
- Pool: the 79-player #11 primary set (id-set hash checked against the lock file as film_meter.buildReps does),
  restricted to players with an official forty (not null) and a feature (mean top speed over usable attempts).
- Usable attempt: status ok or peak_at_end (viability_sg_check.fortyAttempt). Feature = mean of their tops.
- Eligible pair: same combine_position, same draft_year, |round(forty*100) differences| <= 2.
- Clean pair: every usable attempt of both players has status ok, and min top of the faster-clip player
  (higher mean) > max top of the slower-clip player.
- Gap: mean top of faster-clip player minus mean top of slower-clip player (yd/s, > 0).
- Pick: the clean pair whose gap is closest to the median gap of clean pairs; ties go to the smaller forty gap
  (in hundredths), then the lowest (min nfl_id, max nfl_id).
- Chosen attempt per player: the usable attempt whose top is closest to his mean top, earlier (by clip start
  time, then attempt, then event_id; index = position among ALL his forty attempts in that order) on ties.
- Tracked time to 40 yd: from the run-start frame (last frame at or under START_S before the first frame at or
  over RUN_S, as trimForty) to the first frame whose distance along x from the start frame is >= 40 yd (linear
  interpolation between frames). A clip 'ends short' if it never reaches 40 yd.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import speed_carry_stage2 as sc
import viability_combine as vc
import viability_sg_check as vs
from prereg_lock import readLock, requireHash

from bowl.paths import rawDataDir
from bowl.results import writeResults

FORTY_TOL_HUNDREDTHS = 2
N_NEXT = 5
N_PRECHECK = 10
DT = 0.1
FORTY_YD = 40.0
RESULT_NAME = "same-forty-pair"


# ---------------------------------------------------------------------------------------------
# Pure functions
# ---------------------------------------------------------------------------------------------
def fortyHundredths(forty: float) -> int:
    """Official forty in whole hundredths of a second."""
    return int(round(float(forty) * 100))


def usableTops(player: dict[str, Any]) -> list[float]:
    """Tops of the usable attempts (ok or peak_at_end)."""
    return [a["top"] for a in player["attempts"] if a["status"] in sc.USABLE]


def meanTop(player: dict[str, Any]) -> float:
    """Mean tracked top speed over usable attempts (the #11 feature)."""
    return float(np.mean(usableTops(player)))


def isEligiblePair(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Same position, same draft class, official forties within 2 hundredths."""
    return (a["position"] == b["position"] and a["draft_year"] == b["draft_year"]
            and abs(fortyHundredths(a["forty"]) - fortyHundredths(b["forty"])) <= FORTY_TOL_HUNDREDTHS)


def isCleanPair(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """All usable attempts of both are status ok, and every attempt of the faster-clip player beats every attempt of the other."""
    for p in (a, b):
        use = [x for x in p["attempts"] if x["status"] in sc.USABLE]
        if not use or any(x["status"] != "ok" for x in use):
            return False
    fast, slow = (a, b) if meanTop(a) >= meanTop(b) else (b, a)
    return min(usableTops(fast)) > max(usableTops(slow))


def pairRecord(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    """Orient a pair as (fast, slow) by mean tracked top speed (ties: lower nfl_id is 'fast') with its gaps."""
    fast, slow = sorted([a, b], key=lambda p: (-meanTop(p), p["nfl_id"]))
    return {"fast": fast, "slow": slow, "gap": meanTop(fast) - meanTop(slow),
            "forty_gap_hundredths": abs(fortyHundredths(a["forty"]) - fortyHundredths(b["forty"])),
            "ids": (min(a["nfl_id"], b["nfl_id"]), max(a["nfl_id"], b["nfl_id"]))}


def eligiblePairs(pool: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """All eligible pairs (not only clean ones), oriented fast/slow."""
    ps = sorted(pool, key=lambda p: p["nfl_id"])
    return [pairRecord(ps[i], ps[j]) for i in range(len(ps)) for j in range(i + 1, len(ps)) if isEligiblePair(ps[i], ps[j])]


def medianGap(pairs: list[dict[str, Any]]) -> float:
    return float(np.median([p["gap"] for p in pairs]))


def rankByMedianDistance(pairs: list[dict[str, Any]], med: float) -> list[dict[str, Any]]:
    """Closest gap to the median first; ties go to the smaller forty gap, then the lowest pair of ids."""
    return sorted(pairs, key=lambda p: (round(abs(p["gap"] - med), 9), p["forty_gap_hundredths"], p["ids"]))


def chooseAttempt(attempts: list[dict[str, Any]]) -> dict[str, Any]:
    """The usable attempt closest to the mean usable top; the earlier one (lower idx) on ties."""
    use = [a for a in attempts if a["status"] in sc.USABLE]
    m = float(np.mean([a["top"] for a in use]))
    return sorted(use, key=lambda a: (round(abs(a["top"] - m), 9), a["idx"]))[0]  # rounded so exact ties (always so for k = 2) go to the earlier


def runStartIndex(s: np.ndarray) -> int | None:
    """Frame of the run start as trimForty/fortyAttempt define it; None if the clip never reaches RUN_S."""
    run = np.where(np.asarray(s, dtype=float) >= vc.RUN_S)[0]
    if len(run) == 0:
        return None
    pre = np.where(np.asarray(s, dtype=float)[: run[0]] <= vc.START_S)[0]
    return int(pre[-1]) if len(pre) else 0


def timeToForty(x: np.ndarray, i0: int, dt: float = DT, yd: float = FORTY_YD) -> tuple[float | None, bool]:
    """(seconds from frame i0 to `yd` yards of distance along x, clip_ends_short). Interpolated; None when not reached."""
    d = np.abs(np.asarray(x, dtype=float)[i0:] - float(x[i0]))
    hit = np.where(d >= yd)[0]
    if len(hit) == 0:
        return None, True
    j = int(hit[0])
    if j == 0:
        return 0.0, False
    lo, hi = d[j - 1], d[j]
    frac = (yd - lo) / (hi - lo) if hi != lo else 1.0
    return float(((j - 1) + frac) * dt), False


def sha256Block(block: Any) -> str:
    """SHA-256 of the canonical JSON (sorted keys, compact separators) of a block."""
    return hashlib.sha256(json.dumps(block, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


# ---------------------------------------------------------------------------------------------
# Combine-side data
# ---------------------------------------------------------------------------------------------
def buildPool() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """The 79 #11 players with forty and feature, with every forty attempt's status and top. Combine side only."""
    ft = sc.featureTable()
    prim = sc.population(ft, sc.routeCounts(sc.verticalRoutes(withValues=False)))  # route COUNTS only (>= 10 filter)
    requireHash(readLock(), "carry_idset_sha256", sc.idsetSha(prim["nfl_id"].to_list()))
    ids = prim["nfl_id"].to_list()
    _, _, _, af = vs.loadCombine()
    af = af.filter(pl.col("nfl_id").is_in(ids))
    af = af.sort(["nfl_id", "t0", "attempt", "event_id"]).with_columns(pl.int_range(pl.len()).over("nfl_id").alias("idx"))
    names = pl.read_csv(rawDataDir() / "players.csv", null_values=["NA"]).select(
        "nfl_id", pl.col("display_name").alias("name"), "draft_overall_pick")
    meta = prim.select("nfl_id", "combine_position", "draft_year", "forty").join(names, on="nfl_id", how="left")
    pool: list[dict[str, Any]] = []
    for r in meta.sort("nfl_id").iter_rows(named=True):
        if r["forty"] is None:
            continue
        att = af.filter(pl.col("nfl_id") == r["nfl_id"])
        attempts = [{"idx": int(a["idx"]), "event_id": a["event_id"], "attempt": int(a["attempt"]), "status": a["status"],
                     "top": None if a["top"] != a["top"] else float(a["top"])} for a in att.iter_rows(named=True)]
        if not any(a["status"] in sc.USABLE for a in attempts):
            continue
        pool.append({"nfl_id": int(r["nfl_id"]), "name": r["name"], "position": r["combine_position"],
                     "draft_year": int(r["draft_year"]), "forty": float(r["forty"]),
                     "draft_overall_pick": None if r["draft_overall_pick"] is None else int(r["draft_overall_pick"]),
                     "attempts": attempts})
    return pool, {"primary_n": prim.height, "pool_n": len(pool), "id_set_hash_checked": True}


def chosenClip(player: dict[str, Any]) -> dict[str, Any]:
    """Chosen attempt (rule), its tracked time to 40 yd and whether the clip ends short."""
    ch = chooseAttempt(player["attempts"])
    g = (pl.read_csv(rawDataDir() / "combine_tracking.csv", null_values=["NA"],
                     columns=["nfl_id", "entity_type", "event_id", "attempt", "time", "s", "x"])
         .filter((pl.col("nfl_id") == player["nfl_id"]) & (pl.col("entity_type") == "PLAYER")
                 & (pl.col("event_id") == ch["event_id"]) & (pl.col("attempt") == ch["attempt"])).sort("time"))
    s, x = g["s"].to_numpy(), g["x"].to_numpy()
    i0 = runStartIndex(s)
    t40, short = (None, True) if i0 is None else timeToForty(x, i0)
    return {"attempt_index": ch["idx"], "event_id": ch["event_id"], "attempt": ch["attempt"], "status": ch["status"],
            "top_speed_ydps": ch["top"], "tracked_time_to_40yd_s": t40, "clip_ends_short": bool(short), "frames": len(s)}


def playerBlock(p: dict[str, Any], withClip: bool) -> dict[str, Any]:
    out = {"nfl_id": p["nfl_id"], "name": p["name"], "position": p["position"], "class": p["draft_year"],
           "draft_overall_pick": p["draft_overall_pick"], "official_forty_s": p["forty"],
           "mean_tracked_top_speed_ydps": meanTop(p),
           "attempt_statuses": [a["status"] for a in p["attempts"]],
           "attempt_top_speeds_ydps": [a["top"] for a in p["attempts"]],
           "usable_top_range_ydps": [min(usableTops(p)), max(usableTops(p))]}
    if withClip:
        out["chosen_attempt"] = chosenClip(p)
    return out


def pairBlock(r: dict[str, Any], withClip: bool) -> dict[str, Any]:
    return {"faster_clip": playerBlock(r["fast"], withClip), "slower_clip": playerBlock(r["slow"], withClip),
            "top_speed_gap_ydps": r["gap"], "forty_gap_hundredths": r["forty_gap_hundredths"]}


def r4(o: Any) -> Any:
    """Round floats to 4 decimals recursively so the hashed block is stable."""
    if isinstance(o, float):
        return round(o, 4)
    if isinstance(o, dict):
        return {k: r4(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [r4(v) for v in o]
    return o


def pickStage() -> None:
    pool, poolInfo = buildPool()
    elig = eligiblePairs(pool)
    clean = [p for p in elig if isCleanPair(p["fast"], p["slow"])]
    payload: dict[str, Any] = {
        "stage": "pick",
        "question": "Same forty, different clip: pair picked from Combine data only. No game value read, joined or stored.",
        "rule": "docs/task-history/2026-11-20-phase-e-build.md, 'Picking the pair (Combine data only)'",
        "method": __doc__,
        "pool": poolInfo,
        "counts": {"eligible_pairs": len(elig), "clean_pairs": len(clean),
                   "median_gap_clean_pairs_ydps": medianGap(clean) if clean else None},
    }
    # pre-join check: top 10 eligible pairs by raw gap (statuses + attempt ranges)
    top = sorted(elig, key=lambda p: (-p["gap"], p["forty_gap_hundredths"], p["ids"]))[:N_PRECHECK]
    payload["pre_join_check_top10_by_raw_gap"] = [
        {**pairBlock(p, False), "clean": isCleanPair(p["fast"], p["slow"])} for p in top]
    if not clean:
        payload["pick"] = None
        payload["no_pair_note"] = "No eligible clean pair: none is shown and section 2 keeps its current text."
        print("no clean eligible pair; eligible", len(elig))
    else:
        med = medianGap(clean)
        ranked = rankByMedianDistance(clean, med)
        pick = r4(pairBlock(ranked[0], True))
        nxt = [r4({**pairBlock(p, False), "distance_to_median_gap_ydps": abs(p["gap"] - med)}) for p in ranked[1 : 1 + N_NEXT]]
        payload["pick"] = pick
        payload["pick_sha256"] = sha256Block(pick)
        payload["next_five"] = nxt
        print("pick:", pick["faster_clip"]["name"], "vs", pick["slower_clip"]["name"], "gap", pick["top_speed_gap_ydps"],
              "| median", round(med, 4), "| eligible", len(elig), "clean", len(clean))
    path = writeResults(RESULT_NAME, r4(payload))  # pick block is already rounded, so its hash stays valid
    print("wrote", path.name)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["pick"], required=True)
    a = ap.parse_args()
    if a.stage == "pick":
        pickStage()


if __name__ == "__main__":
    main()
