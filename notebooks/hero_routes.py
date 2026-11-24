"""Figure 1 sample routes: one route per player of the McMillan / Thrash pair, plus the average WR go route. POST-LOCK, EXPLORATORY.

Rule (approved by Tyler 2026-11-22, written first in docs/task-history/2026-11-22-r2-hero-routes.md):
  1. Reps: the player's reps in the Speed Carry outcome set (film_meter.buildReps; id-set hash checked against the lock file), GO,
     not nullified (built into the set), target = 1, pass_result C, tracking through arrival (pass_arrived exists).
  2. Pick: highest rec_yards (player_play.csv); ties: earliest season, week, game_id, play_id.
  3. Fallbacks: no qualifying GO -> any vertical (GO, POST, CORNER, WHEEL) by the same order; none of those -> drop "completed" (target and
     pass_result no longer required; tracking through arrival kept) and take his GO rep whose peak speed is closest to his median
     vertical-rep peak (ties: earliest season, week, game_id, play_id).
  4. Comparison line: mean speed by 1-yd bins of yards run since the snap over all WR GO reps in the same set. "Yards run" matches film_card's
     speed-panel x axis: film_queue.cumDist of the 10 Hz speed (trapezoid), snap onward. Each rep contributes the mean of its frames in a bin
     (once), the bin mean is the mean over reps that reached it; a bin is drawn only when at least MIN_REPS_BIN reps reached it.
  5. Disclosure: outcome-based pick (longest completed go).

CLI: python notebooks/hero_routes.py   -> results/hero-routes.json
"""

import json
import sys
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

LABEL = "post-lock, exploratory; outcome-based pick (longest completed go)"
OUT_NAME = "hero-routes"
PLAYERS = {"faster_clip": 57213, "slower_clip": 57277}  # same-forty-pair.json pick.faster_clip / slower_clip (asserted at run time)
VERTICAL = ("GO", "POST", "CORNER", "WHEEL")
BIN_YD = 1.0
STANDING_MAX_YDPS = 1.0  # third amendment: standing start = speed under this at the snap frame
MIN_REPS_PLAYER_BIN = 10  # a player's own average curve is drawn only where at least this many of his reps reached the bin
MIN_REPS_BIN = 30  # a WR-average bin is drawn only where at least this many reps reached it (display rule, fixed before the run)
RULE = ("Reps: the player's reps in the Speed Carry outcome set (the #11 vertical reps; film_meter.buildReps, id-set hash checked), GO, not nullified, "
        "target 1, pass_result C, tracking through arrival. Pick: highest rec_yards; ties to the earliest season, week, game_id, play_id. Fallbacks: "
        "(1) no qualifying GO -> any vertical (GO, POST, CORNER, WHEEL) by the same order; (2) none of those -> drop 'completed' (target and pass_result "
        "not required) and take his GO rep whose peak speed is closest to his median vertical-rep peak. Comparison line: mean speed by 1-yd bins of "
        "yards run since the snap (film_queue.cumDist of the 10 Hz speed) over all WR GO reps in the set; each rep counts once per bin; drawn where "
        f"at least {MIN_REPS_BIN} reps reached the bin.")


GHOST_SHARE = 0.95  # the ghost starts running slower at his first frame at this share of the rep's peak speed


def ghostDeficit(speed: np.ndarray, d: float, dt: float, share: float = GHOST_SHARE) -> dict[str, Any]:
    """Change 2 (docs/task-history/2026-11-24-r5-ghost-board.md). The ghost runs his speed until his first frame at `share` of the rep's peak,
    then his speed minus d (yd/s) to the last frame. Returns k95, T (s from k95 to the last frame) and the cumulative distance deficit per frame
    (d * dt per frame after k95, so deficit[-1] = d * T)."""
    s = np.asarray(speed, float)
    k95 = int(np.argmax(s >= share * float(np.max(s))))
    deficit = np.maximum(np.arange(len(s)) - k95, 0) * d * dt
    return {"k95": k95, "T_s": (len(s) - 1 - k95) * dt, "deficit_yd": deficit}


