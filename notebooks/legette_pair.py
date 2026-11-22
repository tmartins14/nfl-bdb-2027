"""Legette's "same forty, different clip" pair (post-lock, exploratory).

Rule: docs/task-history/2026-11-21-r2-visual-swap.md, section "Legette's same-forty partner rule" (Tyler approved, written
before this ran). Figure 1's pair rule (same_forty_pair.py) with Xavier Legette (nfl_id 57153) fixed:
1. Partners: 2024 WRs in the 79 whose official forty is within 0.02 s (2 hundredths) of his 4.39 (sfp.isEligiblePair).
2. Clean pairs only: every usable attempt of both is status ok, and Legette's slowest usable clip top > the partner's fastest.
3. Pick: the clean pair with the largest gap in mean top speed; ties go to the smaller forty gap (hundredths), then the
   lower partner nfl_id.
4. Fallback: no clean pair -> drop the clean condition and re-apply step 3.
5. Clip per player: the usable attempt nearest his mean top speed (sfp.chooseAttempt).

`--stage pick` reads Combine data only. `--stage sunday` (run after the pick file is written) joins game data for the two
players and computes the Sunday comparison exactly as same_forty_pair.showStage does (same helpers, same seed, same draws,
faster-clip player resampled first).
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import same_forty_pair as sfp
import speed_carry_stage2 as sc

from bowl.paths import resultsDir
from bowl.results import writeResults

LEGETTE_ID = 57153
RESULT_NAME = "legette-pair"
LABEL = "post-lock, exploratory; Legette picked after results were seen; partner by Combine-only rule"
RULE_TEXT = ("Partners: 2024 WRs in the 79 with official forty within 0.02 s of Legette's 4.39. Clean pairs only: every usable "
             "attempt of both status ok and Legette's slowest clip top above the partner's fastest. Pick: largest gap in mean top "
             "speed; ties go to the smaller forty gap in hundredths, then the lower partner nfl_id. Fallback: no clean pair, drop "
             "the clean condition and re-apply. Clip per player: usable attempt nearest his mean top speed.")


# ---------------------------------------------------------------------------------------------
# Pure functions
# ---------------------------------------------------------------------------------------------
def legetteOf(pool: list[dict[str, Any]], legetteId: int = LEGETTE_ID) -> dict[str, Any]:
    return next(p for p in pool if p["nfl_id"] == legetteId)


def legettePartners(pool: list[dict[str, Any]], legetteId: int = LEGETTE_ID) -> list[dict[str, Any]]:
    """Pool players eligible as Legette's partner (same position and class, forty within 2 hundredths), by nfl_id."""
    lg = legetteOf(pool, legetteId)
    return sorted((p for p in pool if p["nfl_id"] != legetteId and sfp.isEligiblePair(lg, p)), key=lambda p: p["nfl_id"])


def isLegetteClean(lg: dict[str, Any], partner: dict[str, Any]) -> bool:
    """Every usable attempt of both is ok, and Legette's slowest usable top is above the partner's fastest."""
    return bool(sfp.isCleanPair(lg, partner) and sfp.meanTop(lg) > sfp.meanTop(partner))


def candidateRows(pool: list[dict[str, Any]], legetteId: int = LEGETTE_ID) -> list[dict[str, Any]]:
    """One row per partner: gap (absolute, mean top), forty gap in hundredths, clean flag."""
    lg = legetteOf(pool, legetteId)
    rows = []
    for p in legettePartners(pool, legetteId):
        rows.append({"partner": p, "gap": abs(sfp.meanTop(lg) - sfp.meanTop(p)),
                     "legette_minus_partner": sfp.meanTop(lg) - sfp.meanTop(p),
                     "forty_gap_hundredths": abs(sfp.fortyHundredths(lg["forty"]) - sfp.fortyHundredths(p["forty"])),
                     "clean": isLegetteClean(lg, p)})
    return rows


