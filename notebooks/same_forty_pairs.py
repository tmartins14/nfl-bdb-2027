"""Same-forty pairs test (post-lock, exploratory).

Rule: docs/task-history/2026-11-22-r2-same-forty-pairs.md, "Rule 1: same-forty pairs test". Implemented as written.

Stage `pairs` (Combine data only): every two players of the #11 pool (79) with the same combine_position and
draft_year and official forties within 0.02 s (same_forty_pair.isEligiblePair). The faster clip is the player
with the higher mean tracked top speed (same_forty_pair.meanTop). Exact ties in mean top are dropped and counted.
Writes the pair list and a sha256 of the pair block. (same_forty_pair.buildPool reads vertical-route COUNTS for
the >= 10 routes filter, nothing else from the game side.)

Stage `sunday`: reads the player-level outcome ybar from results/speed-carry.json (speed_carry_metric players),
checks the pair block hash, and adds wins, the share of pairs won by the faster clip, and the mean within-pair
ybar difference (faster minus slower).

Bootstrap: players who appear in at least one pair are resampled with replacement (n draws, seed
speed_carry_stage2.SEED, NBOOT draws). A pair is kept only when both players are drawn, and is weighted by the
product of the two players' multiplicities (a player drawn twice counts twice). Share = weighted wins / weighted
pairs; mean diff = weighted mean of the within-pair differences. Percentile 95% interval.
Ties in ybar within a pair (none expected) would count as no win and are reported.
By-position (WR, TE) rows are descriptive only. Label: post-lock, exploratory.
"""

import argparse
import itertools
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import same_forty_pair as sf
import speed_carry_stage2 as sc

from bowl.paths import resultsDir
from bowl.results import writeResults

RESULT_NAME = "same-forty-pairs"
LABEL = "post-lock, exploratory"
TIE_DECIMALS = 9


# ---------------------------------------------------------------------------------------------
# Pure functions
# ---------------------------------------------------------------------------------------------
def buildPairs(pool: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Eligible pairs oriented (faster clip, slower clip) by mean top; returns (pairs, n exact ties dropped)."""
    ps = sorted(pool, key=lambda p: p["nfl_id"])
    pairs: list[dict[str, Any]] = []
    ties = 0
    for a, b in itertools.combinations(ps, 2):
        if not sf.isEligiblePair(a, b):
            continue
        ma, mb = round(sf.meanTop(a), TIE_DECIMALS), round(sf.meanTop(b), TIE_DECIMALS)
        if ma == mb:
            ties += 1
            continue
        fast, slow = (a, b) if ma > mb else (b, a)
        pairs.append({
            "position": a["position"], "draft_year": a["draft_year"],
            "faster_clip_id": fast["nfl_id"], "faster_clip_name": fast["name"],
            "slower_clip_id": slow["nfl_id"], "slower_clip_name": slow["name"],
            "faster_clip_forty_s": fast["forty"], "slower_clip_forty_s": slow["forty"],
            "faster_clip_mean_top_ydps": sf.meanTop(fast), "slower_clip_mean_top_ydps": sf.meanTop(slow),
        })
    return pairs, ties


def scorePairs(pairs: list[dict[str, Any]], ybar: dict[int, float]) -> list[dict[str, Any]]:
    """Add each side's ybar, the within-pair difference (faster minus slower) and whether the faster clip won."""
    out = []
    for p in pairs:
        yf, ys = ybar[p["faster_clip_id"]], ybar[p["slower_clip_id"]]
        out.append({**p, "faster_clip_ybar": yf, "slower_clip_ybar": ys, "diff_faster_minus_slower": yf - ys, "faster_clip_wins": yf > ys})
    return out


def shareAndDiff(fast: np.ndarray, slow: np.ndarray, y: np.ndarray, w: np.ndarray) -> tuple[float, float]:
    """Weighted share of pairs won by the faster clip, and weighted mean ybar difference. Index arrays into y; w per pair."""
    d = y[fast] - y[slow]
    tot = float(w.sum())
    return float((w * (d > 0)).sum() / tot), float((w * d).sum() / tot)


def pairWeights(draw: np.ndarray, fast: np.ndarray, slow: np.ndarray, nPlayers: int) -> np.ndarray:
    """Pair weight under a player resample: product of multiplicities, so zero unless both players were drawn."""
    mult = np.bincount(draw, minlength=nPlayers).astype(float)
    return mult[fast] * mult[slow]


def bootstrapPairs(fast: np.ndarray, slow: np.ndarray, y: np.ndarray, nboot: int, seed: int) -> dict[str, Any]:
    """Player bootstrap of the share and the mean difference. fast/slow/y index the same player axis (length = len(y))."""
    rng = np.random.default_rng(seed)
    n = len(y)
    shares, diffs, kept = [], [], []
    for _ in range(nboot):
        w = pairWeights(rng.integers(0, n, n), fast, slow, n)
        if w.sum() == 0:
            continue
        s, d = shareAndDiff(fast, slow, y, w)
        shares.append(s)
        diffs.append(d)
        kept.append(float((w > 0).sum()))
    sh, df = np.asarray(shares), np.asarray(diffs)
    pct = lambda x: [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]  # noqa: E731
    return {"share_ci95": pct(sh), "mean_diff_ci95": pct(df), "draws_used": len(sh),
            "mean_pairs_kept_per_draw": float(np.mean(kept))}


def arrays(scored: list[dict[str, Any]]) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[int]]:
    """(fast idx, slow idx, y per player, player ids) with players indexed in sorted-id order."""
    ids = sorted({p["faster_clip_id"] for p in scored} | {p["slower_clip_id"] for p in scored})
    ix = {i: k for k, i in enumerate(ids)}
    yv: dict[int, float] = {}
    for p in scored:
        yv[p["faster_clip_id"]], yv[p["slower_clip_id"]] = p["faster_clip_ybar"], p["slower_clip_ybar"]
    return (np.array([ix[p["faster_clip_id"]] for p in scored]), np.array([ix[p["slower_clip_id"]] for p in scored]),
            np.array([yv[i] for i in ids]), ids)


