"""Figure 1 (file f1_race_routes): the same-forty race, then one TYPICAL go route per player side by side (GIF + final-frame PNG).
Every number is read from results/ (same-forty-pair.json, same-forty-clips.json, hero-routes.json `late_throw_routes` and
`wr_route_average_by_type`, speed-carry.json). Reuses the clip loaders of fig_same_forty.py (which is not modified).

Beat 1: the race (real time, same clips as f6_same_forty), ending on the gap between the two peaks.
Beat 2: two columns (McMillan | Thrash): the tracked path draws in (lane, throw marker), with his speed by yards run against the dotted average WR go
route; peak marked, his median vertical peak noted. Each route is the one picked by hero_routes.selectTypical. Close: the Sunday difference and the Speed Carry r.

Beat 3 (ghost): McMillan's targeted late-throw rep (results/hero-routes.json `ghost_targeted`, Rule D), zoom view only, from his 95% frame to the ball's arrival: a ghost
with Thrash's clip speed (an expected gap, not an observed one) falls behind, with a live yards counter; the final frame holds. Also saved as f1_ghost.png / .svg.

CLI: python notebooks/fig_race_routes.py   (writes results/figures/f1_race_routes.gif / .png)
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
GHOST_FRAME_MS, HOLD_GHOST_MS = 130, 5500  # one frame per 10 Hz sample, shown at 0.77x real time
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


def raceBody(fig: Figure, J: dict[str, Any], C: dict[str, Any], clips: dict[str, dict[str, np.ndarray]], xProg: float | None, gap: bool) -> None:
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
        zoom.text(11.3, (hi + lo) / 2, "gap between the two peaks", ha="left", va="center", fontsize=FS, fontweight="bold", color=S.INK)
    txt(fig, 0.14, 6.55, "Each clip is the attempt nearest that player's mean top speed. Tracked clips are timed differently from the\n"
        "official forty, so they are drawn by distance, not raced on a clock.\n"
        "Sources: results/same-forty-pair.json, results/same-forty-clips.json.", color=S.REFERENCE)


def sundayBody(fig: Figure, R: dict[str, Any], J: dict[str, Any]) -> None:
    """Final frame: each player's average vertical peak on Sunday (95% game-bootstrap interval), the WR average as a reference line."""
    PD = R["peak_dots"]
    txt(fig, 0.14, 0.72, "Sunday: average peak speed on every vertical route (go, post, corner, wheel),\nwith the 95% interval from resampling his games.", color=S.REFERENCE)
    ax = axT(fig, 0.95, 1.7, 5.8, 3.9)
    ax.grid(axis="y", color=S.RULE, lw=0.6, zorder=0)
    ax.tick_params(labelsize=FS)
    ax.set_xlim(-1.1, 2.7)
    ax.set_ylim(7.0, 8.2)
    ax.set_yticks([7.0, 7.5, 8.0])
    ax.set_ylabel("average peak speed (yd/s)", fontsize=FS)
    xs = {}
    for i, role in enumerate(ROLES):
        d = PD["players"][role]
        col, mk, ls = STYLE[role]
        lo, hi = d["ci95_game_bootstrap"]
        xs[role] = i * 1.6
        ax.errorbar([xs[role]], [d["mean_peak_ydps"]], yerr=[[d["mean_peak_ydps"] - lo], [hi - d["mean_peak_ydps"]]], color=col, ecolor=col, elinewidth=2.4, capsize=7, capthick=2.4, marker=mk, ms=11, mec="white", mew=1, ls="", zorder=4)
        ax.text(xs[role] + (-0.12 if i == 0 else 0.12), d["mean_peak_ydps"] + (0.12 if i == 0 else 0.0), f"{d['mean_peak_ydps']:.2f}\n[{lo:.2f}, {hi:.2f}]", ha="right" if i == 0 else "left", va="center", fontsize=FS, color=S.INK)
    ax.set_xticks([0, 1.6])
    ax.set_xticklabels([f"{lastName(PD['players'][r]['name'])}\n{PD['players'][r]['n_routes']} routes, {PD['players'][r]['n_games']} games" for r in ROLES], fontsize=FS)
    wr = PD["wr_average_peak"]["mean_peak_ydps"]
    ax.axhline(wr, color=S.REFERENCE, lw=1.4, ls=":", zorder=2)
    ax.text(2.68, wr, f"average WR: {wr:.2f}", ha="right", va="bottom", fontsize=FS, color=S.REFERENCE)
    d = PD["difference_faster_minus_slower_ydps"]
    lo, hi = d["ci95_game_bootstrap"]
    ax.annotate("", xy=(0.5, PD["players"]["faster_clip"]["mean_peak_ydps"]), xytext=(0.5, PD["players"]["slower_clip"]["mean_peak_ydps"]), arrowprops={"arrowstyle": "<->", "color": S.INK, "lw": 1.6, "shrinkA": 0, "shrinkB": 0})
    ax.text(0.5, PD["players"]["slower_clip"]["mean_peak_ydps"] - 0.1, f"{lastName(PD['players']['faster_clip']['name'])} {d['point']:.2f} yd/s\nhigher ({lo:.2f} to {hi:.2f})", ha="center", va="top", fontsize=FS, fontweight="bold", color=S.INK)
    exp = float(json.loads((resultsDir() / "clip-edge-yards.json").read_text())["sunday_yards"]["mcmillan_thrash"]["sunday_peak_diff_ydps"])
    base = PD["players"]["slower_clip"]["mean_peak_ydps"]
    ax.annotate("", xy=(1.12, base + exp), xytext=(1.12, base), arrowprops={"arrowstyle": "<->", "color": S.REFERENCE, "lw": 1.6, "shrinkA": 0, "shrinkB": 0})
    ax.plot([1.04, 1.20], [base + exp] * 2, color=S.REFERENCE, lw=2.4, zorder=5)
    ax.text(1.12, base + exp + 0.03, f"expected from\nhis clip: {exp:.2f}", ha="center", va="bottom", fontsize=FS, color=S.REFERENCE)
    txt(fig, 0.14, 7.2, "Source: results/hero-routes.json, results/clip-edge-yards.json.", color=S.REFERENCE)


