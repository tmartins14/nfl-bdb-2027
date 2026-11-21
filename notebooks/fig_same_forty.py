"""Figure 6: "Same stopwatch, different clip" (GIF + final-frame PNG). Post-lock, exploratory, descriptive.

Every number is read from results/same-forty-pair.json (the `pick` and `show` blocks) or from the two chosen Combine
clips (combine_tracking.csv, through bowl.paths.rawDataDir()). Nothing is computed that the JSON already holds; the
clips' tracked time to 40 yd is checked against the JSON, not re-derived into a new number.

CLI:  python notebooks/fig_same_forty.py
"""

import io
import json
import os
import sys
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import polars as pl
import same_forty_pair as sfp
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
from PIL import Image

from bowl import style as S
from bowl.paths import rawDataDir, resultsDir

FIGS = resultsDir() / "figures"
DT = sfp.DT
FIELD = "#F4F5F2"
W, H, DPI = 12.0, 6.75, 80  # 960 x 540
FAST_COL, SLOW_COL = S.GAME, S.REFERENCE  # neutral grey: orange means "behind pace" in the house style
FORTY = 40.0
TITLE = "Same stopwatch, different clip"


def loadJson() -> dict[str, Any]:
    return json.loads((resultsDir() / "same-forty-pair.json").read_text())


def loadClip(p: dict[str, Any]) -> dict[str, np.ndarray]:
    """The chosen attempt: frames from the run start to the first frame at >= 40 yd. d = yards along x, s = speed (yd/s)."""
    ch = p["chosen_attempt"]
    g = (pl.read_csv(rawDataDir() / "combine_tracking.csv", null_values=["NA"],
                     columns=["nfl_id", "entity_type", "event_id", "attempt", "time", "s", "x"])
         .filter((pl.col("nfl_id") == p["nfl_id"]) & (pl.col("entity_type") == "PLAYER")
                 & (pl.col("event_id") == ch["event_id"]) & (pl.col("attempt") == ch["attempt"])).sort("time"))
    s, x = g["s"].to_numpy().astype(float), g["x"].to_numpy().astype(float)
    i0 = sfp.runStartIndex(s)
    assert i0 is not None
    t40, short = sfp.timeToForty(x, i0)
    assert not short and abs(t40 - ch["tracked_time_to_40yd_s"]) < 5e-4, "clip does not match the pick file"
    d = np.abs(x[i0:] - x[i0])
    n = int(np.argmax(d >= FORTY)) + 1
    return {"d": np.minimum(d[:n], FORTY), "s": s[i0:][:n]}


def laneAxes(fig: Figure, rect: tuple[float, float, float, float]) -> Any:
    ax = fig.add_axes(rect)
    ax.set_facecolor(FIELD)
    ax.set_xlim(-1.5, 42)
    ax.set_ylim(-1, 1)
    for yd in range(0, 41, 10):
        ax.axvline(yd, color="white", lw=1.4, zorder=0)
    ax.axvline(FORTY, color=S.INK, lw=1.6)
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)
    return ax


