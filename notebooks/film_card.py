"""The pacer film card, the hero GIF (F1), the Monday page (F5) and the hero gallery. Post-lock, exploratory.

The card draws the line the meter actually judges: pace = his Combine forty slowed by the typical position x phase
loss (writeup_numbers.pacerTrace), with a +-1 yd/s ribbon. Meter bins are READ from results/film-meter.json, never
recomputed. No "yards behind the pacer" number is printed anywhere (it depends on an arbitrary early-yards choice).

CLI:  python notebooks/film_card.py prep | f1 | f5 | gallery | qe3 | all
Raw tracking is read through bowl.paths.rawDataDir(); a rep cache lives outside the repo (CACHE).
"""

import argparse
import io
import json
import os
import pickle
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
import matplotlib.pyplot as plt
import writeup_numbers as wn
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from bowl import style as S
from bowl.paths import rawDataDir, resultsDir

CACHE = Path(os.environ.get("CARD_CACHE", "/private/tmp/claude-501/cards"))
FIGS = resultsDir() / "figures"
DT = fq.DT_S
FIELD = "#F4F5F2"
COACH = os.environ.get("COACH_FIGS") == "1"  # coach version of F5: no label footer
RIBBON = "#ECEAE4"
ROUTE_WORD = {"GO": "go", "POST": "post", "CORNER": "corner", "WHEEL": "wheel"}
EXCUSE_WORD = {"ball_out_before_runway": "ball out before he could reach top speed", "no_pass": "no pass",
               "play_over_elsewhere": "play went elsewhere", "back_shoulder_timing": "back-shoulder or timing throw",
               "te_chip_release": "TE chip"}
WATCH = {"release": "Jammed or re-routed, a planned hesitation, or squeezed to the sideline?",
         "stem": "Selling something, reading the safety, or caught in a hand-fight?",
         "finish": "Came back for an underthrow, or slowed to find the ball? Check the throw first.",
         "ahead": "Teaching tape: what did he do right?",
         "on_pace": "Nothing to fix on speed."}
STATE_WORD = {"behind": "behind pace", "on_pace": "on pace", "ahead": "ahead of pace", None: "not scored"}


def repKey(rep: fq.Rep) -> str:
    return f"{rep.play[0]}-{rep.play[1]}-{rep.nfl_id}"


def watchQuestion(bins: dict[str, str | None], peer: dict[str, float | None]) -> str:
    """One film question from the meter pattern: the most-behind phase wins; else teaching tape if any ahead."""
    behind = [p for p in S.PHASES if bins.get(p) == "behind"]
    if behind:
        return WATCH[min(behind, key=lambda p: peer.get(p) if peer.get(p) is not None else 0.0)]
    if any(bins.get(p) == "ahead" for p in S.PHASES):
        return WATCH["ahead"]
    return WATCH["on_pace"]


# ---------------------------------------------------------------------------------------------
# Data bundle (slow once, cached)
# ---------------------------------------------------------------------------------------------
def loadTracking(mine: list[fq.Rep]) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Post-snap x/y paths and play context (down, clock, yard line) for these reps, keyed 'game-play-nfl'."""
    import polars as pl

    raw = rawDataDir()
    fmt = "%Y-%m-%dT%H:%M:%S%.3f"
    paths: dict[str, dict[str, Any]] = {}
    for season in sorted({r.season for r in mine}):
        keys = [(r.play[0], r.play[1], r.nfl_id) for r in mine if r.season == season]
        kdf = pl.DataFrame(keys, schema=["game_id", "play_id", "nfl_id"], orient="row")
        t = (pl.scan_csv(raw / f"game_tracking_{season}.csv", null_values=["NA"], schema_overrides={"time": pl.Utf8, "event": pl.Utf8})
             .join(kdf.lazy(), on=["game_id", "play_id", "nfl_id"])
             .select("game_id", "play_id", "nfl_id", "time", "x", "y", "s", "event").collect()
             .with_columns(pl.col("time").str.to_datetime(fmt).dt.epoch("ms").alias("ms")).sort("ms"))
        for (g, p, n), grp in t.group_by(["game_id", "play_id", "nfl_id"]):
            ev = grp["event"].to_list()
            ms = grp["ms"].to_numpy()
            snaps = [m for m, e in zip(ms, ev, strict=True) if e == "ball_snap"]
            if not snaps:
                continue
            keep = ms >= snaps[0]
            paths[f"{g}-{p}-{n}"] = {"x": grp["x"].to_numpy()[keep], "y": grp["y"].to_numpy()[keep]}
    allKeys = pl.DataFrame([(r.play[0], r.play[1], r.nfl_id) for r in mine], schema=["game_id", "play_id", "nfl_id"], orient="row")
    pp = (pl.scan_csv(raw / "player_play.csv", null_values=["NA"]).join(allKeys.lazy(), on=["game_id", "play_id", "nfl_id"])
          .select("game_id", "play_id", "nfl_id", "quarter", "game_clock", "down", "yards_to_go", "possession_team",
                  "yardline_side", "yardline_number", "play_direction").collect())
    plays = {f"{r['game_id']}-{r['play_id']}-{r['nfl_id']}": r for r in pp.iter_rows(named=True)}
    return paths, plays


def prepBundle() -> dict[str, Any]:
    """Reps for the hero player (all his reps) and the gallery picks, their tracking paths and play labels."""
    f = CACHE / "bundle.pkl"
    if f.exists():
        return pickle.loads(f.read_bytes())
    import film_meter as fm
    import polars as pl

    numbers = json.loads((resultsDir() / "writeup-numbers.json").read_text())
    hero = numbers["hero"]
    pick = hero["pick"] if "pick" in hero else hero["hero"]
    heroKey = pick["id"] if isinstance(pick, dict) else str(pick)
    player = int(heroKey.split("-")[2])
    wanted = {heroKey} | {n["id"] for n in hero["next"]}
    reps = fm.buildReps()[0]
    mine = [r for r in reps if r.nfl_id == player or repKey(r) in wanted]
    paths, plays = loadTracking(mine)
    raw = rawDataDir()
    cls = int(pl.read_csv(raw / "players.csv", null_values=["NA"], columns=["nfl_id", "draft_year"])
              .filter(pl.col("nfl_id") == player)["draft_year"][0])
    out = {"reps": mine, "paths": paths, "plays": plays, "heroKey": heroKey, "player": player, "cls": cls,
           "next": [n["id"] for n in hero["next"]]}
    CACHE.mkdir(parents=True, exist_ok=True)
    f.write_bytes(pickle.dumps(out))
    return out


def anchorData() -> dict[str, Any]:
    return json.loads((resultsDir() / "anchor.json").read_text())


def qe3Pick() -> dict[str, Any]:
    return json.loads((resultsDir() / "qe3-disagreement.json").read_text())["Q3_card"]


def prepQe3Bundle() -> dict[str, Any]:
    """The Q-E3 rule's pick rep (results/qe3-disagreement.json Q3_card.pick): rep, tracking path, play context, draft class."""
    f = CACHE / "bundle_qe3.pkl"
    pick = qe3Pick()["pick"]
    if f.exists():
        out = pickle.loads(f.read_bytes())
        if out["key"] == pick["rep_key"]:
            return out
    import film_meter as fm
    import polars as pl

    reps = fm.buildReps()[0]
    mine = [r for r in reps if repKey(r) == pick["rep_key"]]
    paths, plays = loadTracking(mine)
    cls = int(pl.read_csv(rawDataDir() / "players.csv", null_values=["NA"], columns=["nfl_id", "draft_year"])
              .filter(pl.col("nfl_id") == pick["nfl_id"])["draft_year"][0])
    out = {"reps": mine, "paths": paths, "plays": plays, "key": pick["rep_key"], "cls": cls}
    CACHE.mkdir(parents=True, exist_ok=True)
    f.write_bytes(pickle.dumps(out))
    return out


