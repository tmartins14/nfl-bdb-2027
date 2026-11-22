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
RULE_COMMIT = "1a75496"


def ruleText(name: str, season: int) -> str:
    return (f"Reps: {name}'s {season} scored vertical reps (non-excused, of the 1,349) with target = 1 and tracking through arrival. "
            f"Phase: the part of the route with the highest share of his scored {season} parts binned behind (peer-relative bins, as film-meter.json and figF7); "
            "phase ties go to release, stem, finish. Keep reps behind in that phase. Pick: most parts behind; then the more negative peer score in that phase; "
            "then earliest game_id, then play_id. Fallback: if none qualify, drop target = 1 and re-apply.")


def captionClause(name: str) -> str:
    return f"{name.split()[-1]} and this rep were chosen after his results were seen."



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


def run(playerId: int = PLAYER_ID, name: str = PLAYER_NAME, season: int = SEASON, outName: str = OUT_NAME, ruleCommit: str = RULE_COMMIT) -> None:
    from bowl.results import writeResults

    reps, *_ = fm.buildReps()
    assert sum(fq.excuseReason(r) is None for r in reps) == 1349, "non-excused rep count is not 1,349"
    nonIx = [i for i, r in enumerate(reps) if fq.excuseReason(r) is None]
    gaps = {i: fm.phaseGaps(reps[i]) for i in nonIx}
    ref = fm.referenceMedians([(reps[i].position, ph, g) for i in nonIx for ph, g in gaps[i].items() if g is not None])
    cands = []
    for i in nonIx:
        r = reps[i]
        if r.nfl_id != playerId or r.season != season:
            continue
        peer = fm.peerScores(r.position, gaps[i], ref)
        cands.append({"game_id": r.play[0], "play_id": r.play[1], "week": r.week, "route": r.route, "target": bool(r.target),
                      "pass_result": r.pass_result, "arrived": r.t_arrived is not None, "peer": peer,
                      "bins": {ph: fm.binGap(s) for ph, s in peer.items()}, "gap": gaps[i]})
    assert cands, "no scored reps for the player and season"
    phase = worstPhase([c["bins"] for c in cands])
    ranked = choose(cands, phase, needTarget=True)
    fallback = not ranked
    if fallback:
        ranked = choose(cands, phase, needTarget=False)
    assert ranked, "no qualifying rep even after the fallback"
    pick = ranked[0]
    payload = {"label": LABEL, "rule_text": ruleText(name, season), "rule_commit": ruleCommit, "caption_clause": captionClause(name), "nfl_id": playerId,
               "display_name": name, "season": season,
               f"n_scored_reps_{season}": len(cands), "worst_phase": phase, "n_qualifying": len(ranked), "fallback_triggered": fallback,
               "pick": pick, "runner_up": ranked[1] if len(ranked) > 1 else None}
    print("wrote", writeResults(outName, fq._round(payload)).name)
    print("scored", len(cands), "| worst phase", phase, "| qualifying", len(ranked), "| fallback", fallback)
    print("pick", pick["game_id"], pick["play_id"], "wk", pick["week"], pick["route"], pick["pass_result"], pick["bins"])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--nfl-id", type=int, default=PLAYER_ID)
    ap.add_argument("--name", default=PLAYER_NAME)
    ap.add_argument("--season", type=int, default=SEASON)
    ap.add_argument("--out", default=OUT_NAME, help="results/<out>.json")
    ap.add_argument("--rule-commit", default=RULE_COMMIT)
    a = ap.parse_args()
    run(a.nfl_id, a.name, a.season, a.out, a.rule_commit)


if __name__ == "__main__":
    main()
