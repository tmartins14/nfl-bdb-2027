"""Figure 6 GIF: one receiver's season review log, then the one rep it points to (default Xavier Legette 2024; --nfl-id etc. for others).

Phase 1 is the season review log (writeup_figures.drawWeekBlocks, from results/film-meter.json) with week 14 outlined;
phase 2 plays the picked rep (results/fig6-pick.json) with film_card.heroFrameV2, the same frame as Figure 1.
Run: PYTHONPATH=<worktree>/src:<worktree>/notebooks BDB_DATA_DIR=<raw dir> python notebooks/fig7_legette_gif.py [--nfl-id N --season Y --pick-file F --out O]
Writes results/figures/<out>.gif and .png (default f7_legette_log).
"""

import io
import json
import argparse
from typing import Any, NamedTuple

import film_card as fc
import anchor
import film_queue as fq
import matplotlib.pyplot as plt
import numpy as np
import polars as pl
import writeup_figures as wf
from matplotlib.figure import Figure
from matplotlib.patches import Patch, Rectangle
from PIL import Image

from bowl import style as S
from bowl.paths import rawDataDir, resultsDir



class Cfg(NamedTuple):
    playerId: int = 57153
    season: str = "2024"
    pickFile: str = "fig6-pick"
    out: str = "f7_legette_log"


W_PX, H_PX, FOOT_PX, DPI = 700, 480, 56, 100
SCALE = 2  # render at 2x pixel density (1400 px wide), shown at 700
PACER_NOTE = "pacer = his forty, minus what a\ntypical WR loses in each part"
FS = 11
COMBINE_SOURCE = "Official forty and Combine tracking."
BRIDGE = "His forty becomes the pacer in the rep that follows."

ELSEWHERE = ("ball thrown\n(elsewhere)", "thrown\nelsewhere")  # for reps not thrown to him; reps thrown to him keep the plain "throw"


SHORT_NOTE = "Calls net out the typical receiver's gap."


def sourceLine(c: Cfg) -> str:
    return "Player chosen after his Sunday results; rep chosen by a set criterion (notebook)."


def titleFor(name: str, c: Cfg) -> str:
    return f"{name}, {c.season}: the review log points to a rep; the rep shows where"



def loadPick(c: Cfg) -> dict[str, Any]:
    return json.loads((resultsDir() / f"{c.pickFile}.json").read_text())["pick"]


def playerName(c: Cfg) -> str:
    df = pl.read_csv(rawDataDir() / "players.csv", null_values=["NA"], columns=["nfl_id", "display_name"]).filter(pl.col("nfl_id") == c.playerId)
    return str(df["display_name"][0])


RESULT_WORD = {"C": "pass complete", "I": "pass incomplete", "IN": "pass intercepted"}


def headerLine(rep: fq.Rep, pick: dict[str, Any]) -> str:
    where = "ball thrown to him" if pick["target"] else "ball thrown elsewhere"
    return f"{rep.position} · {rep.season} week {rep.week} · go route · {where} ({RESULT_WORD[pick['pass_result']]})"