def meterData() -> dict[str, Any]:
    return json.loads((resultsDir() / "film-meter.json").read_text())["A_meter"]


# ---------------------------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------------------------
def cardGeometry(rep: fq.Rep, path: dict[str, Any], play: dict[str, Any], ref: dict[str, Any]) -> dict[str, Any]:
    """Arrays for one card: his path upfield/lateral, distance run, pace on his distance axis, the pacer on his path."""
    n = len(rep.game_speed)
    dg = fq.cumDist(rep.game_speed)
    fromOwn = play["yardline_number"] if play["yardline_side"] == play["possession_team"] else 100 - play["yardline_number"]
    right = play["play_direction"] == "right"
    los = 10 + fromOwn if right else 110 - fromOwn
    sign = 1.0 if right else -1.0
    x, y = path["x"][:n], path["y"][:n]
    up, lat = sign * (x - los), -sign * y
    lat = lat - lat[0]
    tr = wn.pacerTrace(rep, ref)
    dMax = max(float(dg[-1]), float(tr["dist"][-1]))
    dAxis = np.arange(0.0, dMax + 1e-9, fq.GRID_YD)
    pace = np.where(dAxis <= tr["dist"][-1], np.interp(dAxis, tr["dist"], tr["pace"]), tr["pace"][-1])
    forty = np.interp(dAxis, fq.cumDist(rep.ghost_speed), rep.ghost_speed, right=np.nan)
    tPacer = [wn.pacerDistanceAt(tr, k * DT)[0] for k in range(n)]
    # pacer on HIS path: interpolate his path by distance; past his last yard, continue along his last direction
    dirv = np.array([lat[-1] - lat[max(0, n - 4)], up[-1] - up[max(0, n - 4)]])
    dirv = dirv / (np.linalg.norm(dirv) or 1.0)
    px, py = [], []
    for dp in tPacer:
        if dp <= dg[-1]:
            px.append(float(np.interp(dp, dg, lat)))
            py.append(float(np.interp(dp, dg, up)))
        else:
            px.append(float(lat[-1] + dirv[0] * (dp - dg[-1])))
            py.append(float(up[-1] + dirv[1] * (dp - dg[-1])))
    kFwd = min(int(round(rep.t_forward / DT)), n - 1) if rep.t_forward is not None else n - 1
    kRel = int(np.argmax(dg >= 10.0)) if dg[-1] >= 10.0 else n - 1
    return dict(n=n, dg=dg, up=up, lat=lat, dAxis=dAxis, pace=pace, forty=forty, px=np.array(px), py=np.array(py),
                kFwd=kFwd, kRel=kRel, dFwd=float(dg[kFwd]), right=right)


def headerText(rep: fq.Rep, play: dict[str, Any], cls: int, context: list[str], name: str | None = None) -> tuple[str, str]:
    """Card header (left) and chips (right), football words only."""
    dn = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th"}.get(play.get("down"), "")
    left = ((f"{name} · " if name else "") + f"{rep.position} · {cls} class · {rep.season} week {rep.week} · Q{play.get('quarter')} {play.get('game_clock')} · "
            f"{dn} & {play.get('yards_to_go')} · {ROUTE_WORD.get(rep.route, rep.route.lower())}")
    return left, "  ".join(f"[{c}]" for c in context)


