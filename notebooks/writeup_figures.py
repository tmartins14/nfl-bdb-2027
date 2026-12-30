"""Writeup figures F3, F4, F7. Numbers come only from results/*.json.

Run from the repo root:  python notebooks/writeup_figures.py f3 f4 f7 [--player NFLID]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Optional

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bowl import style as S  # noqa: E402
from bowl.paths import resultsDir  # noqa: E402

OUT = resultsDir() / "figures"
COACH = os.environ.get("COACH_FIGS") == "1"  # coach versions: no source/label footers, written as *_coach


def loadJson(name: str) -> dict[str, Any]:
    with open(resultsDir() / name) as fh:
        return json.load(fh)


def save(fig: plt.Figure, name: str) -> list[Path]:
    OUT.mkdir(parents=True, exist_ok=True)
    paths = []
    for ext in ("png", "svg"):
        p = OUT / f"{name}.{ext}"
        fig.savefig(p, dpi=200 if ext == "png" else None)
        paths.append(p)
    plt.close(fig)
    return paths


def figF3() -> list[Path]:
    res = loadJson("speed-carry.json")["results"]
    P, pl = res["primary"], res["speed_carry_metric"]["players"]
    fig, ax = plt.subplots(figsize=(8.6, 6.2))
    fig.subplots_adjust(left=0.10, right=0.97, top=0.84, bottom=0.17)
    S.sentenceTitle(fig, "On vertical routes, Combine top speed carries to Sunday",
                    "Each dot is one player. Faster at the Combine, higher peak speed on vertical routes.")
    x = np.array([p["zc"] for p in pl]); y = np.array([p["ybar"] for p in pl])
    g = np.array([p["combine_position"] for p in pl])
    for pos, mk, filled in (("WR", "o", True), ("TE", "^", False)):
        m = g == pos
        ax.scatter(x[m], y[m], marker=mk, s=46, fc=S.GAME if filled else S.PAPER, ec=S.GAME,
                   lw=1.5, alpha=0.9, zorder=3)
    anchor = loadJson("mcmillan-pick.json")  # the running example (Figures 1 and 6): ring and name, no new numbers
    ai = [i for i, p in enumerate(pl) if p["nfl_id"] == anchor["nfl_id"]]
    if ai:
        i = ai[0]
        ax.scatter([x[i]], [y[i]], s=210, fc="none", ec=S.INK, lw=1.8, zorder=5)
        ax.annotate(f"{anchor['display_name']} (Figures 1, 6)", (x[i], y[i]), xytext=(-34, -78), textcoords="offset points",
                    fontsize=9.5, fontweight="bold", color=S.INK, ha="right", va="top",
                    arrowprops=dict(arrowstyle="-", color=S.INK, lw=1), zorder=7)
    xd, yd = x.copy(), y.copy()  # within-position fit, same centring as the model
    for k in set(g):
        xd[g == k] -= x[g == k].mean(); yd[g == k] -= y[g == k].mean()
    slope = (xd * yd).sum() / (xd ** 2).sum()
    xs = np.array([x.min(), x.max()])
    ax.plot(xs, y.mean() + slope * (xs - x.mean()), color=S.INK, lw=2, zorder=4)
    ax.axhline(0, color=S.RULE, lw=0.8, zorder=1); ax.axvline(0, color=S.RULE, lw=0.8, zorder=1)
    ax.set_xlabel("Combine top speed, compared with his position group →\n(slower  ←  0 = group average  →  faster)")
    ax.set_ylabel("Peak speed on vertical routes, compared with\nhis position group that season (units of spread)")
    nW, nT = int((g == "WR").sum()), int((g == "TE").sum())
    ax.legend(handles=[
        Line2D([], [], marker="o", ls="", mfc=S.GAME, mec=S.GAME, ms=7, label=f"WR ({nW})"),
        Line2D([], [], marker="^", ls="", mfc=S.PAPER, mec=S.GAME, mew=1.5, ms=7, label=f"TE ({nT})"),
        Line2D([], [], color=S.INK, lw=2, label="fitted line, within position")],
        loc="lower right", frameon=False, fontsize=9.5)
    ax.set_ylim(top=ax.get_ylim()[1] + 0.35)
    ax.text(0.02, 0.98,
            f"Faster Combine receivers reach higher peaks on verticals:\n"
            f"correlation {P['r']:.2f} (range {P['r_lo95']:.2f} to {P['r_hi95']:.2f}), {P['n']} players.\n"
            f"How strong is not settled.",
            transform=ax.transAxes, va="top", ha="left", fontsize=10.5, linespacing=1.4,
            bbox=dict(boxstyle="square,pad=0.5", fc=S.PAPER, ec=S.INK, lw=1), zorder=6)
    fig.text(0.02, 0.012, "Range = 95% interval from resampling players. "
             "Correlation is after removing differences between positions and draft classes.",
             fontsize=7.8, color=S.REFERENCE)
    return save(fig, "f3_combine_speed_carries")


def figF4() -> list[Path]:
    res = loadJson("speed-carry.json")["results"]
    fa = loadJson("film-meter.json")["F_forty_alone"]
    P, sens, r1 = res["primary"], res["sensitivities"], res["rule1_reported_not_partialled"]
    sw = sens["stopwatch_gap_partial_pick_ngs_forty_ten"]
    pk, ng = r1["log_pick_given_undrafted_flag"], r1["ngs_athleticism_score"]
    f40, t10 = fa["forty_alone"], fa["ten_split_alone"]
    # (label, r, lo, hi, main comparison?, highlighted?)
    rows = [
        ("Tracked Combine top speed", P["r"], P["r_lo95"], P["r_hi95"], True, True),
        ("Stopwatch forty alone", f40["r"], f40["r_lo95"], f40["r_hi95"], False, False),
        ("Ten-yard split alone", t10["r"], t10["r_lo95"], t10["r_hi95"], False, False),
        ("Draft pick", pk["r"], pk["r_lo95"], pk["r_hi95"], True, False),
        ("NGS athleticism score", ng["r"], ng["r_lo95"], ng["r_hi95"], True, False),
        ("Tracked top speed beyond stopwatch,\nten-yard split, pick and NGS score", sw["r"], sw["r_lo95"], sw["r_hi95"], True, False),
    ]
    fig, ax = plt.subplots(figsize=(9.6, 5.8))
    fig.subplots_adjust(left=0.28, right=0.87, top=0.82, bottom=0.20)
    S.sentenceTitle(fig, "What carries to game speed: tracked Combine top speed does; draft slot and NGS score show no detectable link",
                    f"Correlation with peak speed on vertical routes, {P['n']} players. Dot = estimate, bar = range (95%).")
    ys = [5, 4, 3, 2, 1, -0.5]
    for (lab, r, lo, hi, pre, hl), y in zip(rows, ys):
        col = S.GAME if hl else S.REFERENCE
        ax.plot([lo, hi], [y, y], color=col, lw=4 if hl else 2.2, solid_capstyle="butt", zorder=3)
        ax.scatter([r], [y], s=130 if hl else 70, marker="o" if pre else "D", fc=col if pre else S.PAPER,
                   ec=col, lw=2, zorder=4)
        ax.text(1.01, y, f"{r:.2f}  [{lo:.2f}, {hi:.2f}]", transform=ax.get_yaxis_transform(), ha="left",
                va="center", fontsize=9.5, fontweight="bold" if hl else "normal", clip_on=False)
    ax.axvline(0, color=S.INK, lw=1.2, zorder=2)
    ax.axhline(0.25, color=S.RULE, lw=1, ls=(0, (4, 3)), zorder=1)
    ax.set_yticks(ys, [r[0] for r in rows])
    ax.get_yticklabels()[0].set_fontweight("bold")
    ax.set_ylim(-1.2, 5.6); ax.set_xlim(-0.35, 0.8)
    ax.spines["left"].set_visible(False); ax.tick_params(axis="y", length=0)
    ax.set_xlabel("Correlation with peak speed on vertical routes  (0 = no link)")
    ax.text(0.8, 0.40, "robustness check (below)", fontsize=8.5, color=S.REFERENCE, va="bottom", ha="right", style="italic")
    ax.legend(handles=[
        Line2D([], [], marker="o", ls="", mfc=S.REFERENCE, mec=S.REFERENCE, ms=7, label="main comparison"),
        Line2D([], [], marker="D", ls="", mfc=S.PAPER, mec=S.REFERENCE, mew=2, ms=6.5, label="added comparison")],
        loc="upper center", bbox_to_anchor=(0.4, -0.13), ncol=2, frameon=False, fontsize=9)
    fig.text(0.02, 0.012, "Draft pick and NGS score are reported alongside, not removed from the main result.",
             fontsize=7.8, color=S.REFERENCE)
    return save(fig, "f4_what_carries")


def defaultPlayer(strip: dict[str, Any]) -> str:
    """The WR with the most non-excused reps."""
    pl = {str(p["nfl_id"]): p for p in loadJson("speed-carry.json")["results"]["speed_carry_metric"]["players"]}
    best, bestN = "", -1
    for k, weeks in strip.items():
        if pl.get(k, {}).get("combine_position") != "WR":
            continue
        n = sum(w["n_reps"] - w["n_excused"] for w in weeks.values())
        if n > bestN:
            best, bestN = k, n
    return best


def drawWeekBlocks(ax: plt.Axes, w: dict[str, Any], x0: float, maxExc: int, colW: float = 1.0 / 3, gap: float = 0.06) -> None:
    """One week's column of the review log: a block per scored rep per phase (behind on the baseline), hatched skipped reps below."""
    for i, ph in enumerate(S.PHASES):
        c = w["cells"][ph]; yb = 0
        for st in ("behind", "on_pace", "ahead"):  # behind sits on the baseline
            for _ in range(c[st]):
                ax.add_patch(Rectangle((x0 + i * colW + gap / 2, yb + 0.04), colW - gap, 0.92,
                                       fc=S.STATES[st][0], ec=S.PAPER, lw=0.4))
                yb += 1
    if w["n_excused"]:
        h = w["n_excused"] / maxExc * 3.0
        S.hatchedRect(ax, x0 + 0.1, -0.3 - h, 0.8, h)


