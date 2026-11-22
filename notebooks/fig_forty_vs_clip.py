"""Figure 5 (file f5_forty_vs_clip): official forty vs tracked Combine top speed. Static PNG + SVG. Combine data only.

Every number is read from results/forty-vs-clip.json; nothing is recomputed except the drawn fitted lines (from the stored slope and intercept).
WR filled circles, TE open triangles (as Figure 3); one fitted line per position; Figure 1's pair ringed and named.

CLI: python notebooks/fig_forty_vs_clip.py   (writes results/figures/f5_forty_vs_clip.png and .svg)
"""

import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.figure import Figure
from matplotlib.lines import Line2D

from bowl import style as S
from bowl.paths import resultsDir

OUT_NAME = "f5_forty_vs_clip"


def lastName(n: str) -> str:
    return n.split()[-1]


def build(J: dict[str, Any]) -> Figure:
    pl = J["players"]
    fp = J["same_forty_pairs"]
    fig, ax = plt.subplots(figsize=(8.6, 6.2))
    fig.subplots_adjust(left=0.10, right=0.97, top=0.84, bottom=0.15)
    S.sentenceTitle(fig, "Same stopwatch, different top speed",
                    "Each dot is one player's Combine forty: the official time, and the top speed tracked in his clips.")
    for pos, mk, filled in (("WR", "o", True), ("TE", "^", False)):
        q = [p for p in pl if p["position"] == pos]
        x = np.array([p["official_forty_s"] for p in q]); y = np.array([p["mean_tracked_top_ydps"] for p in q])
        ax.scatter(x, y, marker=mk, s=46, fc=S.GAME if filled else S.PAPER, ec=S.GAME, lw=1.5, alpha=0.9, zorder=3)
        f = J["by_position"][pos]
        xs = np.array([x.min(), x.max()])
        ax.plot(xs, f["intercept_ydps"] + f["slope_ydps_per_s"] * xs, color=S.INK, lw=2 if pos == "WR" else 1.4,
                ls="-" if pos == "WR" else (0, (4, 2)), zorder=4)
    byId = {p["nfl_id"]: p for p in pl}
    offs = {"faster_clip": (-70, 34), "slower_clip": (40, -40)}
    for k, pid in J["marked_pair"].items():
        p = byId[pid]
        ax.scatter([p["official_forty_s"]], [p["mean_tracked_top_ydps"]], s=210, fc="none", ec=S.INK, lw=1.8, zorder=5)
        ax.annotate(f"{lastName(p['name'])} ({p['official_forty_s']:.2f}, {p['mean_tracked_top_ydps']:.1f} yd/s)",
                    (p["official_forty_s"], p["mean_tracked_top_ydps"]), xytext=offs[k], textcoords="offset points",
                    fontsize=9.5, fontweight="bold", color=S.INK, ha="center", va="center",
                    arrowprops=dict(arrowstyle="-", color=S.INK, lw=1), zorder=7)
    ax.invert_xaxis()  # faster forty to the right, so both axes read "faster" the same way
    ax.set_xlabel("Official forty (s), faster →")
    ax.set_ylabel("Tracked Combine top speed (yd/s)")
    ax.grid(color=S.RULE, lw=0.6, zorder=0)
    w, t = J["by_position"]["WR"], J["by_position"]["TE"]
    ax.legend(handles=[
        Line2D([], [], marker="o", ls="", mfc=S.GAME, mec=S.GAME, ms=7, label=f"WR ({w['n']})"),
        Line2D([], [], marker="^", ls="", mfc=S.PAPER, mec=S.GAME, mew=1.5, ms=7, label=f"TE ({t['n']})"),
        Line2D([], [], color=S.INK, lw=2, label="fitted line, WR"),
        Line2D([], [], color=S.INK, lw=1.4, ls=(0, (4, 2)), label="fitted line, TE")],
        loc="lower right", frameon=False, fontsize=9.5)
    ax.text(0.02, 0.98,
            f"The stopwatch gets most of it, not all.\n"
            f"A typical receiver sits {w['residual_sd_ydps']:.2f} yd/s off the line.\n"
            f"Same-forty pairs differ by up to {fp['max_gap_ydps']:.2f} yd/s (median {fp['median_gap_ydps']:.2f}).",
            transform=ax.transAxes, va="top", ha="left", fontsize=10.5, linespacing=1.4,
            bbox=dict(boxstyle="square,pad=0.5", fc=S.PAPER, ec=S.INK, lw=1), zorder=6)
    fig.text(0.02, 0.012,
             f"Source: results/forty-vs-clip.json. Top speed: mean over usable clips. Correlation with the forty: WR {w['r']:.2f}, TE {t['r']:.2f}. "
             f"Same-forty pair: same position and class, forties within 0.02 s ({fp['n']} pairs). Combine data only.",
             fontsize=7.8, color=S.REFERENCE)
    return fig


def main() -> None:
    S.applyClipboardStyle()
    J = json.loads((resultsDir() / "forty-vs-clip.json").read_text())
    fig = build(J)
    out = resultsDir() / "figures"
    out.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "svg"):
        fig.savefig(out / f"{OUT_NAME}.{ext}", dpi=200 if ext == "png" else None)
    plt.close(fig)
    print(OUT_NAME, "png + svg")


if __name__ == "__main__":
    main()