# ---------------------------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------------------------
def drawCard(fig: Figure, rect: tuple[float, float, float, float], rep: fq.Rep, geo: dict[str, Any], cell: dict[str, Any],
             header: tuple[str, str], upto: int | None = None, compact: bool = False) -> dict[str, Any]:
    """Draw one film card into the figure rectangle (x0, y0, w, h, figure fractions). upto = last frame shown (GIF).

    Returns the artists the GIF updates."""
    x0, y0, w, h = rect
    k = geo["n"] - 1 if upto is None else upto
    fs = 0.85 if compact else 1.0
    fig.patches.append(Rectangle((x0, y0), w, h, transform=fig.transFigure, fc=S.PAPER, ec=S.RULE, lw=1.0, zorder=-1))
    fig.text(x0 + 0.012 * w / 0.96, y0 + h - 0.035 * h, header[0], ha="left", va="top", fontsize=11 * fs, fontweight="bold", color=S.INK)
    if header[1]:
        fig.text(x0 + w - 0.012, y0 + h - 0.035 * h, header[1], ha="right", va="top", fontsize=9.5 * fs, color=S.REFERENCE)

    # lane
    lane = fig.add_axes((x0 + 0.02 * w, y0 + 0.08 * h, 0.27 * w, 0.78 * h))
    lane.set_facecolor(FIELD)
    upMax = max(float(np.max(geo["up"])), float(np.max(geo["py"]))) + 3
    latMin = min(float(np.min(geo["lat"])), float(np.min(geo["px"]))) - 4
    latMax = max(float(np.max(geo["lat"])), float(np.max(geo["px"]))) + 4
    half = max(latMax - latMin, upMax / 1.6) / 2
    mid = (latMax + latMin) / 2
    lane.set_xlim(mid - half, mid + half)
    lane.set_ylim(-4, upMax)
    for yd in range(5, int(upMax) + 1, 5):
        lane.axhline(yd, color="white", lw=1.4, zorder=0)
        lane.text(mid + half - 0.5, yd + 0.3, f"{yd}", ha="right", va="bottom", fontsize=7.5 * fs, color=S.REFERENCE)
    lane.axhline(0, color=S.INK, lw=1.6)
    lane.text(mid - half + 0.6, -0.6, "line of scrimmage", ha="left", va="top", fontsize=7.5 * fs, color=S.INK)
    lane.plot(geo["lat"], geo["up"], color=S.RULE, lw=1.2, zorder=1)
    trail, = lane.plot(geo["lat"][: k + 1], geo["up"][: k + 1], color=S.GAME, lw=2.4, zorder=2)
    if k >= geo["kFwd"]:
        lane.plot(geo["lat"][geo["kFwd"]], geo["up"][geo["kFwd"]], marker="D", ms=6 * fs, color=S.INK, zorder=4)
        lane.text(geo["lat"][geo["kFwd"]] - 1.2, geo["up"][geo["kFwd"]], "throw", fontsize=8 * fs, va="center", ha="right", color=S.INK)
    pacer, = lane.plot([geo["px"][k]], [geo["py"][k]], marker="o", ms=11 * fs, mfc="none", mec=S.REFERENCE, mew=2.2, zorder=3)
    me, = lane.plot([geo["lat"][k]], [geo["up"][k]], marker="o", ms=10 * fs, color=S.GAME, mec="white", mew=1.2, zorder=5)
    lane.set_xticks([])
    lane.set_yticks([])
    for sp in lane.spines.values():
        sp.set_visible(False)
    lane.set_title("him (blue) and the pacer (ring)", fontsize=8.5 * fs, color=S.REFERENCE, loc="left", pad=3)

    # speed panel
    sp_ = fig.add_axes((x0 + 0.36 * w, y0 + 0.42 * h, 0.61 * w, 0.43 * h))
    d, pace = geo["dAxis"], geo["pace"]
    xmax = float(geo["dg"][-1]) + 1
    sp_.fill_between(d, pace - S_BAND, pace + S_BAND, color=RIBBON, lw=0, zorder=0)
    sp_.plot(d, pace, color=S.REFERENCE, lw=1.6, ls=(0, (4, 2)), zorder=2)
    sp_.plot(d, geo["forty"], color=S.REFERENCE, lw=0.8, alpha=0.6, zorder=1)
    xl = min(16.0, 0.45 * xmax)
    sp_.text(xl, float(np.interp(xl, d, np.nan_to_num(geo["forty"], nan=float(np.nanmax(geo["forty"]))))) + 0.35, "his forty",
             ha="center", va="bottom", fontsize=7.5 * fs, color=S.REFERENCE)
    pi = np.interp(geo["dg"], d, pace)
    gs = rep.game_speed
    dd, ss, pp_ = geo["dg"][: k + 1], gs[: k + 1], pi[: k + 1]
    # shade only inside parts of the route whose meter box carries that call, so shading and box never disagree
    spans = {"release": (fq.STANCE_ALLOW_YD, 10.0), "stem": (10.0, geo["dFwd"]), "finish": (geo["dFwd"], float(geo["dg"][-1]) + 1)}
    inBehind = np.zeros(len(dd), bool)
    inAhead = np.zeros(len(dd), bool)
    for ph, (lo, hi) in spans.items():
        m = (dd >= lo) & (dd <= hi)
        if cell["bin"].get(ph) == "behind":
            inBehind |= m
        elif cell["bin"].get(ph) == "ahead":
            inAhead |= m
    sp_.fill_between(dd, ss, pp_ - S_BAND, where=(ss < pp_ - S_BAND) & inBehind, color=S.BEHIND, alpha=0.45, lw=0, interpolate=True, zorder=1)
    sp_.fill_between(dd, ss, pp_ + S_BAND, where=(ss > pp_ + S_BAND) & inAhead, color=S.AHEAD, alpha=0.35, lw=0, interpolate=True, zorder=1)
    line, = sp_.plot(dd, ss, color=S.GAME, lw=2.4, zorder=3)
    for xb in (fq.STANCE_ALLOW_YD, 10.0, geo["dFwd"]):
        sp_.axvline(xb, color=S.RULE, lw=0.9, zorder=0)
    ytop = max(float(np.nanmax(geo["forty"])), float(np.max(gs))) + 1.6
    for name, a, b in (("release", 2.0, 10.0), ("stem", 10.0, geo["dFwd"]), ("finish", geo["dFwd"], xmax)):
        if b - a > 2.5:
            sp_.text((a + b) / 2, ytop - 0.2, name, ha="center", va="top", fontsize=8.5 * fs, color=S.REFERENCE)
    sp_.text(geo["dFwd"] - 0.25, 0.04 * ytop, "throw", rotation=90, ha="right", va="bottom", fontsize=8 * fs, fontweight="bold", color=S.INK)
    sp_.set_xlim(0, xmax)
    sp_.set_ylim(0, ytop)
    sp_.set_ylabel("speed (yd/s; 1 yd/s ≈ 2 mph)", fontsize=8.5 * fs)
    sp_.set_xlabel("yards run since the snap", fontsize=8.5 * fs, labelpad=8)
    sp_.tick_params(labelsize=8 * fs)
    sp_.set_title("dashed: pace = his forty, slowed by what receivers typically lose in each part · band: within 1 yd/s · thin: his forty",
                  fontsize=7.4 * fs, color=S.REFERENCE, loc="left", pad=3)

    # meter + watch
    mt = fig.add_axes((x0 + 0.36 * w, y0 + 0.05 * h, 0.61 * w, 0.25 * h))
    mt.set_xlim(0, 3.6)
    mt.set_ylim(0, 1.25)
    mt.axis("off")
    ends = {"release": geo["kRel"], "stem": geo["kFwd"], "finish": geo["n"] - 1}
    cells = {}
    for i, ph in enumerate(S.PHASES):
        st = cell["bin"].get(ph)
        shown = st if (st is not None and k >= ends[ph]) else None
        if st is not None and shown is None:
            mt.add_patch(Rectangle((i * 1.2, 0.35), 1.1, 0.75, fc=S.PAPER, ec=S.RULE, lw=1.0))
        else:
            S.drawMeterCell(mt, i * 1.2, 0.35, 1.1, 0.75, shown, fontsize=11 * fs, word=True)
        mt.text(i * 1.2 + 0.55, 1.15, ph.capitalize(), ha="center", va="bottom", fontsize=9 * fs, fontweight="bold")
        cells[ph] = shown
    done = k >= geo["n"] - 1
    mt.text(0.0, 0.12, ("Watch: " + watchQuestion(cell["bin"], cell.get("peer", {}))) if done else " ",
            ha="left", va="center", fontsize=10 * fs, fontweight="bold", color=S.INK)
    return {"lane": lane, "speed": sp_, "meter": mt, "trail": trail, "me": me, "pacer": pacer, "line": line}


NOTE = "Each call scores the part's average gap to the pacer, net of the typical receiver's gap in that part; within 1 yd/s is on pace."
S_BAND = 1.0  # the locked +-1.0 yd/s band (film_meter.BIN_YPS)


def heroBits(b: dict[str, Any], key: str) -> tuple[fq.Rep, dict[str, Any], dict[str, Any], tuple[str, str]]:
    meter = meterData()
    ref = meter["reference_medians_all_non_excused"]
    rep = next(r for r in b["reps"] if repKey(r) == key)
    geo = cardGeometry(rep, b["paths"][key], b["plays"][key], ref)
    cell = meter["cells_by_rep"][key]
    return rep, geo, cell, headerText(rep, b["plays"][key], b["cls"], cell.get("context", []))


def caption(rep: fq.Rep, cell: dict[str, Any]) -> str:
    """Generated one-line summary of the meter, e.g. 'On pace off the line and through the stem, behind pace at the finish.'"""
    b = cell["bin"]
    parts = [f"{STATE_WORD[b.get(p)]} in the {p}" for p in S.PHASES if b.get(p) is not None]
    s = ", ".join(parts)
    return s[0].upper() + s[1:] + "."


SUBTITLE = ("His real route against the pacer: his Combine forty, slowed by what receivers typically lose in each part of the route. "
            "The calls are effectively judged against his position group.")
