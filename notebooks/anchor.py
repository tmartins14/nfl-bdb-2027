"""The anchor: Figure 1's rep and player, and the one real forty attempt shown in the GIF prologue. POST-LOCK, DESCRIPTIVE.

Implements "Rules for the anchor and the leaderboard / Anchor" in docs/task-history/2026-11-20-phase-e-build.md (v2, approved by Tyler 2026-11-20):
  * the anchor is the Figure 1 rep and player (results/writeup-numbers.json hero pick); nothing is re-picked;
  * the prologue attempt is his usable forty attempt whose top speed is closest to his mean top speed; with two attempts both are equally close, so the earlier one;
  * recorded: rule text, ids, attempt index and how to load it, his Speed Carry value, his display name.
The card's pacer is built from the MEAN of his usable attempts (film_queue.meanGhost), not from this one attempt.
Run: PYTHONPATH=<worktree>/src BDB_DATA_DIR=<raw dir> python notebooks/anchor.py   ->   results/anchor.json
"""

import argparse
from typing import Any

import film_meter as fm
import film_queue as fq
import numpy as np

LABEL = "post-lock, exploratory"
OUT_NAME = "anchor"
RULE = ("Anchor = the Figure 1 rep and player (writeup-numbers.json hero.pick: rookie WR with the most non-excused vertical reps; his GO rep with the league's most common "
        "meter pattern closest to that pattern's median peer scores; ties earliest week). Prologue attempt = his usable forty attempt whose top speed is closest to his mean "
        "top speed over usable attempts; ties (two attempts are always equally close) go to the earlier attempt. Never chosen for his outcome: the rule picks on non-excused volume "
        "and the league's most common meter pattern only.")
PROLOGUE_STATES = "It shows one real attempt; the card's pacer is built from the mean of his usable attempts (film_queue.meanGhost)."


def closestToMean(tops: list[float], decimals: int = 9) -> int:
    """Index of the value closest to the mean of `tops`; distances are rounded so exact ties (the two-attempt case) go to the earlier index."""
    m = float(np.mean(tops))
    d = [round(abs(t - m), decimals) for t in tops]
    return int(min(range(len(tops)), key=lambda i: (d[i], i)))