def pickOrder(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Largest gap first; ties (to 9 dp) go to the smaller forty gap, then the lower partner nfl_id."""
    return sorted(rows, key=lambda r: (-round(r["gap"], 9), r["forty_gap_hundredths"], r["partner"]["nfl_id"]))


def pickPartner(pool: list[dict[str, Any]], legetteId: int = LEGETTE_ID) -> tuple[dict[str, Any] | None, bool]:
    """(chosen row, fallback_used). Clean pairs first; if none, the same ordering over all partners."""
    rows = candidateRows(pool, legetteId)
    clean = [r for r in rows if r["clean"]]
    if clean:
        return pickOrder(clean)[0], False
    return (pickOrder(rows)[0] if rows else None), True


# ---------------------------------------------------------------------------------------------
# Stage 1: pick (Combine data only)
# ---------------------------------------------------------------------------------------------
def pickStage() -> None:
    pool, poolInfo = sfp.buildPool()
    rows = candidateRows(pool)
    row, fallback = pickPartner(pool)
    if row is None:
        raise SystemExit("no partner within 0.02 s of Legette's forty")
    lg = legetteOf(pool)
    rec = sfp.pairRecord(lg, row["partner"])
    block = sfp.r4(sfp.pairBlock(rec, True))
    block["legette_role"] = "faster_clip" if rec["fast"]["nfl_id"] == LEGETTE_ID else "slower_clip"
    block["fallback_used"] = fallback
    payload: dict[str, Any] = {
        "stage": "pick", "label": LABEL, "rule": RULE_TEXT, "method": __doc__,
        "rule_source": "docs/task-history/2026-11-21-r2-visual-swap.md, 'Legette's same-forty partner rule'",
        "pool": poolInfo, "legette_nfl_id": LEGETTE_ID,
        "candidates": sfp.r4([{"nfl_id": r["partner"]["nfl_id"], "name": r["partner"]["name"],
                               "official_forty_s": r["partner"]["forty"], "mean_tracked_top_speed_ydps": sfp.meanTop(r["partner"]),
                               "usable_top_range_ydps": [min(sfp.usableTops(r["partner"])), max(sfp.usableTops(r["partner"]))],
                               "attempt_statuses": [a["status"] for a in r["partner"]["attempts"]],
                               "gap_vs_legette_ydps": r["gap"], "legette_minus_partner_ydps": r["legette_minus_partner"],
                               "forty_gap_hundredths": r["forty_gap_hundredths"], "clean": r["clean"]}
                              for r in pickOrder(rows)]),
        "legette": sfp.r4(sfp.playerBlock(lg, False)),
        "n_candidates": len(rows), "n_clean": sum(r["clean"] for r in rows),
        "pick": block, "pick_sha256": sfp.sha256Block(block),
        "chosen_clips_tracked_time_to_40yd": {k: {"name": block[k]["name"], "official_forty_s": block[k]["official_forty_s"],
                                                   "tracked_time_to_40yd_s": block[k]["chosen_attempt"]["tracked_time_to_40yd_s"],
                                                   "clip_ends_short": block[k]["chosen_attempt"]["clip_ends_short"]}
                                              for k in ("faster_clip", "slower_clip")},
    }
    path = writeResults(RESULT_NAME, payload)
    print("pick:", block["faster_clip"]["name"], "(faster clip) vs", block["slower_clip"]["name"], "gap",
          block["top_speed_gap_ydps"], "| candidates", len(rows), "clean", payload["n_clean"], "fallback", fallback)
    print("wrote", path.name)


# ---------------------------------------------------------------------------------------------
# Stage 2: Sunday (after the pick is written); the same code path as sfp.showStage
# ---------------------------------------------------------------------------------------------
def sundayStage() -> None:
    path = resultsDir() / f"{RESULT_NAME}.json"
    onDisk = json.loads(path.read_text())
    if sfp.sha256Block(onDisk["pick"]) != onDisk["pick_sha256"]:
        raise SystemExit("refusing sunday: the pick block does not hash to its pick_sha256")
    pick = onDisk["pick"]
    fast, slow = pick["faster_clip"], pick["slower_clip"]
    ids = [fast["nfl_id"], slow["nfl_id"]]
    z = sc.zRoutes().filter(pl.col("nfl_id").is_in(ids))
    outcomes = sc.routeOutcomes().filter(pl.col("nfl_id").is_in(ids))
    stored = {r["nfl_id"]: r for r in json.loads((resultsDir() / "speed-carry.json").read_text())["results"]["speed_carry_metric"]["players"]}
    rng = np.random.default_rng(sc.SEED)  # faster-clip player first, then slower, as showStage
    players: dict[str, Any] = {}
    draws: dict[int, np.ndarray] = {}
    for tag, p in (("faster_clip", fast), ("slower_clip", slow)):
        zi = z.filter(pl.col("nfl_id") == p["nfl_id"])
        o = outcomes.filter(pl.col("nfl_id") == p["nfl_id"])
        ybar, n = float(o["ybar"][0]), int(o["n"][0])
        assert abs(ybar - stored[p["nfl_id"]]["ybar"]) < 1e-5, f"ybar for {p['name']} differs from speed-carry.json"
        assert zi.height == n and abs(float(zi["z"].mean()) - ybar) < 1e-9
        d = sfp.bootstrapGames(zi["z"].to_numpy(), zi["game_id"].to_numpy(), sc.NBOOT, rng)
        draws[p["nfl_id"]] = d
        players[tag] = {"nfl_id": p["nfl_id"], "name": p["name"], "draft_overall_pick": p["draft_overall_pick"],
                        "vertical_routes": n, "games": int(zi["game_id"].n_unique()),
                        "vertical_peak_outcome_ybar_z": ybar, "ybar_ci95_game_bootstrap": sfp.percentileInterval(d),
                        "matches_speed_carry_json": True}
    diff = draws[fast["nfl_id"]] - draws[slow["nfl_id"]]
    point = players["faster_clip"]["vertical_peak_outcome_ybar_z"] - players["slower_clip"]["vertical_peak_outcome_ybar_z"]
    lo, hi = sfp.percentileInterval(diff)
    sign = 1.0 if pick["legette_role"] == "faster_clip" else -1.0  # Legette minus partner
    lgPoint, lgInt = sign * point, sorted([sign * lo, sign * hi])
    show = {"game_data_joined_for": ids,
            "bootstrap": {"draws": sc.NBOOT, "seed": sc.SEED, "unit": "games, resampled with replacement per player; one generator, faster-clip player first",
                          "ybar_units": "z within season x position (#11 per-player outcome)"},
            "players": players,
            "difference_faster_minus_slower": {"point_z": point, "ci95_game_bootstrap": [lo, hi],
                                               "wording_branch": sfp.wordingBranch(point, lo, hi)},
            "difference_legette_minus_partner": {"point_z": lgPoint, "ci95_game_bootstrap": lgInt},
            "legette_role": pick["legette_role"], "label": LABEL}
    out = dict(onDisk)
    out["stage"] = "pick_and_sunday"
    out["sunday"] = sfp.r4(show)
    writeResults(RESULT_NAME, out)
    print("Legette minus partner:", round(lgPoint, 4), [round(lgInt[0], 4), round(lgInt[1], 4)],
          "| faster-minus-slower", round(point, 4), [round(lo, 4), round(hi, 4)])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["pick", "sunday"], required=True)
    a = ap.parse_args()
    pickStage() if a.stage == "pick" else sundayStage()


if __name__ == "__main__":
    main()