TITLE_CARD = "Sunday: the same speed as a pacer, slowed by what receivers lose on a route"


def comboTrace(anchor: dict[str, Any]) -> np.ndarray:
    """The anchor's chosen Combine forty attempt (results/anchor.json): trimmed 10 Hz speed trace, yd/s."""
    pid = int(anchor["player"]["nfl_id"])
    idx = int(anchor["forty_attempts"]["chosen"]["index"])
    tr = fq.usableForty({pid})[pid][idx]
    assert abs(fq.attemptTop(tr) - anchor["forty_attempts"]["chosen"]["top_speed_yps"]) < 5e-3, "attempt does not match anchor.json"
    return np.asarray(tr, dtype=float)


def comboFrame(a: np.ndarray, k: int, anchor: dict[str, Any], cls: int, W: float = 12.0, H: float = 6.75, title: bool = True) -> Figure:
    """One frame of the Indianapolis beat: a dot on a straight 40-yd lane (top-down) and speed against yards run, drawing in."""
    ch = anchor["forty_attempts"]
    name, pos = anchor["player"]["display_name"], anchor["player"]["position"]
    d = fq.cumDist(a)
    fig = plt.figure(figsize=(W, H))
    if title:
        S.sentenceTitle(fig, "Combine, Indianapolis: his forty",
                        f"{name} · {pos} · {cls} class · one of his {ch['n_usable']} usable attempts, the one closest to his own average top speed. "
                        "Real time, 10 frames a second.")
    x0, w = 0.02, 0.96
    fig.patches.append(Rectangle((x0, 0.06), w, 0.80, transform=fig.transFigure, fc=S.PAPER, ec=S.RULE, lw=1.0, zorder=-1))
    fig.text(x0 + 0.012, 0.86 - 0.025, f"{pos} · {cls} class · {name} · the run, from above", ha="left", va="top", fontsize=11, fontweight="bold", color=S.INK)
    lane = fig.add_axes((x0 + 0.03, 0.56, w - 0.06, 0.20))
    lane.set_facecolor(FIELD)
    lane.set_xlim(-1.5, 42)
    lane.set_ylim(-1, 1)
    for yd in range(0, 41, 5):
        lane.axvline(yd, color="white", lw=1.4, zorder=0)
        lane.text(yd, -1.12, "start" if yd == 0 else (f"{yd} yd" if yd < 40 else "40 yd"), ha="center", va="top", fontsize=8, color=S.REFERENCE)
    lane.axvline(40, color=S.INK, lw=1.6)
    lane.plot(d[: k + 1], np.zeros(k + 1), color=S.GAME, lw=2.4, zorder=2)
    lane.plot([d[k]], [0], marker="o", ms=12, color=S.GAME, mec="white", mew=1.2, zorder=5)
    lane.text(-1.2, 0.8, f"clip time {k * DT:.1f} s", ha="left", va="top", fontsize=10, fontweight="bold", color=S.INK)
    lane.set_xticks([])
    lane.set_yticks([])
    for sp in lane.spines.values():
        sp.set_visible(False)
    sp_ = fig.add_axes((x0 + 0.07, 0.14, w - 0.10, 0.33))
    sp_.plot(d[: k + 1], a[: k + 1], color=S.GAME, lw=2.4, zorder=3)
    sp_.axvline(40, color=S.INK, lw=1.0, zorder=0)
    sp_.set_xlim(-1.5, 42)
    sp_.set_ylim(0, float(np.max(a)) + 1.6)
    sp_.set_xlabel("yards run", fontsize=9, labelpad=6)
    sp_.set_ylabel("speed (yd/s; 1 yd/s ≈ 2 mph)", fontsize=9)
    sp_.tick_params(labelsize=8)
    if k >= len(a) - 1:
        top = float(ch["chosen"]["top_speed_yps"])
        sp_.axhline(top, color=S.REFERENCE, lw=0.9, ls=(0, (4, 2)), zorder=1)
        sp_.text(1.0, top + 0.25, f"top speed {top:.1f} yd/s", ha="left", va="bottom", fontsize=9, color=S.INK)
    if not COACH:
        fig.text(0.02, 0.02, "His forty attempt chosen by a fixed rule (see the notebook). Post-lock, exploratory.", fontsize=8, color=S.REFERENCE)
    return fig


def titleCard(W: float = 12.0, H: float = 6.75) -> Figure:
    fig = plt.figure(figsize=(W, H))
    fig.text(0.5, 0.5, TITLE_CARD, ha="center", va="center", fontsize=21, fontweight="bold", color=S.INK, wrap=True)
    return fig


def figF1(b: dict[str, Any]) -> list[Path]:
    """Odunze hero (anchor v1, kept for the notebook; files carry the _odunze suffix). Figure 1 itself is figF1V2."""
    S.applyClipboardStyle()
    rep, geo, cell, hdr0 = heroBits(b, b["heroKey"])
    anchor = anchorData()
    assert repKey(rep) == anchor["figure1_rep"]["rep_key"], "hero rep differs from anchor.json"
    name = anchor["player"]["display_name"]
    hdr = headerText(rep, b["plays"][b["heroKey"]], b["cls"], cell.get("context", []), name=name)
    combo = comboTrace(anchor)
    out = []
    W, H = 12.0, 6.75
    rule = "Rep picked by a fixed rule, not by eye (see the notebook). Post-lock, exploratory."

    def frame(k: int | None, title: bool = True) -> Figure:
        fig = plt.figure(figsize=(W, H))
        if title:
            S.sentenceTitle(fig, caption(rep, cell), SUBTITLE)
        drawCard(fig, (0.02, 0.06, 0.96, 0.80), rep, geo, cell, hdr, upto=k)
        if not COACH:
            fig.text(0.02, 0.02, rule, fontsize=8, color=S.REFERENCE)
        return fig

    fig = frame(None)
    p = FIGS / "f1_hero_odunze.png"
    fig.savefig(p, dpi=150)
    plt.close(fig)
    out.append(p)

    # filmstrip: Combine forty, then snap, 10 yd, throw, arrival
    panels = [("Indianapolis: his forty", lambda: comboFrame(combo, len(combo) - 1, anchor, b["cls"], title=False))]
    for k, nm in zip([0, geo["kRel"], geo["kFwd"], geo["n"] - 1], ["Sunday: snap", "10 yards", "throw", "ball arrives"], strict=True):
        panels.append((nm, lambda k=k: frame(k, title=False)))
    imgs = []
    for _, mk in panels:
        f = mk()
        buf = io.BytesIO()
        f.savefig(buf, dpi=60, format="png")
        plt.close(f)
        imgs.append(plt.imread(io.BytesIO(buf.getvalue())))
    fig, axs = plt.subplots(2, 3, figsize=(15, 7.2))
    for ax, im, (nm, _) in zip(list(axs.flat)[:5], imgs, panels, strict=True):
        ax.imshow(im)
        ax.set_axis_off()
        ax.set_title(nm, loc="left", fontsize=11, fontweight="bold")
    axs.flat[5].set_axis_off()
    axs.flat[5].text(0.0, 0.62, "Left, then across: his Combine forty,\nthen his Sunday route.", fontsize=12, fontweight="bold", color=S.INK,
                     transform=axs.flat[5].transAxes, va="center")
    axs.flat[5].text(0.0, 0.40, "The dashed line on each Sunday film clip is pace:\nhis forty, slowed by what receivers typically\nlose in each part of the route.",
                     fontsize=10.5, color=S.REFERENCE, transform=axs.flat[5].transAxes, va="center")
    fig.tight_layout()
    p = FIGS / "f1_filmstrip_odunze.png"
    fig.savefig(p, dpi=110)
    plt.close(fig)
    out.append(p)

    # GIF, real time (10 Hz): Indianapolis, a 1 s title card, then Sunday, with a hold on the last frame
    from PIL import Image

    def grab(f: Figure) -> Image.Image:
        buf = io.BytesIO()
        f.savefig(buf, dpi=80, format="png")
        plt.close(f)
        return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")

    cf = [grab(comboFrame(combo, k, anchor, b["cls"])) for k in range(len(combo))]
    tc = grab(titleCard())
    sf = []
    for k in range(geo["n"]):
        f = frame(k)
        f.text(0.98, 0.02, "real time", ha="right", fontsize=8, color=S.REFERENCE)
        sf.append(grab(f))
    palA = cf[-1].quantize(colors=40, method=Image.Quantize.MEDIANCUT)
    palB = sf[-1].quantize(colors=48, method=Image.Quantize.MEDIANCUT)
    q = ([f.quantize(palette=palA, dither=Image.Dither.NONE) for f in cf] + [tc.quantize(palette=palA, dither=Image.Dither.NONE)]
         + [f.quantize(palette=palB, dither=Image.Dither.NONE) for f in sf])
    durs = [int(DT * 1000)] * len(cf) + [1000] + [int(DT * 1000)] * len(sf)
    durs[0] = 1200
    durs[len(cf) - 1] = 800
    durs[-1] = 3500
    p = FIGS / "f1_hero_odunze.gif"
    q[0].save(p, save_all=True, append_images=q[1:], duration=durs, loop=0, optimize=True, disposal=1)
    assert p.stat().st_size <= 4 * 1024 * 1024, f"GIF {p.stat().st_size} bytes > 4 MB"
    out.append(p)
    return out


