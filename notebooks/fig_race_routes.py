"""Figure 1 (file f1_race_routes): the same-forty race, then one dot per vertical route at its peak speed (GIF + final-frame PNG).
Post-lock, exploratory. Every number is read from results/ (same-forty-pair.json, same-forty-clips.json, hero-routes.json `peak_dots`, speed-carry.json).
Reuses the clip loaders of fig_same_forty.py (which is not modified).

Beat 1: the race (real time, same clips as f6_same_forty), ending on the labelled peak gap.
Beat 2: a McMillan row and a Thrash row of dots (peak raw speed of each vertical route in the Speed Carry set, the per-route values behind the Sunday
outcome), each mean with its 95% game-bootstrap interval, and the average WR peak as a reference line. Close: the Sunday difference and the Speed Carry r.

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
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from PIL import Image

from bowl import style as S
from bowl.paths import resultsDir

FIGS = resultsDir() / "figures"
STEM = "f1_race_routes"
W, H, DPI = 7.0, 8.0, 100  # 700 x 800 px
DT = fq.DT_S
STRIDE = 2  # every second 10 Hz frame, each shown for 2 x 0.1 s, so playback stays in real time
ROLES = ("faster_clip", "slower_clip")
STYLE = fsf.STYLE
FS = 11
HOLD_RACE_MS, HOLD_END_MS = 1500, 4500
DOT_STEPS, DOT_FRAME_MS = 4, 150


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


def raceBody(fig: Figure, J: dict[str, Any], C: dict[str, Any], clips: dict[str, dict[str, np.ndarray]], k: int | None, gap: bool) -> None:
    P = J["pick"]
    pk = {r: c["top"] for r, c in clips.items()}
    txt(fig, 0.14, 0.72, f"Jalen McMillan ran the forty in {P['faster_clip']['official_forty_s']:.2f} s and Jamari Thrash in "
        f"{P['slower_clip']['official_forty_s']:.2f} s.\nOne Combine clip each: speed against yards run (10 frames a second).", color=S.REFERENCE)
    zoom = axT(fig, 0.75, 1.55, 6.0, 1.35)
    main = axT(fig, 0.75, 3.2, 6.0, 2.4)
    for a in (zoom, main):
        a.set_xlim(0, 41)
        a.axvline(fsf.FORTY, color=S.INK, lw=1.0, zorder=0)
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
        kk = len(c["d"]) - 1 if k is None else min(k, len(c["d"]) - 1)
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
    txt(fig, 0.14, 6.55, "Each clip is the attempt nearest that player's mean top speed; its 40 yd time is not the official one.\n"
        f"Mean top-speed gap over all forty attempts: {P['top_speed_gap_ydps']:.2f} yd/s.\n"
        "Sources: results/same-forty-pair.json, results/same-forty-clips.json. Post-lock, exploratory, descriptive.", color=S.REFERENCE)


ROWS = {"faster_clip": 1.0, "slower_clip": 0.0}


def dotsData(R: dict[str, Any]) -> dict[str, Any]:
    return R["peak_dots"]


def titleText(P: dict[str, Any]) -> str:
    d = P["difference_faster_minus_slower_ydps"]
    wr = P["wr_average_peak"]["mean_peak_ydps"]
    lo = P["players"]["slower_clip"]["mean_peak_ydps"] < wr
    assert d["ci95_game_bootstrap"][0] > 0 and lo, "title text assumes the raw-peak difference excludes 0 and Thrash sits below the WR average"
    return (f"Same forty, different top speed. On Sunday vertical routes, the faster clip's player\n"
            f"peaks {d['point']:.1f} yd/s higher on average, and the slower clip's sits below the average WR")


def dotsBody(fig: Figure, J: dict[str, Any], P: dict[str, Any], frac: dict[str, float], showMean: dict[str, bool], showWr: bool, final: bool, sc: dict[str, Any]) -> None:
    """frac[role] = share of that row's dots drawn so far (0..1), in a fixed random order; showMean[role]: its mean and interval."""
    txt(fig, 0.14, 0.72, "Then Sunday: one dot per vertical route, at its peak speed from the snap to the catch or arrival.\nBar: his mean with a 95% interval over his games.",
        color=S.REFERENCE)
    ax = axT(fig, 1.55, 1.75, 5.25, 2.9)
    ax.set_xlim(5.0, 11.0)
    ax.set_ylim(-0.75, 1.75)
    ax.set_yticks([])
    for sp_ in ("left", "right", "top"):
        ax.spines[sp_].set_visible(False)
    ax.tick_params(labelsize=FS)
    ax.grid(axis="x", color=S.RULE, lw=0.6, zorder=0)
    ax.set_xlabel("peak speed on a vertical route (yd/s)", fontsize=FS, labelpad=3)
    wr = P["wr_average_peak"]
    if showWr:
        ax.axvline(wr["mean_peak_ydps"], color=S.INK, lw=1.6, ls=(0, (1.2, 2.0)), zorder=2)
        ax.text(wr["mean_peak_ydps"] + 0.06, 1.72, f"average WR peak\n{wr['mean_peak_ydps']:.1f} yd/s", ha="left", va="top", fontsize=FS, color=S.INK, linespacing=1.1)
    for role, y in ROWS.items():
        q = P["players"][role]
        col, mk, _ = STYLE[role]
        v = np.array(q["peaks_ydps"])
        rng = np.random.default_rng(20261118 + (0 if role == "faster_clip" else 1))
        jit = rng.uniform(-0.30, 0.30, len(v))
        order = rng.permutation(len(v))
        nShow = int(round(frac[role] * len(v)))
        keep = order[:nShow]
        ax.plot(v[keep], y + jit[keep], ls="none", marker=mk, ms=5.5, mfc=col, mec="white", mew=0.4, alpha=0.55, zorder=3)
        fig.text(0.02, (top(1.75 + 2.9 * (1.75 - y) / 2.5)) / H, q["name"].replace(" ", "\n", 1), ha="left", va="center", fontsize=FS + 1, fontweight="bold", color=S.INK)
        fig.text(0.02, (top(1.75 + 2.9 * (1.75 - y) / 2.5) - 0.50) / H, f"{q['n_routes']} routes,\n{q['n_games']} games", ha="left", va="center", fontsize=FS, color=S.REFERENCE)
        if showMean[role]:
            lo, hi = q["ci95_game_bootstrap"]
            ax.plot([lo, hi], [y - 0.42] * 2, color=col, lw=4.0, solid_capstyle="butt", zorder=4)
            ax.plot([q["mean_peak_ydps"]], [y - 0.42], marker="D", ms=9, mfc=col, mec=S.INK, mew=1.0, zorder=5)
            ax.text(10.95, y - 0.42, f"mean {q['mean_peak_ydps']:.2f}\n({lo:.2f} to {hi:.2f})", ha="right", va="center", fontsize=FS, color=S.INK, linespacing=1.1)
    if final:
        dd = J["show"]["difference_faster_minus_slower"]
        fn, sn = lastName(J["pick"]["faster_clip"]["name"]), lastName(J["pick"]["slower_clip"]["name"])
        txt(fig, 0.14, 5.25, f"On Sunday vertical routes, {fn}'s peaks beat {sn}'s by {dd['point_z']:.2f} of a position\n"
            f"group's spread (95% interval over games: {dd['ci95_game_bootstrap'][0]:.2f} to {dd['ci95_game_bootstrap'][1]:.2f}).\n"
            f"Across all {sc['n']} players, faster Combine receivers reach higher Sunday peaks on\n"
            f"verticals: correlation {sc['r']:.2f} ({sc['r_lo95']:.2f} to {sc['r_hi95']:.2f}).", fontweight="bold")
    body = ("Dots are raw peak speed (yd/s) for every vertical route (go, post, corner, wheel) each player ran in the Speed Carry set; "
            f"the {wr['n_routes']:,} WR routes of {wr['n_players']} players in that set give the average. The {dd_z(J):.2f} is within position and season, "
            "so it is not the raw gap between the bars. Jitter is vertical only. Post-lock, exploratory. "
            "Sources: results/same-forty-pair.json, hero-routes.json, speed-carry.json.")
    txt(fig, 0.14, 6.4, "\n".join(textwrap.wrap(body, 108)), color=S.REFERENCE)