def ghostPath(x: np.ndarray, y: np.ndarray, deficit: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Ghost positions: his path, taken at arc length (his arc length minus the deficit) at each frame."""
    arc = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
    a = np.clip(arc - deficit, 0.0, None)
    return np.interp(a, arc, x), np.interp(a, arc, y)


def ghostBlock(hr: dict[str, Any] | None = None, label: str | None = None, note: str | None = None) -> dict[str, Any]:
    """Build the ghost on a picked rep `hr` (default: late_throw_routes.picks.faster_clip, the round-5 ghost); read d from clip-edge-yards.json."""
    import polars as pl

    from bowl.paths import rawDataDir, resultsDir

    dt = 0.1
    if hr is None:
        hr = json.loads((resultsDir() / f"{OUT_NAME}.json").read_text())["late_throw_routes"]["picks"]["faster_clip"]
    edge = json.loads((resultsDir() / "clip-edge-yards.json").read_text())["sunday_yards"]["mcmillan_thrash"]
    d = float(edge["sunday_peak_diff_ydps"])
    g, p, n, season = hr["game_id"], hr["play_id"], hr["nfl_id"], hr["season"]
    t = (pl.scan_csv(rawDataDir() / f"game_tracking_{season}.csv", null_values=["NA"], schema_overrides={"time": pl.Utf8, "event": pl.Utf8})
         .filter((pl.col("game_id") == g) & (pl.col("play_id") == p) & (pl.col("nfl_id") == n))
         .select("time", "x", "y", "s", "event").collect()
         .with_columns(pl.col("time").str.to_datetime("%Y-%m-%dT%H:%M:%S%.3f").dt.epoch("ms").alias("ms")).sort("ms"))
    ms, ev = t["ms"].to_numpy(), t["event"].to_list()
    snap = next(m for m, e in zip(ms, ev, strict=True) if e == "ball_snap")
    arr = next(m for m, e in zip(ms, ev, strict=True) if e == "pass_arrived")
    keep = (ms >= snap) & (ms <= arr)
    x, y, sp = t["x"].to_numpy()[keep], t["y"].to_numpy()[keep], t["s"].to_numpy()[keep]
    assert abs((len(sp) - 1) * dt - hr["t_arrived_s"]) < 1e-6, "rep length does not match the pick"
    gd = ghostDeficit(sp, d, dt)
    gx, gy = ghostPath(x, y, gd["deficit_yd"])
    return {"label": label or "expected gap, not observed: same path and speed until his first frame at 95% of the rep's peak, then his speed minus d (docs/task-history/2026-11-24-r5-ghost-board.md)",
            "game_id": g, "play_id": p, "nfl_id": n, "d_ydps": d, "k95": gd["k95"], "t95_s": round(gd["k95"] * dt, 2), "T_s": round(gd["T_s"], 2),
            "ground_gap_at_arrival_yd": round(float(gd["deficit_yd"][-1]), 4), "straight_line_gap_at_arrival_yd": round(float(np.hypot(x[-1] - gx[-1], y[-1] - gy[-1])), 4),
            "median_T_check_yards": edge["yards_at_median_T"], "arrival_x": round(float(x[-1]), 2), "arrival_y": round(float(y[-1]), 2),
            "ball_arrival_note": note or "no ball tracking in the data: the arrival point is his position at the pass_arrived frame (he was not the target)",
            "dt_s": dt, "x": [round(float(v), 3) for v in x], "y": [round(float(v), 3) for v in y],
            "ghost_x": [round(float(v), 3) for v in gx], "ghost_y": [round(float(v), 3) for v in gy]}


TARGETED_SEASONS = (2024, 2025)
TARGETED_LEVELS = ("own_curve, targeted, not sack/scramble, 95% at the throw frame", "drop the 95%-at-throw condition", "drop own_curve (targeted, tracked through arrival)")


@dataclass
class DCand:
    """One rep for Rule D (pure). ownCurve: thrown at or after his top-speed time (own_curve late throw). notSack: not a sack or scramble.
    atTop: speed at the throw frame >= 95% of vmax_route. Reps are already in the Speed Carry set (not nullified), vertical, tracked through arrival."""
    game_id: int
    play_id: int
    peak: float
    target: bool
    ownCurve: bool
    notSack: bool
    atTop: bool


def targetedPool(cands: list[DCand], level: int) -> list[DCand]:
    """Level 0: own_curve, targeted, not sack, 95% at throw. 1: drop the 95% condition. 2: drop own_curve too (targeted and tracked through arrival only)."""
    if level == 0:
        return [c for c in cands if c.ownCurve and c.target and c.notSack and c.atTop]
    if level == 1:
        return [c for c in cands if c.ownCurve and c.target and c.notSack]
    return [c for c in cands if c.target]


def selectTargeted(cands: list[DCand]) -> tuple[DCand, int, float]:
    """Rule D steps 2-3: the first level with a rep; the rep whose peak (vmax_route) is nearest the median over that pool; ties earliest game_id then play_id."""
    for level in range(3):
        pool = targetedPool(cands, level)
        if pool:
            med = float(np.median([c.peak for c in pool]))
            return min(pool, key=lambda c: (round(abs(c.peak - med), 9), c.game_id, c.play_id)), level, med
    raise ValueError("no targeted rep tracked through arrival")


def targetedPick() -> dict[str, Any]:
    """Rule D (docs/task-history/2026-11-24-r6-board-ghost.md): pick McMillan's targeted late-throw rep and build the ghost on it. Never reads catch, yards or EPA."""
    import anchor_v2 as a2
    import film_meter as fm
    import film_queue as fq
    import polars as pl
    import speed_carry_stage2 as sc

    from bowl.paths import rawDataDir, resultsDir

    pid = PLAYERS["faster_clip"]
    reps = fm.buildReps()[0]
    zr = sc.zRoutes()
    vmax = {(int(g), int(p), int(n)): float(v) for g, p, n, v in zr.select("game_id", "play_id", "nfl_id", "vmax_route").iter_rows()}
    raw = rawDataDir()
    pp = pl.read_csv(raw / "player_play.csv", null_values=["NA"], columns=["game_id", "play_id", "nfl_id", "possession_team"])
    team = {(int(a), int(b), int(c)): d for a, b, c, d in pp.iter_rows()}
    games = {int(r[0]): (r[1], r[2]) for r in pl.read_csv(raw / "games.csv", null_values=["NA"], columns=["game_id", "home_team_abbr", "visitor_team_abbr"]).iter_rows()}
    mine = [r for r in reps if r.nfl_id == pid and r.route in VERTICAL and r.season in TARGETED_SEASONS and r.t_arrived is not None and (r.play[0], r.play[1], pid) in vmax]
    pairs = []
    for r in mine:
        k = min(int(round(r.t_forward / fq.DT_S)), len(r.game_speed) - 1) if r.t_forward is not None else None
        pk = vmax[(r.play[0], r.play[1], pid)]
        pairs.append((r, DCand(r.play[0], r.play[1], pk, bool(r.target), r.t_forward is not None and r.t_forward >= a2.runwayS(r.ghost_speed),
                               r.pass_result not in ("S", "R"), k is not None and float(r.game_speed[k]) >= 0.95 * pk)))
    cs = [c for _, c in pairs]
    c, level, med = selectTargeted(cs)
    r = next(x for x, y in pairs if y is c)
    k = min(int(round(r.t_forward / fq.DT_S)), len(r.game_speed) - 1)
    home, away = games[c.game_id]
    tm = team[(c.game_id, c.play_id, pid)]
    counts = {"verticals_in_set_2024_25_with_arrival": len(cs), "own_curve": sum(c.ownCurve for c in cs), "own_curve_not_sack_or_scramble": sum(c.ownCurve and c.notSack for c in cs),
              "own_curve_targeted": sum(c.ownCurve and c.target for c in cs), "own_curve_targeted_not_sack": len(targetedPool(cs, 1)),
              "own_curve_at_top_by_throw": sum(c.ownCurve and c.atTop for c in cs), "all_conditions": len(targetedPool(cs, 0)),
              "targeted_with_arrival_any": len(targetedPool(cs, 2))}
    pick = {"nfl_id": pid, "name": "Jalen McMillan", "game_id": c.game_id, "play_id": c.play_id, "season": r.season, "week": r.week, "opponent": away if tm == home else home,
            "possession_team": tm, "route": r.route, "vmax_route_ydps": round(c.peak, 4), "his_median_vmax_route_ydps": round(med, 4), "peak_minus_median_ydps": round(c.peak - med, 4),
            "t_forward_s": r.t_forward, "t_arrived_s": r.t_arrived, "throw_frame": k, "throw_frame_speed_ydps": round(float(r.game_speed[k]), 4),
            "throw_speed_share_of_peak": round(float(r.game_speed[k]) / c.peak, 4), "targeted": bool(c.target)}
    gb = ghostBlock(pick, label="expected gap, not observed: same path and speed until his first frame at 95% of the rep's peak, then his speed minus d (Rule D, docs/task-history/2026-11-24-r6-board-ghost.md)",
                    note="no ball tracking in the data: the arrival point is his position at the pass_arrived frame (the pass was thrown to him)")
    fig6 = json.loads((resultsDir() / "mcmillan-pick.json").read_text())["pick"]
    return {"label": "expected gap, not observed; targeted late-throw rep (Rule D, approved 2026-11-24, written before it ran)",
            "rule": "docs/task-history/2026-11-24-r6-board-ghost.md, 'Rule D'", "counts": counts, "fallback_level": level, "fallback_used": TARGETED_LEVELS[level], "fallback_fired": level > 0,
            "median_vmax_route_ydps": round(med, 4), "n_pool": len(targetedPool(cs, level)), "pick": pick,
            "same_play_as_figure_6": bool((fig6["game_id"], fig6["play_id"]) == (c.game_id, c.play_id)), "figure_6_play": [fig6["game_id"], fig6["play_id"]],
            "d_ydps": gb["d_ydps"], "T_s": gb["T_s"], "gap_at_arrival_yd": gb["ground_gap_at_arrival_yd"], **gb}


def addTargeted() -> None:
    """Add "ghost_targeted" to results/hero-routes.json, and mark the round-5 "ghost" superseded (kept). Every other key untouched."""
    from bowl.paths import resultsDir

    f = resultsDir() / f"{OUT_NAME}.json"
    o = json.loads(f.read_text())
    g = targetedPick()
    o["ghost"]["superseded"] = "SUPERSEDED by ghost_targeted (Rule D, docs/task-history/2026-11-24-r6-board-ghost.md): the round-5 rep was not thrown to him; kept for the record"
    o["ghost_targeted"] = g
    f.write_text(json.dumps(o, indent=2, default=lambda v: v.item()) + "\n")
    p = g["pick"]
    print("counts", g["counts"], "level", g["fallback_level"], "median", g["median_vmax_route_ydps"], "n_pool", g["n_pool"])
    print("pick", p["game_id"], p["play_id"], f"wk{p['week']}", p["opponent"], p["route"], p["vmax_route_ydps"], p["throw_speed_share_of_peak"], p["t_forward_s"], p["t_arrived_s"])
    print("d", g["d_ydps"], "T", g["T_s"], "gap", g["gap_at_arrival_yd"], "same as fig 6", g["same_play_as_figure_6"])


def addGhost() -> None:
    """Add the "ghost" key to results/hero-routes.json (every other key untouched)."""
    from bowl.paths import resultsDir

    f = resultsDir() / f"{OUT_NAME}.json"
    o = json.loads(f.read_text())
    o["ghost"] = ghostBlock()
    f.write_text(json.dumps(o, indent=2) + "\n")
    gb = o["ghost"]
    print("ghost d", gb["d_ydps"], "k95", gb["k95"], "T", gb["T_s"], "gap", gb["ground_gap_at_arrival_yd"], "straight", gb["straight_line_gap_at_arrival_yd"])


@dataclass
class Cand:
    """One rep's pick-relevant fields (pure; no tracking)."""
    route: str
    target: bool
    pass_result: str
    has_arrival: bool
    rec_yards: float | None
    season: int
    week: int
    game_id: int
    play_id: int
    peak: float


def orderKey(c: Cand) -> tuple[float, int, int, int, int]:
    """Ascending sort: more rec_yards first, then earliest season, week, game_id, play_id."""
    return (-(c.rec_yards if c.rec_yards is not None else float("-inf")), c.season, c.week, c.game_id, c.play_id)


def completed(c: Cand) -> bool:
    return bool(c.target and c.pass_result == "C" and c.has_arrival and c.rec_yards is not None)


def selectRoute(cands: list[Cand]) -> tuple[Cand | None, str]:
    """(pick, tier). tier: 'go_completed', 'vertical_completed' (fallback 1) or 'go_closest_to_median_peak' (fallback 2)."""
    tier1 = sorted((c for c in cands if c.route == "GO" and completed(c)), key=orderKey)
    if tier1:
        return tier1[0], "go_completed"
    tier2 = sorted((c for c in cands if c.route in VERTICAL and completed(c)), key=orderKey)
    if tier2:
        return tier2[0], "vertical_completed"
    vert = [c.peak for c in cands if c.route in VERTICAL]
    gos = [c for c in cands if c.route == "GO" and c.has_arrival]
    if not vert or not gos:
        return None, "none"
    med = float(np.median(vert))
    gos.sort(key=lambda c: (round(abs(c.peak - med), 9), c.season, c.week, c.game_id, c.play_id))
    return gos[0], "go_closest_to_median_peak"


@dataclass
class TCand:
    """One GO rep for the typical-route rule (pure): peak = vmax_route, thrown_after = pass_forward at or after his own top-speed time + 0.3 s."""
    game_id: int
    play_id: int
    peak: float
    has_arrival: bool
    thrown_after: bool
    snap_speed: float = 0.0  # speed at the snap frame (yd/s)


def selectTypical(cands: list[TCand], medianPeak: float, requireThrowTiming: bool = True, standingMax: float | None = None) -> tuple[TCand | None, bool]:
    """(pick, fallback_fired). Qualifying: GO rep with tracking through arrival and thrown_after; pick the peak closest to his median vertical peak
    (distance rounded to 9 dp), ties earliest game_id then play_id. If none qualify, drop the throw-timing condition (fallback_fired True)."""
    def best(pool: list[TCand]) -> TCand | None:
        return min(pool, key=lambda c: (round(abs(c.peak - medianPeak), 9), c.game_id, c.play_id)) if pool else None

    if not requireThrowTiming:  # second amendment: tracking through arrival only; no throw-timing condition
        if standingMax is None:
            return best([c for c in cands if c.has_arrival]), False
        q = best([c for c in cands if c.has_arrival and c.snap_speed < standingMax])  # third amendment: standing start; fallback drops it for this player
        return (q, False) if q is not None else (best([c for c in cands if c.has_arrival]), True)
    q = best([c for c in cands if c.has_arrival and c.thrown_after])
    if q is not None:
        return q, False
    return best([c for c in cands if c.has_arrival]), True


@dataclass
class LCand:
    """One rep for the late-throw rule (pure). Base pool (own_curve verticals, not nullified, tracked through arrival) is built by the caller.
    notSack: not a sack or scramble (a). standing: snap speed under 1 yd/s (b). atTop: speed at the throw frame >= 95% of vmax_route (c)."""
    game_id: int
    play_id: int
    peak: float
    target: bool
    notSack: bool
    standing: bool
    atTop: bool


LATE_BAND_YDPS = 0.10
LATE_DROPS = (("none",), ("b",), ("b", "c"))


def latePool(cands: list[LCand], level: int) -> list[LCand]:
    """Level 0: (a),(b),(c). 1: drop (b) -> (a),(c). 2: drop (c) too -> (a) only."""
    if level == 0:
        return [c for c in cands if c.notSack and c.standing and c.atTop]
    if level == 1:
        return [c for c in cands if c.notSack and c.atTop]
    return [c for c in cands if c.notSack]


def selectLate(cands: dict[str, list[LCand]]) -> tuple[dict[str, LCand], int, dict[str, float]]:
    """Both players together. Level = the first of 0 (a,b,c), 1 (drop b), 2 (drop b and c = a only) at which BOTH have a rep. Per player: median of vmax_route over
    the pool, the rep nearest it; within 0.10 yd/s of the median a targeted rep wins (the targeted rep nearest the median); no targeted rep in the band -> nearest
    the median; ties earliest game_id then play_id. Target never filters the pool or sets the median. Raises ValueError if even (a) leaves a player empty."""
    for level in range(3):
        pools = {k: latePool(v, level) for k, v in cands.items()}
        if all(pools.values()):
            picks, meds = {}, {}
            for k, pool in pools.items():
                med = float(np.median([c.peak for c in pool]))
                meds[k] = med
                key = lambda c: (round(abs(c.peak - med), 9), c.game_id, c.play_id)  # noqa: E731
                band = [c for c in pool if round(abs(c.peak - med), 9) <= LATE_BAND_YDPS and c.target]
                picks[k] = min(band, key=key) if band else min(pool, key=key)
            return picks, level, meds
    raise ValueError("a player has no rep even under (a) only")


def binnedMeanSpeed(reps: list[tuple[np.ndarray, np.ndarray]], binYd: float = BIN_YD) -> dict[str, Any]:
    """reps: (distance run, speed) per rep. Per rep, mean speed of its frames in each [b, b+binYd) bin (once per rep); the curve is the mean over reps
    that reached the bin, at the bin centre. Returns centres, mean, n reps per bin."""
    nBins = int(max(float(d[-1]) for d, _ in reps) // binYd) + 1 if reps else 0
    sums, cnts = np.zeros(nBins), np.zeros(nBins, dtype=int)
    for d, s in reps:
        idx = np.floor(np.asarray(d) / binYd).astype(int)
        for b in np.unique(idx):
            sums[b] += float(np.mean(np.asarray(s)[idx == b]))
            cnts[b] += 1
    mean = np.where(cnts > 0, sums / np.maximum(cnts, 1), np.nan)
    return {"yards_centre": [(b + 0.5) * binYd for b in range(nBins)], "mean_speed_ydps": mean, "n_reps": cnts}


def repMatrix(reps: list[tuple[np.ndarray, np.ndarray]], nBins: int, binYd: float = BIN_YD) -> np.ndarray:
    """Per-rep bin means: rows = reps, columns = 1-yd bins, nan where the rep never reached the bin (same definition as binnedMeanSpeed)."""
    m = np.full((len(reps), nBins), np.nan)
    for i, (d, s) in enumerate(reps):
        idx = np.floor(np.asarray(d) / binYd).astype(int)
        for b in np.unique(idx):
            if b < nBins:
                m[i, b] = float(np.mean(np.asarray(s)[idx == b]))
    return m


def gameBootBand(mat: np.ndarray, games: np.ndarray, seed: int, nBoot: int) -> dict[str, np.ndarray]:
    """Mean over reps per bin, with a 95% percentile band from resampling GAMES with replacement (all reps of a drawn game come along).
    Returns mean, lo, hi (nan where no rep reached the bin) and n reps per bin."""
    ug = np.unique(games)
    rows = [np.where(games == g)[0] for g in ug]
    rng = np.random.default_rng(seed)
    with warnings.catch_warnings(), np.errstate(all="ignore"):
        warnings.simplefilter("ignore", RuntimeWarning)  # empty bins are nan by design
        mean = np.nanmean(mat, axis=0)
        bs = np.empty((nBoot, mat.shape[1]))
        for k in range(nBoot):
            ix = np.concatenate([rows[j] for j in rng.integers(0, len(ug), len(ug))])
            bs[k] = np.nanmean(mat[ix], axis=0)
        lo, hi = np.nanpercentile(bs, 2.5, axis=0), np.nanpercentile(bs, 97.5, axis=0)
    return {"mean": mean, "lo": lo, "hi": hi, "n_reps": (~np.isnan(mat)).sum(axis=0)}


def peakDots(zr: Any, pair: dict[str, Any]) -> dict[str, Any]:
    """Per-route peaks behind the Sunday outcome: speed_carry_stage2.zRoutes() rows (vertical routes GO/POST/CORNER/WHEEL, pinned game filters, game-eligible
    players), column vmax_route = peak raw speed (yd/s) from ball_snap to pass_arrived (snap + 6 s if none). Each player's mean is bootstrapped exactly as
    same_forty_pair.showStage does (resample his games, same seed, same draws, faster-clip player first); the WR line is the mean peak over all WR routes in zRoutes."""
    import polars as pl
    import same_forty_pair as sfp
    import speed_carry_stage2 as sc

    rng = np.random.default_rng(sc.SEED)
    out: dict[str, Any] = {}
    draws: dict[str, np.ndarray] = {}
    for role in PLAYERS:
        zi = zr.filter(pl.col("nfl_id") == pair[role]["nfl_id"])
        v, g = zi["vmax_route"].to_numpy().astype(float), zi["game_id"].to_numpy()
        d = sfp.bootstrapGames(v, g, sc.NBOOT, rng)
        draws[role] = d
        out[role] = {"name": pair[role]["name"], "nfl_id": pair[role]["nfl_id"], "n_routes": int(len(v)), "n_games": int(len(np.unique(g))),
                     "mean_peak_ydps": float(v.mean()), "ci95_game_bootstrap": sfp.percentileInterval(d), "mean_z_check": float(zi["z"].mean()),
                     "peaks_ydps": [round(float(x), 4) for x in v], "game_ids": [int(x) for x in g]}
    diff = draws["faster_clip"] - draws["slower_clip"]
    wr = zr.filter(pl.col("combine_position") == "WR")
    return {"definition": "one dot per vertical route (GO, POST, CORNER, WHEEL) in the Speed Carry outcome set (speed_carry_stage2.zRoutes: pinned game filters, game-eligible "
                          "players); value = peak raw speed from the snap to pass_arrived (snap + 6 s if none), yd/s; the same per-route values whose within season x position z "
                          "scores give the 0.43 in same-forty-pair.json",
            "bootstrap": f"his games resampled with replacement, {sc.NBOOT} draws, seed {sc.SEED}, one generator, faster-clip player first (as same_forty_pair.showStage)",
            "players": out,
            "difference_faster_minus_slower_ydps": {"point": out["faster_clip"]["mean_peak_ydps"] - out["slower_clip"]["mean_peak_ydps"],
                                                    "ci95_game_bootstrap": sfp.percentileInterval(diff)},
            "wr_average_peak": {"mean_peak_ydps": float(wr["vmax_route"].mean()), "n_routes": int(wr.height), "n_players": int(wr["nfl_id"].n_unique())}}


def latePicks(reps: list[Any], vmax: dict[tuple[int, int, int], float], recY: dict[tuple[int, int, int], Any], games: dict[int, tuple[str, str]],
              pair: dict[str, Any], wrByType: dict[str, Any]) -> dict[str, Any]:
    """Round 3 rule (docs/task-history/2026-11-23-r3-hero-late-reps.md, 'Rule'): own_curve verticals (thrown, t_forward >= anchor_v2.runwayS, as qeA_gates), in the
    Speed Carry set (not nullified), tracked through arrival, with (a) not a sack/scramble (pass_result S or R), (b) snap speed < 1 yd/s, (c) speed at the throw frame
    >= 95% of vmax_route. Never reads catch, yards or EPA; target only breaks the near-median band."""
    import anchor_v2 as a2
    import film_queue as fq

    base: dict[str, list[tuple[Any, LCand]]] = {}
    counts: dict[str, Any] = {}
    for role, pid in PLAYERS.items():
        mine = [r for r in reps if r.nfl_id == pid and (r.play[0], r.play[1], pid) in vmax]
        own = [r for r in mine if r.route in VERTICAL and r.t_forward is not None and r.t_forward >= a2.runwayS(r.ghost_speed) and r.t_arrived is not None]
        pairs = []
        for r in own:
            k = min(int(round(r.t_forward / fq.DT_S)), len(r.game_speed) - 1)
            pk = vmax[(r.play[0], r.play[1], pid)]
            pairs.append((r, LCand(r.play[0], r.play[1], pk, bool(r.target), r.pass_result not in ("S", "R"), float(r.game_speed[0]) < STANDING_MAX_YDPS,
                                   float(r.game_speed[k]) >= 0.95 * pk)))
        base[role] = pairs
        cs = [c for _, c in pairs]
        counts[role] = {"verticals_in_set": len(mine), "own_curve_with_arrival": len(cs), "pass_a_not_sack_or_scramble": sum(c.notSack for c in cs),
                        "pass_b_standing_start": sum(c.standing for c in cs), "pass_c_at_top_speed_by_throw": sum(c.atTop for c in cs),
                        "pass_a_b_c": len(latePool(cs, 0)), "pass_a_c_(drop_b)": len(latePool(cs, 1)), "pass_a_only": len(latePool(cs, 2))}
    picks, level, meds = selectLate({k: [c for _, c in v] for k, v in base.items()})
    out: dict[str, Any] = {}
    for role, pid in PLAYERS.items():
        c = picks[role]
        r = next(x for x, y in base[role] if y is c)
        k = min(int(round(r.t_forward / fq.DT_S)), len(r.game_speed) - 1)
        home, away = games[c.game_id]
        team = recY[(c.game_id, c.play_id, pid)][1]
        out[role] = {"nfl_id": pid, "name": pair[role]["name"], "game_id": c.game_id, "play_id": c.play_id, "season": r.season, "week": r.week,
                     "opponent": away if team == home else home, "possession_team": team, "route": r.route,
                     "peak_vmax_route_ydps": round(c.peak, 4), "peak_game_speed_ydps": round(float(np.max(r.game_speed)), 4),
                     "his_median_vmax_route_ydps": round(meds[role], 4), "peak_minus_median_ydps": round(c.peak - meds[role], 4),
                     "t_forward_s": r.t_forward, "t_arrived_s": r.t_arrived, "throw_frame": k, "throw_frame_speed_ydps": round(float(r.game_speed[k]), 4),
                     "throw_speed_share_of_peak": round(float(r.game_speed[k]) / c.peak, 4), "snap_speed_ydps": round(float(r.game_speed[0]), 3),
                     "targeted": bool(c.target), "yards_run_to_arrival": round(float(fq.cumDist(r.game_speed)[-1]), 2),
                     "n_pool": len(latePool([y for _, y in base[role]], level)), "counts": counts[role]}
    routes = sorted({o["route"] for o in out.values()})
    wrOwn: dict[str, Any] = {}
    for rt in routes:
        w = [r for r in reps if r.position == "WR" and r.route == rt and r.t_arrived is not None and r.t_forward is not None and r.t_forward >= a2.runwayS(r.ghost_speed)]
        cv = binnedMeanSpeed([(fq.cumDist(r.game_speed), np.asarray(r.game_speed, float)) for r in w])
        k = cv["n_reps"] >= MIN_REPS_BIN
        wrOwn[rt] = {"label": f"mean speed of all WR {rt.lower()} own_curve reps (late throw) in the set, by yards run since the snap", "route": rt, "bin_yd": BIN_YD,
                     "min_reps_per_bin": MIN_REPS_BIN, "n_routes": len(w), "n_players": len({r.nfl_id for r in w}),
                     "yards_centre": [c for c, kk in zip(cv["yards_centre"], k, strict=True) if kk],
                     "mean_speed_ydps": [round(float(v), 4) for v, kk in zip(cv["mean_speed_ydps"], k, strict=True) if kk],
                     "n_reps_in_bin": [int(n) for n, kk in zip(cv["n_reps"], k, strict=True) if kk]}
    return {"label": "post-lock, exploratory; late-throw typical route (round 3)",
            "note": "not shown in Figure 1 (Tyler, 2026-11-23): Thrash's rep read as a clear-out (scout)",
            "rule": "docs/task-history/2026-11-23-r3-hero-late-reps.md, section 'Rule' (approved 2026-11-23): own_curve verticals (thrown, t_forward >= anchor_v2.runwayS), Speed Carry set, "
                    "tracked through arrival, (a) not a sack or scramble, (b) standing start (snap speed < 1 yd/s), (c) throw-frame speed >= 95% of vmax_route; median vmax_route over them; "
                    "nearest the median, a targeted rep winning within 0.10 yd/s; ties game_id then play_id; fallback for both players together: drop (b), then (c), then (a) only",
            "fallback_level": level, "fallback_dropped": list(LATE_DROPS[level]), "fallback_fired": level > 0, "band_ydps": LATE_BAND_YDPS,
            "picks": out,
            "wr_own_curve_average_by_type": wrOwn,
            "wr_own_curve_average_note": "comparison line (rule step 7) = mean speed by yards run (1-yd bins, same min-reps-per-bin rule) of all WR own_curve reps (thrown, t_forward >= anchor_v2.runwayS) "
                                         "of the same route type in the Speed Carry set, tracked through arrival"}


def run() -> None:
    import film_meter as fm
    import film_queue as fq
    import polars as pl
    import speed_carry_stage2 as sc

    from bowl.paths import rawDataDir, resultsDir
    from bowl.results import writeResults

    import anchor_v2 as a2

    pair = json.loads((resultsDir() / "same-forty-pair.json").read_text())["pick"]
    assert {r: pair[r]["nfl_id"] for r in PLAYERS} == PLAYERS, "pair file does not match PLAYERS"
    reps = fm.buildReps()[0]
    zr = sc.zRoutes()
    vmax = {(int(g), int(p), int(n)): float(v) for g, p, n, v in zr.select("game_id", "play_id", "nfl_id", "vmax_route").iter_rows()}
    raw = rawDataDir()
    pp = pl.read_csv(raw / "player_play.csv", null_values=["NA"], columns=["game_id", "play_id", "nfl_id", "rec_yards", "possession_team"])
    recY = {(int(a), int(b), int(c)): (d, e) for a, b, c, d, e in pp.iter_rows()}
    games = {int(r[0]): (r[1], r[2]) for r in pl.read_csv(raw / "games.csv", null_values=["NA"],
                                                          columns=["game_id", "home_team_abbr", "visitor_team_abbr"]).iter_rows()}

    def cand(r: fq.Rep) -> Cand:
        y = recY.get((r.play[0], r.play[1], r.nfl_id), (None, None))[0]
        return Cand(r.route, bool(r.target), r.pass_result, r.t_arrived is not None, None if y is None else float(y), r.season, r.week,
                    r.play[0], r.play[1], float(np.max(r.game_speed)))

    wr = [r for r in reps if r.position == "WR" and r.route == "GO"]
    curve = binnedMeanSpeed([(fq.cumDist(r.game_speed), np.asarray(r.game_speed, float)) for r in wr])
    ok = curve["n_reps"] >= MIN_REPS_BIN
    avg = {"label": "mean speed of all WR go reps in the set, by yards run since the snap", "bin_yd": BIN_YD, "min_reps_per_bin": MIN_REPS_BIN,
           "n_routes": len(wr), "n_players": len({r.nfl_id for r in wr}),
           "yards_centre": [c for c, k in zip(curve["yards_centre"], ok, strict=True) if k],
           "mean_speed_ydps": [round(float(v), 4) for v, k in zip(curve["mean_speed_ydps"], ok, strict=True) if k],
           "n_reps_in_bin": [int(n) for n, k in zip(curve["n_reps"], ok, strict=True) if k]}

    wrByType: dict[str, Any] = {}
    for rt in VERTICAL:
        w = [r for r in reps if r.position == "WR" and r.route == rt]
        cv = binnedMeanSpeed([(fq.cumDist(r.game_speed), np.asarray(r.game_speed, float)) for r in w])
        k = cv["n_reps"] >= MIN_REPS_BIN
        wrByType[rt] = {"label": f"mean speed of all WR {rt.lower()} reps in the set, by yards run since the snap", "route": rt, "bin_yd": BIN_YD,
                        "min_reps_per_bin": MIN_REPS_BIN, "n_routes": len(w), "n_players": len({r.nfl_id for r in w}),
                        "yards_centre": [c for c, kk in zip(cv["yards_centre"], k, strict=True) if kk],
                        "mean_speed_ydps": [round(float(v), 4) for v, kk in zip(cv["mean_speed_ydps"], k, strict=True) if kk],
                        "n_reps_in_bin": [int(n) for n, kk in zip(cv["n_reps"], k, strict=True) if kk]}

    picks: dict[str, Any] = {}
    for role, pid in PLAYERS.items():
        mine = [r for r in reps if r.nfl_id == pid]
        cs = [cand(r) for r in mine]
        c, tier = selectRoute(cs)
        assert c is not None, f"no route for {pid}"
        r = next(x for x in mine if x.play == (c.game_id, c.play_id))
        home, away = games[c.game_id]
        team = recY[(c.game_id, c.play_id, pid)][1]
        n = len(r.game_speed)
        goReps = [x for x in mine if x.route == "GO"]
        mat = repMatrix([(fq.cumDist(x.game_speed), np.asarray(x.game_speed, float)) for x in goReps], len(curve["yards_centre"]))
        bb = gameBootBand(mat, np.array([x.play[0] for x in goReps]), sc.SEED, sc.NBOOT)
        ok = bb["n_reps"] >= MIN_REPS_PLAYER_BIN
        pkMean = float(np.mean([np.max(x.game_speed) for x in goReps]))
        playerAvg = {"label": "mean speed of ALL his go reps in the set (no target or catch filter), by yards run since the snap",
                     "n_go_reps": len(goReps), "n_games": len({x.play[0] for x in goReps}), "min_reps_per_bin": MIN_REPS_PLAYER_BIN,
                     "band": f"95% percentile band, player-game bootstrap (his games resampled with replacement), {sc.NBOOT} draws, seed {sc.SEED} (speed_carry_stage2.SEED / NBOOT)",
                     "mean_of_per_rep_peak_speed_ydps": round(pkMean, 4),
                     "yards_centre": [c for c, k in zip(curve["yards_centre"], ok, strict=True) if k],
                     "mean_speed_ydps": [round(float(v), 4) for v, k in zip(bb["mean"], ok, strict=True) if k],
                     "lo95": [round(float(v), 4) for v, k in zip(bb["lo"], ok, strict=True) if k],
                     "hi95": [round(float(v), 4) for v, k in zip(bb["hi"], ok, strict=True) if k],
                     "n_reps_in_bin": [int(v) for v, k in zip(bb["n_reps"], ok, strict=True) if k]}
        picks[role] = {"sample_path_only": "this one rep draws the path in the figure; it is not the average",
                       "player_average": playerAvg, "nfl_id": pid, "name": pair[role]["name"], "game_id": c.game_id, "play_id": c.play_id, "season": c.season, "week": c.week,
                       "route": r.route, "rec_yards": c.rec_yards, "peak_speed_ydps": round(c.peak, 4),
                       "yards_run_to_arrival": round(float(fq.cumDist(r.game_speed)[-1]), 2), "t_arrived_s": r.t_arrived, "n_frames": n,
                       "possession_team": team, "opponent": away if team == home else home, "tier": tier,
                       "fallback_fired": tier != "go_completed",
                       "n_reps_in_set": len(mine), "n_go_reps_in_set": sum(x.route == "GO" for x in mine),
                       "n_qualifying_go": sum(1 for x in cs if x.route == "GO" and completed(x))}
    dots = peakDots(zr, pair)
    for role in PLAYERS:
        assert dots["players"][role]["n_routes"] == pair[role].get("vertical_routes", dots["players"][role]["n_routes"])
    def typicalPicks(routes: tuple[str, ...], timing: bool = True, standing: float | None = None) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for role, pid in PLAYERS.items():
            mine = [r for r in reps if r.nfl_id == pid]
            med = float(np.median([vmax[(r.play[0], r.play[1], pid)] for r in mine if (r.play[0], r.play[1], pid) in vmax]))
            n_vert = sum((r.play[0], r.play[1], pid) in vmax for r in mine)
            cr = [r for r in mine if r.route in routes and (r.play[0], r.play[1], pid) in vmax]
            byKey = {(r.play[0], r.play[1]): r for r in cr}
            tc = [TCand(r.play[0], r.play[1], vmax[(r.play[0], r.play[1], pid)], r.t_arrived is not None,
                        r.t_forward is not None and r.t_forward >= a2.runwayS(r.ghost_speed), float(r.game_speed[0])) for r in cr]
            c, fb = selectTypical(tc, med, timing, standing)
            assert c is not None, f"no typical route for {pid}"
            r = byKey[(c.game_id, c.play_id)]
            home, away = games[c.game_id]
            team = recY[(c.game_id, c.play_id, pid)][1]
            out[role] = {"nfl_id": pid, "name": pair[role]["name"], "game_id": c.game_id, "play_id": c.play_id, "season": r.season, "week": r.week,
                         "opponent": away if team == home else home, "possession_team": team, "route": r.route, "peak_vmax_route_ydps": round(c.peak, 4),
                         "peak_game_speed_ydps": round(float(np.max(r.game_speed)), 4), "his_median_vertical_peak_ydps": round(med, 4),
                         "peak_minus_median_ydps": round(c.peak - med, 4), "n_verticals_in_set": n_vert,
                         "t_forward_s": r.t_forward, "his_top_speed_time_plus_0p3_s": round(a2.runwayS(r.ghost_speed), 3),
                         "thrown_after_top_speed_time": bool(c.thrown_after), "ball_out_before_he_could_reach_top_speed": not bool(c.thrown_after), "t_arrived_s": r.t_arrived, "targeted": bool(r.target), "pass_result": r.pass_result,
                         "caught": bool(r.target and r.pass_result == "C"), "rec_yards": recY[(c.game_id, c.play_id, pid)][0],
                         "yards_run_to_arrival": round(float(fq.cumDist(r.game_speed)[-1]), 2),
                         "n_qualifying": sum(1 for x in tc if x.has_arrival and (x.thrown_after or not timing)), "n_candidates_of_route_types": len(tc),
                         "snap_speed_ydps": round(float(r.game_speed[0]), 3), "n_standing_start_with_arrival": sum(1 for x in tc if x.has_arrival and x.snap_speed < STANDING_MAX_YDPS),
                         "n_candidates_with_arrival": sum(1 for x in tc if x.has_arrival), "n_thrown_after_top_speed_time": sum(1 for x in tc if x.has_arrival and x.thrown_after),
                         "n_qualifying_by_route": {rt: sum(1 for x, y in zip(tc, cr, strict=True) if y.route == rt and x.has_arrival and (x.thrown_after or not timing)) for rt in routes},
                         "fallback_fired": fb}
        return out

    typical = typicalPicks(VERTICAL, timing=False, standing=STANDING_MAX_YDPS)
    late = latePicks(reps, vmax, recY, games, pair, wrByType)
    superseded3 = typicalPicks(VERTICAL, timing=False)
    superseded = typicalPicks(("GO",))
    superseded2 = typicalPicks(VERTICAL)
    writeResults(OUT_NAME, {"label": "post-lock, exploratory; typical route picked by rule (peak nearest his median vertical peak, thrown after he could reach top speed)",
                            "typical_routes_rule": "docs/task-history/2026-11-22-r2-hero-routes.md, 'Tyler: not the dots' as amended three times (third amendment at eb028dc: standing start, speed under 1 yd/s at the snap frame; fallback drops it for a player with none): his vertical "
                            "(GO, POST, CORNER, WHEEL) reps in the Speed Carry set (film_meter.buildReps; zRoutes peaks), tracking through arrival (no throw-timing condition); pick vmax_route closest to his median vmax_route over all his verticals in the set; ties earliest game_id then play_id; same rule for both; standing start (snap speed < 1 yd/s), dropped for a player with no standing-start rep (fallback_fired)", "typical_routes": {"note": "SUPERSEDED by late_throw_routes (docs/task-history/2026-11-23-r3-hero-late-reps.md): both reps had the ball out before top speed; kept for the record, not used", **typical}, "late_throw_routes": late, "typical_routes_go_only_superseded": {"note": "superseded by the all-vertical amendment, not used", **superseded},
                            "typical_routes_vertical_no_timing_no_stance_superseded": {"note": "superseded by the third amendment (standing start), not used", **superseded3},
                            "typical_routes_vertical_with_throw_timing_superseded": {"note": "superseded by the second amendment (no throw-timing condition), not used", **superseded2},
                            "wr_route_average_by_type": wrByType,
                            "rule": RULE, "peak_dots": dots,
                            "not_used_in_figure": "picks (longest-catch rule), peak_dots, wr_go_average, player_average and typical_routes_go_only_superseded are kept for the record; the figure uses late_throw_routes and wr_route_average_by_type (typical_routes is superseded)", "task_doc": "docs/task-history/2026-11-22-r2-hero-routes.md", "picks": picks,
                            "wr_go_average": avg})
    for role, p in picks.items():
        print(role, p["name"], p["game_id"], p["play_id"], f"wk{p['week']}", p["route"], p["rec_yards"], "yd", f"peak {p['peak_speed_ydps']}", p["tier"], "vs", p["opponent"])
    for role, p in picks.items():
        a = p["player_average"]
        print(role, "go reps", a["n_go_reps"], "games", a["n_games"], "bins", len(a["yards_centre"]), "mean peak", a["mean_of_per_rep_peak_speed_ydps"])
    for role, t in typical.items():
        print("typical", role, t["game_id"], t["play_id"], f"wk{t['week']}", t["opponent"], "peak", t["peak_vmax_route_ydps"], "median", t["his_median_vertical_peak_ydps"],
              "tf", t["t_forward_s"], "top+0.3", t["his_top_speed_time_plus_0p3_s"], "targeted", t["targeted"], t["pass_result"], "fallback", t["fallback_fired"],
              t["route"], "qual", t["n_qualifying"], t["n_qualifying_by_route"])
    print("wr own_curve avg", {k: (v["n_routes"], len(v["yards_centre"])) for k, v in late["wr_own_curve_average_by_type"].items()})
    print("late level", late["fallback_level"], late["fallback_dropped"])
    for role, p in late["picks"].items():
        print("late", role, p["route"], f"wk{p['week']}", p["opponent"], "peak", p["peak_vmax_route_ydps"], "med", p["his_median_vmax_route_ydps"], "tgt", p["targeted"],
              "thr", p["throw_speed_share_of_peak"], p["counts"])
    for role, p in dots["players"].items():
        print(role, p["n_routes"], p["n_games"], round(p["mean_peak_ydps"], 3), [round(x, 3) for x in p["ci95_game_bootstrap"]], round(p["mean_z_check"], 4))
    print("diff", dots["difference_faster_minus_slower_ydps"], "WR", dots["wr_average_peak"])
    print("WR GO avg: n routes", avg["n_routes"], "players", avg["n_players"], "bins", len(avg["yards_centre"]))


if __name__ == "__main__":
    import sys as _sys

    addTargeted() if "--targeted" in _sys.argv else addGhost() if "--ghost" in _sys.argv else run()