def drawFrame(k: int | None, J: dict[str, Any], clips: dict[str, dict[str, np.ndarray]], final: bool) -> Figure:
    """k = frame index of the race (None = after the race, both finished). final adds the Sunday panel and sentence."""
    P, SH = J["pick"], J["show"]
    fig = plt.figure(figsize=(W, H))
    S.sentenceTitle(fig, TITLE, "Two receivers, nearly the same official forty, one chosen Combine clip each, raced in real time "
                                "(10 frames a second). Top-down, 40 yd.")
    roles = [("faster_clip", FAST_COL, "o", "-"), ("slower_clip", SLOW_COL, "s", (0, (5, 2)))]
    lanesY = [0.700, 0.545]
    LW, LX = 0.60, 0.04
    sp_ = fig.add_axes((LX + 0.035, 0.215, LW - 0.035, 0.235))
    sp_.set_xlim(-1.5, 42)
    sp_.set_ylim(0, 13.5)
    sp_.axvline(FORTY, color=S.INK, lw=1.0, zorder=0)
    sp_.set_xlabel("yards run", fontsize=9, labelpad=3)
    sp_.set_ylabel("speed (yd/s)", fontsize=9)
    sp_.tick_params(labelsize=8)
    for (role, col, mk, ls), y in zip(roles, lanesY, strict=True):
        p, c = P[role], clips[role]
        n = len(c["d"])
        kk = n - 1 if k is None else min(k, n - 1)
        lane = laneAxes(fig, (LX, y, LW, 0.115))
        lane.plot(c["d"][: kk + 1], np.zeros(kk + 1), color=col, lw=2.4, zorder=2, ls=ls)
        lane.plot([c["d"][kk]], [0], marker=mk, ms=12, color=col, mec="white", mew=1.2, zorder=5)
        lane.text(-1.2, 0.85, p["name"], ha="left", va="top", fontsize=10, fontweight="bold", color=S.INK)
        done = kk >= n - 1
        sp_.plot(c["d"][: kk + 1], c["s"][: kk + 1], color=col, lw=2.4, ls=ls, zorder=3)
        sp_.plot([c["d"][kk]], [c["s"][kk]], marker=mk, ms=7, color=col, mec="white", mew=0.8, zorder=5)
        if done:
            t40 = p["chosen_attempt"]["tracked_time_to_40yd_s"]
            lane.text(39.4, 0.85, f"40 yd at {t40:.2f} s", ha="right", va="top", fontsize=9.5, fontweight="bold", color=S.INK)
        # right column: labels
        yy = y + 0.115
        fig.text(0.665, yy, p["name"], ha="left", va="top", fontsize=11, fontweight="bold", color=S.INK)
        fig.text(0.665, yy - 0.030, f"official forty {p['official_forty_s']:.2f} s", ha="left", va="top", fontsize=9.5, color=S.INK)
        fig.text(0.665, yy - 0.055, f"mean tracked top speed {p['mean_tracked_top_speed_ydps']:.2f} yd/s", ha="left", va="top",
                 fontsize=9.5, color=S.INK)
        fig.text(0.665, yy - 0.080, f"draft pick {p['draft_overall_pick']} (class of {p['class']})", ha="left", va="top",
                 fontsize=9.5, color=S.INK)
        fig.patches.append(Rectangle((0.655, y + 0.005), 0.005, 0.105, transform=fig.transFigure, fc=col, ec="none"))
    for yd, nm in [(0, "start"), (10, "10 yd"), (20, "20 yd"), (30, "30 yd"), (40, "40 yd")]:
        fig.text(LX + LW * (yd + 1.5) / 43.5, 0.525, nm, ha="center", va="top", fontsize=8, color=S.REFERENCE)
    clock = "" if k is None else f"clip time {k * DT:.1f} s"
    if clock:
        fig.text(LX, 0.832, clock, ha="left", va="bottom", fontsize=10, fontweight="bold", color=S.INK)
    fig.text(0.98, 0.012, "real time", ha="right", va="bottom", fontsize=8, color=S.REFERENCE)

    # Sunday panel (final frame only)
    if final:
        ax = fig.add_axes((0.775, 0.262, 0.195, 0.185))
        pl_ = SH["players"]
        ax.set_xlim(-0.8, 0.5)
        ax.set_ylim(-0.4, 2.75)
        ax.axvline(0, color=S.REFERENCE, lw=1.0, ls=(0, (3, 2)))
        for role, col, mk, _ in roles:
            q = pl_[role]
            yv = 1.5 if role == "faster_clip" else 0.0
            lo, hi = q["ybar_ci95_game_bootstrap"]
            ax.plot([lo, hi], [yv, yv], color=col, lw=3.0, solid_capstyle="butt", zorder=2)
            ax.plot([q["vertical_peak_outcome_ybar_z"]], [yv], marker=mk, ms=9, color=col, mec="white", mew=1.0, zorder=3)
            ax.text(0.5, yv + 0.25, f"{q['name']}: {q['vertical_peak_outcome_ybar_z']:+.2f}  [{lo:+.2f}, {hi:+.2f}]\n"
                    f"{q['vertical_routes']} vertical routes", ha="right", va="bottom", fontsize=7.6, color=S.INK,
                    linespacing=1.2, bbox={"fc": "white", "ec": "none", "pad": 1})
        ax.set_yticks([])
        ax.tick_params(labelsize=7.5)
        ax.spines["left"].set_visible(False)
        ax.set_xlabel("0 = average for his position group (units of spread)", fontsize=7.6, labelpad=2)
        fig.text(0.775, 0.472, "Sunday: peak speed on vertical routes\nvs his position group", ha="left", va="bottom",
                 fontsize=9.5, fontweight="bold", color=S.INK, linespacing=1.15)
        dd = SH["difference_faster_minus_slower"]
        fig.text(0.775, 0.178, f"difference (McMillan minus Thrash): {dd['point_z']:+.2f}  [{dd['ci95_game_bootstrap'][0]:+.2f}, "
                               f"{dd['ci95_game_bootstrap'][1]:+.2f}]", ha="left", va="top", fontsize=7.6, color=S.INK)
        fig.text(0.775, 0.154, f"95% intervals: bootstrap over games ({SH['bootstrap']['draws']:,} draws)", ha="left", va="top",
                 fontsize=7.6, color=S.REFERENCE)

    # caption block
    cf = SH["caption_flag"]
    t = cf["tracked_time_to_40yd_s"]
    flag = (f"The chosen attempts' tracked times to 40 yd differ ({t['faster_clip']:.2f} s vs {t['slower_clip']:.2f} s), so "
            "\"the attempt shown may not be the one that set his official time\".")
    y0 = 0.115
    if final:
        fig.text(0.02, y0, SH["sentence"], ha="left", va="top", fontsize=8.0, fontweight="bold", color=S.INK)
    fig.text(0.02, y0 - 0.032, flag, ha="left", va="top", fontsize=8.4, color=S.INK)
    fig.text(0.02, y0 - 0.060, SH["always_added"], ha="left", va="top", fontsize=8.4, color=S.REFERENCE)
    return fig


