"""Viability map: cross the Combine and game reliability results into a power table.

Outcome-blind. Reads only results/viability-combine.json and results/viability-game.json,
so no game metric is ever joined to a Combine feature.

For each Combine feature that repeats beyond the stopwatch (residual ICC >= 0.6) and each
game metric that repeats week to week (split-half >= 0.3) in the same group and population:
- n is estimated as 0.8 x the smaller of the two player counts. The players who qualify on
  both sides are a subset; VSRP had 60 and 61 and an overlap of 47 (0.77).
- MDE is the smallest observed partial r detectable with 80% power at two-sided alpha 0.005
  (about a family of 10), with 3 baseline covariates, by the Fisher z approximation.
- The true r needed is the MDE divided by the square root of the product of the two
  reliabilities, because measurement noise shrinks an observed correlation.
"""

import json
import math
from pathlib import Path

from bowl.results import writeResults

ROOT = Path(__file__).resolve().parents[1]
ALPHA_Z = 2.807  # two-sided alpha 0.005
POWER_Z = 0.842  # 80% power
N_COVARIATES = 3
OVERLAP_SHRINK = 0.8
COMBINE_BAR = 0.6
GAME_BAR = 0.3


def mdePartialR(n: int, k: int = N_COVARIATES) -> float | None:
    df = n - k - 3
    if df <= 0:
        return None
    return math.tanh((ALPHA_Z + POWER_Z) / math.sqrt(df))


def combineCells(comb: dict) -> list[dict]:
    out = []
    for c in comb["cells"]:
        r = c.get("resid_icc21")
        if r is None or r < COMBINE_BAR:
            continue
        out.append(
            {
                "group": c["group"],
                "population": c["population"],
                "drill": c["drill"],
                "feature": c["feature"],
                "n": c.get("n_resid"),
                "rel": r,
                "start_unobserved": bool(c.get("start_unobserved", False)),
            }
        )
    return out


def gameCells(game: dict) -> list[dict]:
    out = []
    for c in game["cells"]:
        sb = c.get("sb")
        if not c.get("tested") or sb is None or sb < GAME_BAR:
            continue
        out.append({"group": c["group"], "population": c["population"], "metric": c["metric"], "n": c["n_players"], "rel": sb})
    return out


def main() -> None:
    comb = json.loads((ROOT / "results/viability-combine.json").read_text())
    game = json.loads((ROOT / "results/viability-game.json").read_text())
    cc = combineCells(comb)
    gc = gameCells(game)
    rows = []
    for f in cc:
        for g in gc:
            if f["group"] != g["group"] or f["population"] != g["population"]:
                continue
            n = int(OVERLAP_SHRINK * min(f["n"], g["n"]))
            mde = mdePartialR(n)
            need = None if mde is None else mde / math.sqrt(f["rel"] * g["rel"])
            rows.append(
                {
                    "group": f["group"],
                    "population": f["population"],
                    "combine": f"{f['drill']}:{f['feature']}",
                    "combine_rel": round(f["rel"], 6),
                    "start_unobserved": f["start_unobserved"],
                    "game_metric": g["metric"],
                    "game_rel": round(g["rel"], 6),
                    "n_est": n,
                    "mde_observed_r": None if mde is None else round(mde, 6),
                    "true_r_needed": None if need is None else round(need, 6),
                }
            )
    rows.sort(key=lambda r: (r["true_r_needed"] is None, r["true_r_needed"] or 9, r["group"], r["population"], r["combine"], r["game_metric"]))
    writeResults(
        "viability-map",
        {
            "question": "Which Combine-feature x game-metric pairings could detect a link at this sample size?",
            "method": {
                "combine_bar": COMBINE_BAR,
                "game_bar": GAME_BAR,
                "alpha_two_sided": 0.005,
                "power": 0.8,
                "n_covariates": N_COVARIATES,
                "overlap_shrink": OVERLAP_SHRINK,
                "note": "n_est is an estimate, not an exact overlap. Reliabilities are upper bounds where context was light (see the game results).",
            },
            "n_combine_cells": len(cc),
            "n_game_cells": len(gc),
            "n_pairs": len(rows),
            "pairs": rows,
        },
    )
    print(f"combine cells {len(cc)}, game cells {len(gc)}, pairs {len(rows)}")
    for r in rows[:12]:
        print(r["group"], r["population"], r["combine"], r["game_metric"], r["n_est"], r["true_r_needed"])


if __name__ == "__main__":
    main()