def weekRepBins(nflId: str, weekKeys: list[str]) -> dict[str, list[tuple[str, dict[str, Any]]]]:
    """Scored reps of one player per week key ("YYYY-WW"), in play order: [(rep key, {phase: state or None})] (round 9b: one group per rep)."""
    cells = loadJson("film-meter.json")["A_meter"]["cells_by_rep"]
    out: dict[str, list[tuple[str, dict[str, Any]]]] = {k: [] for k in weekKeys}
    for key, c in cells.items():
        if key.endswith(f"-{nflId}"):
            wk = f"{c['season']}-{int(c['week']):02d}"
            if wk in out:
                out[wk].append((key, c["bin"]))
    for wk in out:
        out[wk].sort(key=lambda kc: tuple(int(v) for v in kc[0].split("-")[:2]))
    return out


def drawWeekReps(ax: plt.Axes, reps: list[tuple[str, dict[str, Any]]], x0: float, nExcused: int, maxExc: int,
                 highlight: Optional[str] = None) -> None:
    """One week's column of the review log: each scored rep is one boxed group of three cells (release | stem | finish), stacked in play order;
    hatched skipped reps below the line. With highlight, every other rep is faded and the highlighted group gets a heavy outline."""
    left, width, cw = x0 + 0.06, 0.88, 0.88 / 3
    for j, (key, bins) in enumerate(reps):
        y = j + 0.08
        dim = highlight is not None and key != highlight
        a = 0.22 if dim else 1.0
        for i, ph in enumerate(S.PHASES):
            st = bins.get(ph) or "none"
            ax.add_patch(Rectangle((left + i * cw, y), cw, 0.84, fc=S.STATES[st][0], ec=S.PAPER, lw=0.8, alpha=a, zorder=2))
        hot = highlight is not None and key == highlight
        ax.add_patch(Rectangle((left, y), width, 0.84, fill=False, ec=S.INK if hot else S.REFERENCE, lw=2.4 if hot else 0.9,
                               alpha=1.0 if hot else (0.3 if dim else 1.0), zorder=3))
    if nExcused:
        h = nExcused / maxExc * 3.0
        r = S.hatchedRect(ax, x0 + 0.1, -0.3 - h, 0.8, h)
        if highlight is not None:
            r.set_alpha(0.3)


