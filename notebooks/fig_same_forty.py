"""Figure 5 (file f6_same_forty): "Same forty time, different top speed" (GIF + final-frame PNG).
Post-lock, exploratory, descriptive; Combine data only for the clips.

Numbers come from results/same-forty-pair.json (`pick` and `show` blocks) and from the two Combine clips
(combine_tracking.csv through bowl.paths.rawDataDir()). The clip choice (which attempt is drawn) is recomputed from the
Combine files and written to results/same-forty-clips.json (block `clip_choice`); same-forty-pair.json is not edited.

The race is on distance: x = yards run from a matched start (first frame at >= viability_combine.RUN_S yd/s), y = speed.

CLI:  python notebooks/fig_same_forty.py                  (Figure 1, results/figures/f6_same_forty.*)
      python notebooks/fig_same_forty.py --pair legette   (Legette pair, results/figures/f8_legette_same_forty.*; post-lock, exploratory)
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
import matplotlib.pyplot as plt
import polars as pl
import same_forty_pair as sfp
import viability_combine as vc
import viability_sg_check as vs
from matplotlib.figure import Figure
from PIL import Image

from bowl import style as S
from bowl.paths import rawDataDir, resultsDir
from bowl.results import writeResults

FIGS = resultsDir() / "figures"
DT = sfp.DT
W, H, DPI = 7.0, 7.4, 100  # 700 x 680 px: text sizes below are the sizes at 700 px wide
DY = 0.0  # extra height (inches) added at the bottom for the Legette pair; everything bottom-anchored shifts up by DY
PAIR = "default"
FAST_COL, SLOW_COL = S.GAME, S.REFERENCE  # orange is reserved for "behind pace" in the house style
STYLE = {"faster_clip": (FAST_COL, "o", "-"), "slower_clip": (SLOW_COL, "s", (0, (4, 2)))}
FORTY = 40.0
MATCH_TOL_S = 0.05
TITLE = "Same forty time, different top speed"
LABEL = "post-lock, exploratory, descriptive; Combine data only"


def loadJson() -> dict[str, Any]:
    """Figure 1: same-forty-pair.json as is. Legette pair: legette-pair.json with its `sunday` block exposed as `show`."""
    if PAIR == "legette":
        J = json.loads((resultsDir() / "legette-pair.json").read_text())
        J["show"] = J["sunday"]
        return J
    return json.loads((resultsDir() / "same-forty-pair.json").read_text())


def lastName(name: str) -> str:
    return name.split()[-1]


def attemptFrames(nflId: int, eventId: str, attempt: int) -> tuple[np.ndarray, np.ndarray]:
    g = (pl.read_csv(rawDataDir() / "combine_tracking.csv", null_values=["NA"],
                     columns=["nfl_id", "entity_type", "event_id", "attempt", "time", "s", "x"])
         .filter((pl.col("nfl_id") == nflId) & (pl.col("entity_type") == "PLAYER")
                 & (pl.col("event_id") == eventId) & (pl.col("attempt") == attempt)).sort("time"))
    return g["s"].to_numpy().astype(float), g["x"].to_numpy().astype(float)


def clipChoice(J: dict[str, Any]) -> dict[str, Any]:
    """Each usable forty attempt's tracked time to 40 yd (sfp helpers); use the attempt within 0.05 s of the official forty
    (closest, then earlier), else keep the pick-file attempt."""
    _, _, _, af = vs.loadCombine()
    out: dict[str, Any] = {}
    for role in ("faster_clip", "slower_clip"):
        p = J["pick"][role]
        a = af.filter(pl.col("nfl_id") == p["nfl_id"]).sort(["t0", "attempt", "event_id"])
        rows = []
        for idx, r in enumerate(a.iter_rows(named=True)):
            s, x = attemptFrames(p["nfl_id"], r["event_id"], int(r["attempt"]))
            i0 = sfp.runStartIndex(s)
            t = None if i0 is None else sfp.timeToForty(x, i0)[0]
            run = np.where(s >= vc.RUN_S)[0]
            t1 = sfp.timeToForty(x, int(run[0]))[0] if len(run) else None
            rows.append({"attempt_index": idx, "attempt": int(r["attempt"]), "event_id": r["event_id"], "status": r["status"],
                         "top_speed_ydps": float(r["top"]),
                         "tracked_time_to_40yd_s": None if t is None else round(t, 4),
                         "tracked_time_from_first_frame_at_1ydps_s": None if t1 is None else round(t1, 4)})
        use = [q for q in rows if q["status"] in sfp.sc.USABLE and q["tracked_time_to_40yd_s"] is not None]
        off = p["official_forty_s"]
        near = [q for q in use if abs(q["tracked_time_to_40yd_s"] - off) <= MATCH_TOL_S]
        near.sort(key=lambda q: (round(abs(q["tracked_time_to_40yd_s"] - off), 9), q["attempt_index"]))
        keep = p["chosen_attempt"]
        chosen = near[0] if near else next(q for q in rows if q["event_id"] == keep["event_id"] and q["attempt"] == keep["attempt"])
        out[role] = {"name": p["name"], "nfl_id": p["nfl_id"], "official_forty_s": off, "attempts": rows,
                     "matched_official_time": bool(near), "chosen_event_id": chosen["event_id"],
                     "chosen_attempt": chosen["attempt"], "chosen_tracked_time_to_40yd_s": chosen["tracked_time_to_40yd_s"]}
    return {"clip_choice": {"label": LABEL, "rule": f"use the usable attempt whose tracked time to 40 yd (sfp.runStartIndex/timeToForty) is within "
                            f"{MATCH_TOL_S} s of the official forty (closest, then earlier); else keep the pick-file attempt",
                            "players": out, "both_matched": all(v["matched_official_time"] for v in out.values())}}


def loadClip(c: dict[str, Any]) -> dict[str, np.ndarray]:
    """Frames from the first frame at >= RUN_S yd/s to the first frame at >= 40 yd. d = yards along x, s = speed (yd/s)."""
    s, x = attemptFrames(c["nfl_id"], c["chosen_event_id"], c["chosen_attempt"])
    sm = vc.movingMean5(s)  # the same 5-frame mean the JSON's top speeds use
    i0 = int(np.where(s >= vc.RUN_S)[0][0])
    d = np.abs(x[i0:] - x[i0])
    n = int(np.argmax(d >= FORTY)) + 1
    return {"d": np.minimum(d[:n], FORTY), "s": sm[i0:][:n], "top": float(sm[i0:].max())}


def ax_(fig: Figure, l: float, b: float, w: float, h: float) -> Any:
    """Axes from inches (left, bottom, width, height); b is shifted up by DY."""
    return fig.add_axes((l / W, (b + DY) / H, w / W, h / H))


def drawFrame(k: int | None, J: dict[str, Any], C: dict[str, Any], clips: dict[str, dict[str, np.ndarray]], final: bool) -> Figure:
    """k = frame index of the race (None = finished). final adds the Sunday strip and the gap label."""
    P, SH = J["pick"], J["show"]
    fig = plt.figure(figsize=(W, H))
    pk = {r: c["top"] for r, c in clips.items()}
    if PAIR == "legette":
        dd = SH["difference_faster_minus_slower"]
        sunday = {"above_0": "are higher", "same_direction_spans_0": "aren't clearly higher"}.get(dd["wording_branch"], "aren't higher")
        fn, sn = lastName(P["faster_clip"]["name"]), lastName(P["slower_clip"]["name"])
        fig.text(0.02, (H - 0.08) / H, f"Same forty: {fn}'s clip peaks {pk['faster_clip'] - pk['slower_clip']:.2f} yd/s\nhigher than {sn}'s; his Sunday peaks {sunday}",
                 ha="left", va="top", fontsize=13, fontweight="bold", color=S.INK, linespacing=1.15)
        fig.text(0.02, (H - 0.75) / H, f"Official forties {P['faster_clip']['official_forty_s']:.2f} s and {P['slower_clip']['official_forty_s']:.2f} s. "
                 "One Combine clip each,\nspeed against yards run (10 frames a second).", ha="left", va="top", fontsize=11, color=S.REFERENCE,
                 linespacing=1.15)
    else:
        fig.text(0.02, (H - 0.08) / H, f"{TITLE}: in these clips Jalen McMillan\npeaks {pk['faster_clip'] - pk['slower_clip']:.2f} yd/s higher than Jamari Thrash", ha="left", va="top",
                 fontsize=13, fontweight="bold", color=S.INK, linespacing=1.15)
        fig.text(0.02, (H - 0.75) / H, f"Official forties {P['faster_clip']['official_forty_s']:.2f} s and {P['slower_clip']['official_forty_s']:.2f} s. "
                 "One Combine clip each,\nspeed against yards run (10 frames a second).", ha="left", va="top", fontsize=11, color=S.REFERENCE,
                 linespacing=1.15)
    zoom = ax_(fig, 0.75, 4.75, 6.0, 1.10)
    main = ax_(fig, 0.75, 3.00, 6.0, 1.65)
    for a in (zoom, main):
        a.set_xlim(0, 41)
        a.axvline(FORTY, color=S.INK, lw=1.0, zorder=0)
        a.tick_params(labelsize=11)
        a.grid(axis="y", color=S.RULE, lw=0.6, zorder=0)
    main.set_ylim(0, 12.5)
    main.set_yticks([0, 4, 8, 12])
    main.set_xticks([0, 10, 20, 30, 40])
    main.set_xlabel("yards run from a matched start (first frame at 1 yd/s)", fontsize=11, labelpad=2)
    main.set_ylabel("speed (yd/s)", fontsize=11)
    if PAIR == "legette":
        lo_p, hi_p = min(pk.values()), max(pk.values())
        zoom.set_ylim(lo_p - 0.60, hi_p + 0.30)
        zoom.set_yticks([v for v in np.arange(np.ceil((lo_p - 0.60) * 2) / 2, hi_p + 0.30, 0.5)])
    else:
        zoom.set_ylim(10.3, 11.35)
        zoom.set_yticks([10.5, 11.0])
    zoom.set_xticks([0, 10, 20, 30, 40])
    zoom.tick_params(labelbottom=False)
    zoom.set_ylabel("speed (yd/s)", fontsize=11)
    zoom.set_title("Zoom on the top of the curve", fontsize=11, loc="left", color=S.INK, pad=2)

    peaks = {}
    for role, y in (("faster_clip", None), ("slower_clip", None)):
        col, mk, ls = STYLE[role]
        c = clips[role]
        n = len(c["d"])
        kk = n - 1 if k is None else min(k, n - 1)
        peaks[role] = c["top"]
        assert abs(c["top"] - P[role]["chosen_attempt"]["top_speed_ydps"]) < 5e-4 and abs(c["s"].max() - c["top"]) < 0.05
        for a, ms in ((main, 7), (zoom, 7)):
            a.plot(c["d"][: kk + 1], c["s"][: kk + 1], color=col, lw=2.8, ls=ls, zorder=3, clip_on=True)
            a.plot([c["d"][kk]], [c["s"][kk]], marker=mk, ms=ms, color=col, mec="white", mew=0.8, zorder=5, clip_on=True)
        tr = C["clip_choice"]["players"][role]
        main.plot([], [], color=col, lw=2.8, ls=ls, marker=mk, ms=6,
                  label=f"{tr['name']}\nofficial {tr['official_forty_s']:.2f} s")
    main.legend(loc="lower right", fontsize=11, frameon=True, framealpha=1, edgecolor=S.RULE, labelspacing=0.6, handlelength=2.6)

    if final:
        hi, lo = peaks["faster_clip"], peaks["slower_clip"]
        gap = hi - lo
        for role, v in peaks.items():
            zoom.axhline(v, color=STYLE[role][0], lw=1.2, ls=":", zorder=2)
        zoom.fill_between([0, 24], lo, hi, color=S.ON_PACE, alpha=0.7, zorder=1, lw=0)
        zoom.annotate("", xy=(10, hi), xytext=(10, lo), arrowprops={"arrowstyle": "<->", "color": S.INK, "lw": 1.6, "shrinkA": 0, "shrinkB": 0})
        if PAIR == "legette":
            zoom.text(11.3, (lo + hi) / 2, f"peak gap,\nthese clips: {gap:.2f} yd/s", ha="left", va="center", fontsize=11, fontweight="bold",
                      color=S.INK, linespacing=1.1)
        else:
            zoom.text(11.3, lo - 0.04, f"peak gap, these clips: {gap:.2f} yd/s", ha="left", va="top", fontsize=11, fontweight="bold",
                      color=S.INK, linespacing=1.1)

    # Sunday strip (final frame only)
    if final:
        fig.text(0.02, (2.20 + DY) / H, "On Sunday: vertical-route peak speed (0 = position-group average)", ha="left", va="center",
                 fontsize=11, fontweight="bold", color=S.INK)
        sa = ax_(fig, 2.45, 1.30, 4.3, 0.72)
        sa.set_xlim(-0.8, 0.5)
        sa.set_ylim(-0.6, 1.6)
        sa.axvline(0, color=S.REFERENCE, lw=1.0, ls=(0, (3, 2)))
        sa.set_yticks([])
        sa.spines["left"].set_visible(False)
        sa.tick_params(labelsize=11)
        sa.set_xlabel("position-group units", fontsize=11, labelpad=2)
        for role, yv in (("faster_clip", 1.0), ("slower_clip", 0.0)):
            q = SH["players"][role]
            col, mk, _ = STYLE[role]
            lo_, hi_ = q["ybar_ci95_game_bootstrap"]
            sa.plot([lo_, hi_], [yv, yv], color=col, lw=3.0, solid_capstyle="butt", zorder=2)
            sa.plot([q["vertical_peak_outcome_ybar_z"]], [yv], marker=mk, ms=9, color=col, mec="white", mew=1.0, zorder=3)
            fig.text(2.38 / W, (1.30 + DY + 0.72 * (yv + 0.6) / 2.2) / H, q["name"], ha="right", va="center", fontsize=11, color=S.INK)
        dd = SH["difference_faster_minus_slower"]
        fn, sn = lastName(P["faster_clip"]["name"]), lastName(P["slower_clip"]["name"])
        fig.text(0.02, (0.60 + DY) / H, f"Difference ({fn} minus {sn}): {dd['point_z']:+.2f} "
                 f"[{dd['ci95_game_bootstrap'][0]:+.2f}, {dd['ci95_game_bootstrap'][1]:+.2f}], 95% interval over games.",
                 ha="left", va="center", fontsize=11, color=S.INK)
        if PAIR == "legette":
            ct = J["chosen_clips_tracked_time_to_40yd"]
            fig.text(0.02, 0.48 / H, f"Each clip is the attempt nearest that player's mean top speed. Its tracked 40 yd time\n"
                     f"({fn} {ct['faster_clip']['tracked_time_to_40yd_s']:.2f} s, {sn} {ct['slower_clip']['tracked_time_to_40yd_s']:.2f} s) is not the official "
                     f"{P['faster_clip']['official_forty_s']:.2f} s. Mean top-speed gap over all\nforty attempts: {P['top_speed_gap_ydps']:.2f} yd/s. Post-lock, exploratory: "
                     f"{fn} was picked after his results\nwere seen. Sources: results/legette-pair.json, results/legette-clips.json.",
                     ha="left", va="center", fontsize=11, color=S.REFERENCE, linespacing=1.15)
        else:
            fig.text(0.02, 0.22 / H, "Each clip is the attempt nearest that player's mean top speed; its 40 yd time is not the official one.\n"
                     f"Mean top-speed gap over all forty attempts: {J['pick']['top_speed_gap_ydps']:.2f} yd/s.",
                     ha="left", va="center", fontsize=11, color=S.REFERENCE, linespacing=1.15)
    return fig


def grab(f: Figure) -> Image.Image:
    buf = io.BytesIO()
    f.savefig(buf, dpi=DPI, format="png")
    plt.close(f)
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")


def main() -> None:
    global PAIR, DY, H
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--pair", choices=["default", "legette"], default="default")
    PAIR = ap.parse_args().pair
    if PAIR == "legette":
        DY = 0.80
        H = 7.4 + DY
    stem = "f8_legette_same_forty" if PAIR == "legette" else "f6_same_forty"
    clipsName = "legette-clips" if PAIR == "legette" else "same-forty-clips"
    S.applyClipboardStyle()
    J = loadJson()
    C = clipChoice(J)
    C["clip_choice"]["inputs"] = ("results/legette-pair.json (pick block, unchanged); " if PAIR == "legette"
                                  else "results/same-forty-pair.json (pick block, unchanged); ") + "combine_tracking.csv"
    writeResults(clipsName, C)
    clips = {r: loadClip(C["clip_choice"]["players"][r]) for r in ("faster_clip", "slower_clip")}
    nRace = max(len(c["d"]) for c in clips.values())
    FIGS.mkdir(parents=True, exist_ok=True)
    final = drawFrame(None, J, C, clips, True)
    final.savefig(FIGS / f"{stem}.png", dpi=200)
    if PAIR != "legette":
        final.savefig(FIGS / f"{stem}.svg")
    plt.close(final)
    race = [grab(drawFrame(k, J, C, clips, False)) for k in range(nRace)]
    hold = grab(drawFrame(None, J, C, clips, False))
    last = grab(drawFrame(None, J, C, clips, True))
    pal = last.quantize(colors=48, method=Image.Quantize.MEDIANCUT)
    frames = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in race + [hold, last]]
    durs = [int(DT * 1000)] * nRace + [1200, 5000]
    durs[0] = 1000
    p = FIGS / f"{stem}.gif"
    frames[0].save(p, save_all=True, append_images=frames[1:], duration=durs, loop=0, optimize=True, disposal=1)
    print(f"{p} {p.stat().st_size / 1e6:.2f} MB, {len(frames)} frames, {Image.open(p).size}")
    print({r: (v["matched_official_time"], v["chosen_tracked_time_to_40yd_s"]) for r, v in C["clip_choice"]["players"].items()})
    last.save("/private/tmp/claude-501/-Users-tylermartins-Documents-portfolio-nfl-bdb-2027--claude-worktrees-revision-round-f8c8c2/38bfadad-e9b8-451e-840d-7f82461ff23d/scratchpad/" + ("f8" if PAIR == "legette" else "f5") + "_preview_700.png")


if __name__ == "__main__":
    main()