def summarize(scored: list[dict[str, Any]], nboot: int, seed: int) -> dict[str, Any]:
    fast, slow, y, ids = arrays(scored)
    share, diff = shareAndDiff(fast, slow, y, np.ones(len(fast)))
    ci = bootstrapPairs(fast, slow, y, nboot, seed)
    return {"n_pairs": len(scored), "n_players": len(ids), "wins": int(sum(p["faster_clip_wins"] for p in scored)),
            "ybar_ties": int(sum(p["diff_faster_minus_slower"] == 0 for p in scored)),
            "share_faster_clip_wins": share, "mean_diff_faster_minus_slower_z": diff, **ci}


# ---------------------------------------------------------------------------------------------
# Stages
# ---------------------------------------------------------------------------------------------
def r6(o: Any) -> Any:
    if isinstance(o, float):
        return round(o, 6)
    if isinstance(o, dict):
        return {k: r6(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [r6(v) for v in o]
    return o


def pairsStage() -> None:
    pool, info = sf.buildPool()
    pairs, ties = buildPairs(pool)
    block = r6(pairs)
    elig = sum(sf.isEligiblePair(a, b) for a, b in itertools.combinations(pool, 2))
    payload = {"stage": "pairs", "label": LABEL, "method": __doc__, "pool": info,
               "n_eligible_pairs": elig, "n_ties_dropped": ties, "n_pairs": len(block),
               "pairs": block, "pairs_sha256": sf.sha256Block(block)}
    writeResults(RESULT_NAME, payload)
    print(f"pairs: eligible {elig}, ties dropped {ties}, kept {len(block)}, sha256 {payload['pairs_sha256'][:12]}")


def sundayStage() -> None:
    d = json.loads((resultsDir() / f"{RESULT_NAME}.json").read_text())
    if sf.sha256Block(d["pairs"]) != d["pairs_sha256"]:
        raise SystemExit("refusing sunday: the pair block does not hash to its pairs_sha256")
    players = json.loads((resultsDir() / "speed-carry.json").read_text())["results"]["speed_carry_metric"]["players"]
    ybar = {int(r["nfl_id"]): float(r["ybar"]) for r in players}
    missing = {p[k] for p in d["pairs"] for k in ("faster_clip_id", "slower_clip_id")} - set(ybar)
    if missing:
        raise SystemExit(f"no ybar for {len(missing)} paired players")
    scored = scorePairs(d["pairs"], ybar)
    overall = summarize(scored, sc.NBOOT, sc.SEED)
    byPos = {pos: summarize([p for p in scored if p["position"] == pos], sc.NBOOT, sc.SEED)
             for pos in sorted({p["position"] for p in scored})}
    out = dict(d)
    out["stage"] = "pairs_and_sunday"
    out["sunday"] = r6({"overall": overall, "by_position_descriptive_only": byPos,
                        "bootstrap": {"draws": sc.NBOOT, "seed": sc.SEED, "unit": "players in at least one pair, resampled with replacement",
                                      "pair_rule": "kept when both drawn; weight = product of multiplicities"},
                        "outcome": "ybar from results/speed-carry.json (z within season x position)",
                        "label": LABEL, "pair_rows": scored})
    writeResults(RESULT_NAME, out)
    o = out["sunday"]["overall"]
    print(f"overall: pairs {o['n_pairs']}, players {o['n_players']}, wins {o['wins']}, share {o['share_faster_clip_wins']:.3f} {o['share_ci95']}, "
          f"mean diff {o['mean_diff_faster_minus_slower_z']:.3f} {o['mean_diff_ci95']}")
    for pos, s in out["sunday"]["by_position_descriptive_only"].items():
        print(f"{pos}: pairs {s['n_pairs']}, wins {s['wins']}, share {s['share_faster_clip_wins']:.3f}, diff {s['mean_diff_faster_minus_slower_z']:.3f}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["pairs", "sunday"], required=True)
    a = ap.parse_args()
    pairsStage() if a.stage == "pairs" else sundayStage()


if __name__ == "__main__":
    main()
