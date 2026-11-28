"""Figure 1 (file f1_same_forty_two_days.png): a static two-panel hero that reads in one glance (round 9, replaces the three-beat GIF in the writeup).

Left: the same-forty pair's Combine clips (McMillan, Thrash), speed by yards run, zoomed on the top of the curve, with the gap between peaks.
Right: their average Sunday vertical peak (95% game-bootstrap interval), the WR average, and the gap the 79-player slope expects from the clip gap.
Every number is read from results/ (same-forty-pair.json, same-forty-clips.json via fig_same_forty, hero-routes.json `peak_dots`, clip-edge-yards.json).
No new analysis: the same values Figure 1's GIF showed. The GIF script (fig_race_routes.py) stays for the notebook.

CLI: python notebooks/fig_hero_static.py   (writes results/figures/f1_same_forty_two_days.png)
"""

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import matplotlib

matplotlib.use("Agg")
import fig_same_forty as fsf
import matplotlib.pyplot as plt

from bowl import style as S
from bowl.paths import resultsDir

FIGS = resultsDir() / "figures"
STEM = "f1_same_forty_two_days"
ROLES = ("faster_clip", "slower_clip")
STYLE = fsf.STYLE
FS = 11


def lastName(n: str) -> str:
    return n.split()[-1]


def combinePanel(ax: Any, J: dict[str, Any], C: dict[str, Any], clips: dict[str, list[dict[str, np.ndarray]]]) -> None:
    """Every usable forty attempt of both players by yards run, zoomed on the top of the curve, with the gap between their mean tops
    (round 9 critic: one clip each showed a 0.25 gap against a 0.20 mean-gap label, and no clip is known to be the official run)."""
    ax.set_xlim(0, 41)
    ax.set_ylim(9.0, 11.5)
    ax.set_yticks([9.0, 9.5, 10.0, 10.5, 11.0, 11.5])
    ax.set_xticks([0, 10, 20, 30, 40])
    ax.grid(axis="y", color=S.RULE, lw=0.6, zorder=0)
    ax.tick_params(labelsize=FS)
    ax.set_xlabel("yards run in his Combine forty", fontsize=FS)
    ax.set_ylabel("speed (yd/s)", fontsize=FS)
    pk = {}
    for role in ROLES:
        col, _mk, ls = STYLE[role]
        tr = C["clip_choice"]["players"][role]
        for j, c in enumerate(clips[role]):
            ax.plot(c["d"], c["s"], color=col, lw=2.4, ls=ls, zorder=3,
                    label=f"{tr['name']} ({tr['official_forty_s']:.2f} s), {len(clips[role])} attempts" if j == 0 else None)
        pk[role] = float(J["pick"][role]["mean_tracked_top_speed_ydps"])
        ax.axhline(pk[role], xmin=0, xmax=1, color=col, lw=1.0, ls=":", zorder=2)
    hi, lo = pk["faster_clip"], pk["slower_clip"]
    gapAll = J["pick"]["top_speed_gap_ydps"]
    ax.annotate("", xy=(6, hi), xytext=(6, lo), arrowprops={"arrowstyle": "<->", "color": S.INK, "lw": 1.6, "shrinkA": 0, "shrinkB": 0})
    ax.text(1.0, lo - 0.08, f"top speed {gapAll:.2f} yd/s higher", ha="left", va="top", fontsize=FS, fontweight="bold", color=S.INK)
    ax.text(1.0, lo - 0.22, "dotted: each player's mean top speed\nover his attempts (one line each)", ha="left", va="top", fontsize=FS, color=S.REFERENCE)
    ax.legend(loc="lower right", fontsize=FS, frameon=True, framealpha=1, edgecolor=S.RULE, handlelength=2.6)
    ax.set_title("Combine: same forty, different top speed", fontsize=12.5, fontweight="bold", loc="left", color=S.INK)