# ---------------------------------------------------------------------------------------------
# Figure 1, anchor v2 (results/anchor-v2.json): simplified to read at about 700 px wide
# ---------------------------------------------------------------------------------------------
HW, HH, HDPI = 7.0, 4.8, 100  # 700 x 480 px frames
HFS = 11  # smallest text on the figure, pt


def anchorV2() -> dict[str, Any]:
    return json.loads((resultsDir() / "anchor-v2.json").read_text())


def prepBundlePlayer(heroKey: str, cacheName: str) -> dict[str, Any]:
    """All reps of the player in heroKey ("game-play-nfl_id"), with heroKey as the hero rep; cached outside the repo (round 9: McMillan for the coaching packet)."""
    f = CACHE / cacheName
    if f.exists():
        out = pickle.loads(f.read_bytes())
        if out["heroKey"] == heroKey:
            return out
    import film_meter as fm
    import polars as pl

    player = int(heroKey.split("-")[2])
    mine = [r for r in fm.buildReps()[0] if r.nfl_id == player]
    assert any(repKey(r) == heroKey for r in mine), "hero rep not among the player's reps"
    paths, plays = loadTracking(mine)
    cls = int(pl.read_csv(rawDataDir() / "players.csv", null_values=["NA"], columns=["nfl_id", "draft_year"])
              .filter(pl.col("nfl_id") == player)["draft_year"][0])
    out = {"reps": mine, "paths": paths, "plays": plays, "heroKey": heroKey, "player": player, "cls": cls, "next": []}
    CACHE.mkdir(parents=True, exist_ok=True)
    f.write_bytes(pickle.dumps(out))
    return out


def prepBundleV2(pick: dict[str, Any] | None = None, cacheName: str = "bundle_v2.pkl") -> dict[str, Any]:
    """The v2 anchor rep (results/anchor-v2.json pick): rep, tracking path, play context, draft class, cached outside the repo.

    Another rep can be passed as pick (needs game_id, play_id, nfl_id) with its own cacheName; the default is unchanged.
    """
    pick = pick if pick is not None else anchorV2()["pick"]
    key = f"{pick['game_id']}-{pick['play_id']}-{pick['nfl_id']}"
    f = CACHE / cacheName
    if f.exists():
        out = pickle.loads(f.read_bytes())
        if out["heroKey"] == key:
            return out
    import film_meter as fm
    import polars as pl

    mine = [r for r in fm.buildReps()[0] if repKey(r) == key]
    assert len(mine) == 1, "v2 pick rep not found"
    paths, plays = loadTracking(mine)
    cls = int(pl.read_csv(rawDataDir() / "players.csv", null_values=["NA"], columns=["nfl_id", "draft_year"])
              .filter(pl.col("nfl_id") == pick["nfl_id"])["draft_year"][0])
    out = {"reps": mine, "paths": paths, "plays": plays, "heroKey": key, "player": pick["nfl_id"], "cls": cls, "next": []}
    CACHE.mkdir(parents=True, exist_ok=True)
    f.write_bytes(pickle.dumps(out))
    return out


def heroTitle(pick: dict[str, Any]) -> str:
    """One takeaway sentence, built from the recorded phase pattern (only release/stem/finish calls the data shows)."""
    pat = pick["phase_pattern"]
    assert (pat["release"], pat["stem"], pat["finish"]) == ("behind", "on_pace", "ahead"), "title text assumes behind / on pace / ahead"
    return (f"Beside a pacer built from his Combine forty, he started behind, held pace, then finished ahead "
            f"on a {int(pick['rec_yards'])}-yard catch")


