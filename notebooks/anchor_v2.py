"""Anchor v2: Figure 1's new rep, picked by the fixed rule in docs/task-history/2026-11-21-rev-f-anchor.md. POST-LOCK, EXPLORATORY.

Outcome-based pick made after every result had been seen: it illustrates the metric and is not evidence for it.
Rule (committed at 397b6b9 before this ran): pool = leaderboard.json table.top whose game-bootstrap Speed Carry interval excludes 0; reps = vertical routes
(GO/POST/CORNER/WHEEL) with target = 1, pass_result C, t_forward >= own runway (meanGhost time to 95% of peak + STANCE_ALLOW_S), non-excused (the 1,349),
tracking through arrival; pick = highest rec_yards; tie-breaks: larger runway margin, higher Speed Carry, earliest season then week, lowest game_id then play_id.
Run: PYTHONPATH=<worktree>/src:<worktree>/notebooks BDB_DATA_DIR=<raw dir> python notebooks/anchor_v2.py   ->   results/anchor-v2.json
The old anchor (results/anchor.json) is untouched.
"""

import argparse
import json
from typing import Any

import anchor
import film_meter as fm
import film_queue as fq
import numpy as np

LABEL = "post-lock, exploratory; outcome-based pick made after results were seen"
OUT_NAME = "anchor-v2"
VERTICAL = ("GO", "POST", "CORNER", "WHEEL")
POOL_TOP_N = 5
FALLBACK_TOP_N = 10
MIN_QUALIFYING = 6  # the pick plus the next five
RULE = ("Pool: Table 1's printed top end (first 5 rows of leaderboard.json table.top), keeping players whose game-bootstrap Speed Carry interval excludes 0. "
        "Reps: vertical routes (GO, POST, CORNER, WHEEL; not nullified) with target = 1 and pass_result = C, t_forward >= his own runway time (his mean Combine forty "
        "film_queue.meanGhost reaches 95% of its peak, + 0.3 s), one of the 1,349 non-excused scored reps, tracking through arrival. Pick: highest rec_yards. "
        "Tie-breaks in order: larger runway margin (t_forward minus runway time), higher player Speed Carry, earliest season then week, lowest game_id then play_id. "
        "Next five: the next five reps in that order across the pool. Fallback: if fewer than six reps qualify, extend the pool to the top 10 in Table 1 rank order, "
        "keeping the interval-excludes-0 filter. Phase pattern is reported, never used to pick.")


def sortKey(recYards: float, margin: float, speedCarry: float, season: int, week: int, gameId: int, playId: int) -> tuple:
    """Ascending sort key for the rule's order: more rec_yards, larger runway margin (rounded to 6 dp so float noise cannot break a tie), higher Speed Carry,
    earlier season, earlier week, lower game_id, lower play_id."""
    return (-float(recYards), -round(float(margin), 6), -float(speedCarry), int(season), int(week), int(gameId), int(playId))


def intervalExcludesZero(ci: list[float]) -> bool:
    return bool(ci[0] > 0 or ci[1] < 0)


def poolFromTable(top: list[dict[str, Any]], n: int) -> list[dict[str, Any]]:
    """First n rows of the table (rank order), keeping those whose game-bootstrap interval excludes 0."""
    return [r for r in top[:n] if intervalExcludesZero(r["speed_carry_ci95_game_bootstrap"])]


def runwayS(ghost: np.ndarray) -> float:
    return fq.ghostTimeToTop(ghost) + fq.STANCE_ALLOW_S


def qualifies(rep: fq.Rep, recYards: float | None) -> bool:
    return bool(rep.route in VERTICAL and rep.target and rep.pass_result == "C" and rep.t_forward is not None and rep.t_arrived is not None
                and rep.t_forward >= runwayS(rep.ghost_speed) and fq.excuseReason(rep) is None and recYards is not None)


