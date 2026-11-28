"""Figure 1 (file f1_race_sunday.gif / .png): the same-forty race beside a static Sunday panel (round 9b, Tyler 2026-11-28).

Left, animated: McMillan's and Thrash's Combine forties as a race, each a straight 40-yd lane with his dot, above both speed curves drawing in.
The race advances by distance (Tyler chose this: tracked clips are timed differently from the official forty, 4.46 s vs 4.74 s from the
first frame at 1 yd/s against official 4.47 and 4.46, so a clock race would show a gap the stopwatch doesn't). Both dots move together;
the difference is in the speed curves and readouts. The clip shown is each player's chosen attempt (fig_same_forty.clipChoice).
Right, the same in every frame: the Sunday panel from fig_hero_static.sundayPanel.
Every number is read from results/ (same-forty-pair.json, same-forty-clips.json, hero-routes.json `peak_dots`, clip-edge-yards.json).

CLI: python notebooks/fig_race_sunday.py   (writes results/figures/f1_race_sunday.gif and its final frame as .png)
"""

import io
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
import fig_hero_static as fhs
import fig_same_forty as fsf
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from PIL import Image

from bowl import style as S
from bowl.paths import resultsDir

FIGS = resultsDir() / "figures"
STEM = "f1_race_sunday"
ROLES = ("faster_clip", "slower_clip")
STYLE = fsf.STYLE
FS = 11
W, H, DPI = 12.0, 5.6, 100
STEP_YD, FRAME_MS, START_MS, END_MS = 1.0, 110, 900, 5000
FIELD = "#F2F2EE"


def speedAt(c: dict[str, np.ndarray], x: float) -> float:
    return float(np.interp(x, c["d"], c["s"]))


def raceAxes(fig: Figure, J: dict[str, Any], C: dict[str, Any], clips: dict[str, dict[str, np.ndarray]], xProg: float | None) -> None:
    """Two lanes (one per player) above one speed chart; xProg = yards reached (None = finished)."""
    x = 40.0 if xProg is None else xProg
    lanes = {"faster_clip": fig.add_axes((0.11, 0.765, 0.36, 0.07)), "slower_clip": fig.add_axes((0.11, 0.665, 0.36, 0.07))}
    for role, ax in lanes.items():
        col, mk, ls = STYLE[role]
        P = C["clip_choice"]["players"][role]
        ax.set_xlim(-0.5, 41.5)
        ax.set_ylim(-1, 1)
        ax.set_facecolor(FIELD)
        for yd in (10, 20, 30):
            ax.axvline(yd, color="white", lw=2, zorder=1)
        ax.axvline(40, color=S.INK, lw=1.6, zorder=1)
        ax.plot([0, x], [0, 0], color=col, lw=3, ls=ls, zorder=2)
        ax.plot([x], [0], marker=mk, ms=11, color=col, mec="white", mew=1, zorder=3)
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_visible(False)
        fig.text(0.105, ax.get_position().y0 + 0.035, f"{fhs.lastName(P['name'])}  {P['official_forty_s']:.2f} s", ha="right", va="center", fontsize=FS, color=S.INK)
        c = clips[role]
        top = float(max(np.max(c["s"][c["d"] <= x], initial=0.0), speedAt(c, x)))
        ax.text(41.3, 0.0, f"top so far {top:.2f} yd/s", ha="left", va="center", fontsize=FS, fontweight="bold", color=col, clip_on=False)
    ax = fig.add_axes((0.11, 0.13, 0.36, 0.46))
    ax.set_xlim(-0.5, 41.5)
    ax.set_ylim(0, 12.5)
    ax.set_yticks([0, 4, 8, 12])
    ax.set_xticks([0, 10, 20, 30, 40])
    ax.grid(axis="y", color=S.RULE, lw=0.6, zorder=0)
    ax.tick_params(labelsize=FS)
    ax.set_xlabel("yards run in his Combine forty (drawn together by distance)", fontsize=FS)
    ax.set_ylabel("speed (yd/s)", fontsize=FS)
    for role in ROLES:
        col, mk, ls = STYLE[role]
        c = clips[role]
        k = c["d"] <= x
        ax.plot(c["d"][k], c["s"][k], color=col, lw=2.6, ls=ls, zorder=3)
        ax.plot([x], [speedAt(c, x)], marker=mk, ms=7, color=col, mec="white", mew=0.8, zorder=4)
    if xProg is None:
        gap = J["pick"]["top_speed_gap_ydps"]
        ax.text(40.5, 1.0, f"Same official forty; McMillan tops out\n{gap:.2f} yd/s higher (mean over his two attempts;\nthese clips "
                f"{clips['faster_clip']['top']:.2f} vs {clips['slower_clip']['top']:.2f})", ha="right", va="bottom", fontsize=FS, fontweight="bold", color=S.INK)
    fig.text(0.06, 0.93, "Combine: same forty, different top speed", fontsize=12.5, fontweight="bold", ha="left", va="bottom", color=S.INK)


def frame(J: dict[str, Any], C: dict[str, Any], clips: dict[str, dict[str, np.ndarray]], R: dict[str, Any], xProg: float | None) -> Figure:
    fig = plt.figure(figsize=(W, H))
    raceAxes(fig, J, C, clips, xProg)
    ax = fig.add_axes((0.66, 0.13, 0.32, 0.75))
    fhs.sundayPanel(ax, R)
    ax.set_title("", loc="left")
    exp = float(json.loads((resultsDir() / "clip-edge-yards.json").read_text())["sunday_yards"]["mcmillan_thrash"]["sunday_peak_diff_ydps"])
    dd = R["peak_dots"]["difference_faster_minus_slower_ydps"]["point"]
    fig.text(0.60, 0.93, f"Sunday: {dd:.2f} yd/s apart; the clip gap predicts {exp:.2f}", fontsize=12.5, fontweight="bold", ha="left", va="bottom", color=S.INK)
    return fig


def grab(f: Figure) -> Image.Image:
    buf = io.BytesIO()
    f.savefig(buf, dpi=DPI, format="png")
    plt.close(f)
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")


def main() -> None:
    S.applyClipboardStyle()
    J = fsf.loadJson()
    C = fsf.clipChoice(J)
    clips = {r: fsf.loadClip(C["clip_choice"]["players"][r]) for r in ROLES}
    R = json.loads((resultsDir() / "hero-routes.json").read_text())
    steps = [float(v) for v in np.arange(0.0, 40.0, STEP_YD)]
    imgs = [grab(frame(J, C, clips, R, v)) for v in steps]
    fin = frame(J, C, clips, R, None)
    fin.savefig(FIGS / f"{STEM}.png", dpi=200)
    imgs.append(grab(fin))
    durs = [FRAME_MS] * len(imgs)
    durs[0], durs[-1] = START_MS, END_MS
    pal = imgs[-1].quantize(colors=64, method=Image.Quantize.MEDIANCUT)
    q = [im.quantize(palette=pal, dither=Image.Dither.NONE) for im in imgs]
    p = FIGS / f"{STEM}.gif"
    q[0].save(p, save_all=True, append_images=q[1:], duration=durs, loop=0, optimize=True, disposal=1)
    print(f"{p.name} {p.stat().st_size / 1e6:.2f} MB, {len(q)} frames, {sum(durs) / 1000:.1f} s, {q[0].size}")


if __name__ == "__main__":
    main()
