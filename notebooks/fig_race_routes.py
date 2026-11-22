"""Figure 1 (file f1_race_routes): the same-forty race, then one TYPICAL go route per player side by side (GIF + final-frame PNG).
Post-lock, exploratory. Every number is read from results/ (same-forty-pair.json, same-forty-clips.json, hero-routes.json `typical_routes` and
`wr_go_average`, speed-carry.json). Reuses the clip loaders of fig_same_forty.py (which is not modified).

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
W, H, DPI = 7.0, 8.4, 100  # 700 x 840 px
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
        zoom.text(11.3, lo - 0.04, f"peak gap, these clips: {hi - lo:.2f} yd/s", ha="left", va="top", fontsize=FS, fontweight="bold", color=S.INK)
    txt(fig, 0.14, 6.55, "Each clip is the attempt nearest that player's mean top speed. Tracked clips are timed differently from the\n"
        "official forty, so they are drawn by distance, not raced on a clock. "
        f"Mean top-speed gap over all forty attempts: {P['top_speed_gap_ydps']:.2f} yd/s.\n"
        "Sources: results/same-forty-pair.json, results/same-forty-clips.json. Post-lock, exploratory, descriptive.", color=S.REFERENCE)


def routeData(R: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Per role: his typical rep's up/lat path (yards from the snap), distance run, speed, throw and peak frames."""
    allReps = fm.buildReps()[0]
    out: dict[str, dict[str, Any]] = {}
    for role in ROLES:
        t = R["typical_routes"][role]
        rep = next(r for r in allReps if r.nfl_id == t["nfl_id"] and r.play == (t["game_id"], t["play_id"]))
        paths, plays = fc.loadTracking([rep])
        key = fc.repKey(rep)
        path, play = paths[key], plays[key]
        own = play["yardline_number"] if play["yardline_side"] == play["possession_team"] else 100 - play["yardline_number"]
        right = play["play_direction"] == "right"
        los, sign = (10 + own, 1.0) if right else (110 - own, -1.0)
        n = len(rep.game_speed)
        up, lat = sign * (path["x"][:n] - los), -sign * path["y"][:n]
        lat = lat - lat[0]
        dg = fq.cumDist(rep.game_speed)
        s = np.asarray(rep.game_speed, float)
        assert abs(float(s.max()) - t["peak_game_speed_ydps"]) < 1e-3 and abs(float(dg[-1]) - t["yards_run_to_arrival"]) < 0.01
        kFwd = min(int(round(rep.t_forward / DT)), n - 1)
        out[role] = {"n": n, "up": up, "lat": lat, "d": dg, "s": s, "kFwd": kFwd, "kPeak": int(np.argmax(s))}
    return out


NEAR_MEDIAN_YDPS = 0.3  # a pick whose peak is farther than this from his median is said to be (title and header)


def offMedian(t: dict[str, Any]) -> str:
    d = t["peak_minus_median_ydps"]
    return "" if abs(d) <= NEAR_MEDIAN_YDPS else f", {abs(d):.1f} {'above' if d > 0 else 'below'} his median"


def titleText(R: dict[str, Any]) -> str:
    t = R["typical_routes"]
    a, b = t["faster_clip"], t["slower_clip"]
    same = a["route"] == b["route"]
    second = f"{lastName(b['name'])}'s at {b['peak_vmax_route_ydps']:.1f}" if same else f"{lastName(b['name'])}'s typical {b['route'].lower()} route at {b['peak_vmax_route_ydps']:.1f}"
    near = all(abs(x["peak_minus_median_ydps"]) <= NEAR_MEDIAN_YDPS for x in (a, b))
    tail = " (each at his own median)" if near else "".join(f" ({lastName(x['name'])}: {offMedian(x)[2:]})" for x in (a, b) if offMedian(x))
    return (f"Same forty. On Sunday, {lastName(a['name'])}'s typical {a['route'].lower()} route peaks at {a['peak_vmax_route_ydps']:.1f} yd/s,\n"
            f"{second}{tail}")