def logFrame(highlight: bool, pick: dict[str, Any], c: Cfg, title: str) -> Figure:
    """The 2024 review log at 700 x 480 px; week of the picked rep outlined when highlight is on."""
    strip = wf.loadJson("film-meter.json")["A_meter"]["player_weekly_strip"][str(c.playerId)]
    weeks = {k: w for k, w in sorted(strip.items()) if k[:4] == c.season}
    keys = list(weeks)
    xs = {k: float(i) for i, k in enumerate(keys)}
    tot = {s: 0 for s in ("behind", "on_pace", "ahead")}
    nScored = nSkipped = 0
    for w in weeks.values():
        nScored += w["n_reps"] - w["n_excused"]
        nSkipped += w["n_excused"]
        for ph in S.PHASES:
            for s in tot:
                tot[s] += w["cells"][ph][s]
    maxStack = max(sum(c.values()) for w in weeks.values() for c in w["cells"].values())
    maxExc = max(max(w["n_excused"] for w in weeks.values()), 1)
    fig = plt.figure(figsize=(W_PX / DPI, H_PX / DPI))
    fig.text(0.02, 0.985, title, ha="left", va="top", fontsize=13, fontweight="bold", color=S.INK)
    fig.text(0.02, 0.915, f"Review log: {nScored} scored vertical-route reps; behind pace in {tot['behind'] / sum(tot.values()):.0%} "
             f"of scored parts.", ha="left", va="top", fontsize=FS, color=S.INK)
    fig.text(0.02, 0.865, f"{nSkipped} more reps skipped (speed was not the point). Blocks per week: release | stem | finish.",
             ha="left", va="top", fontsize=FS, color=S.INK)
    ax = fig.add_axes((0.075, 0.25, 0.915, 0.50))
    for k, w in weeks.items():
        wf.drawWeekBlocks(ax, w, xs[k], maxExc)
    ax.axhline(0, color=S.INK, lw=1)
    ax.set_xticks([xs[k] + 0.5 for k in keys], [str(int(k[5:])) for k in keys], fontsize=FS)
    ax.set_xlabel(f"NFL week, {c.season}", fontsize=FS)
    ax.set_xlim(-0.3, len(keys) + 0.3)
    ax.set_ylim(-3.7, maxStack + 1.0)
    ax.set_yticks(range(0, maxStack + 1, 2 if maxStack > 8 else 1))
    ax.tick_params(axis="y", labelsize=FS)
    ax.set_ylabel("scored reps", fontsize=FS)
    ax.spines["left"].set_bounds(0, maxStack)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    if highlight:
        wk = f"{c.season}-{pick['week']:02d}"
        x0 = xs[wk]
        # One rep, not a week: fade the log, then redraw only the picked rep's three blocks (one per part) on top, outlined.
        # Blocks stack behind, on pace, ahead from the baseline, so the rep's block in each part is the first of its state.
        ax.add_patch(Rectangle((-0.3, -3.7), len(keys) + 0.6, maxStack + 4.7, fc=S.PAPER, ec="none", alpha=0.72, zorder=5))
        colW, gp = 1.0 / 3, 0.06
        order = ("behind", "on_pace", "ahead")
        top = 0.0
        for i, ph in enumerate(S.PHASES):
            st = pick["bins"][ph]
            cells = weeks[wk]["cells"][ph]
            yb = sum(cells[o] for o in order[: order.index(st)])
            ax.add_patch(Rectangle((x0 + i * colW + gp / 2, yb + 0.04), colW - gp, 0.92, fc=S.STATES[st][0], ec=S.INK, lw=2.0, zorder=6))
            top = max(top, yb + 1.0)
        word = {"behind": "behind", "on_pace": "on pace", "ahead": "ahead"}
        parts = ", ".join(f"{ph} {word[pick['bins'][ph]]}" for ph in S.PHASES)
        ax.annotate(f"This rep is played next: week {pick['week']}, go route\n({parts})", xy=(x0 + 1.0, top - 0.3), xytext=(x0 + 1.6, maxStack + 0.95),
                    fontsize=FS, fontweight="bold", color=S.INK, ha="left", va="center",
                    arrowprops=dict(arrowstyle="-|>", color=S.INK, lw=1.6, shrinkA=2, shrinkB=2), zorder=7)
    handles = [Patch(fc=S.STATES[s][0], ec=S.REFERENCE, label=S.STATES[s][2]) for s in ("behind", "on_pace", "ahead")]
    handles.append(Patch(fc=S.PAPER, ec=S.REFERENCE, hatch="////", label="skipped"))
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 0.0), ncol=4, frameon=False, fontsize=FS, handlelength=1.6)
    return fig


def footerStrip(note: bool, source: str) -> Image.Image:
    fig = plt.figure(figsize=(W_PX / DPI, FOOT_PX / DPI))
    line = f"{SHORT_NOTE} {source}" if note else source  # one footer line (round 3)
    fig.text(0.02, 0.5, line, ha="left", va="center", fontsize=10, color=S.REFERENCE)
    return grab(fig)


def grab(f: Figure) -> Image.Image:
    buf = io.BytesIO()
    f.savefig(buf, dpi=DPI * SCALE, format="png")
    plt.close(f)
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")


def noteJump(fig: Figure, geo: dict[str, Any]) -> Figure:
    """One short label on the pacer's drop at the 10 yd boundary (the same reset happens at the throw)."""
    ax = fig.axes[1]
    ax.annotate(PACER_NOTE, xy=(10.0, float(np.interp(10.0, geo["dAxis"], geo["pace"]))), xytext=(11.2, ax.get_ylim()[1] - 0.15),
                fontsize=10, color=S.INK, ha="left", va="top", arrowprops=dict(arrowstyle="-|>", color=S.INK, lw=1.2, shrinkA=2, shrinkB=2), zorder=8)
    return fig


def withFooter(img: Image.Image, foot: Image.Image) -> Image.Image:
    out = Image.new("RGB", (W_PX * SCALE, (H_PX + FOOT_PX) * SCALE), (255, 255, 255))
    out.paste(img, (0, 0))
    out.paste(foot, (0, H_PX * SCALE))
    return out


def officialForty(c: Cfg) -> float:
    df = pl.read_csv(rawDataDir() / "combine_results.csv", null_values=["NA"], columns=["nfl_id", "forty"]).filter(pl.col("nfl_id") == c.playerId)
    return float(df["forty"][0])