def figF7(nflId: Optional[str] = None, season: Optional[str] = None) -> list[Path]:
    strip = loadJson("film-meter.json")["A_meter"]["player_weekly_strip"]
    pid = str(nflId) if nflId else defaultPlayer(strip)
    info = {str(p["nfl_id"]): p for p in loadJson("speed-carry.json")["results"]["speed_carry_metric"]["players"]}[pid]
    weeks = strip[pid]
    if season:
        weeks = {k: w for k, w in weeks.items() if k[:4] == str(season)}
    keys = sorted(weeks)
    seasons = sorted({k[:4] for k in keys})
    xs, x, prev = {}, 0.0, None  # one slot per week, a gap between seasons
    for k in keys:
        if prev is not None and k[:4] != prev:
            x += 1.6
        xs[k] = x; x += 1.0; prev = k[:4]
    tot = {s: 0 for s in ("behind", "on_pace", "ahead")}
    behindBy = {p: 0 for p in S.PHASES}; graded = {p: 0 for p in S.PHASES}
    nGraded = nExcused = 0
    maxStack = maxExc = 1
    for w in weeks.values():
        nGraded += w["n_reps"] - w["n_excused"]; nExcused += w["n_excused"]
        maxExc = max(maxExc, w["n_excused"])
        for ph in S.PHASES:
            c = w["cells"][ph]
            for s in tot:
                tot[s] += c[s]
            behindBy[ph] += c["behind"]; graded[ph] += sum(c.values())
            maxStack = max(maxStack, sum(c.values()))
    nCells = sum(tot.values())
    worst = max(S.PHASES, key=lambda p: behindBy[p] / graded[p] if graded[p] else 0)
    title = (f"{info['combine_position']}, {info['draft_year']} class, review log: look first at "
             f"weeks with runs of orange")
    sub = (f"{nGraded} scored vertical-route reps {"in " + seasons[0] if len(seasons) == 1 else f"over {len(seasons)} seasons"}; behind pace in {tot['behind'] / nCells:.0%} of scored "
           f"parts of the route, most often the {S.PHASE_WORD[worst]}. "
           f"{nExcused} more reps were skipped because speed was not the point" + (" (reasons on the Monday page)." if COACH else "."))
    fig, ax = plt.subplots(figsize=(14, 6.4))
    fig.subplots_adjust(left=0.05, right=0.985, top=0.84, bottom=0.20)
    S.sentenceTitle(fig, title, sub)
    repsBy = weekRepBins(pid, keys)
    for k, w in weeks.items():
        assert len(repsBy[k]) == w["n_reps"] - w["n_excused"], f"week {k}: per-rep cells differ from the strip"
        drawWeekReps(ax, repsBy[k], xs[k], w["n_excused"], maxExc)
    maxStack = max(maxStack, *(len(v) for v in repsBy.values()))
    ax.axhline(0, color=S.INK, lw=1)
    top = maxStack + 1.4
    for s in seasons:
        ks = [k for k in keys if k[:4] == s]
        ax.text((xs[ks[0]] + xs[ks[-1]] + 1) / 2, top, s, ha="center", va="center", fontsize=11, fontweight="bold")
    ax.set_xticks([xs[k] + 0.5 for k in keys], [str(int(k[5:])) for k in keys], fontsize=7.5)
    ax.set_xlabel("NFL week")
    ax.set_xlim(-0.3, x + 0.3); ax.set_ylim(-3.7, maxStack + 2.2)
    ax.set_yticks(range(0, maxStack + 1, 1 if maxStack < 8 else 2))
    ax.set_ylabel("scored reps in the week\n(one boxed group of three per rep)")
    ax.spines["left"].set_bounds(0, maxStack)
    ax.text(-0.25, -3.5, f"hatched, below the line: skipped reps (tallest = {maxExc})", fontsize=8.5, color=S.REFERENCE)
    handles = [Patch(fc=S.STATES[s][0], ec=S.REFERENCE, label=f"{S.STATES[s][1]} {S.STATES[s][2]}")
               for s in ("behind", "on_pace", "ahead")]
    handles.append(Patch(fc=S.PAPER, ec=S.REFERENCE, hatch="////", label="– skipped"))
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=4, frameon=False, fontsize=9.5)
    ax.text(1.0, 1.0, "each box is one rep: release | stem | finish", transform=ax.transAxes, ha="right", va="center", fontsize=8.5, color=S.REFERENCE)
    if not COACH:
        fig.text(0.02, 0.012, "Source: results/film-meter.json. Pace = a typical receiver's loss in that "
                 "part of the route; within about 1 yd/s counts as on pace.", fontsize=7.8, color=S.REFERENCE)
    return save(fig, "f7_season_strip" + ("_coach" if COACH else ""))


FIGS = {"f3": lambda a: figF3(), "f4": lambda a: figF4(), "f7": lambda a: figF7(a.player, a.season)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("figs", nargs="+", choices=sorted(FIGS))
    ap.add_argument("--player", default=None, help="NFL id for f7")
    ap.add_argument("--season", default=None, help="f7: keep only this season, e.g. 2024")
    a = ap.parse_args()
    S.applyClipboardStyle()
    for f in a.figs:
        for p in FIGS[f](a):
            print(p)


if __name__ == "__main__":
    main()
