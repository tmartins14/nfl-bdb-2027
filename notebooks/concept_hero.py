"""Concept pass: the hero "film card" built from ONE real rep, plus a style tile. Prototype, not a result.

Rep choice rule (fixed, not cherry-picked): among non-excused GO reps in results/film-meter.json (A_meter.cells_by_rep)
whose bins have all three phases, take the one with the longest time from snap to pass_arrived; ties by lowest
game_id then play_id. Every number drawn comes from film_meter/film_queue code or the tracking CSVs.

Run (from repo root):
  BDB_DATA_DIR=<raw dir> <python> notebooks/concept_hero.py [prep|still|gif|tile|all] [--rank N]
Outputs: writeup/concept/{hero_still.png, hero.gif, style_tile.png}. Heavy prep is cached under the scratch dir, not the repo.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.patches import FancyBboxPatch, Rectangle

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path[:0] = [str(HERE), str(REPO / "src")]

OUT = REPO / "writeup" / "concept"
CACHE = Path("/private/tmp/claude-501/hero")
DT = 0.1  # 10 Hz tracking

# ---- palette (see style tile; luminance checked there) ----
BG, INK, MUTED, FAINT, LINE = "#FFFFFF", "#10151C", "#4B5563", "#9AA3AE", "#D8DDE3"
GAME = "#1450B0"  # his game run: blue
BEHIND = "#F28C1E"  # gap / behind: orange
AHEAD = "#0B2F73"  # ahead: deep blue
ONPACE = "#C9D0D8"  # on pace: pale neutral
REF = "#7A8490"  # Combine reference and excused: grey
FIELD = "#F3F5F2"
STATE = {"behind": (BEHIND, "Behind", "down"), "on_pace": (ONPACE, "On pace", "flat"), "ahead": (AHEAD, "Ahead", "up")}
PHASE_LABEL = {"release": "Release", "stem": "Stem", "finish": "Finish"}
PHASE_SUB = {"release": "2 to 10 yd off the line", "stem": "10 yd to the throw", "finish": "throw to catch"}
FONT = ["Avenir Next", "Helvetica Neue", "Arial", "DejaVu Sans"]


def setStyle() -> None:
    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": FONT, "figure.facecolor": BG,
                         "axes.facecolor": BG, "text.color": INK, "axes.edgecolor": LINE, "axes.labelcolor": MUTED,
                         "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False})


# ---------------------------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------------------------
def chooseRep(reps: list[Any], cells: dict[str, Any], rank: int = 0) -> Any:
    """The rep the rule picks (rank 0); other ranks only for comparison, never for the shipped hero."""
    cand = []
    for r in reps:
        k = f"{r.play[0]}-{r.play[1]}-{r.nfl_id}"
        v = cells.get(k)
        if v and r.route == "GO" and r.t_arrived is not None and all(v["bin"].get(p) for p in ("release", "stem", "finish")):
            cand.append((-r.t_arrived, r.play[0], r.play[1], r))
    cand.sort(key=lambda c: c[:3])
    return cand[rank][3]


def prepare(rank: int = 0) -> dict[str, Any]:
    """Build (or load) the cached bundle for the chosen rep: speeds, path, event times, bins, gaps, medians."""
    import polars as pl

    from bowl.paths import rawDataDir, resultsDir

    f = CACHE / f"prep_rank{rank}.npz"
    if f.exists():
        z = np.load(f, allow_pickle=True)
        return {k: z[k].item() if z[k].dtype == object else z[k] for k in z.files}
    import film_meter as fm

    reps = fm.buildReps()[0]
    meter = json.load(open(resultsDir() / "film-meter.json"))["A_meter"]
    rep = chooseRep(reps, meter["cells_by_rep"], rank)
    g, p = rep.play
    cell = meter["cells_by_rep"][f"{g}-{p}-{rep.nfl_id}"]
    raw = rawDataDir()
    fmt = "%Y-%m-%dT%H:%M:%S%.3f"
    t = (pl.scan_csv(raw / f"game_tracking_{rep.season}.csv", null_values=["NA"], schema_overrides={"time": pl.Utf8, "event": pl.Utf8})
         .filter((pl.col("game_id") == g) & (pl.col("play_id") == p) & (pl.col("nfl_id") == rep.nfl_id))
         .select("time", "x", "y", "s", "event").collect()
         .with_columns(pl.col("time").str.to_datetime(fmt).dt.epoch("ms").alias("ms")).sort("ms"))
    ms, ev = t["ms"].to_numpy(), t["event"].to_list()
    snap = next(m for m, e in zip(ms, ev, strict=True) if e == "ball_snap")
    arr = next(m for m, e in zip(ms, ev, strict=True) if e == "pass_arrived")
    keep = (ms >= snap) & (ms <= arr)
    x, y, s = t["x"].to_numpy()[keep], t["y"].to_numpy()[keep], t["s"].to_numpy()[keep]
    assert np.allclose(s, rep.game_speed), "tracking speed != Rep.game_speed"
    pp = (pl.scan_csv(raw / "player_play.csv", null_values=["NA"])
          .filter((pl.col("game_id") == g) & (pl.col("play_id") == p) & (pl.col("nfl_id") == rep.nfl_id))
          .select("possession_team", "yardline_side", "yardline_number", "play_direction", "team_abbr").collect().row(0, named=True))
    fromOwn = pp["yardline_number"] if pp["yardline_side"] == pp["possession_team"] else 100 - pp["yardline_number"]
    right = pp["play_direction"] == "right"
    los = 10 + fromOwn if right else 110 - fromOwn
    players = pl.read_csv(raw / "players.csv", null_values=["NA"], columns=["nfl_id", "draft_year"])
    cls = int(players.filter(pl.col("nfl_id") == rep.nfl_id)["draft_year"][0])
    out = dict(game=rep.game_speed, ghost=rep.ghost_speed, x=x, y=y, los=float(los), sign=1.0 if right else -1.0,
               tFwd=float(rep.t_forward), tArr=float(rep.t_arrived), cls=cls, season=rep.season, week=rep.week,
               position=rep.position, ids=np.array([g, p, rep.nfl_id]), bins=cell["bin"], gaps=cell["gap"],
               medians={k: v["median"] for k, v in meter["reference_medians_all_non_excused"].items()},
               rank=rank)
    CACHE.mkdir(parents=True, exist_ok=True)
    np.savez(f, **{k: np.array(v, dtype=object) if isinstance(v, dict) else np.asarray(v) for k, v in out.items()})
    return out


def geometry(d: dict[str, Any]) -> dict[str, Any]:
    """Derived arrays for drawing. Upfield is up the page; lateral keeps the real left/right of the field."""
    import film_queue as fq

    n = len(d["game"])
    dg = fq.cumDist(d["game"])  # distance run at each frame (same integral the meter uses)
    dc = fq.cumDist(d["ghost"])  # his forty
    dRef = np.interp(np.arange(n) * DT, np.arange(len(dc)) * DT, dc)  # forty distance at the same elapsed time, parked at forty's end
    up = d["sign"] * (d["x"] - d["los"])
    lat = -d["sign"] * d["y"]
    refX = np.interp(dRef, dg, lat)  # reference dot sits ON HIS OWN PATH at the distance the forty had covered
    refY = np.interp(dRef, dg, up)
    kFwd = int(round(d["tFwd"] / DT))
    kRel = int(np.argmax(dg >= 10.0))
    return dict(n=n, dg=dg, dc=dc, dRef=dRef, up=up, lat=lat, refX=refX, refY=refY, kFwd=kFwd, kRel=kRel,
                dFwd=float(dg[kFwd]), fortyEnd=len(dc) - 1, al=fq.alignTraces(d["game"], d["ghost"]))


def sentence(d: dict[str, Any]) -> str:
    """Headline built from the rep's own bins (no hand-typed claim)."""
    b = d["bins"]
    word = {"behind": "fell behind", "on_pace": "kept pace", "ahead": "pulled ahead"}
    return (f"Off the line he {word[b['release']].replace('fell behind', 'was behind').replace('pulled ahead', 'was ahead')}, "
            f"through the stem he {word[b['stem']]}, and at the catch he {word[b['finish']].replace('kept pace', 'was back on pace') if b['finish'] == 'on_pace' and b['stem'] != 'on_pace' else word[b['finish']]}.")


