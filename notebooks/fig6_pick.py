"""Figure 6 rep pick: which Xavier Legette rep the review-log GIF highlights. POST-LOCK, EXPLORATORY.

Outcome-based pick made after his results were seen; it illustrates the review log and is not evidence for anything.
Rule (committed at 1a75496 in docs/task-history/2026-11-21-r2-visual-swap.md before this ran, approved by Tyler 2026-11-21).
Run: PYTHONPATH=<worktree>/src:<worktree>/notebooks BDB_DATA_DIR=<raw dir> python notebooks/fig6_pick.py   ->   results/fig6-pick.json
"""

import argparse
from typing import Any

import film_meter as fm
import film_queue as fq

LABEL = "post-lock, exploratory; outcome-based pick made after results were seen"
OUT_NAME = "fig6-pick"
PLAYER_ID = 57153
PLAYER_NAME = "Xavier Legette"
SEASON = 2024
RULE = ("Reps: Xavier Legette's 2024 scored vertical reps (non-excused, of the 1,349) with target = 1 and tracking through arrival. "
        "Phase: the part of the route with the highest share of his scored 2024 parts binned behind (peer-relative bins, as film-meter.json and figF7); "
        "phase ties go to release, stem, finish. Keep reps behind in that phase. Pick: most parts behind; then the more negative peer score in that phase; "
        "then earliest game_id, then play_id. Fallback: if none qualify, drop target = 1 and re-apply.")
CAPTION_CLAUSE = "Legette and this rep were chosen after his results were seen."


def worstPhase(bins: list[dict[str, str | None]]) -> str:
    """Phase with the highest behind share among scored parts; ties by route order (max keeps the first)."""
    def share(ph: str) -> float:
        scored = [b[ph] for b in bins if b.get(ph)]
        return sum(s == fm.BEHIND for s in scored) / len(scored) if scored else 0.0
    return max(fm.PHASES, key=share)


def pickKey(c: dict[str, Any], phase: str) -> tuple:
    nBehind = sum(b == fm.BEHIND for b in c["bins"].values())
    return (-nBehind, float(c["peer"][phase]), int(c["game_id"]), int(c["play_id"]))


def choose(cands: list[dict[str, Any]], phase: str, needTarget: bool) -> list[dict[str, Any]]:
    keep = [c for c in cands if c["bins"].get(phase) == fm.BEHIND and c["arrived"] and (c["target"] or not needTarget)]
    return sorted(keep, key=lambda c: pickKey(c, phase))


def run() -> None:
    from bowl.results import writeResults

    reps, *_ = fm.buildReps()
    assert sum(fq.excuseReason(r) is None for r in reps) == 1349, "non-excused rep count is not 1,349"
    nonIx = [i for i, r in enumerate(reps) if fq.excuseReason(r) is None]
    gaps = {i: fm.phaseGaps(reps[i]) for i in nonIx}
    ref = fm.referenceMedians([(reps[i].position, ph, g) for i in nonIx for ph, g in gaps[i].items() if g is not None])
    cands = []
    for i in nonIx:
        r = reps[i]
        if r.nfl_id != PLAYER_ID or r.season != SEASON:
            continue
        peer = fm.peerScores(r.position, gaps[i], ref)
        cands.append({"game_id": r.play[0], "play_id": r.play[1], "week": r.week, "route": r.route, "target": bool(r.target),
                      "pass_result": r.pass_result, "arrived": r.t_arrived is not None, "peer": peer,
                      "bins": {ph: fm.binGap(s) for ph, s in peer.items()}, "gap": gaps[i]})
    assert cands, "no 2024 scored reps for the player"
    phase = worstPhase([c["bins"] for c in cands])
    ranked = choose(cands, phase, needTarget=True)
    fallback = not ranked
    if fallback:
        ranked = choose(cands, phase, needTarget=False)
    assert ranked, "no qualifying rep even after the fallback"
    pick = ranked[0]
    payload = {"label": LABEL, "rule_text": RULE, "rule_commit": "1a75496", "caption_clause": CAPTION_CLAUSE, "nfl_id": PLAYER_ID, "display_name": PLAYER_NAME, "season": SEASON,
               "n_scored_reps_2024": len(cands), "worst_phase": phase, "n_qualifying": len(ranked), "fallback_triggered": fallback,
               "pick": pick, "runner_up": ranked[1] if len(ranked) > 1 else None}
    print("wrote", writeResults(OUT_NAME, fq._round(payload)).name)
    print("scored", len(cands), "| worst phase", phase, "| qualifying", len(ranked), "| fallback", fallback)
    print("pick", pick["game_id"], pick["play_id"], "wk", pick["week"], pick["route"], pick["pass_result"], pick["bins"])


def main() -> None:
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    run()


if __name__ == "__main__":
    main()