def grab(f: Figure) -> Image.Image:
    buf = io.BytesIO()
    f.savefig(buf, dpi=DPI, format="png")
    plt.close(f)
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")


def main() -> None:
    S.applyClipboardStyle()
    J = loadJson()
    clips = {r: loadClip(J["pick"][r]) for r in ("faster_clip", "slower_clip")}
    nRace = max(len(c["d"]) for c in clips.values())
    FIGS.mkdir(parents=True, exist_ok=True)

    final = drawFrame(None, J, clips, True)
    final.savefig(FIGS / "f6_same_forty.png", dpi=150)
    final.savefig(FIGS / "f6_same_forty.svg")
    plt.close(final)

    race = [grab(drawFrame(k, J, clips, False)) for k in range(nRace)]
    hold = grab(drawFrame(None, J, clips, False))
    last = grab(drawFrame(None, J, clips, True))
    pal = last.quantize(colors=48, method=Image.Quantize.MEDIANCUT)
    frames = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in race + [hold, last]]
    durs = [int(DT * 1000)] * nRace + [1200, 5000]
    durs[0] = 1000
    p = FIGS / "f6_same_forty.gif"
    frames[0].save(p, save_all=True, append_images=frames[1:], duration=durs, loop=0, optimize=True, disposal=1)
    print(f"{p} {p.stat().st_size / 1e6:.2f} MB, {len(frames)} frames, {Image.open(p).size}")
    print(f"{FIGS / 'f6_same_forty.png'} {(FIGS / 'f6_same_forty.png').stat().st_size / 1e3:.0f} kB")
    mid = nRace // 2
    scratch = os.environ.get("F6_SCRATCH")
    if scratch:
        race[mid].save(Path(scratch) / "mid.png")


if __name__ == "__main__":
    main()
