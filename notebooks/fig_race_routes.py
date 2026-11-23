"""Figure 1 (file f1_race_routes): the same-forty race, then one TYPICAL go route per player side by side (GIF + final-frame PNG).
Post-lock, exploratory. Every number is read from results/ (same-forty-pair.json, same-forty-clips.json, hero-routes.json `late_throw_routes` and
`wr_route_average_by_type`, speed-carry.json). Reuses the clip loaders of fig_same_forty.py (which is not modified).

Beat 1: the race (real time, same clips as f6_same_forty), ending on the labelled peak gap.
Beat 2: two columns (McMillan | Thrash): the tracked path draws in (lane, throw marker), with his speed by yards run against the dotted average WR go
route; peak marked, his median vertical peak noted. Each route is the one picked by hero_routes.selectTypical. Close: the Sunday difference and the Speed Carry r.

CLI: python notebooks/fig_race_routes.py   (writes results/figures/f1_race_routes.gif / .png)
"""

import io
import json
import sys
import textwrap
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import matplotlib

matplotlib.use("Agg")
import film_queue as fq
import fig_same_forty as fsf
import film_card as fc
import film_meter as fm
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from PIL import Image

from bowl import style as S
from bowl.paths import resultsDir

FIGS = resultsDir() / "figures"
STEM = "f1_race_routes"
W, H, DPI = 7.0, 7.7, 100  # 700 x 770 px
FIELD = fc.FIELD
DT = fq.DT_S
RACE_STEP_YD, RACE_FRAME_MS = 2.0, 160  # the race beat advances by distance (no clock): 2 yd per frame
ROLES = ("faster_clip", "slower_clip")
STYLE = fsf.STYLE
FS = 11
HOLD_RACE_MS, HOLD_ROUTE_MS, HOLD_END_MS = 1500, 1200, 4500
LANE_STRIDE, LANE_FRAME_MS = 3, 100  # routes play at 3x (a stride-3 frame is 0.3 s of tracking)


def lastName(n: str) -> str:
    return n.split()[-1]


def top(off: float, h: float = 0.0) -> float:
    """Bottom edge (inches from the bottom) of a box whose top is `off` inches below the top of the figure and which is h tall."""
    return H - off - h


def axT(fig: Figure, l: float, off: float, w: float, h: float) -> Any:
    return fig.add_axes((l / W, top(off, h) / H, w / W, h / H))


def txt(fig: Figure, x: float, off: float, s: str, **kw: Any) -> None:
    kw.setdefault("ha", "left")
    kw.setdefault("va", "top")
    kw.setdefault("fontsize", FS)
    kw.setdefault("color", S.INK)
    kw.setdefault("linespacing", 1.15)
    fig.text(x / W, (H - off) / H, s, **kw)


def raceBody(fig: Figure, J: dict[str, Any], C: dict[str, Any], clips: dict[str, dict[str, np.ndarray]], xProg: float | None, gap: bool, closing: str | None = None) -> None:
    P = J["pick"]
    pk = {r: c["top"] for r, c in clips.items()}
    txt(fig, 0.14, 0.72, f"Same official forty: {P['faster_clip']['official_forty_s']:.2f} s and {P['slower_clip']['official_forty_s']:.2f} s. One Combine clip each,\n"
        "drawn together by distance: speed against yards run (10 frames a second).", color=S.REFERENCE)
    zoom = axT(fig, 0.75, 1.55, 6.0, 1.35)
    main = axT(fig, 0.75, 3.2, 6.0, 2.4)
    for a in (zoom, main):
        a.set_xlim(0, 41)
        a.tick_params(labelsize=FS)
        a.grid(axis="y", color=S.RULE, lw=0.6, zorder=0)
    main.set_ylim(0, 12.5)
    main.set_yticks([0, 4, 8, 12])
    main.set_xticks([0, 10, 20, 30, 40])
    main.set_xlabel("yards run from a matched start (first frame at 1 yd/s)", fontsize=FS, labelpad=2)
    main.set_ylabel("speed (yd/s)", fontsize=FS)
    zoom.set_ylim(10.3, 11.35)
    zoom.set_yticks([10.5, 11.0])
    zoom.set_xticks([0, 10, 20, 30, 40])
    zoom.tick_params(labelbottom=False)
    zoom.set_ylabel("speed (yd/s)", fontsize=FS)
    zoom.set_title("Zoom on the top of the curve", fontsize=FS, loc="left", color=S.INK, pad=2)
    for role in ROLES:
        col, mk, ls = STYLE[role]
        c = clips[role]
        kk = len(c["d"]) - 1 if xProg is None else int(np.searchsorted(c["d"], xProg, side="right")) - 1
        if kk < 0:
            continue
        for a in (main, zoom):
            a.plot(c["d"][: kk + 1], c["s"][: kk + 1], color=col, lw=2.8, ls=ls, zorder=3)
            a.plot([c["d"][kk]], [c["s"][kk]], marker=mk, ms=7, color=col, mec="white", mew=0.8, zorder=5)
        tr = C["clip_choice"]["players"][role]
        main.plot([], [], color=col, lw=2.8, ls=ls, marker=mk, ms=6, label=f"{tr['name']}\nofficial {tr['official_forty_s']:.2f} s")
    main.legend(loc="lower right", fontsize=FS, frameon=True, framealpha=1, edgecolor=S.RULE, labelspacing=0.6, handlelength=2.6)
    if gap:
        hi, lo = pk["faster_clip"], pk["slower_clip"]
        for role, v in pk.items():
            zoom.axhline(v, color=STYLE[role][0], lw=1.2, ls=":", zorder=2)
        zoom.fill_between([0, 24], lo, hi, color=S.ON_PACE, alpha=0.7, zorder=1, lw=0)
        zoom.annotate("", xy=(10, hi), xytext=(10, lo), arrowprops={"arrowstyle": "<->", "color": S.INK, "lw": 1.6, "shrinkA": 0, "shrinkB": 0})
        zoom.text(11.3, lo - 0.04, f"peak gap, these clips: {hi - lo:.2f} yd/s", ha="left", va="top", fontsize=FS, fontweight="bold", color=S.INK)
    if closing is not None:
        txt(fig, 0.14, 6.55, "\n".join(textwrap.wrap(closing, 66)), fontweight="bold")
        txt(fig, 0.14, 7.2, "Post-lock, exploratory. Source: results/same-forty-pair.json, results/hero-routes.json.", color=S.REFERENCE)
        return
    txt(fig, 0.14, 6.55, "Each clip is the attempt nearest that player's mean top speed. Tracked clips are timed differently from the\n"
        "official forty, so they are drawn by distance, not raced on a clock. "
        f"Mean top-speed gap over all forty attempts: {P['top_speed_gap_ydps']:.2f} yd/s.\n"
        "Sources: results/same-forty-pair.json, results/same-forty-clips.json. Post-lock, exploratory, descriptive.", color=S.REFERENCE)