def run() -> None:
    import json

    import polars as pl
    import viability_combine as vc
    import viability_sg_check as vs

    from bowl.paths import rawDataDir, resultsDir
    from bowl.results import writeResults

    hero = json.loads((resultsDir() / "writeup-numbers.json").read_text())["hero"]
    repKey = hero["pick"]["id"]
    gameId, playId, nflId = (int(x) for x in repKey.split("-"))
    assert nflId == hero["rookie_wr_nfl_id"]

    # his usable attempts with their ids, in exactly film_queue.usableForty's order
    raw = rawDataDir()
    merge = json.loads((resultsDir() / "phase-b-counts.json").read_text())["drill_merge_map"]
    trk = (pl.read_csv(raw / "combine_tracking.csv", null_values=["NA"], columns=["nfl_id", "entity_type", "drill_name", "attempt", "event_id", "time", "s"])
           .filter((pl.col("entity_type") == "PLAYER") & (pl.col("nfl_id") == nflId))
           .with_columns(pl.col("drill_name").replace(merge)).filter(pl.col("drill_name") == vc.FORTY).sort(["nfl_id", "event_id", "attempt", "time"]))
    usable: list[dict[str, Any]] = []
    traces: list[np.ndarray] = []
    nAll = 0
    for (_, ev, att), g in trk.group_by(["nfl_id", "event_id", "attempt"], maintain_order=True):
        nAll += 1
        s = g.sort("time")["s"].to_numpy()
        st = vs.fortyAttempt(s)["status"]
        if st in ("ok", "peak_at_end"):
            tr = fq.trimForty(s, vc.RUN_S, vc.START_S)
            traces.append(tr)
            usable.append({"index": len(usable), "event_id": int(ev), "attempt": int(att), "status": st, "top_speed_yps": fq.attemptTop(tr), "n_frames_trimmed": len(tr)})
    ref = fq.usableForty({nflId})[nflId]
    assert len(ref) == len(traces) and all(np.array_equal(a, b) for a, b in zip(ref, traces, strict=True))
    tops = [u["top_speed_yps"] for u in usable]
    idx = closestToMean(tops)
    mean = float(np.mean(tops))

    # Speed Carry, display name, class
    _reps, prim, _ft, sc, _att = fm.buildReps()
    metric = sc.speedCarry(prim.join(sc.routeOutcomes(), on="nfl_id"))
    row = metric.filter(pl.col("nfl_id") == nflId).to_dicts()[0]
    stored = {p["nfl_id"]: p["speed_carry"] for p in json.loads((resultsDir() / "speed-carry.json").read_text())["results"]["speed_carry_metric"]["players"]}
    assert abs(stored[nflId] - row["speed_carry"]) < 1e-5
    ply = pl.read_csv(raw / "players.csv", null_values=["NA"]).filter(pl.col("nfl_id") == nflId).to_dicts()[0]

    payload = {"label": LABEL, "question": "the anchor: Figure 1 player and the GIF-prologue forty attempt", "rule_text": RULE, "prologue_states": PROLOGUE_STATES,
               "figure1_rep": {"rep_key": repKey, "game_id": gameId, "play_id": playId, "nfl_id": nflId, "season": hero["pick"]["season"], "week": hero["pick"]["week"],
                               "pattern": hero["pick"]["pattern"], "source": "results/writeup-numbers.json hero.pick"},
               "player": {"nfl_id": nflId, "display_name": ply["display_name"], "position": row["combine_position"], "draft_year": int(ply["draft_year"]),
                          "draft_overall_pick": ply["draft_overall_pick"], "speed_carry": float(row["speed_carry"]), "speed_carry_game_outcome_mean_z": float(row["ybar"]),
                          "combine_top_speed_z_within_position": float(row["zc"])},
               "forty_attempts": {"n_attempts_in_forty_drill": nAll, "n_usable": len(usable), "mean_top_speed_yps": mean, "usable": usable,
                                  "chosen": {**usable[idx], "distance_to_mean_yps": abs(tops[idx] - mean)},
                                  "tie": bool(len(tops) > 1 and sorted(round(abs(t - mean), 9) for t in tops)[0] == sorted(round(abs(t - mean), 9) for t in tops)[1]),
                                  "how_to_load": ("fq.usableForty({nfl_id})[nfl_id][index]  (film_queue.usableForty; Combine-only; each array is the trimmed 10 Hz speed trace in yd/s, "
                                                  "trimmed at the first frame >= viability_combine.RUN_S). The same attempt in the raw file: combine_tracking.csv rows with entity_type PLAYER, "
                                                  "nfl_id, event_id and attempt as given, drill (after the phase-b-counts drill_merge_map) = viability_combine.FORTY, sorted by time, column s.")},
               "implementation_choices": [
                   "Attempt order is film_queue.usableForty's: sorted by (event_id, attempt); index 0 is the first usable attempt. Asserted equal to usableForty's arrays.",
                   "Top speed per attempt is film_queue.attemptTop (peak of the centred 5-frame moving mean, the Combine feature's definition) on the trimmed attempt; his mean is the mean of those.",
                   "Distances are rounded to 9 decimals before comparing so equal distances (two attempts) fall to the earlier index.",
                   "Speed Carry is speed_carry_stage2.speedCarry on the primary population joined to routeOutcomes (same as results/speed-carry.json; asserted equal)."]}
    print("wrote", writeResults(OUT_NAME, fq._round(payload)).name)
    print("rep", repKey, "| usable attempts", len(usable), "| chosen index", idx, "| tie", payload["forty_attempts"]["tie"], "| speed carry", round(row["speed_carry"], 3))


def main() -> None:
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    run()


if __name__ == "__main__":
    main()