def routesBody(fig: Figure, J: dict[str, Any], R: dict[str, Any], D: dict[str, dict[str, Any]], k: int | None, final: bool, sc: dict[str, Any]) -> None:
    txt(fig, 0.14, 0.72, "Then Sunday: one typical vertical route each. The tracked path, then his speed against the average WR\nroute of the same type at the same yards run.", color=S.REFERENCE)
    avgs = {r: R["wr_route_average_by_type"][R["typical_routes"][r]["route"]] for r in ROLES}
    upMax = max(float(D[r]["up"].max()) for r in ROLES) + 3
    xMax = max(float(D[r]["d"][-1]) for r in ROLES) + 1
    yMax = max(max(float(D[r]["s"].max()) for r in ROLES), max(float(np.max(np.array(avgs[r]["mean_speed_ydps"])[np.array(avgs[r]["yards_centre"]) <= xMax])) for r in ROLES)) + 2.6
    colW, colL = 2.95, (0.62, 3.95)
    for j, role in enumerate(ROLES):
        d, (col, mk, ls) = D[role], STYLE[role]
        t = R["typical_routes"][role]
        avg = avgs[role]
        ax_, ay = np.array(avg["yards_centre"]), np.array(avg["mean_speed_ydps"])
        l = colL[j]
        txt(fig, l - 0.35, 1.2, t["name"], fontweight="bold", fontsize=12)
        txt(fig, l - 0.35, 1.45, f"{t['route'].lower()} route, {t['season']} week {t['week']} vs {t['opponent']}, thrown " + ("to him" if t["targeted"] else "elsewhere") +
            f"\ntypical: peak {t['peak_vmax_route_ydps']:.1f} yd/s, his median {t['his_median_vertical_peak_ydps']:.1f}"
            + ("\nball out before he could reach top speed" if t["ball_out_before_he_could_reach_top_speed"] else ""))
        kk = d["n"] - 1 if k is None else min(k, d["n"] - 1)
        lane = axT(fig, l, 2.3, colW, 1.45)
        lane.set_facecolor(FIELD)
        half = upMax * colW / 1.5 / 2
        lane.set_xlim(-half, half)
        lane.set_ylim(min(-4.5, min(float(D[r]["up"].min()) for r in ROLES) - 1.5), upMax)
        for yd in range(10, int(upMax), 10):
            lane.axhline(yd, color="white", lw=1.4, zorder=0)
            lane.text(half - 0.4, yd + 0.4, f"{yd} yd", ha="right", va="bottom", fontsize=FS, color=S.REFERENCE)
        lane.axhline(0, color=S.INK, lw=1.6)
        lane.plot(d["lat"], d["up"], color=S.RULE, lw=1.2, zorder=1)
        lane.plot(d["lat"][: kk + 1], d["up"][: kk + 1], color=col, lw=2.8, ls=ls, zorder=2)
        if kk >= d["kFwd"]:
            lane.plot([d["lat"][d["kFwd"]]], [d["up"][d["kFwd"]]], marker="D", ms=6, color=S.INK, zorder=4)
            lane.text(d["lat"][d["kFwd"]] + 1.2, d["up"][d["kFwd"]], "throw", fontsize=FS, va="center", ha="left", color=S.INK)
        lane.plot([d["lat"][kk]], [d["up"][kk]], marker=mk, ms=9, color=col, mec="white", mew=1.2, zorder=5)
        lane.set_xticks([])
        lane.set_yticks([])
        for sp in lane.spines.values():
            sp.set_visible(False)
        a = axT(fig, l, 3.95, colW, 1.75)
        a.set_xlim(0, xMax)
        a.set_ylim(0, yMax)
        a.set_xticks(range(0, int(xMax), 10))
        a.tick_params(labelsize=FS)
        a.grid(axis="y", color=S.RULE, lw=0.6, zorder=0)
        a.set_xlabel("yards run since the snap", fontsize=FS, labelpad=2)
        if j == 0:
            a.set_ylabel("speed (yd/s)", fontsize=FS)
        else:
            a.tick_params(labelleft=False)
        m = ax_ <= xMax
        a.plot(ax_[m], ay[m], color=S.INK, lw=1.6, ls=(0, (1.2, 2.0)), zorder=2)
        a.plot(d["d"][: kk + 1], d["s"][: kk + 1], color=col, lw=2.8, ls=ls, zorder=3)
        a.plot([d["d"][kk]], [d["s"][kk]], marker=mk, ms=7, color=col, mec="white", mew=0.8, zorder=5)
        if kk >= d["kPeak"]:
            pk = float(d["s"][d["kPeak"]])
            a.plot([d["d"][d["kPeak"]]], [pk], marker="*", ms=14, color=col, mec=S.INK, mew=1.0, zorder=6)
            a.annotate(f"peak {pk:.1f}", xy=(d["d"][d["kPeak"]], pk), xytext=(d["d"][d["kPeak"]] + 1.0, pk + 1.0), fontsize=FS, color=S.INK, ha="left", va="bottom",
                       arrowprops={"arrowstyle": "-", "color": S.INK, "lw": 0.8})
        a.text(xMax - 0.3, 0.3, f"dotted: average WR {t['route'].lower()} route", ha="right", va="bottom", fontsize=FS, color=S.INK)
    if final:
        dd = J["show"]["difference_faster_minus_slower"]
        fn, sn = lastName(J["pick"]["faster_clip"]["name"]), lastName(J["pick"]["slower_clip"]["name"])
        txt(fig, 0.14, 6.25, f"On Sunday vertical routes, {fn}'s peaks beat {sn}'s by {dd['point_z']:.2f} of a position\n"
            f"group's spread (95% interval over games: {dd['ci95_game_bootstrap'][0]:.2f} to {dd['ci95_game_bootstrap'][1]:.2f}).\n"
            f"Across all {sc['n']} players, faster Combine receivers reach higher Sunday peaks on\n"
            f"verticals: correlation {sc['r']:.2f} ({sc['r_lo95']:.2f} to {sc['r_hi95']:.2f}).", fontweight="bold")
    na = ", ".join(f"{a['n_routes']:,} {a['route'].lower()}" for a in {avgs[r]["route"]: avgs[r] for r in ROLES}.values())
    body = ("Each route is the player's vertical route with a peak nearest his median: a typical rep, picked by rule. "
            f"Dotted: all WR routes of that type in the Speed Carry set ({na}). Routes play at 3x. Post-lock, exploratory. "
            "Sources: results/same-forty-pair.json, hero-routes.json, speed-carry.json.")
    txt(fig, 0.14, 7.25, "\n".join(textwrap.wrap(body, 108)), color=S.REFERENCE)