def sundayPanel(ax: Any, R: dict[str, Any]) -> None:
    """Average Sunday vertical peak for each, with the WR average and the gap the clip predicts."""
    PD = R["peak_dots"]
    ax.grid(axis="y", color=S.RULE, lw=0.6, zorder=0)
    ax.tick_params(labelsize=FS)
    ax.set_xlim(-0.8, 2.4)
    ax.set_ylim(7.0, 8.2)
    ax.set_yticks([7.0, 7.25, 7.5, 7.75, 8.0])
    ax.set_ylabel("average peak speed on vertical routes (yd/s)", fontsize=FS)
    xs = {"faster_clip": 0.0, "slower_clip": 1.6}
    for i, role in enumerate(ROLES):
        d = PD["players"][role]
        col, mk, _ = STYLE[role]
        lo, hi = d["ci95_game_bootstrap"]
        m = d["mean_peak_ydps"]
        ax.errorbar([xs[role]], [m], yerr=[[m - lo], [hi - m]], color=col, ecolor=col, elinewidth=2.4, capsize=7, capthick=2.4, marker=mk, ms=11, mec="white", mew=1, ls="", zorder=4)
        ax.text(xs[role] + (-0.14 if i == 0 else 0.14), m, f"{m:.2f}", ha="right" if i == 0 else "left", va="center", fontsize=FS, color=S.INK)
    ax.set_xticks([xs[r] for r in ROLES])
    ax.set_xticklabels([f"{lastName(PD['players'][r]['name'])}\n{PD['players'][r]['n_routes']} verticals" for r in ROLES], fontsize=FS)
    wr = PD["wr_average_peak"]["mean_peak_ydps"]
    ax.axhline(wr, color=S.REFERENCE, lw=1.2, ls=":", zorder=2)
    ax.text(2.38, wr + 0.01, f"average WR {wr:.2f}", ha="right", va="bottom", fontsize=FS, color=S.REFERENCE)
    dd = PD["difference_faster_minus_slower_ydps"]
    lo, hi = dd["ci95_game_bootstrap"]
    fast, slow = PD["players"]["faster_clip"]["mean_peak_ydps"], PD["players"]["slower_clip"]["mean_peak_ydps"]
    ax.annotate("", xy=(0.55, fast), xytext=(0.55, slow), arrowprops={"arrowstyle": "<->", "color": S.INK, "lw": 1.6, "shrinkA": 0, "shrinkB": 0})
    ax.text(0.62, (fast + slow) / 2 + 0.06, f"{dd['point']:.2f} higher\n({lo:.2f} to {hi:.2f})", ha="left", va="center", fontsize=FS, fontweight="bold", color=S.INK)
    exp = float(json.loads((resultsDir() / "clip-edge-yards.json").read_text())["sunday_yards"]["mcmillan_thrash"]["sunday_peak_diff_ydps"])
    ax.annotate("", xy=(1.05, slow + exp), xytext=(1.05, slow), arrowprops={"arrowstyle": "<->", "color": S.INK, "lw": 1.6, "shrinkA": 0, "shrinkB": 0})
    ax.plot([0.95, 1.15], [slow, slow], color=S.INK, lw=1.0, ls=":", zorder=2)
    ax.text(1.05, slow - 0.03, f"clip gap predicts\n+{exp:.2f}", ha="center", va="top", fontsize=FS, fontweight="bold", color=S.INK)
    ax.set_title(f"Sunday: {dd['point']:.2f} yd/s apart; the clip gap predicts {exp:.2f}", fontsize=12.5, fontweight="bold", loc="left", color=S.INK)


def main() -> None:
    S.applyClipboardStyle()
    J = fsf.loadJson()
    C = fsf.clipChoice(J)
    clips = {}
    for r in ROLES:
        P = C["clip_choice"]["players"][r]
        att = [a for a in P["attempts"] if a["status"] in fsf.sfp.sc.USABLE]
        clips[r] = [fsf.loadClip({"nfl_id": P["nfl_id"], "chosen_event_id": a["event_id"], "chosen_attempt": a["attempt"]}) for a in att]
    R = json.loads((resultsDir() / "hero-routes.json").read_text())
    fig, (a, b) = plt.subplots(1, 2, figsize=(11.0, 4.8), gridspec_kw={"width_ratios": [1.25, 1.0], "wspace": 0.28})
    combinePanel(a, J, C, clips)
    sundayPanel(b, R)
    fig.subplots_adjust(left=0.07, right=0.985, top=0.9, bottom=0.15)
    FIGS.mkdir(parents=True, exist_ok=True)
    p = FIGS / f"{STEM}.png"
    fig.savefig(p, dpi=200)
    plt.close(fig)
    print(f"{p.name} written")


if __name__ == "__main__":
    main()