def run() -> None:
    import polars as pl

    from bowl.paths import rawDataDir, resultsDir
    from bowl.results import writeResults

    top = json.loads((resultsDir() / "leaderboard.json").read_text())["table"]["top"]
    reps, _prim, _ft, _sc, attempts = fm.buildReps()
    assert len(reps) and sum(fq.excuseReason(r) is None for r in reps) == 1349, "non-excused rep count is not 1,349"
    pp = pl.read_csv(rawDataDir() / "player_play.csv", null_values=["NA"], columns=["game_id", "play_id", "nfl_id", "rec_yards"])
    recY = {(int(a), int(b), int(c)): d for a, b, c, d in pp.iter_rows()}
    # reference medians exactly as film_meter.run: from all non-excused reps, then peer-relative bins
    nonIx = [i for i, r in enumerate(reps) if fq.excuseReason(r) is None]
    gaps = {i: fm.phaseGaps(reps[i]) for i in nonIx}
    ref = fm.referenceMedians([(reps[i].position, ph, g) for i in nonIx for ph, g in gaps[i].items() if g is not None])
    byId = {r["nfl_id"]: r for r in top}

    def candidates(pool: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, int]]:
        ids = {r["nfl_id"] for r in pool}
        out: list[dict[str, Any]] = []
        counts = dict.fromkeys((r["name"] for r in pool), 0)
        for i in nonIx:
            r = reps[i]
            if r.nfl_id not in ids:
                continue
            y = recY.get((r.play[0], r.play[1], r.nfl_id))
            if not qualifies(r, y):
                continue
            row = byId[r.nfl_id]
            counts[row["name"]] += 1
            margin = r.t_forward - runwayS(r.ghost_speed)  # type: ignore[operator]
            peer = fm.peerScores(r.position, gaps[i], ref)
            out.append({"game_id": r.play[0], "play_id": r.play[1], "nfl_id": r.nfl_id, "name": row["name"], "position": r.position, "route": r.route,
                        "season": r.season, "week": r.week, "rec_yards": float(y), "t_forward": r.t_forward, "runway_s": runwayS(r.ghost_speed),
                        "runway_margin_s": margin, "pass_length": r.pass_length,
                        "speed_carry": row["speed_carry"], "speed_carry_ci95_game_bootstrap": row["speed_carry_ci95_game_bootstrap"],
                        "phase_pattern": {ph: fm.binGap(s) for ph, s in peer.items()}, "phase_gap_yps": gaps[i], "phase_peer_score_yps": peer,
                        "_key": sortKey(float(y), margin, row["speed_carry"], r.season, r.week, r.play[0], r.play[1])})
        out.sort(key=lambda d: d["_key"])
        return out, counts

    pool = poolFromTable(top, POOL_TOP_N)
    cand, counts = candidates(pool)
    fallback = len(cand) < MIN_QUALIFYING
    if fallback:
        pool = poolFromTable(top, FALLBACK_TOP_N)
        cand, counts = candidates(pool)
    assert cand, "no qualifying rep"
    ties = [c for c in cand[1:] if c["_key"][:2] == cand[0]["_key"][:2]]  # same yards and margin as the pick
    for c in cand:
        c.pop("_key")
    pick, nxt = cand[0], cand[1:6]

    pid = pick["nfl_id"]
    tops = [fq.attemptTop(a) for a in attempts[pid]]
    idx = anchor.closestToMean(tops)
    ply = pl.read_csv(rawDataDir() / "players.csv", null_values=["NA"]).filter(pl.col("nfl_id") == pid).to_dicts()[0]
    prologue = {"nfl_id": pid, "n_usable_attempts": len(tops), "usable_top_speeds_yps": tops, "mean_top_speed_yps": float(np.mean(tops)), "chosen_index": idx,
                "chosen_top_speed_yps": tops[idx], "tie_two_attempts": bool(len(tops) > 1 and len({round(abs(t - float(np.mean(tops))), 9) for t in tops}) < len(tops)),
                "how_to_load": "fq.usableForty({nfl_id})[nfl_id][chosen_index] (film_queue.usableForty; same order as results/anchor.json)", "rule": anchor.RULE.split("Prologue attempt = ")[1].split(" Never")[0]}
    payload = {"label": LABEL, "question": "Figure 1 anchor v2: new rep picked by the written rule", "rule_text": RULE,
               "pool_after_interval_filter": [{"rank": r["rank"], "name": r["name"], "nfl_id": r["nfl_id"], "speed_carry": r["speed_carry"],
                                               "speed_carry_ci95_game_bootstrap": r["speed_carry_ci95_game_bootstrap"]} for r in pool],
               "pool_dropped_by_interval": [r["name"] for r in top[:FALLBACK_TOP_N if fallback else POOL_TOP_N] if r not in pool],
               "n_qualifying_reps_by_pool_player": counts, "n_qualifying_reps_total": len(cand), "fallback_triggered": fallback,
               "pick": {**pick, "display_name": ply["display_name"], "draft_overall_pick": ply["draft_overall_pick"]},
               "n_other_reps_tied_with_pick_on_yards_and_margin": len(ties), "next_five": nxt,
               "prologue_attempt": prologue, "disclosure_clause": "Picked by a fixed rule written after Table 1 and every receiving result had been seen; it illustrates the metric and is not evidence for it.",
               "implementation_choices": [
                   "rec_yards from player_play.csv; reps come from film_meter.buildReps (non-nullified, vertical, id-set hash checked); non-excused = film_queue.excuseReason is None, asserted to be 1,349.",
                   "Runway time = film_queue.ghostTimeToTop(meanGhost) + STANCE_ALLOW_S; qualifies when t_forward >= runway (excuse rule 2 uses strict <).",
                   "'Tracking runs through arrival' = t_arrived is not None (the trace ends at pass_arrived).",
                   "Phase pattern: film_meter.phaseGaps binned with film_meter.binGap on peer scores (gap minus position x phase median over all non-excused reps), as the cards do.",
                   "Runway margin rounded to 6 dp in the sort key so float noise cannot break a tie; Speed Carry and its interval are leaderboard.json's."]}
    print("wrote", writeResults(OUT_NAME, fq._round(payload)).name)
    print("fallback", fallback, "| qualifying", len(cand), counts)
    for k, c in enumerate([pick, *nxt]):
        print(k, c["name"], c["game_id"], c["play_id"], c["route"], c["rec_yards"], "margin", round(c["runway_margin_s"], 2), c["phase_pattern"])
    print("prologue idx", idx, "of", len(tops), "| ties w/ pick on yards+margin", len(ties))


def main() -> None:
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    run()


if __name__ == "__main__":
    main()