def dd_z(J: dict[str, Any]) -> float:
    return float(J["show"]["difference_faster_minus_slower"]["point_z"])


def frame(beat: int, k: int | None, J: dict[str, Any], C: dict[str, Any], clips: Any, R: dict[str, Any], sc: dict[str, Any], gap: bool = False,
          frac: tuple[float, float] = (0.0, 0.0), means: tuple[bool, bool] = (False, False), showWr: bool = False, final: bool = False) -> Figure:
    fig = plt.figure(figsize=(W, H))
    P = dotsData(R)
    txt(fig, 0.14, 0.08, titleText(P), fontsize=13, fontweight="bold")
    if beat == 1:
        raceBody(fig, J, C, clips, k, gap)
    else:
        dotsBody(fig, J, P, dict(zip(ROLES, frac, strict=True)), dict(zip(ROLES, means, strict=True)), showWr, final, sc)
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
    sc = json.loads((resultsDir() / "speed-carry.json").read_text())["results"]["primary"]
    for r in ROLES:  # the dots are the data behind the stored Sunday outcome
        assert abs(R["peak_dots"]["players"][r]["mean_z_check"] - J["show"]["players"][r]["vertical_peak_outcome_ybar_z"]) < 1e-4
    nRace = max(len(c["d"]) for c in clips.values())
    FIGS.mkdir(parents=True, exist_ok=True)
    fin = frame(2, None, J, C, clips, R, sc, frac=(1, 1), means=(True, True), showWr=True, final=True)
    fin.savefig(FIGS / f"{STEM}.png", dpi=200)
    plt.close(fin)
    last = grab(frame(2, None, J, C, clips, R, sc, frac=(1, 1), means=(True, True), showWr=True, final=True))
    raceK = list(range(0, nRace, STRIDE))
    imgs = [grab(frame(1, k, J, C, clips, R, sc)) for k in raceK]
    imgs.append(grab(frame(1, None, J, C, clips, R, sc, gap=True)))
    durs = [int(DT * 1000 * STRIDE)] * len(raceK) + [HOLD_RACE_MS]
    durs[0] = 1000
    nPre = len(imgs)
    imgs.append(grab(frame(2, None, J, C, clips, R, sc, showWr=True)))
    durs.append(500)
    for row in range(2):  # one row at a time: dots in chunks, then its mean and interval
        for i in range(1, DOT_STEPS + 1):
            fr = [1.0 if row == 1 and j == 0 else 0.0 for j in range(2)]
            fr[row] = i / DOT_STEPS
            m = (row == 1, False)
            imgs.append(grab(frame(2, None, J, C, clips, R, sc, frac=(fr[0], fr[1]), means=m, showWr=True)))
            durs.append(DOT_FRAME_MS)
        imgs.append(grab(frame(2, None, J, C, clips, R, sc, frac=(1, 1.0 if row == 1 else 0.0), means=(True, row == 1), showWr=True)))
        durs.append(700)
    imgs.append(last)
    durs.append(HOLD_END_MS)
    sheet = Image.new("RGB", (imgs[0].width, imgs[0].height * 2))
    sheet.paste(imgs[nPre - 1], (0, 0))
    sheet.paste(last, (0, imgs[0].height))
    pal = sheet.quantize(colors=48, method=Image.Quantize.MEDIANCUT)
    frames = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in imgs]
    p = FIGS / f"{STEM}.gif"
    frames[0].save(p, save_all=True, append_images=frames[1:], duration=durs, loop=0, optimize=True, disposal=1)
    print(f"{p.name} {p.stat().st_size / 1e6:.2f} MB, {len(frames)} frames, {sum(durs) / 1000:.1f} s, {Image.open(p).size}")


if __name__ == "__main__":
    main()