# ---------------------------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------------------------
def glyph(ax: Any, kind: str, cx: float, cy: float, size: float, color: str) -> None:
    """Direction glyph in axes-fraction coordinates: triangle up (ahead), down (behind) or bar (on pace)."""
    if kind == "flat":
        ax.add_patch(Rectangle((cx - size, cy - size * 0.18), 2 * size, size * 0.36, color=color, transform=ax.transAxes, zorder=5))
        return
    sgn = 1 if kind == "up" else -1
    ax.fill([cx - size, cx + size, cx], [cy - sgn * size * 0.6, cy - sgn * size * 0.6, cy + sgn * size * 0.8],
            color=color, transform=ax.transAxes, zorder=5)


class Hero:
    """One scene object; update(k) draws the state at frame k (k = last frame gives the still)."""

    def __init__(self, d: dict[str, Any], figsize: tuple[float, float] = (16, 9), dpi: int = 100) -> None:
        setStyle()
        self.d, self.g = d, geometry(d)
        g = self.g
        self.fig = plt.figure(figsize=figsize, dpi=dpi, facecolor=BG)
        f = self.fig
        f.text(0.04, 0.935, sentence(d), fontsize=21, fontweight="demibold", va="center", ha="left")
        f.text(0.04, 0.887, f"{d['position']}  |  {d['cls']} draft class  |  {d['season']} season, week {d['week']}  |  deep (go) route, 10 Hz tracking from the snap to the catch",
               fontsize=11.5, color=MUTED, va="center")
        self.field = f.add_axes([0.04, 0.17, 0.33, 0.66])
        self.strip = f.add_axes([0.46, 0.54, 0.51, 0.25])
        self.meter = f.add_axes([0.46, 0.19, 0.51, 0.22])
        self.meter.axis("off")
        self._field()
        self._strip()
        self._meter()
        f.text(0.04, 0.105, "How to read it: the filled dot is his game run; the hollow dot is where his own Combine forty had him at the same moment. "
               "Behind / on pace / ahead compares his gap to his forty with the typical WR's gap in the same phase.",
               fontsize=9.5, color=MUTED, va="top", wrap=True)
        f.text(0.04, 0.068, "Caveat: a forty starts from a standing start the clock sets, a game rep starts at the snap, so the hollow dot is quicker than fair early on. "
               "The forty ends at 40 yd, so the hollow dot parks there.",
               fontsize=9.5, color=MUTED, va="top")
        f.text(0.04, 0.032, "Rep chosen by rule, not by eye: of all non-excused go routes with a full release/stem/finish read, the longest snap-to-catch time.  "
               "Source: NFL Big Data Bowl 2027 tracking and Combine data.", fontsize=9.5, color=FAINT, va="top")

    # ---- field lane
    def _field(self) -> None:
        d, g, ax = self.d, self.g, self.field
        pad = 3.5
        x0, x1 = g["lat"].min() - pad, g["lat"].max() + pad
        y0, y1 = min(-3.0, g["up"].min() - pad), g["up"].max() + pad
        w = max(x1 - x0, (y1 - y0) * 0.78)  # keep the lane a sensible shape
        cx = (x0 + x1) / 2
        ax.set_xlim(cx - w / 2, cx + w / 2)
        ax.set_ylim(y0, y1)
        ax.set_aspect("equal", adjustable="datalim")
        ax.set_facecolor(FIELD)
        for s in ax.spines.values():
            s.set_visible(False)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.apply_aspect()
        y0, y1 = ax.get_ylim()
        for yd in range(int(np.ceil(y0 / 5) * 5), int(y1) + 1, 5):
            if yd == 0:
                continue
            ax.axhline(yd, color="#DDE2DA", lw=1, zorder=0)
            ax.text(0.97, yd + 0.35, f"{yd} yd past the line", transform=ax.get_yaxis_transform(), fontsize=9, color=FAINT, va="bottom", ha="right", zorder=1,
                    bbox=dict(fc=FIELD, ec="none", pad=0.5))
        ax.axhline(0, color=INK, lw=2.2, zorder=1)
        ax.text(0.03, 0.45, "Line of scrimmage", transform=ax.get_yaxis_transform(), fontsize=9.5, color=INK, fontweight="demibold", va="bottom", zorder=1)
        ax.plot(g["lat"], g["up"], color=FAINT, lw=1.3, ls=(0, (1, 2)), zorder=2, label="path to come")  # full path, faint
        self.trail, = ax.plot([], [], color=GAME, lw=3.6, solid_capstyle="round", zorder=4)
        self.refTrail, = ax.plot([], [], color=REF, lw=1.6, ls=(0, (3, 2)), zorder=3)
        ax.scatter([g["lat"][0]], [g["up"][0]], marker="x", s=55, color=INK, lw=1.8, zorder=5)
        self.dotRef = ax.scatter([], [], s=520, facecolors="none", edgecolors=REF, linewidths=3, zorder=6)
        self.dotGame = ax.scatter([], [], s=360, color=GAME, edgecolors="white", linewidths=2, zorder=7)
        self.fwdMark = ax.scatter([], [], marker="D", s=70, color=INK, zorder=6)
        self.fwdTxt = ax.text(0, 0, "", fontsize=9.5, color=INK, fontweight="demibold", zorder=8, visible=False, va="bottom", ha="left",
                              bbox=dict(fc="white", ec="none", alpha=0.8, pad=1))
        self.refTxt = ax.text(0, 0, "", fontsize=9.5, color=REF, fontweight="demibold", zorder=8, visible=False, va="top", ha="center",
                              bbox=dict(fc="white", ec="none", alpha=0.8, pad=1))
        self.readout = ax.text(0.03, 0.03, "", transform=ax.transAxes, fontsize=11.5, color=INK, fontweight="demibold", va="bottom", zorder=9,
                               bbox=dict(fc="white", ec=LINE, pad=5))
        ax.text(0.98, 0.985, "Top-down, offense moving up", transform=ax.transAxes, fontsize=9, color=FAINT, ha="right", va="top")
        # legend, drawn by hand
        ax.scatter([], [], s=1)

    # ---- speed strip
    def _strip(self) -> None:
        d, g, ax = self.d, self.g, self.strip
        ax.set_xlim(0, g["dg"][-1] * 1.01)
        top = max(float(np.max(d["game"])), float(np.max(d["ghost"]))) + 2.4
        ax.set_ylim(0, top)
        ax.set_ylabel("Speed (yards per second)", fontsize=10)
        ax.set_xlabel("Distance run since the snap (yards)", fontsize=10, labelpad=4)
        ax.tick_params(labelsize=9.5, length=0)
        ax.grid(axis="y", color=LINE, lw=0.8)
        ax.spines["left"].set_visible(False)
        ax.spines["bottom"].set_color(LINE)
        bounds = [("release", 2.0, 10.0), ("stem", 10.0, g["dFwd"]), ("finish", g["dFwd"], g["dg"][-1])]
        for i, (ph, a, b) in enumerate(bounds):
            ax.axvspan(a, b, color="#F4F6F8" if i % 2 == 0 else "#FFFFFF", zorder=0)
            ax.axvline(a, color=LINE, lw=1, zorder=1)
            ax.text((a + b) / 2, top - 0.2, PHASE_LABEL[ph], ha="center", va="top", fontsize=10.5, fontweight="demibold", color=MUTED)
        ax.set_xticks([t for t in range(0, int(g["dg"][-1]) + 1, 10)])
        al = g["al"]
        self.refLine, = ax.plot(np.arange(len(d["ghost"])) * 0 + g["dc"], d["ghost"], color=REF, lw=2.2, ls=(0, (4, 2)), zorder=3)
        ax.text(g["dc"][-1] + 0.6, d["ghost"][-1], "His Combine forty", fontsize=10, color=REF, fontweight="demibold", ha="left", va="center")
        self.alDist, self.alGame, self.alRef = al["dist"], al["game_speed"], al["ghost_speed"]
        self.fillBehind = ax.fill_between([], [], [], color=BEHIND, alpha=0.55, lw=0, zorder=2)
        self.fillAhead = ax.fill_between([], [], [], color=GAME, alpha=0.25, lw=0, zorder=2)
        self.gameLine, = ax.plot([], [], color=GAME, lw=2.8, zorder=4)
        self.gameDot = ax.scatter([], [], s=60, color=GAME, edgecolors="white", linewidths=1.5, zorder=6)
        self.gameLab = ax.text(0, 0, "Game", fontsize=10, color=GAME, fontweight="demibold", va="bottom", ha="right")
        ax.text(0.0, 1.08, "Speed against distance: where he fell short of his forty", transform=ax.transAxes, fontsize=12.5, fontweight="demibold", va="bottom")

    # ---- meter
    def _meter(self) -> None:
        ax, d = self.meter, self.d
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.text(0, 1.12, "Phase meter: how each part of the route compares", transform=ax.transAxes, fontsize=12.5, fontweight="demibold", va="bottom")
        self.cells = {}
        w, gap = 0.31, 0.035
        for i, ph in enumerate(("release", "stem", "finish")):
            x0 = i * (w + gap)
            ax.text(x0, 1.0, PHASE_LABEL[ph], fontsize=11.5, fontweight="demibold", va="top")
            ax.text(x0, 0.875, PHASE_SUB[ph], fontsize=9.5, color=MUTED, va="top")
            box = FancyBboxPatch((x0, 0.18), w, 0.55, boxstyle="round,pad=0,rounding_size=0.025", fc="white", ec=LINE, lw=2, transform=ax.transAxes)
            ax.add_patch(box)
            gp = d["gaps"][ph]
            med = d["medians"][f"{d['position']}|{ph}"]
            sub = ax.text(x0, 0.12, f"{abs(gp):.1f} yd/s {'below' if gp < 0 else 'above'} his forty\ntypical {d['position']}: {abs(med):.1f} {'below' if med < 0 else 'above'}",
                          fontsize=9.5, color=MUTED, va="top", visible=False, linespacing=1.4)
            self.cells[ph] = dict(box=box, x0=x0, w=w, sub=sub, artists=[])

    def _fillCell(self, ph: str, state: str) -> None:
        c, ax = self.cells[ph], self.meter
        col, label, kind = STATE[state]
        if c["artists"]:
            return
        c["box"].set_facecolor(col)
        c["box"].set_edgecolor(col)
        fg = "white" if state == "ahead" else INK
        cx = c["x0"] + c["w"] / 2
        glyph_ax = ax
        # glyph drawn in axes fraction; correct for non-square axes by sizing in x
        asp = ax.get_position().height * self.fig.get_size_inches()[1] / (ax.get_position().width * self.fig.get_size_inches()[0])
        sz = 0.032
        pts = ([[cx - sz, cx + sz, cx], [0.52 - sz / asp * 0.6, 0.52 - sz / asp * 0.6, 0.52 + sz / asp * 0.8]] if kind == "up" else
               [[cx - sz, cx + sz, cx], [0.58 + sz / asp * 0.6, 0.58 + sz / asp * 0.6, 0.58 - sz / asp * 0.8]] if kind == "down" else None)
        if pts is not None:
            c["artists"] += glyph_ax.fill(pts[0], pts[1], color=fg, transform=ax.transAxes, zorder=5)
        else:
            c["artists"].append(ax.add_patch(Rectangle((cx - sz, 0.555 - sz / asp * 0.18), 2 * sz, sz / asp * 0.36, color=fg, transform=ax.transAxes, zorder=5)))
        c["artists"].append(ax.text(cx, 0.36, label, ha="center", va="center", fontsize=17, fontweight="demibold", color=fg, zorder=5))
        c["sub"].set_visible(True)

    # ---- per frame
    def update(self, k: int) -> list[Any]:
        d, g = self.d, self.g
        k = min(k, g["n"] - 1)
        self.trail.set_data(g["lat"][:k + 1], g["up"][:k + 1])
        self.refTrail.set_data(g["refX"][:k + 1], g["refY"][:k + 1])
        self.dotGame.set_offsets([[g["lat"][k], g["up"][k]]])
        self.dotRef.set_offsets([[g["refX"][k], g["refY"][k]]])
        # event marks
        if k >= g["kFwd"]:
            self.fwdMark.set_offsets([[g["lat"][g["kFwd"]], g["up"][g["kFwd"]]]])
            self.fwdTxt.set_position((g["lat"][g["kFwd"]] + 0.6, g["up"][g["kFwd"]] + 0.9))
            self.fwdTxt.set_text("Ball thrown")
            self.fwdTxt.set_visible(True)
        else:
            self.fwdMark.set_offsets(np.empty((0, 2)))
            self.fwdTxt.set_visible(False)
        # readout: time-aligned lead of the forty
        t = k * DT
        if k <= g["fortyEnd"]:
            lead = g["dRef"][k] - g["dg"][k]
            self.readout.set_text(f"{t:4.1f} s   |   {abs(lead):.1f} yd {'behind' if lead > 0 else 'ahead of'} his forty pace")
            self.refTxt.set_visible(False)
        else:
            self.readout.set_text(f"{t:4.1f} s   |   his forty ended at 40 yd ({g['fortyEnd'] * DT:.1f} s)")
            self.refTxt.set_position((g["refX"][k], g["refY"][k] - 1.9))
            self.refTxt.set_text("his forty ends here")
            self.refTxt.set_visible(True)
        # strip
        m = self.alDist <= g["dg"][k] + 1e-9
        self.fillBehind.remove()
        self.fillAhead.remove()
        gm, rf, dd = self.alGame[m], self.alRef[m], self.alDist[m]
        self.fillBehind = self.strip.fill_between(dd, gm, rf, where=rf >= gm, color=BEHIND, alpha=0.6, lw=0, interpolate=True, zorder=2)
        self.fillAhead = self.strip.fill_between(dd, gm, rf, where=gm > rf, color=GAME, alpha=0.25, lw=0, interpolate=True, zorder=2)
        self.gameLine.set_data(g["dg"][:k + 1], d["game"][:k + 1])
        self.gameDot.set_offsets([[g["dg"][k], d["game"][k]]])
        self.gameLab.set_position((g["dg"][k] - 0.6, d["game"][k] + 0.45))
        # meter: fill at phase end
        done = {"release": k >= g["kRel"], "stem": k >= g["kFwd"], "finish": k >= g["n"] - 1}
        active = "release" if not done["release"] else "stem" if not done["stem"] else "finish"
        for ph, c in self.cells.items():
            if done[ph]:
                self._fillCell(ph, d["bins"][ph])
            else:
                c["box"].set_edgecolor(INK if ph == active else LINE)
        return []