def ghostBody(fig: Figure, R: dict[str, Any], k: int | None) -> None:
    """Zoom view of the targeted rep, camera on him (him at 0, yards behind him to the left, same scale both ways), from his first frame at 95% of his peak to the
    ball's arrival. k is the frame index; None is the final frame (arrival). The ghost's gap is the live counter."""
    G = R["ghost_targeted"]
    P = G["pick"]
    k95, d, dt = G["k95"], G["d_ydps"], G["dt_s"]
    x, y, gx, gy = (np.array(G[n]) for n in ("x", "y", "ghost_x", "ghost_y"))
    ang = float(np.arctan2(np.mean(np.diff(y)[k95:]), np.mean(np.diff(x)[k95:])))  # his mean heading from the 95% frame; the view is rotated so he runs to the right
    c, s_ = np.cos(-ang), np.sin(-ang)
    rot = lambda a, b: (c * a - s_ * b, s_ * a + c * b)  # noqa: E731
    u, v = rot(x, y)
    gu, gv = rot(gx, gy)
    kk = len(x) - 1 if k is None else k
    gap = d * dt * max(kk - k95, 0)
    assert abs(d * dt * (len(x) - 1 - k95) - G["ground_gap_at_arrival_yd"]) < 1e-3
    col, mk, _ = STYLE["faster_clip"]
    gcol = STYLE["slower_clip"][0]
    txt(fig, 0.14, 0.72, f"{lastName(P['name'])}, {P['season']} week {P['week']} vs {P['opponent']}, {P['route'].lower()} route. The pass was thrown to him at {P['t_forward_s']:.1f} s and\n"
        f"arrived at {P['t_arrived_s']:.1f} s. The ghost matches his speed to {G['t95_s']:.1f} s, then runs {d:.2f} yd/s slower.", color=S.REFERENCE)
    ax = axT(fig, 0.75, 1.75, 6.0, 4.0)
    ax.set_facecolor(FIELD)
    ax.set_xlim(-1.3, 0.2)
    ax.set_ylim(-0.5, 0.5)
    ax.set_aspect("equal", adjustable="box")
    ax.set_yticks([])
    ax.set_xticks([-1.0, -0.75, -0.5, -0.25, 0.0])
    ax.set_xticklabels(["1.0", "0.75", "0.5", "0.25", "him"])
    ax.tick_params(labelsize=FS)
    ax.set_xlabel("yards behind him along his path (same scale both ways)", fontsize=FS, labelpad=2)
    ax.axvline(0.0, color=S.INK, lw=1.0, ls=":", zorder=1)
    if kk >= k95:
        sl = slice(k95, kk + 1)
        ax.plot(u[sl] - u[kk], v[sl] - v[kk], color=col, lw=2.6, zorder=3)
        ax.plot(gu[sl] - u[kk], gv[sl] - v[kk], color=gcol, lw=1.4, ls=(0, (4, 2)), zorder=2)
    gxk, gyk = gu[kk] - u[kk], gv[kk] - v[kk]
    ax.plot([gxk], [gyk], marker="o", ms=22, mfc="none", mec=gcol, mew=2.4, zorder=4)
    ax.plot([0.0], [0.0], marker=mk, ms=12, color=col, mec="white", mew=1.0, zorder=5)
    yb = -0.14
    if gap > 0.02:
        ax.annotate("", xy=(0.0, yb), xytext=(gxk, yb), arrowprops={"arrowstyle": "<->", "color": S.INK, "lw": 1.8, "shrinkA": 0, "shrinkB": 0})
    ax.text(-1.27, -0.27, f"gap: {gap:.2f} yd", ha="left", va="top", fontsize=15, fontweight="bold", color=S.INK)
    ax.text(-1.27, -0.37, f"{(kk * dt):.1f} s after the snap", ha="left", va="top", fontsize=FS, color=S.INK)
    ax.text(0.185, 0.46, f"{lastName(P['name'])}", ha="right", va="top", fontsize=FS, color=S.INK)
    ax.text(min(gxk - 0.06, -0.15), 0.25, "same forty, Thrash's clip speed (expected)" if gap > 0.1 else "", ha="right", va="bottom", fontsize=FS, color=S.INK)
    if k is None:
        ax.text(0.185, 0.38, "ball arrives", ha="right", va="top", fontsize=FS, fontweight="bold", color=S.INK)
    txt(fig, 0.14, 7.2, "Source: results/hero-routes.json, results/clip-edge-yards.json.", color=S.REFERENCE)


