"""Evidence figures F2 (runway) and F6 (stability). Numbers come only from results/*.json.

Run from the repo root:  python notebooks/figs_evidence.py f2 f6
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bowl import style as S  # noqa: E402
from bowl.paths import resultsDir  # noqa: E402

OUT = resultsDir() / "figures"
COACH = os.environ.get("COACH_FIGS") == "1"  # coach version: no source footer, written as f2_runway_coach
X_MAX = 4.0  # seconds; right tail beyond this is clipped from view (counted in a note)


def loadJson(name: str) -> dict[str, Any]:
    with open(resultsDir() / name) as fh:
        return json.load(fh)


def save(fig: plt.Figure, name: str) -> list[Path]:
    OUT.mkdir(parents=True, exist_ok=True)
    paths = []
    for ext in ("png", "svg"):
        p = OUT / f"{name}.{ext}"
        fig.savefig(p, dpi=200 if ext == "png" else None)
        paths.append(p)
    plt.close(fig)
    return paths


def figF2() -> list[Path]:
    rm = loadJson("writeup-numbers.json")["runway_margin"]
    q4 = loadJson("film-meter.json")["E_Q4_runway"]
    h = rm["time_hist"]
    lo = np.array(h["bin_lo_s"]); cnt = np.array(h["count"])
    n_exc, n_vert, share = q4["ball_out_before_runway_reps"], q4["vertical_reps"], q4["share"]
    n_early_all = rm["time_margin_negative_count_all_throws"]
    n_there = rm["n_with_throw"] - n_early_all
    n_nothrow = rm["n_no_throw"]
    n_other = n_early_all - n_exc
    keep = lo < X_MAX - 1e-9
    clipped = int(cnt[~keep].sum())
    w = 0.1
    fig, ax = plt.subplots(figsize=(8.6, 5.6))
    fig.subplots_adjust(left=0.09, right=0.97, top=0.82, bottom=0.27)
    S.sentenceTitle(fig, "On 7 of 10 vertical routes, the ball is out before he could reach top speed",
                    f"Every vertical route, by when the ball came out ({n_nothrow:,} with no throw are counted in the {n_vert:,} but not drawn).")
    neg = keep & (lo < -1e-9)
    pos = keep & (lo >= -1e-9)
    ax.bar(lo[neg] + w / 2, cnt[neg], width=w, color=S.PAPER, ec=S.REFERENCE, lw=0.4, hatch="////", zorder=3)
    ax.bar(lo[pos] + w / 2, cnt[pos], width=w, color=S.GAME, ec=S.PAPER, lw=0.4, zorder=3)
    ax.axvline(0, color=S.INK, lw=1.4, zorder=4)
    top = cnt.max()
    ax.set_ylim(0, top * 1.55)
    ax.set_xlim(lo.min(), X_MAX)
    ax.text(-0.08, top * 1.5, f"{n_exc:,} of {n_vert:,} reps ({share:.0%})\nthrown before he could reach top speed",
            ha="right", va="top", fontsize=11.5, fontweight="bold", color=S.INK)
    ax.text(-0.08, top * 1.25, "These are skipped: the ball left too early\nfor top speed to matter.",
            ha="right", va="top", fontsize=9.5, color=S.REFERENCE)
    ax.text(0.08, top * 1.5, f"{n_there:,} reps: the throw came after\nhe could reach top speed",
            ha="left", va="top", fontsize=11.5, fontweight="bold", color=S.GAME)
    ax.text(0.08, top * 1.25, "The throw came after he could have\nreached top speed.",
            ha="left", va="top", fontsize=9.5, color=S.REFERENCE)
    ax.set_xlabel("Throw came this many seconds after he could have reached top speed\n"
                  "(negative = the ball was already out; his own Combine forty plus 0.3 s to react)")
    ax.set_ylabel("Vertical-route reps (count)")
    ax.grid(axis="y", color=S.RULE, lw=0.6, zorder=0)
    ax.set_axisbelow(True)
    if COACH:
        ax.set_ylabel("vertical routes")
        fig.text(0.02, 0.025, f"Not drawn: {n_nothrow:,} routes with no throw and {clipped} thrown more than {X_MAX:.0f} s late. "
                 f"{n_other} early throws were skipped for another reason (shaded, not in the {n_exc:,}).",
                 ha="left", va="bottom", fontsize=8.2, color=S.REFERENCE)
        return save(fig, "f2_runway_coach")
    fig.text(0.02, 0.025,
             f"Source: results/writeup-numbers.json, results/film-meter.json. {n_nothrow:,} reps had no throw and are not shown. "
             f"View clipped at +{X_MAX:.0f} s ({clipped} later reps off the right edge).\n"
             f"{n_other} reps threw early but were skipped for another reason; they are shaded here, not counted in the {n_exc:,}.",
             ha="left", va="bottom", fontsize=8.2, color=S.REFERENCE)
    return save(fig, "f2_runway")


def figF6() -> list[Path]:
    q = loadJson("queue-validity.json")
    P = q["primary_oddEven_scored_cells_behind_share"]
    n = P["n_players"]
    bar = 0.3
    rows = [("G", "Scored against his position group\nonly (no Combine curve)", "o", S.GAME),
            ("C", "Scored as the film clip does", "s", S.INK),
            ("Cp", "Film clip, with matched starts", "D", S.REFERENCE)]
    fig, ax = plt.subplots(figsize=(8.6, 4.8))
    fig.subplots_adjust(left=0.30, right=0.96, top=0.74, bottom=0.25)
    S.sentenceTitle(fig, "Are the calls stable for the same player? Not yet: a review aid, not a diagnosis.",
                    f"Same {n} players, odd weeks against even weeks: the estimates clear the bar, but the ranges are wide.")
    ys = np.arange(len(rows))[::-1]
    for y, (k, lab, mk, col) in zip(ys, rows):
        r = P[k]["reliability_SB"]; lo, hi = P[k]["ci95_SB"]
        ax.plot([lo, hi], [y, y], color=col, lw=2.6, solid_capstyle="butt", zorder=3)
        ax.plot([r], [y], marker=mk, ms=10, color=col, mfc=col if k != "Cp" else S.PAPER,
                mec=col, mew=1.8, zorder=4)
        ax.text(r, y + 0.2, f"{r:.2f}", ha="center", va="bottom", fontsize=10, fontweight="bold", color=col)
        ax.text(lo - 0.015, y, f"{lo:.2f}".replace('-', '\u2212'), ha="right", va="center", fontsize=8.5, color=S.REFERENCE,
                bbox=dict(fc=S.PAPER, ec="none", pad=1.5), zorder=5)
        ax.text(hi + 0.015, y, f"{hi:.2f}".replace('-', '\u2212'), ha="left", va="center", fontsize=8.5, color=S.REFERENCE)
    ax.set_yticks(ys, [r[1] for r in rows], fontsize=10.5)
    ax.tick_params(axis="y", length=0)
    ax.axvline(0, color=S.INK, lw=1.2, zorder=2)
    ax.axvline(bar, color=S.BEHIND, lw=1.6, ls=(0, (5, 3)), zorder=2)
    ax.text(bar + 0.01, len(rows) - 0.45, f"pre-set bar {bar:g}", color=S.BEHIND, fontsize=9.5,
            fontweight="bold", ha="left", va="bottom")
    ax.text(-0.01, len(rows) - 0.45, "no agreement", color=S.REFERENCE, fontsize=9.5, ha="right", va="bottom")
    ax.set_ylim(-0.7, len(rows) - 0.3)
    ax.set_xlim(-0.3, 1.0)
    ax.set_xlabel("Agreement between a player's odd-week and even-week calls\n"
                  "(0 = none, 1 = identical; dot = estimate, line = 95% interval from resampling players)")
    ax.grid(axis="x", color=S.RULE, lw=0.6, zorder=0)
    ax.set_axisbelow(True)
    fig.text(0.02, 0.025,
             "The film-clip version needs its whole range above zero to pass: it does not (line crosses 0). "
             "Scored against his position group only, the range clears 0.\nSource: results/queue-validity.json. "
             "Agreement = how closely the odd-week and even-week shares match, stepped up to a full season.",
             ha="left", va="bottom", fontsize=8.2, color=S.REFERENCE)
    return save(fig, "f6_stability")


FIGS = {"f2": figF2, "f6": figF6}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("figs", nargs="+", choices=sorted(FIGS))
    a = ap.parse_args()
    S.applyClipboardStyle()
    for f in a.figs:
        for p in FIGS[f]():
            print(p)


if __name__ == "__main__":
    main()
