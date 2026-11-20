"""The pacer film card, the hero GIF (F1), the Monday page (F5) and the hero gallery. Post-lock, exploratory.

The card draws the line the meter actually judges: pace = his Combine forty slowed by the typical position x phase
loss (writeup_numbers.pacerTrace), with a +-1 yd/s ribbon. Meter bins are READ from results/film-meter.json, never
recomputed. No "yards behind the pacer" number is printed anywhere (it depends on an arbitrary early-yards choice).

CLI:  python notebooks/film_card.py prep | f1 | f5 | gallery | all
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

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

import film_queue as fq  # noqa: E402
import writeup_numbers as wn  # noqa: E402
from bowl import style as S  # noqa: E402
from bowl.paths import rawDataDir, resultsDir  # noqa: E402

CACHE = Path(os.environ.get("CARD_CACHE", "/private/tmp/claude-501/cards"))
FIGS = resultsDir() / "figures"
DT = fq.DT_S
FIELD = "#F4F5F2"
COACH = os.environ.get("COACH_FIGS") == "1"  # coach version of F5: no label footer
RIBBON = "#ECEAE4"
ROUTE_WORD = {"GO": "go", "POST": "post", "CORNER": "corner", "WHEEL": "wheel"}
EXCUSE_WORD = {"ball_out_before_runway": "ball out before the runway", "no_pass": "no pass",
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
def prepBundle() -> dict[str, Any]:
    """Reps for the hero player (all his reps) and the gallery picks, their tracking paths and play labels."""
    f = CACHE / "bundle.pkl"
    if f.exists():
        return pickle.loads(f.read_bytes())
    import polars as pl

    import film_meter as fm

    numbers = json.loads((resultsDir() / "writeup-numbers.json").read_text())
    hero = numbers["hero"]
    pick = hero["pick"] if "pick" in hero else hero["hero"]
    heroKey = pick["id"] if isinstance(pick, dict) else str(pick)
    player = int(heroKey.split("-")[2])
    wanted = {heroKey} | {n["id"] for n in hero["next"]}
    reps = fm.buildReps()[0]
    mine = [r for r in reps if r.nfl_id == player or repKey(r) in wanted]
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
    cls = int(pl.read_csv(raw / "players.csv", null_values=["NA"], columns=["nfl_id", "draft_year"])
              .filter(pl.col("nfl_id") == player)["draft_year"][0])
    out = {"reps": mine, "paths": paths, "plays": plays, "heroKey": heroKey, "player": player, "cls": cls,
           "next": [n["id"] for n in hero["next"]]}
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


def headerText(rep: fq.Rep, play: dict[str, Any], cls: int, context: list[str]) -> tuple[str, str]:
    """Card header (left) and chips (right), football words only."""
    dn = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th"}.get(play.get("down"), "")
    left = (f"{rep.position} · {cls} class · {rep.season} week {rep.week} · Q{play.get('quarter')} {play.get('game_clock')} · "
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
    sp_.fill_between(dd, ss, pp_ - S_BAND, where=ss < pp_ - S_BAND, color=S.BEHIND, alpha=0.45, lw=0, interpolate=True, zorder=1)
    sp_.fill_between(dd, ss, pp_ + S_BAND, where=ss > pp_ + S_BAND, color=S.AHEAD, alpha=0.35, lw=0, interpolate=True, zorder=1)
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
    sp_.set_title("dashed: pace (his forty at route pace) · band: within 1 yd/s · thin: his forty", fontsize=8 * fs,
                  color=S.REFERENCE, loc="left", pad=3)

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


def figF1(b: dict[str, Any]) -> list[Path]:
    """Hero still, filmstrip and GIF for the rule-picked rep."""
    S.applyClipboardStyle()
    rep, geo, cell, hdr = heroBits(b, b["heroKey"])
    out = []
    W, H = 12.0, 6.75
    rule = "Rep picked by a fixed rule, not by eye (see the notebook). Post-lock, exploratory."

    def frame(k: int | None, title: bool = True) -> Figure:
        fig = plt.figure(figsize=(W, H))
        if title:
            S.sentenceTitle(fig, caption(rep, cell), "His real route against the pacer: his own Combine forty, slowed by what a typical receiver loses on a route.")
        drawCard(fig, (0.02, 0.06, 0.96, 0.80), rep, geo, cell, hdr, upto=k)
        if not COACH:
            fig.text(0.02, 0.02, rule, fontsize=8, color=S.REFERENCE)
        return fig

    fig = frame(None)
    p = FIGS / "f1_hero.png"
    fig.savefig(p, dpi=150)
    plt.close(fig)
    out.append(p)

    # filmstrip: snap, 10 yd, throw, arrival
    ks = [0, geo["kRel"], geo["kFwd"], geo["n"] - 1]
    names = ["snap", "10 yards", "throw", "ball arrives"]
    imgs = []
    for k in ks:
        f = frame(k, title=False)
        buf = io.BytesIO()
        f.savefig(buf, dpi=60, format="png")
        plt.close(f)
        imgs.append(plt.imread(io.BytesIO(buf.getvalue())))
    fig, axs = plt.subplots(2, 2, figsize=(12, 7.2))
    for ax, im, nm in zip(axs.flat, imgs, names, strict=True):
        ax.imshow(im)
        ax.set_axis_off()
        ax.set_title(nm, loc="left", fontsize=11, fontweight="bold")
    fig.tight_layout()
    p = FIGS / "f1_filmstrip.png"
    fig.savefig(p, dpi=110)
    plt.close(fig)
    out.append(p)

    # GIF, real time (10 Hz) with a hold on the last frame
    from PIL import Image

    frames, durs = [], []
    for k in range(geo["n"]):
        f = frame(k)
        f.text(0.98, 0.02, "real time", ha="right", fontsize=8, color=S.REFERENCE)
        buf = io.BytesIO()
        f.savefig(buf, dpi=80, format="png")
        plt.close(f)
        frames.append(Image.open(io.BytesIO(buf.getvalue())).convert("RGB"))
        durs.append(int(DT * 1000))
    durs[0] = 1200
    durs[-1] = 3500
    pal = frames[-1].quantize(colors=48, method=Image.Quantize.MEDIANCUT)
    q = [fr.quantize(palette=pal, dither=Image.Dither.NONE) for fr in frames]
    p = FIGS / "f1_hero.gif"
    q[0].save(p, save_all=True, append_images=q[1:], duration=durs, loop=0, optimize=True, disposal=1)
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
    rule = "the week of the Figure 1 rep"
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
    S.sentenceTitle(fig, f"Monday, {s} week {w}: {len(week)} vertical routes, {nAll} worth a look{shown}, {nb} with a part of the route behind pace",
                    f"{hero.position} · {b['cls']} class. Every scored rep is a card; skipped reps are listed by reason. Week chosen by rule: {rule}.")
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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", nargs="+", choices=["prep", "f1", "f5", "gallery", "all"])
    a = ap.parse_args()
    b = prepBundle()
    print(f"bundle: {len(b['reps'])} reps, {len(b['paths'])} paths, hero {b['heroKey']}")
    todo = {"f1": figF1, "f5": figF5, "gallery": figGallery}
    for name, fn in todo.items():
        if name in a.what or "all" in a.what:
            for p in fn(b):
                print(f"wrote {p.relative_to(resultsDir().parent)} ({p.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