def heroFrameV2(rep: fq.Rep, geo: dict[str, Any], cell: dict[str, Any], pick: dict[str, Any], cls: int, k: int,
                title: str | None = None, subtitle: str | None = None, throwLabel: tuple[str, str] | None = None,
                footnote: bool = True, laneLabelLeft: bool = False) -> Figure:
    """One Sunday frame: his path with the pacer ring, speed against the pacer, and the three calls as they are earned.

    title / subtitle override the anchor-rep header text; throwLabel = (lane label, speed-panel label) replaces "throw";
    footnote=False leaves the one-line scoring note to the caller. Defaults keep Figure 1 unchanged."""
    laneThrow, speedThrow = throwLabel if throwLabel is not None else ("throw", "throw")
    from matplotlib.lines import Line2D

    fig = plt.figure(figsize=(HW, HH))
    fig.text(0.02, 0.985, title if title is not None else heroTitle(pick), ha="left", va="top", fontsize=13, fontweight="bold", color=S.INK, wrap=True)
    sub = subtitle if subtitle is not None else (
        f"{pick['display_name']} · {pick['position']} · {rep.season} week {rep.week} · go route, {int(pick['rec_yards'])}-yard catch")
    fig.text(0.02, 0.855, sub,
             ha="left", va="top", fontsize=HFS, color=S.INK)

    # lane
    lane = fig.add_axes((0.02, 0.20, 0.25, 0.56))
    lane.set_facecolor(FIELD)
    upMax = max(float(np.max(geo["up"])), float(np.max(geo["py"]))) + 3
    latMin = min(float(np.min(geo["lat"])), float(np.min(geo["px"]))) - 4
    latMax = max(float(np.max(geo["lat"])), float(np.max(geo["px"]))) + 4
    half = max(latMax - latMin, upMax / 1.6) / 2
    mid = (latMax + latMin) / 2
    lane.set_xlim(mid - half, mid + half)
    lane.set_ylim(-3, upMax)
    for yd in (10, 20, 30):
        if yd < upMax:
            lane.axhline(yd, color="white", lw=1.4, zorder=0)
            lane.text(mid + half - 0.4, yd + 0.3, f"{yd} yd", ha="right", va="bottom", fontsize=HFS, color=S.REFERENCE)
    lane.axhline(0, color=S.INK, lw=1.6)
    lane.plot(geo["lat"], geo["up"], color=S.RULE, lw=1.2, zorder=1)
    lane.plot(geo["lat"][: k + 1], geo["up"][: k + 1], color=S.GAME, lw=2.6, zorder=2)
    if k >= geo["kFwd"]:
        lane.plot(geo["lat"][geo["kFwd"]], geo["up"][geo["kFwd"]], marker="D", ms=6, color=S.INK, zorder=4)
        if laneLabelLeft:
            lane.text(geo["lat"][geo["kFwd"]] - 1.0, geo["up"][geo["kFwd"]], laneThrow, fontsize=HFS, va="center", ha="right", color=S.INK)
        else:
            lane.text(geo["lat"][geo["kFwd"]] + (1.0 if throwLabel is None else 2.2), geo["up"][geo["kFwd"]], laneThrow, fontsize=HFS, va="center", ha="left", color=S.INK)
    lane.plot([geo["px"][k]], [geo["py"][k]], marker="o", ms=12, mfc="none", mec=S.REFERENCE, mew=2.4, zorder=3)
    lane.plot([geo["lat"][k]], [geo["up"][k]], marker="o", ms=10, color=S.GAME, mec="white", mew=1.2, zorder=5)
    lane.set_xticks([])
    lane.set_yticks([])
    for sp in lane.spines.values():
        sp.set_visible(False)

    # speed against the pacer
    sp_ = fig.add_axes((0.40, 0.31, 0.57, 0.45))
    d, pace = geo["dAxis"], geo["pace"]
    xmax = float(geo["dg"][-1]) + 1
    gs = rep.game_speed
    pi = np.interp(geo["dg"], d, pace)
    sp_.fill_between(d, pace - S_BAND, pace + S_BAND, color=RIBBON, lw=0, zorder=0)
    sp_.plot(d, pace, color=S.REFERENCE, lw=1.8, ls=(0, (4, 2)), zorder=2)
    dd, ss, pp_ = geo["dg"][: k + 1], gs[: k + 1], pi[: k + 1]
    spans = {"release": (fq.STANCE_ALLOW_YD, 10.0), "stem": (10.0, geo["dFwd"]), "finish": (geo["dFwd"], xmax)}
    inBehind = np.zeros(len(dd), bool)
    inAhead = np.zeros(len(dd), bool)
    for ph, (lo, hi) in spans.items():  # shade only inside parts of the route whose call matches, as in the cards
        m = (dd >= lo) & (dd <= hi)
        if cell["bin"].get(ph) == "behind":
            inBehind |= m
        elif cell["bin"].get(ph) == "ahead":
            inAhead |= m
    sp_.fill_between(dd, ss, pp_ - S_BAND, where=(ss < pp_ - S_BAND) & inBehind, color=S.BEHIND, alpha=0.55, lw=0, interpolate=True, zorder=1)
    sp_.fill_between(dd, ss, pp_ + S_BAND, where=(ss > pp_ + S_BAND) & inAhead, color=S.AHEAD, alpha=0.30, lw=0, interpolate=True, zorder=1)
    sp_.plot(dd, ss, color=S.GAME, lw=2.6, zorder=3)
    for xb in (10.0, geo["dFwd"]):
        sp_.axvline(xb, color=S.RULE, lw=0.9, zorder=0)
    if throwLabel is None:
        sp_.text(geo["dFwd"] - 0.4, 0.3, speedThrow, rotation=90, ha="right", va="bottom", fontsize=HFS, color=S.INK)
    else:  # a longer label sits flat, right of the line and above the pacer, clear of his speed curve
        sp_.text(geo["dFwd"] + 0.5, float(max(np.max(gs), np.max(pace) + S_BAND)) + 0.6, speedThrow, ha="left", va="top", fontsize=HFS, color=S.INK)
    sp_.set_xlim(0, xmax)
    sp_.set_ylim(0, max(float(np.max(gs)), float(np.max(pace)) + S_BAND) + 0.8)
    sp_.set_ylabel("speed (yd/s)", fontsize=HFS)
    sp_.set_xlabel("yards run since the snap", fontsize=HFS)
    sp_.tick_params(labelsize=HFS)

    # the three calls, filled in as each part of the route ends
    st = fig.add_axes((0.40, 0.10, 0.57, 0.09))
    st.set_xlim(0, 3.0)
    st.set_ylim(0, 1)
    st.axis("off")
    ends = {"release": geo["kRel"], "stem": geo["kFwd"], "finish": geo["n"] - 1}
    for i, ph in enumerate(S.PHASES):
        s_ = cell["bin"].get(ph)
        if s_ is None or k < ends[ph]:
            st.add_patch(Rectangle((i + 0.03, 0.0), 0.94, 1.0, fc=S.PAPER, ec=S.RULE, lw=1.0))
            st.text(i + 0.5, 0.5, ph, ha="center", va="center", fontsize=HFS, color=S.REFERENCE)
        else:
            col, glyph, _ = S.STATES[s_]
            st.add_patch(Rectangle((i + 0.03, 0.0), 0.94, 1.0, fc=col, ec=S.REFERENCE, lw=0.8))
            word = {"behind": "behind", "on_pace": "on pace", "ahead": "ahead"}[s_]
            st.text(i + 0.5, 0.5, f"{ph}: {word}", ha="center", va="center", fontsize=HFS, color=S.PAPER if s_ == "ahead" else S.INK)

    # the one legend line
    if footnote:
        fig.text(0.01, 0.066, NOTE, ha="left", va="bottom", fontsize=HFS, color=S.REFERENCE)
    fig.legend(handles=[Line2D([], [], color=S.GAME, lw=2.6, label="him"),
                        Line2D([], [], color=S.REFERENCE, lw=1.8, ls=(0, (4, 2)), label="the pacer"),
                        Rectangle((0, 0), 1, 1, fc=RIBBON, label="on pace: within 1 yd/s")],
               loc="lower left", bbox_to_anchor=(0.01, 0.0), ncol=3, frameon=False, fontsize=HFS, handlelength=2.0, columnspacing=1.6)
    return fig