def prologue(name: str, cls: int, pos: str, c: Cfg, title: str) -> tuple[list[Image.Image], dict[str, float]]:
    """His tracked Combine forty: the usable attempt closest to his mean top speed (anchor.closestToMean, the rule behind Figure 1's prologue)."""
    attempts = [np.asarray(a, dtype=float) for a in fq.usableForty({c.playerId})[c.playerId]]
    tops = [fq.attemptTop(a) for a in attempts]
    i = anchor.closestToMean(tops)
    a, official = attempts[i], officialForty(c)
    att = {"chosen_top_speed_yps": tops[i]}
    pk = {"display_name": name, "position": pos}
    sub = f"{name} · {pos} · {cls} class · Combine forty, official time {official:.2f} s"
    foot = footerStrip(False, COMBINE_SOURCE)
    n = len(a)
    fr = [withFooter(grab(fc.comboFrameV2(a, k, pk, cls, att, title=title, subtitle=sub, note=BRIDGE if k == n - 1 else None)), foot) for k in range(n)]
    return fr, {"official_forty_s": official, "tracked_top_yps": tops[i], "attempt_index": float(i), "n_usable": float(len(tops)), "n_frames": float(n)}


def build(c: Cfg = Cfg()) -> list[str]:
    S.applyClipboardStyle()
    pick = loadPick(c)
    name = playerName(c)
    title = titleFor(name, c)
    bundle = fc.prepBundleV2({"game_id": pick["game_id"], "play_id": pick["play_id"], "nfl_id": c.playerId}, f"bundle_{c.out}.pkl")
    rep, geo, cell, _ = fc.heroBits(bundle, bundle["heroKey"])
    assert {p: cell["bin"].get(p) for p in S.PHASES} == pick["bins"], f"film-meter bins differ from {c.pickFile}.json"
    assert (rep.week, rep.play) == (pick["week"], (pick["game_id"], pick["play_id"]))
    sub = headerLine(rep, pick)
    throwLabel = None if pick["target"] else ELSEWHERE
    source = sourceLine(c)
    footLog, foot = footerStrip(False, source), footerStrip(True, source)
    pro, pnum = prologue(name, bundle["cls"], rep.position, c, title)
    log = [withFooter(grab(logFrame(h, pick, c, title)), footLog) for h in (False, True)]
    play = [withFooter(grab(noteJump(fc.heroFrameV2(rep, geo, cell, pick, bundle["cls"], k, title=title, subtitle=sub,
                                                  throwLabel=throwLabel, footnote=False, laneLabelLeft=True), geo)), foot) for k in range(geo["n"])]
    fin = noteJump(fc.heroFrameV2(rep, geo, cell, pick, bundle["cls"], geo["n"] - 1, title=title, subtitle=sub,
                                                  throwLabel=throwLabel, footnote=False, laneLabelLeft=True), geo)
    png = withFooter(grab(fin), foot)
    png.save(fc.FIGS / f"{c.out}.png", optimize=True)
    palC = pro[-1].quantize(colors=32, method=Image.Quantize.MEDIANCUT)
    palA = log[1].quantize(colors=32, method=Image.Quantize.MEDIANCUT)
    palB = play[-1].quantize(colors=48, method=Image.Quantize.MEDIANCUT)
    q = [f.quantize(palette=palC, dither=Image.Dither.NONE) for f in pro] + [f.quantize(palette=palA, dither=Image.Dither.NONE) for f in log] + [f.quantize(palette=palB, dither=Image.Dither.NONE) for f in play]
    durs = [int(fc.DT * 1000)] * len(q)
    nP = len(pro)
    durs[0], durs[nP - 1] = 400, 1500  # prologue: brief start, hold on the forty and the bridge line
    durs[nP], durs[nP + 1] = 500, 1500
    durs[-1] = 2500
    p = fc.FIGS / f"{c.out}.gif"
    q[0].save(p, save_all=True, append_images=q[1:], duration=durs, loop=0, optimize=True, disposal=1)
    assert p.stat().st_size <= 2 * 1024 * 1024, f"GIF {p.stat().st_size} bytes > 2 MB"
    return [f"{p.name} {p.stat().st_size / 1024:.0f} KB, {len(q)} frames, {q[0].size}, {sum(durs) / 1000:.1f} s",
            str(pnum)]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--nfl-id", type=int, default=Cfg().playerId)
    ap.add_argument("--season", default=Cfg().season)
    ap.add_argument("--pick-file", default=Cfg().pickFile, help="results/<name>.json from fig6_pick.py")
    ap.add_argument("--out", default=Cfg().out, help="results/figures/<out>.gif and .png")
    a = ap.parse_args()
    for line in build(Cfg(a.nfl_id, a.season, a.pick_file, a.out)):
        print(line)


if __name__ == "__main__":
    main()
