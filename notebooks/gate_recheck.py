"""Re-check past feature-gate verdicts under the 2026-11-13 rule.

The rule: a Combine feature's reliability is measured as it is used. When the feature is a
player's mean over k attempts, its reliability is the Spearman-Brown step-up of the
single-attempt ICC: k * r / (1 + (k - 1) * r). Features whose reliability already came from a
split-half composite are unchanged. Reads only existing results files.
"""

import json
from pathlib import Path

from bowl.results import writeResults

ROOT = Path(__file__).resolve().parents[1]
GATE = 0.6
K = 2


def stepUp(r: float, k: int = K) -> float:
    return k * r / (1 + (k - 1) * r)


def load(name: str) -> dict:
    return json.loads((ROOT / "results" / name).read_text())


def main() -> None:
    nac = load("phase-c-new-angle-checks.json")["part1_residual_reliability"]
    cpc = load("angle-c-prime-checks.json")["a_residual_reliability"]
    comb = {
        (c["group"], c["population"]): c
        for c in load("viability-combine.json")["cells"]
        if c["drill"] == "FORTY_YARD_DASH" and c["feature"] == "top_speed"
    }
    single = [
        ("Kick-Slide Start (OL)", nac["OL"]["residual_icc21"], nac["OL"]["residual_icc21_ci95"]),
        ("Get-Off Twin (DL)", nac["DL"]["residual_icc21"], nac["DL"]["residual_icc21_ci95"]),
        ("C-prime Gauntlet Retention (WR)", cpc["icc_2_1_residual"], cpc["icc_2_1_residual_ci95"]),
        (
            "OL forty top speed, drafted",
            comb[("OL", "drafted")]["resid_icc21"],
            comb[("OL", "drafted")]["resid_icc21_ci95"],
        ),
        (
            "OL forty top speed, all",
            comb[("OL", "all")]["resid_icc21"],
            comb[("OL", "all")]["resid_icc21_ci95"],
        ),
    ]
    rows = []
    for name, r, ci in single:
        rows.append(
            {
                "feature": name,
                "single_attempt": round(r, 6),
                "single_ci95": [round(v, 6) for v in ci],
                "mean_of_2": round(stepUp(r), 6),
                "mean_of_2_ci95": [round(stepUp(v), 6) for v in ci],
                "old_verdict": "pass" if r >= GATE else "fail",
                "new_verdict": "pass" if stepUp(r) >= GATE else "fail",
            }
        )
    unchanged = [
        {
            "feature": "A2 Indy Twin A0 (WR)",
            "reliability": 0.39,
            "why": "already a split-half composite",
        },
        {
            "feature": "Z1 post-corner braking (WR)",
            "reliability": 0.247,
            "why": "already Spearman-Brown on left/right",
        },
        {
            "feature": "VSP / VSRP forty top speed (WR)",
            "reliability": None,
            "why": "already passed",
        },
    ]
    writeResults(
        "gate-recheck",
        {
            "rule": "reliability of the feature as used; mean of k attempts -> Spearman-Brown step-up (decided by Tyler 2026-11-13)",
            "gate": GATE,
            "k": K,
            "rechecked": rows,
            "unchanged": unchanged,
        },
    )
    for r in rows:
        print(
            f"{r['feature']}: {r['single_attempt']:.2f} -> {r['mean_of_2']:.2f} ({r['old_verdict']} -> {r['new_verdict']})"
        )


if __name__ == "__main__":
    main()