def comboFrameV2(a: np.ndarray, k: int, pick: dict[str, Any], cls: int, att: dict[str, Any],
                 title: str | None = None, subtitle: str | None = None, note: str | None = None) -> Figure:
    """The Combine prologue: a dot on a 40-yd lane and speed against yards run, drawing in (his chosen attempt, real time).

    title / subtitle override the header, and note is a line drawn between the lane and the speed panel; defaults keep Figure 1 unchanged."""
    d = fq.cumDist(a)
    fig = plt.figure(figsize=(HW, HH))
    fig.text(0.02, 0.985, title if title is not None else "First, his Combine forty", ha="left", va="top", fontsize=13, fontweight="bold", color=S.INK)
    fig.text(0.02, 0.905, subtitle if subtitle is not None else f"{pick['display_name']} · {pick['position']} · {cls} class · Indianapolis",
             ha="left", va="top", fontsize=HFS, color=S.INK)
    if note:
        fig.text(0.02, 0.485, note, ha="left", va="center", fontsize=HFS, fontweight="bold", color=S.INK)
    lane = fig.add_axes((0.05, 0.58, 0.90, 0.17))
    lane.set_facecolor(FIELD)
    lane.set_xlim(-1.5, 42)
    lane.set_ylim(-1, 1)
    for yd in (0, 10, 20, 30, 40):
        lane.axvline(yd, color="white", lw=1.4, zorder=0)
        lane.text(yd, -1.15, "start" if yd == 0 else f"{yd} yd", ha="center", va="top", fontsize=HFS, color=S.REFERENCE)
    lane.axvline(40, color=S.INK, lw=1.6)
    lane.plot(d[: k + 1], np.zeros(k + 1), color=S.GAME, lw=2.6, zorder=2)
    lane.plot([d[k]], [0], marker="o", ms=12, color=S.GAME, mec="white", mew=1.2, zorder=5)
    lane.set_xticks([])
    lane.set_yticks([])
    for sp in lane.spines.values():
        sp.set_visible(False)
    sp_ = fig.add_axes((0.12, 0.12, 0.83, 0.32))
    sp_.plot(d[: k + 1], a[: k + 1], color=S.GAME, lw=2.6, zorder=3)
    sp_.set_xlim(-1.5, 42)
    sp_.set_ylim(0, float(np.max(a)) + 1.6)
    sp_.set_xlabel("yards run", fontsize=HFS)
    sp_.set_ylabel("speed (yd/s)", fontsize=HFS)
    sp_.tick_params(labelsize=HFS)
    if k >= len(a) - 1:
        top = float(att["chosen_top_speed_yps"])
        sp_.axhline(top, color=S.REFERENCE, lw=1.0, ls=(0, (4, 2)), zorder=1)
        sp_.text(1.0, top + 0.25, f"top speed {top:.1f} yd/s", ha="left", va="bottom", fontsize=HFS, color=S.INK)
    return fig


def figF1V2(b: dict[str, Any]) -> list[Path]:
    """Figure 1 from the v2 anchor: Combine prologue, then the Sunday rep. Writes f1_hero.gif / .png / .svg."""
    from PIL import Image

    S.applyClipboardStyle()
    a2 = anchorV2()
    pick, att = a2["pick"], a2["prologue_attempt"]
    rep, geo, cell, _ = heroBits(b, b["heroKey"])
    assert {p: cell["bin"].get(p) for p in S.PHASES} == pick["phase_pattern"], "film-meter bins differ from anchor-v2.json"
    pid = int(att["nfl_id"])
    combo = np.asarray(fq.usableForty({pid})[pid][int(att["chosen_index"])], dtype=float)
    assert abs(fq.attemptTop(combo) - att["chosen_top_speed_yps"]) < 5e-3, "prologue attempt does not match anchor-v2.json"
    out: list[Path] = []

    fin = heroFrameV2(rep, geo, cell, pick, b["cls"], geo["n"] - 1)
    for ext, dpi in (("png", 200), ("svg", None)):
        p = FIGS / f"f1_hero.{ext}"
        fin.savefig(p, dpi=dpi) if dpi else fin.savefig(p)
        out.append(p)
    plt.close(fin)

    def grab(f: Figure) -> Image.Image:
        buf = io.BytesIO()
        f.savefig(buf, dpi=HDPI, format="png")
        plt.close(f)
        return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")

    cf = [grab(comboFrameV2(combo, k, pick, b["cls"], att)) for k in range(len(combo))]
    sf = [grab(heroFrameV2(rep, geo, cell, pick, b["cls"], k)) for k in range(geo["n"])]
    palA = cf[-1].quantize(colors=32, method=Image.Quantize.MEDIANCUT)
    palB = sf[-1].quantize(colors=48, method=Image.Quantize.MEDIANCUT)
    q = [f.quantize(palette=palA, dither=Image.Dither.NONE) for f in cf] + [f.quantize(palette=palB, dither=Image.Dither.NONE) for f in sf]
    durs = [int(DT * 1000)] * len(q)
    durs[0] = 1000
    durs[len(cf) - 1] = 1200
    durs[len(cf)] = 800
    durs[-1] = 4000
    p = FIGS / "f1_hero.gif"
    q[0].save(p, save_all=True, append_images=q[1:], duration=durs, loop=0, optimize=True, disposal=1)
    assert p.stat().st_size <= 8 * 1024 * 1024, f"GIF {p.stat().st_size} bytes > 8 MB"
    out.append(p)
    return out


