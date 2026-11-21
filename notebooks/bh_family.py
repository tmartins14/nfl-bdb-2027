"""Benjamini-Hochberg adjustment of the pre-registered family, with Speed Carry (#11) added.

The ten earlier tests come from results/pull-burst.json `bh`. #11 is results/speed-carry.json primary
p_boot_two_sided. The family is m = 11 (Tyler, 2026-11-19: #12 demoted to descriptive). m = 12 with #12's
descriptive p (results/h2h-stage2.json primary.p_two_sided_t) is shown alongside, as the Stage 2 doc asks.
m = 13 adds revision item A (results/football-consequence.json primary p_boot_two_sided), a post-lock exploratory look,
also alongside (docs/task-history/2026-11-21-rev-a-football-consequence.md).
Reads results only; writes results/bh-family.json.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bowl.paths import resultsDir  # noqa: E402
from bowl.results import writeResults  # noqa: E402


def bhAdjust(ps: list[float]) -> list[float]:
    """Benjamini-Hochberg adjusted p-values, in the input order (step-up, capped at 1)."""
    m = len(ps)
    order = sorted(range(m), key=lambda i: ps[i])
    adj = [0.0] * m
    running = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        running = min(running, ps[i] * m / rank)
        adj[i] = min(running, 1.0)
    return adj


def family(tests: list[tuple[str, float]]) -> dict:
    """The tests with raw and BH-adjusted p-values."""
    adj = bhAdjust([p for _, p in tests])
    return {"m": len(tests), "tests": [{"test": t, "p": p, "bh_adjusted_p": round(a, 6)} for (t, p), a in zip(tests, adj, strict=True)]}


def main() -> None:
    r = resultsDir()
    prior = [(t["test"], float(t["p"])) for t in json.loads((r / "pull-burst.json").read_text())["bh"]["tests"]]
    carry = float(json.loads((r / "speed-carry.json").read_text())["results"]["primary"]["p_boot_two_sided"])
    h2h = float(json.loads((r / "h2h-stage2.json").read_text())["primary"]["p_two_sided_t"])
    m11 = family(prior + [("Speed Carry #11", carry)])
    m12 = family(prior + [("Speed Carry #11", carry), ("Speed Exchange Rate #12 (descriptive)", h2h)])
    sepP = float(json.loads((r / "football-consequence.json").read_text())["primary"]["p_boot_two_sided"])
    m13 = family(prior + [("Speed Carry #11", carry), ("Speed Exchange Rate #12 (descriptive)", h2h),
                          ("Separation on late-throw verticals #13 (revision A, exploratory)", sepP)])
    out = {
        "question": "BH-adjusted p for the pre-registered family including Speed Carry",
        "primary_family": m11,
        "alongside_m12": m12,
        "alongside_m13": m13,
        "note": "#11's bootstrap p is at the 2,000-draw floor (0.001); the adjusted p is reported, not required (WORKFLOW rule 6).",
    }
    path = writeResults("bh-family", out)
    get = lambda f: next(t["bh_adjusted_p"] for t in f["tests"] if t["test"].startswith("Speed Carry"))  # noqa: E731
    print(f"wrote {path.name}: #11 BH-adjusted p = {get(m11)} (m = 11), {get(m12)} (m = 12), {get(m13)} (m = 13)")


if __name__ == "__main__":
    main()