def saveStill(d: dict[str, Any]) -> Path:
    h = Hero(d)
    h.update(h.g["n"] - 1)
    p = OUT / "hero_still.png"
    h.fig.savefig(p, dpi=100, facecolor=BG)
    plt.close(h.fig)
    return p


def saveGif(d: dict[str, Any], dpi: int = 72, hold: int = 25, step: int = 1) -> Path:
    h = Hero(d, figsize=(16, 9), dpi=dpi)
    frames = list(range(0, h.g["n"], step)) + [h.g["n"] - 1] * hold
    anim = FuncAnimation(h.fig, h.update, frames=frames, blit=False)
    p = OUT / "hero.gif"
    anim.save(p, writer=PillowWriter(fps=int(round(10 / step))), dpi=dpi)
    plt.close(h.fig)
    return p


# ---------------------------------------------------------------------------------------------
# Style tile
# ---------------------------------------------------------------------------------------------
def lum(hexc: str) -> float:
    """CIE L* of an sRGB hex colour (0 black to 100 white), for the greyscale check."""
    c = np.array([int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    y = float(c @ [0.2126, 0.7152, 0.0722])
    return 116 * y ** (1 / 3) - 16 if y > 0.008856 else 903.3 * y


def saveTile(d: dict[str, Any]) -> Path:
    setStyle()
    fig = plt.figure(figsize=(16, 9), dpi=100, facecolor=BG)
    fig.text(0.04, 0.945, "Style tile: one blue-orange system that survives greyscale", fontsize=21, fontweight="demibold", va="center")
    fig.text(0.04, 0.893, "Blue is his game run, orange is the gap, grey is the Combine reference and excused reps. Every state also carries a glyph and a word.", fontsize=11.5, color=MUTED, va="center")
    sw = [("Game run", GAME), ("Gap / behind", BEHIND), ("Combine reference, excused", REF), ("On pace", ONPACE), ("Ahead", AHEAD)]
    # swatches: colour on top, its greyscale (CIE L*) underneath
    ax = fig.add_axes([0.04, 0.58, 0.50, 0.25])
    ax.set_xlim(0, len(sw))
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.text(0, 1.04, "Palette, in colour and in greyscale", fontsize=12.5, fontweight="demibold", va="bottom")
    for i, (name, hx) in enumerate(sw):
        ax.add_patch(Rectangle((i + 0.04, 0.50), 0.92, 0.42, fc=hx, ec="none"))
        L = lum(hx)
        yl = ((L + 16) / 116) ** 3 if L > 8 else L / 903.3
        gcol = "#" + f"{int(round((12.92 * yl if yl <= 0.0031308 else 1.055 * yl ** (1 / 2.4) - 0.055) * 255)):02X}" * 3
        ax.add_patch(Rectangle((i + 0.04, 0.22), 0.92, 0.22, fc=gcol, ec=LINE))
        ax.text(i + 0.5, 0.115, name, ha="center", va="center", fontsize=9.8, fontweight="demibold")
        ax.text(i + 0.5, 0.03, f"{hx}   L* {L:.0f}", ha="center", va="center", fontsize=9.3, color=MUTED)
    # type
    tx = fig.add_axes([0.58, 0.58, 0.38, 0.25])
    tx.axis("off")
    tx.text(0, 1.04, "Type: Avenir Next, three sizes", fontsize=12.5, fontweight="demibold", va="bottom", transform=tx.transAxes)
    tx.text(0, 0.80, "Sentence title, 21 pt demibold", fontsize=21, fontweight="demibold", va="center", transform=tx.transAxes)
    tx.text(0, 0.52, "Panel heading, 12.5 pt demibold", fontsize=12.5, fontweight="demibold", va="center", transform=tx.transAxes)
    tx.text(0, 0.30, "Body and axis text, 9.5 to 11.5 pt, in slate grey", fontsize=10.5, color=MUTED, va="center", transform=tx.transAxes)
    tx.text(0, 0.08, "Numbers: yards, seconds, yards per second. Never jargon.", fontsize=10.5, color=MUTED, va="center", transform=tx.transAxes)
    # meter glyph in all states + excused
    mx = fig.add_axes([0.04, 0.20, 0.50, 0.30])
    mx.axis("off")
    mx.set_xlim(0, 1)
    mx.set_ylim(0, 1)
    mx.text(0, 1.04, "Phase meter glyph: every state", fontsize=12.5, fontweight="demibold", va="bottom")
    states = [("Not yet", None, "pending"), ("Behind", BEHIND, "down"), ("On pace", ONPACE, "flat"), ("Ahead", AHEAD, "up"), ("Excused", "excused", None)]
    w = 0.185
    for i, (lab, col, kind) in enumerate(states):
        x0 = i * (w + 0.0187)
        ec, fc, fg = LINE, "white", INK
        hatch = None
        if col == "excused":
            fc, ec, hatch, fg = "#EDEFF2", REF, "////", REF
        elif col:
            fc = ec = col
            fg = "white" if col == AHEAD else INK
        mx.add_patch(FancyBboxPatch((x0, 0.30), w, 0.58, boxstyle="round,pad=0,rounding_size=0.02", fc=fc, ec=ec, lw=2, hatch=hatch))
        cx = x0 + w / 2
        if kind in ("up", "down"):
            sgn = 1 if kind == "up" else -1
            sz = 0.03
            mx.fill([cx - sz, cx + sz, cx], [0.66 - sgn * 0.05, 0.66 - sgn * 0.05, 0.66 + sgn * 0.08], color=fg)
        elif kind == "flat":
            mx.add_patch(Rectangle((cx - 0.03, 0.655), 0.06, 0.03, color=fg))
        elif kind == "pending":
            mx.text(cx, 0.66, "...", ha="center", va="center", fontsize=18, color=FAINT)
        else:
            pass
        mx.text(cx, 0.45, lab, ha="center", va="center", fontsize=13, fontweight="demibold", color=fg,
                bbox=dict(fc="#EDEFF2", ec="none", pad=1.5) if col == "excused" else None)
        mx.text(cx, 0.17, {"Not yet": "outline only", "Behind": "slower than typical WR", "On pace": "within 1 yd/s of typical", "Ahead": "faster than typical WR", "Excused": "speed was not the point"}[lab],
                ha="center", va="top", fontsize=9, color=MUTED)
    # mini card thumbnail (real rep, drawn by the same scene code at small size)
    h = Hero(d, figsize=(16, 9), dpi=40)
    h.update(h.g["n"] - 1)
    h.fig.canvas.draw()
    thumb = np.asarray(h.fig.canvas.buffer_rgba())
    plt.close(h.fig)
    ax2 = fig.add_axes([0.58, 0.12, 0.38, 0.40])
    ax2.imshow(thumb)
    ax2.set_xticks([])
    ax2.set_yticks([])
    for s in ax2.spines.values():
        s.set_color(LINE)
        s.set_linewidth(1.5)
    fig.text(0.58, 0.535, "Card thumbnail: the same scene at 640 px wide", fontsize=12.5, fontweight="demibold", va="bottom")
    fig.text(0.04, 0.07, "Rules: filled blue = him, hollow grey = his Combine; orange only ever means a gap; ink for lines and text; no gridlines beyond a light rule; one sentence per title.",
             fontsize=10, color=MUTED, va="top")
    p = OUT / "style_tile.png"
    fig.savefig(p, dpi=100, facecolor=BG)
    plt.close(fig)
    return p


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", nargs="?", default="all", choices=["prep", "still", "gif", "tile", "all"])
    ap.add_argument("--rank", type=int, default=0)
    ap.add_argument("--dpi", type=int, default=72)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    d = prepare(a.rank)
    print("rep", [int(v) for v in d["ids"]], d["bins"], d["position"], d["cls"], d["season"], d["week"])
    if a.what in ("still", "all"):
        print(saveStill(d))
    if a.what in ("tile", "all"):
        print(saveTile(d))
    if a.what in ("gif", "all"):
        print(saveGif(d, dpi=a.dpi))


if __name__ == "__main__":
    main()