def figF5(b: dict[str, Any]) -> list[Path]:
    """Monday page: one player-week of the hero player (the hero's week if it has >= 2 scored reps; else his rookie
    week with the most scored reps), every scored rep as a card (up to 4) and the skipped reps by reason."""
    S.applyClipboardStyle()
    meter = meterData()
    cellsBy = meter["cells_by_rep"]
    hero = next(r for r in b["reps"] if repKey(r) == b["heroKey"])
    mine = [r for r in b["reps"] if r.nfl_id == b["player"]]

    def scored(s: int, w: int) -> list[fq.Rep]:
        return [r for r in mine if r.season == s and r.week == w and repKey(r) in cellsBy and repKey(r) in b["paths"]]

    s, w = hero.season, hero.week
    rule = "the week of the example rep"
    if len(scored(s, w)) < 2:
        rook = [r for r in mine if r.rookie]
        weeks = sorted({(r.season, r.week) for r in rook}, key=lambda sw: (-len(scored(*sw)), sw))
        s, w = weeks[0]
        rule = "his rookie week with the most scored reps"
    show = sorted(scored(s, w), key=lambda r: (r.play[0], r.play[1]))[:6]
    week = [r for r in mine if r.season == s and r.week == w]
    reasons: dict[str, int] = {}
    for r in week:
        if repKey(r) not in cellsBy:
            why = fq.excuseReason(r) or "not scored"
            reasons[why] = reasons.get(why, 0) + 1
    n = len(show)
    cols = 3 if n > 4 else 2
    rows = (n + cols - 1) // cols
    fig = plt.figure(figsize=(8 * cols, 4.9 * rows + 1.6))
    nAll = len(scored(s, w))
    nb = sum(1 for r in scored(s, w) if "behind" in cellsBy[repKey(r)]["bin"].values())
    shown = f" ({n} shown)" if n < nAll else ""
    S.sentenceTitle(fig, f"Monday, {s} week {w}: {len(week)} vertical routes, {nAll} scored{shown}, {nb} with a part of the route behind pace",
                    f"{hero.position} · {b['cls']} class. Every scored rep gets a film clip; skipped reps are listed by reason. Week chosen by rule: {rule}. "
                    "Pace = his forty, slowed by what receivers typically lose; the calls are effectively judged against his position group.")
    ref = meter["reference_medians_all_non_excused"]
    top = 1 - 1.3 / fig.get_figheight()
    hgt = (top - 0.9 / fig.get_figheight()) / rows
    for i, r in enumerate(show):
        key = repKey(r)
        geo = cardGeometry(r, b["paths"][key], b["plays"][key], ref)
        cell = cellsBy[key]
        col, row = i % cols, i // cols
        cw = 0.98 / cols
        drawCard(fig, (0.01 + col * cw, top - (row + 1) * hgt + 0.01, cw - 0.01, hgt - 0.02), r, geo, cell,
                 headerText(r, b["plays"][key], b["cls"], cell.get("context", [])), compact=True)
    skipped = " · ".join(f"{EXCUSE_WORD.get(k, k.replace('_', ' '))}: {v}" for k, v in sorted(reasons.items(), key=lambda kv: -kv[1]))
    fig.text(0.01, 0.025, f"Skipped this week ({sum(reasons.values())}): {skipped}", fontsize=10, color=S.INK)
    if not COACH:
        fig.text(0.99, 0.025, "Post-lock, exploratory.", ha="right", fontsize=8, color=S.REFERENCE)
    p = FIGS / ("f5_monday_page_coach.png" if COACH else "f5_monday_page.png")
    fig.savefig(p, dpi=110)
    plt.close(fig)
    return [p]


def figGallery(b: dict[str, Any]) -> list[Path]:
    """The rule's pick and its next five, small, so readers can see the hero isn't hand-chosen (not a writeup figure)."""
    S.applyClipboardStyle()
    meter = meterData()
    ref = meter["reference_medians_all_non_excused"]
    keys = [b["heroKey"]] + [k for k in b["next"] if k in b["paths"]]
    fig = plt.figure(figsize=(18, 4.2 * ((len(keys) + 1) // 2) + 1.0))
    S.sentenceTitle(fig, "The hero rep and the next five the same rule would pick", "Top left is Figure 1. Order follows the rule in the notebook.")
    rows = (len(keys) + 1) // 2
    top = 1 - 1.0 / fig.get_figheight()
    hgt = (top - 0.2 / fig.get_figheight()) / rows
    for i, key in enumerate(keys):
        r = next(x for x in b["reps"] if repKey(x) == key)
        geo = cardGeometry(r, b["paths"][key], b["plays"][key], ref)
        cell = meter["cells_by_rep"][key]
        col, row = i % 2, i // 2
        drawCard(fig, (0.01 + col * 0.495, top - (row + 1) * hgt + 0.01, 0.485, hgt - 0.02), r, geo, cell,
                 headerText(r, b["plays"][key], b["cls"], cell.get("context", [])), compact=True)
    p = FIGS / "hero_next5.png"
    fig.savefig(p, dpi=90)
    plt.close(fig)
    return [p]


def binsText(bins: dict[str, str | None]) -> str:
    return " · ".join(f"{ph} {STATE_WORD[bins.get(ph)]}" for ph in S.PHASES if bins.get(ph) is not None)


def figQe3Pair(_b: dict[str, Any] | None = None) -> list[Path]:
    """Technical notebook only. The Q-E3 rule's pick rep drawn twice: the card is the same; only the meter row and labels change.

    G (the room alone) has no pacer line of its own to draw, so the speed panel is the pacer card on both sides and the left meter
    shows the G bins read from results/qe3-disagreement.json (C bins are read from results/film-meter.json)."""
    S.applyClipboardStyle()
    q3 = qe3Pick()
    pick = q3["pick"]
    qb = prepQe3Bundle()
    key = pick["rep_key"]
    meter = meterData()
    ref = meter["reference_medians_all_non_excused"]
    rep = next(r for r in qb["reps"] if repKey(r) == key)
    geo = cardGeometry(rep, qb["paths"][key], qb["plays"][key], ref)
    cellC = meter["cells_by_rep"][key]
    assert cellC["bin"] == pick["C_bins"], "film-meter C bins differ from qe3-disagreement.json"
    cellG = {**cellC, "bin": dict(pick["G_bins"])}
    hdr = headerText(rep, qb["plays"][key], qb["cls"], cellC.get("context", []))
    fig = plt.figure(figsize=(16, 6.6))
    S.sentenceTitle(fig, "Where the pacer and his position group disagree: the same route, two readings",
                    f"{q3['caption'][0].upper() + q3['caption'][1:]}. Same rep on both sides; only the call row and its label change.")
    for i, (cell, lab) in enumerate(((cellG, "Position group only: " + binsText(cellG["bin"])), (cellC, "Pacer: " + binsText(cellC["bin"])))):
        x0 = 0.01 + i * 0.495
        fig.text(x0 + 0.01, 0.855, lab, ha="left", va="center", fontsize=12, fontweight="bold", color=S.INK)
        drawCard(fig, (x0, 0.06, 0.485, 0.76), rep, geo, cell, hdr, compact=True)
    fig.text(0.01, 0.02, "A typical case, chosen by rule (results/qe3-disagreement.json). Position group only = him against what receivers typically do; "
             "pacer = against his forty slowed by that. The speed-panel line and shading are the pacer's on both sides. Post-lock, exploratory.", fontsize=8, color=S.REFERENCE)
    p = FIGS / "qe3_disagreement_pair.png"
    fig.savefig(p, dpi=130)
    plt.close(fig)
    return [p]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", nargs="+", choices=["prep", "f1", "f5", "gallery", "qe3", "all"])
    ap.add_argument("--anchor", choices=["v1", "v2"], default="v2",
                    help="f1 only: v2 = Ferguson (Figure 1, results/anchor-v2.json), v1 = Odunze (writes the _odunze files). f5/gallery/qe3 always use the Odunze bundle.")
    ap.add_argument("--hero-key", default=None, help="f5 only: game-play-nfl_id of the hero rep; builds that player's Monday page (round 9: McMillan)")
    a = ap.parse_args()
    b = prepBundlePlayer(a.hero_key, f"bundle_player_{a.hero_key}.pkl") if a.hero_key else prepBundle()
    print(f"bundle: {len(b['reps'])} reps, {len(b['paths'])} paths, hero {b['heroKey']}")
    todo = {"f1": figF1V2 if a.anchor == "v2" else figF1, "f5": figF5, "gallery": figGallery, "qe3": figQe3Pair}
    for name, fn in todo.items():
        if name in a.what or "all" in a.what:
            bb = prepBundleV2() if (name == "f1" and a.anchor == "v2") else b
            for p in fn(bb):
                print(f"wrote {p.relative_to(resultsDir().parent)} ({p.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