def frame(beat: int, k: float | None, J: dict[str, Any], C: dict[str, Any], clips: Any, R: dict[str, Any], D: Any, sc: dict[str, Any], gap: bool = False,
          final: bool = False) -> Figure:
    fig = plt.figure(figsize=(W, H))
    txt(fig, 0.14, 0.08, titleText(R), fontsize=13, fontweight="bold")
    if beat == 1:
        raceBody(fig, J, C, clips, k, gap)
    else:
        routesBody(fig, J, R, D, k, final, sc)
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
    D = routeData(R)
    assert all(not t["fallback_fired"] and t["snap_speed_ydps"] < 1.0 for t in R["typical_routes"].values()), "footer assumes both picks start from a stance"
    nRoute = max(d["n"] for d in D.values())
    FIGS.mkdir(parents=True, exist_ok=True)
    fin = frame(2, None, J, C, clips, R, D, sc, final=True)
    fin.savefig(FIGS / f"{STEM}.png", dpi=200)
    plt.close(fin)
    last = grab(frame(2, None, J, C, clips, R, D, sc, final=True))
    raceK = [0.0, *[float(x) for x in np.arange(RACE_STEP_YD, fsf.FORTY + 1e-9, RACE_STEP_YD)]]  # drawn together by distance, no clock
    laneK = list(range(0, nRoute, LANE_STRIDE))
    imgs = [grab(frame(1, k, J, C, clips, R, D, sc)) for k in raceK]
    imgs.append(grab(frame(1, None, J, C, clips, R, D, sc, gap=True)))
    durs = [RACE_FRAME_MS] * len(raceK) + [HOLD_RACE_MS]
    durs[0] = 1000
    nPre = len(imgs)
    imgs += [grab(frame(2, k, J, C, clips, R, D, sc)) for k in laneK]
    durs += [LANE_FRAME_MS] * len(laneK)
    imgs.append(grab(frame(2, None, J, C, clips, R, D, sc)))
    durs.append(HOLD_ROUTE_MS)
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