def closingLine(R: dict[str, Any], J: dict[str, Any]) -> str:
    d = R["peak_dots"]["difference_faster_minus_slower_ydps"]
    lo, hi = d["ci95_game_bootstrap"]
    return f"Sunday, over all their verticals: {lastName(J['pick']['faster_clip']['name'])}'s peaks run {d['point']:.2f} yd/s higher ({lo:.2f} to {hi:.2f})"


def titleText(J: dict[str, Any]) -> str:
    P = J["pick"]
    return (f"Same official forty, {P['faster_clip']['official_forty_s']:.2f} s and {P['slower_clip']['official_forty_s']:.2f} s:\n"
            f"{lastName(P['faster_clip']['name'])} still tops out {P['top_speed_gap_ydps']:.2f} yd/s faster over all forty attempts")


def frame(k: float | None, J: dict[str, Any], C: dict[str, Any], clips: Any, gap: bool = False, closing: str | None = None) -> Figure:
    fig = plt.figure(figsize=(W, H))
    txt(fig, 0.14, 0.08, titleText(J), fontsize=13, fontweight="bold")
    raceBody(fig, J, C, clips, k, gap, closing)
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
    FIGS.mkdir(parents=True, exist_ok=True)
    line = closingLine(R, J)
    fin = frame(None, J, C, clips, gap=True, closing=line)
    fin.savefig(FIGS / f"{STEM}.png", dpi=200)
    plt.close(fin)
    last = grab(frame(None, J, C, clips, gap=True, closing=line))
    raceK = [0.0, *[float(x) for x in np.arange(RACE_STEP_YD, fsf.FORTY + 1e-9, RACE_STEP_YD)]]  # drawn together by distance, no clock
    imgs = [grab(frame(k, J, C, clips)) for k in raceK]
    imgs.append(grab(frame(None, J, C, clips, gap=True)))
    durs = [RACE_FRAME_MS] * len(raceK) + [HOLD_RACE_MS]
    durs[0] = 1000
    imgs.append(last)
    durs.append(HOLD_END_MS)
    sheet = Image.new("RGB", (imgs[0].width, imgs[0].height * 2))
    sheet.paste(imgs[-2], (0, 0))
    sheet.paste(last, (0, imgs[0].height))
    pal = sheet.quantize(colors=48, method=Image.Quantize.MEDIANCUT)
    frames = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in imgs]
    p = FIGS / f"{STEM}.gif"
    frames[0].save(p, save_all=True, append_images=frames[1:], duration=durs, loop=0, optimize=True, disposal=1)
    print(f"{p.name} {p.stat().st_size / 1e6:.2f} MB, {len(frames)} frames, {sum(durs) / 1000:.1f} s, {Image.open(p).size}")


if __name__ == "__main__":
    main()