def ghostTitle(R: dict[str, Any]) -> str:
    G = R["ghost_targeted"]
    return (f"At the ball's arrival, a receiver with Thrash's clip speed\nwould be {G['ground_gap_at_arrival_yd']:.2f} yd behind {lastName(G['pick']['name'])} (expected)")


def titleText(J: dict[str, Any]) -> str:
    P = J["pick"]
    return (f"Same official forty, {P['faster_clip']['official_forty_s']:.2f} s and {P['slower_clip']['official_forty_s']:.2f} s:\n"
            f"{lastName(P['faster_clip']['name'])} still tops out {P['top_speed_gap_ydps']:.2f} yd/s faster over all forty attempts")


def frame(k: float | None, J: dict[str, Any], C: dict[str, Any], clips: Any, gap: bool = False, R: dict[str, Any] | None = None, ghost: int | None | str = "off") -> Figure:
    fig = plt.figure(figsize=(W, H))
    if ghost != "off":
        txt(fig, 0.14, 0.08, ghostTitle(R), fontsize=13, fontweight="bold")
        ghostBody(fig, R, ghost)  # type: ignore[arg-type]
        return fig
    txt(fig, 0.14, 0.08, titleText(J), fontsize=13, fontweight="bold")
    if R is not None:
        sundayBody(fig, R, J)
    else:
        raceBody(fig, J, C, clips, k, gap)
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
    fin = frame(None, J, C, clips, R=R)
    fin.savefig(FIGS / f"{STEM}.png", dpi=200)
    plt.close(fin)
    last = grab(frame(None, J, C, clips, R=R))
    raceK = [0.0, *[float(x) for x in np.arange(RACE_STEP_YD, fsf.FORTY + 1e-9, RACE_STEP_YD)]]  # drawn together by distance, no clock
    imgs = [grab(frame(k, J, C, clips)) for k in raceK]
    imgs.append(grab(frame(None, J, C, clips, gap=True)))
    durs = [RACE_FRAME_MS] * len(raceK) + [HOLD_RACE_MS]
    durs[0] = 1000
    imgs.append(last)
    durs.append(HOLD_END_MS)
    G = R["ghost_targeted"]
    nG = len(G["x"])
    firstGhost = len(imgs)
    for kg in range(G["k95"], nG - 1):
        imgs.append(grab(frame(None, J, C, clips, R=R, ghost=kg)))
        durs.append(GHOST_FRAME_MS)
    gfin = frame(None, J, C, clips, R=R, ghost=None)
    for ext in ("png", "svg"):
        gfin.savefig(FIGS / f"f1_ghost.{ext}", dpi=200)
    imgs.append(grab(gfin))
    durs.append(HOLD_GHOST_MS)
    sheet = Image.new("RGB", (imgs[0].width, imgs[0].height * 3))
    sheet.paste(imgs[firstGhost + (nG - 1 - G["k95"]) // 2], (0, 0))
    sheet.paste(last, (0, imgs[0].height))
    sheet.paste(imgs[-1], (0, imgs[0].height * 2))
    pal = sheet.quantize(colors=48, method=Image.Quantize.MEDIANCUT)
    frames = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in imgs]
    p = FIGS / f"{STEM}.gif"
    frames[0].save(p, save_all=True, append_images=frames[1:], duration=durs, loop=0, optimize=True, disposal=1)
    print(f"{p.name} {p.stat().st_size / 1e6:.2f} MB, {len(frames)} frames, {sum(durs) / 1000:.1f} s, {Image.open(p).size}")


if __name__ == "__main__":
    main()
