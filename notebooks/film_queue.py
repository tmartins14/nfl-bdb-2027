"""Monday film queue (Speed Carry post-lock descriptive analyses 1 and 2, docs/task-history/2026-11-18-speed-carry-prereg.md).

For each receiver-week the queue lists a few REG vertical routes to watch: his game speed-time trace is laid
against his own Combine forty trace (the "ghost"), aligned on DISTANCE run. Step 1 auto-excuses reps where
speed was not the point; step 2 tags what is left by trace shape (late to speed / dropped before the ball /
never reached). Everything here is relative to the player's own norm. No claim about effort, play value or
club use is made.

LOCK. Game speed on vertical routes is the #11 outcome, so nothing that puts a Combine trace beside a game
trace runs before Stage 2 is unlocked. The pure functions below take arrays and run anywhere (tests use
synthetic traces). `runPostLock()` is the only function that joins the two; it calls
prereg_lock.requireLocked() and requireHash(lock, "carry_idset_sha256", idsetSha(...)) FIRST. `main()` prints
the constants and refuses unless locked.

CUTOFF PROVENANCE. Every constant below carries one of three sources:
  football  = set from football reasoning before any data look;
  combine   = set from Combine-only quantities (no game value);
  game      = set from game-only quantities (no Combine value).
No constant was set by looking at a Combine value and a game speed value together. Tuning any of them after
the first locked run is forbidden; changing one needs a new commit and a new lock.
"""

import argparse
from dataclasses import dataclass, field
from typing import Any

import numpy as np

import prereg_dryrun as dry
from prereg_lock import requireHash, requireLocked

# ---------------------------------------------------------------------------------------------
# Constants (all cutoffs live here). Source in the trailing tag.
# ---------------------------------------------------------------------------------------------
SEED = 20261118  # same seed as the rest of the pre-registration
N_BOOT = 2000  # player-bootstrap draws, as Stage 2
DT_S = 0.1  # tracking is 10 Hz [data spec]
GRID_YD = 0.5  # distance grid for aligning traces; finer than a step, coarser than 10 Hz position noise [football]
MAX_ALIGN_YD = 40.0  # the forty is 40 yd; ghost has no data past it [football]
TOP_SPEED_FRAC = 0.95  # "reached top speed" = 95% of the Combine peak, as in the spec [football]
STANCE_ALLOW_S = 0.3  # a receiver reacts to the snap; the forty is self-started, so ball-out check gets 0.3 s [football]
STANCE_ALLOW_YD = 2.0  # first two steps off the line are a release, not a forty drive; no gap is read before 2 yd [football]
GAP_THRESHOLD_YPS = 1.0  # max(1.0, round(2 x Combine attempt-to-attempt speed SD floor, 2)); floor 0.063 yd/s (114 Combine WR/TE, 5-20 yd) -> 2x = 0.13, so the 1.0 minimum binds [combine; results/film-queue-constants.json]
GAP_PERSIST_YD = 1.0  # gap must hold over 1 yd of travel so one noisy frame cannot open it [football]
LATE_GAP_DIST_YD = 10.0  # "late to speed" = gap opens inside the first 10 yd (the acceleration phase) [football, from the spec]
NEVER_REACHED_FRAC = 0.90  # game peak below 90% of the ghost's speed over the same distance = never got there [football]
DROPPED_BEFORE_BALL_FRAC = 0.85  # speed at pass_forward at most 85% of his own peak (peak earlier than the throw) = eased up before the ball [football]
SLOW_BEFORE_ARRIVAL_FRAC = 0.85  # targeted rep with speed at arrival at most 85% of his peak = slowed to catch (back-shoulder/ adjust) [football]
SHORT_GO_PASS_LENGTH_YD = 15.0  # a GO thrown under 15 air yards is not a take-the-top-off throw; speed is not the point [football]
SIDELINE_YD = 3.0  # within 3 yd of the sideline at arrival: toe-tap/ fade, receiver squeezes and slows [football]
FIELD_WIDTH_YD = 53.3  # field width, to turn y into distance from the nearest sideline [football]
LONG_DROPBACK_S = 3.5  # ball held 3.5 s+ without a target: protection broke down, receivers are throttling/ scrambling [football; game-only check of dropback_duration allowed, not needed]
CHIP_WINDOW_S = 1.0  # a TE held up by a chip/ block shows it in the first second [football]
CHIP_MAX_SPEED_YPS = 2.0  # under ~2 yd/s (walking pace) for that whole second = he did not release [football]
PRESS_CUSHION_YD = 2.0  # man coverage with a cornerback within 2 yd at the snap = press look (context chip only) [football]
PEAK_TIE_BIN_YPS = 0.25  # peaks within 0.25 yd/s (~0.5 mph) of own median count as tied, so targeted/3rd-down tiebreaks can act [football]
CEILING_MARGIN_YPS = 0.13  # chip when game peak >= his fastest Combine attempt top + 2 x the Combine attempt-noise floor (0.063 yd/s, rounded 2x = 0.13) [combine; results/film-queue-constants.json]
ABOVE_CEILING_CALIBRATION_SHARE = 0.25  # if more than 25% of players have an above-ceiling rep, read the chip as calibration, not performance [football]
BAND_STEP_YD = 2.0  # card band traces are written every 2 yd to keep the cards file small [football]
CALIBRATION_CAVEAT = (
    "Combine and game tracking may be calibrated differently; a rep above the Combine best can reflect sensor offset, "
    "a flying start or a longer runway, not only a faster player. If more than 25% of players have such a rep, "
    "read the chip as calibration, not performance.")
MAX_FLAGGED = 4  # film-room load: 4 flagged clips per player-week [spec]
N_BEST = 1  # one best rep as teaching tape [spec]
N_EXCUSED = 1  # one auto-excused low-peak rep as the counter-example [spec]
MIN_REPS_WEEK = 3  # fewer than 3 vertical routes in a week -> rolling 3-week cut-up [spec]
ROLLING_WEEKS = 3  # window of the rolling cut-up [spec]
MIN_REPS_PER_HALF = 5  # repeatability population: >= 5 non-excused reps in each half [pre-registered]
MIN_PRIOR_REPS = 3  # median queue needs >= 3 prior same-route reps to have a reference [pre-registered]
REPEAT_STRONG = 0.3  # wording bar, same as rule 6 [pre-registered]
EARLY_LATE_SPLIT_WEEK = 8  # weeks 1-8 vs 9-18 check [pre-registered]
ROOKIE_EARLY_WEEKS = 4  # "weeks 1-4 of the rookie season" [pre-registered]
LATE = "late_to_speed"
DROPPED = "dropped_before_ball"
NEVER = "never_reached"
CAUSES = (LATE, DROPPED, NEVER)
GO_ROUTES = ("GO",)  # GO sorts before the breaking routes (POST/CORNER/WHEEL) [football]
WORDING_REPEAT = "the causes repeat; it describes the player"
WORDING_NOT_REPEAT = "the causes don't repeat at this sample; the queue is a review aid, not a diagnosis"
OUT_NAME = "film-queue"
CONSTANT_NAMES = [
    "SEED", "N_BOOT", "DT_S", "GRID_YD", "MAX_ALIGN_YD", "TOP_SPEED_FRAC", "STANCE_ALLOW_S", "STANCE_ALLOW_YD",
    "GAP_THRESHOLD_YPS", "CEILING_MARGIN_YPS", "ABOVE_CEILING_CALIBRATION_SHARE", "BAND_STEP_YD", "GAP_PERSIST_YD", "LATE_GAP_DIST_YD", "NEVER_REACHED_FRAC", "DROPPED_BEFORE_BALL_FRAC",
    "SLOW_BEFORE_ARRIVAL_FRAC", "SHORT_GO_PASS_LENGTH_YD", "SIDELINE_YD", "FIELD_WIDTH_YD", "LONG_DROPBACK_S",
    "CHIP_WINDOW_S", "CHIP_MAX_SPEED_YPS", "PRESS_CUSHION_YD", "PEAK_TIE_BIN_YPS", "MAX_FLAGGED", "N_BEST",
    "N_EXCUSED", "MIN_REPS_WEEK", "ROLLING_WEEKS", "MIN_REPS_PER_HALF", "MIN_PRIOR_REPS", "REPEAT_STRONG",
    "EARLY_LATE_SPLIT_WEEK", "ROOKIE_EARLY_WEEKS",
]


@dataclass
class Rep:
    """One vertical-route rep: labels plus the game speed trace (snap to pass_arrived, or snap + 6 s) and his Combine ghost.

    Speeds are yd/s at 10 Hz. game_speed[0] is the snap frame; ghost_speed[0] is the start of the forty run.
    Times are seconds after the snap; None means the event did not happen."""

    game_speed: np.ndarray
    ghost_speed: np.ndarray
    route: str = "GO"
    position: str = "WR"
    nfl_id: int = 0
    season: int = 2024
    week: int = 1
    play: tuple[int, int] = (0, 0)  # (game_id, play_id)
    rookie: bool = False
    target: bool = False
    down: int = 1
    pass_length: float | None = None
    pass_result: str = ""
    dropback_s: float | None = None
    t_forward: float | None = None
    t_arrived: float | None = None
    sideline_yd: float | None = None
    man: bool | None = None
    cushion: float | None = None
    median_peak: float | None = None  # his own route-type median game peak, set by the caller (see ownRouteMedian)
    ceiling_yps: float | None = None  # top speed of his fastest usable forty attempt (Combine only)
    band: dict[str, np.ndarray] | None = None  # ghostBand(): dist, lo, mean, hi on the distance grid (cards only)
    extra: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------------------------
# Trace geometry
# ---------------------------------------------------------------------------------------------
def cumDist(s: np.ndarray, dt: float = DT_S) -> np.ndarray:
    """Distance run (yd) at each frame by trapezoid integration of speed; d[0] = 0."""
    s = np.asarray(s, dtype=float)
    if len(s) == 0:
        return s
    return np.concatenate([[0.0], np.cumsum(0.5 * (s[1:] + s[:-1]) * dt)])


def _onGrid(s: np.ndarray, grid: np.ndarray, dt: float) -> tuple[np.ndarray, np.ndarray]:
    """Speed and time at each grid distance; the first frame at each distinct distance is kept so xp is increasing."""
    d = cumDist(s, dt)
    _, ix = np.unique(d, return_index=True)
    ix = np.sort(ix)
    return np.interp(grid, d[ix], np.asarray(s, dtype=float)[ix]), np.interp(grid, d[ix], ix * dt)


def alignTraces(game: np.ndarray, ghost: np.ndarray, dt: float = DT_S, gridYd: float = GRID_YD,
                maxYd: float = MAX_ALIGN_YD) -> dict[str, np.ndarray]:
    """Game and ghost speed/time on a common distance grid, up to the shorter of the two runs (and maxYd).

    Returns dist, game_speed, ghost_speed, gap (= ghost - game; positive = game is behind the ghost), game_t, ghost_t.
    Empty arrays when either trace covers no distance."""
    reach = min(float(cumDist(game, dt)[-1]) if len(game) else 0.0, float(cumDist(ghost, dt)[-1]) if len(ghost) else 0.0, maxYd)
    grid = np.arange(0.0, reach + 1e-9, gridYd)
    if len(grid) < 2:
        e = np.array([])
        return {"dist": e, "game_speed": e, "ghost_speed": e, "gap": e, "game_t": e, "ghost_t": e}
    gs, gt = _onGrid(game, grid, dt)
    cs, ct = _onGrid(ghost, grid, dt)
    return {"dist": grid, "game_speed": gs, "ghost_speed": cs, "gap": cs - gs, "game_t": gt, "ghost_t": ct}


def gapOpenDist(al: dict[str, np.ndarray]) -> float | None:
    """First distance (>= STANCE_ALLOW_YD) where the gap is >= GAP_THRESHOLD_YPS and stays so for GAP_PERSIST_YD."""
    d, gap = al["dist"], al["gap"]
    need = max(1, int(round(GAP_PERSIST_YD / GRID_YD)))
    over = gap >= GAP_THRESHOLD_YPS
    for i in range(len(d)):
        if d[i] >= STANCE_ALLOW_YD and over[i : i + need].all() and len(over[i : i + need]) == need:
            return float(d[i])
    return None


def ghostTimeToTop(ghost: np.ndarray, frac: float = TOP_SPEED_FRAC, dt: float = DT_S) -> float:
    """Seconds from the start of the forty run to the first frame at >= frac of the ghost's peak speed."""
    g = np.asarray(ghost, dtype=float)
    return float(np.argmax(g >= frac * g.max()) * dt)


def trimForty(s: np.ndarray, runS: float, startS: float) -> np.ndarray:
    """Forty speed trace from the last frame at or under startS before the first frame at or over runS (as the Combine feature does)."""
    s = np.asarray(s, dtype=float)
    run = np.where(s >= runS)[0]
    if len(run) == 0:
        return s[:0]
    pre = np.where(s[: run[0]] <= startS)[0]
    return s[int(pre[-1]) if len(pre) else 0 :]


# ---------------------------------------------------------------------------------------------
# Rep helpers
# ---------------------------------------------------------------------------------------------
def gamePeak(rep: Rep) -> float:
    """Peak raw game speed over the trace window (the #11 per-route outcome)."""
    return float(np.max(rep.game_speed))


def peakTime(rep: Rep) -> float:
    """Seconds after the snap at which the game peak occurs."""
    return float(np.argmax(rep.game_speed) * DT_S)


def speedAt(rep: Rep, t: float) -> float:
    """Game speed at t seconds after the snap (clipped to the trace)."""
    i = int(min(max(round(t / DT_S), 0), len(rep.game_speed) - 1))
    return float(rep.game_speed[i])


def referencePeak(rep: Rep) -> float:
    """Reference for 'peak vs own norm': his own route-type median peak if known, else the ghost's best speed over the distance he covered."""
    if rep.median_peak is not None:
        return float(rep.median_peak)
    al = alignTraces(rep.game_speed, rep.ghost_speed)
    return float(al["ghost_speed"].max()) if len(al["dist"]) else float(np.max(rep.ghost_speed))


def peakDeficit(rep: Rep) -> float:
    """Game peak minus reference (yd/s); more negative = lower than his own norm."""
    return gamePeak(rep) - referencePeak(rep)


def isGo(rep: Rep) -> bool:
    return rep.route in GO_ROUTES


# ---------------------------------------------------------------------------------------------
# Step 1: auto-excuse
# ---------------------------------------------------------------------------------------------
def excuseReason(rep: Rep, allowS: float = STANCE_ALLOW_S) -> str | None:
    """First auto-excuse rule that fires (order below), or None. The five rules:

    1 no_pass: no pass_forward, a sack (S) or scramble (R), or the ball held >= LONG_DROPBACK_S with no target.
    2 ball_out_before_runway: pass_forward earlier than the ghost's time to TOP_SPEED_FRAC of top speed + allowS (default STANCE_ALLOW_S).
    3 play_over_elsewhere: not the target and the ball left before his own peak.
    4 back_shoulder_timing: targeted and (GO thrown under SHORT_GO_PASS_LENGTH_YD, or within SIDELINE_YD of the
      sideline, or speed at arrival <= SLOW_BEFORE_ARRIVAL_FRAC of his peak).
    5 te_chip_release: TE whose speed stayed under CHIP_MAX_SPEED_YPS for the first CHIP_WINDOW_S seconds.
    """
    if rep.t_forward is None or rep.pass_result in ("S", "R") or (
            rep.dropback_s is not None and rep.dropback_s >= LONG_DROPBACK_S and not rep.target):
        return "no_pass"
    if rep.t_forward < ghostTimeToTop(rep.ghost_speed) + allowS:
        return "ball_out_before_runway"
    if not rep.target and rep.t_forward < peakTime(rep):
        return "play_over_elsewhere"
    if rep.target:
        short_go = isGo(rep) and rep.pass_length is not None and rep.pass_length < SHORT_GO_PASS_LENGTH_YD
        sideline = rep.sideline_yd is not None and rep.sideline_yd <= SIDELINE_YD
        slows = rep.t_arrived is not None and speedAt(rep, rep.t_arrived) <= SLOW_BEFORE_ARRIVAL_FRAC * gamePeak(rep)
        if short_go or sideline or slows:
            return "back_shoulder_timing"
    if rep.position == "TE":
        n = int(round(CHIP_WINDOW_S / DT_S))
        if len(rep.game_speed) >= n and float(np.max(rep.game_speed[:n])) < CHIP_MAX_SPEED_YPS:
            return "te_chip_release"
    return None


# ---------------------------------------------------------------------------------------------
# Step 2: cause tag
# ---------------------------------------------------------------------------------------------
def causeTag(rep: Rep) -> str | None:
    """Cause by trace shape, first match in this order (None = nothing to flag):

    late_to_speed: the gap to the ghost opens inside LATE_GAP_DIST_YD.
    dropped_before_ball: his peak came before the throw (or the end of the window) and speed at the ball is
      <= DROPPED_BEFORE_BALL_FRAC of that peak.
    never_reached: game peak < NEVER_REACHED_FRAC of the ghost's best speed over the distance he covered.
    """
    al = alignTraces(rep.game_speed, rep.ghost_speed)
    if not len(al["dist"]):
        return None
    open_at = gapOpenDist(al)
    if open_at is not None and open_at <= LATE_GAP_DIST_YD:
        return LATE
    tb = rep.t_forward if rep.t_forward is not None else (len(rep.game_speed) - 1) * DT_S
    pk = gamePeak(rep)
    if peakTime(rep) < tb and speedAt(rep, tb) <= DROPPED_BEFORE_BALL_FRAC * pk:
        return DROPPED
    if pk < NEVER_REACHED_FRAC * float(al["ghost_speed"].max()):
        return NEVER
    return None


def aboveCeiling(rep: Rep) -> bool:
    """Chip only: game peak >= his fastest Combine attempt top + CEILING_MARGIN_YPS. Never excuses, flags or reorders."""
    return rep.ceiling_yps is not None and gamePeak(rep) >= rep.ceiling_yps + CEILING_MARGIN_YPS


def contextChips(rep: Rep) -> list[str]:
    """Context shown on the card; never used to flag or excuse."""
    chips = []
    if rep.man:
        chips.append("man")
        if rep.cushion is not None and rep.cushion < PRESS_CUSHION_YD:
            chips.append("press")
    if aboveCeiling(rep):
        chips.append("above Combine best")
    if rep.target:
        chips.append("targeted")
    if rep.down == 3:
        chips.append("3rd down")
    return chips


def assess(rep: Rep) -> dict[str, Any]:
    """Excuse, cause (None when excused), flagged and peak-vs-norm for one rep."""
    ex = excuseReason(rep)
    cause = None if ex else causeTag(rep)
    return {"excuse": ex, "cause": cause, "flagged": cause is not None, "deficit": peakDeficit(rep)}


# ---------------------------------------------------------------------------------------------
# Queue
# ---------------------------------------------------------------------------------------------
def _orderKey(rep: Rep, a: dict[str, Any]) -> tuple:
    """Lowest peak vs own norm first (binned by PEAK_TIE_BIN_YPS), then GO before breaking routes, then targeted, then 3rd down, then play id."""
    return (int(np.floor(a["deficit"] / PEAK_TIE_BIN_YPS)), 0 if isGo(rep) else 1, 0 if rep.target else 1,
            0 if rep.down == 3 else 1, rep.play)


def _bandOut(rep: Rep, key: str) -> list[float]:
    """Band trace every BAND_STEP_YD, rounded to 2 decimals, for the card."""
    step = max(1, int(round(BAND_STEP_YD / GRID_YD)))
    return [round(float(v), 2) for v in rep.band[key][::step]]  # type: ignore[index]


def buildQueue(reps: list[Rep]) -> list[dict[str, Any]]:
    """Queue for one player-week (or rolling cut-up): up to MAX_FLAGGED flagged reps in order, N_BEST best rep, N_EXCUSED counter-example.

    best = non-excused, unflagged rep with the highest peak vs own norm. counter-example = auto-excused rep with the lowest peak vs own norm."""
    scored = [(r, assess(r)) for r in reps]
    flagged = sorted([x for x in scored if x[1]["flagged"]], key=lambda x: _orderKey(*x))[:MAX_FLAGGED]
    clean = [x for x in scored if not x[1]["excuse"] and not x[1]["flagged"]]
    best = sorted(clean, key=lambda x: (not aboveCeiling(x[0]), -gamePeak(x[0]) if aboveCeiling(x[0]) else -x[1]["deficit"],
                                        x[0].play))[:N_BEST]  # above-ceiling reps first (tie-break on peak), else peak vs own norm
    excused = sorted([x for x in scored if x[1]["excuse"]], key=lambda x: (x[1]["deficit"], x[0].play))[:N_EXCUSED]
    out = []
    for kind, xs in (("flagged", flagged), ("best", best), ("excused", excused)):
        for r, a in xs:
            out.append({"kind": kind, "play": list(r.play), "route": r.route, "cause": a["cause"], "excuse": a["excuse"],
                        "peak_vs_norm": a["deficit"], "context": contextChips(r), "nfl_id": r.nfl_id, "season": r.season,
                        "week": r.week}
                       | ({"band_lo": _bandOut(r, "lo"), "band_hi": _bandOut(r, "hi")} if r.band is not None else {}))
    return out


def rollingReps(bySeasonWeek: dict[tuple[int, int], list[Rep]], season: int, week: int) -> tuple[list[Rep], bool]:
    """One player's reps for the queue: that week's, or the rolling ROLLING_WEEKS-week window (same season) if fewer than MIN_REPS_WEEK."""
    cur = bySeasonWeek.get((season, week), [])
    if len(cur) >= MIN_REPS_WEEK:
        return list(cur), False
    out: list[Rep] = []
    for w in range(week - ROLLING_WEEKS + 1, week + 1):
        out += bySeasonWeek.get((season, w), [])
    return out, True


def ownRouteMedian(rep: Rep, allReps: list[Rep], priorOnly: bool) -> tuple[float | None, int]:
    """Median game peak of his OTHER same-route reps and how many there are.

    priorOnly=True: strictly earlier (season, week) only. False: through the rep's own week, excluding itself."""
    me = (rep.season, rep.week)
    peaks = []
    for o in allReps:
        if o is rep or o.nfl_id != rep.nfl_id or o.route != rep.route:
            continue
        t = (o.season, o.week)
        if t < me or (not priorOnly and t == me):
            peaks.append(gamePeak(o))
    return (float(np.median(peaks)) if peaks else None), len(peaks)


# ---------------------------------------------------------------------------------------------
# Repeatability (pre-written rule)
# ---------------------------------------------------------------------------------------------
def spearmanBrown(r: float) -> float:
    return 2 * r / (1 + r) if r > -1 else float("nan")


def repeatWording(sb: float, lower: float) -> str:
    """Pre-written rule: reliability >= REPEAT_STRONG and lower bound > 0."""
    ok = bool(np.isfinite(sb) and np.isfinite(lower) and sb >= REPEAT_STRONG and lower > 0)
    return WORDING_REPEAT if ok else WORDING_NOT_REPEAT


def repeatability(rows: list[tuple[int, int, str | None]], split: str = "oddEven", cause: str = LATE,
                  seed: int = SEED, nboot: int = N_BOOT) -> dict[str, Any]:
    """Spearman-Brown reliability of each player's share of non-excused reps with `cause`, across two week halves.

    rows: (nfl_id, week, cause or None) for NON-EXCUSED reps only (None = unflagged rep, kept in the denominator).
    split: "oddEven" (odd vs even week) or "earlyLate" (weeks <= EARLY_LATE_SPLIT_WEEK vs later).
    Players need >= MIN_REPS_PER_HALF reps in each half. Pearson r of the half shares, stepped up 2r/(1+r);
    95% player-bootstrap percentile interval. Wording: repeatWording."""
    ids = np.array([r[0] for r in rows]) if rows else np.array([], dtype=int)
    wk = np.array([r[1] for r in rows]) if rows else np.array([], dtype=int)
    hit = np.array([1.0 if r[2] == cause else 0.0 for r in rows]) if rows else np.array([])
    half = (wk % 2 == 1) if split == "oddEven" else (wk <= EARLY_LATE_SPLIT_WEEK)
    a, b = [], []
    for p in np.unique(ids):
        m = ids == p
        n1, n2 = int((m & half).sum()), int((m & ~half).sum())
        if n1 >= MIN_REPS_PER_HALF and n2 >= MIN_REPS_PER_HALF:
            a.append(hit[m & half].mean())
            b.append(hit[m & ~half].mean())
    a, b = np.array(a), np.array(b)
    n = len(a)

    def sb(ix: np.ndarray) -> tuple[float, float]:
        if len(ix) < 3 or np.std(a[ix]) == 0 or np.std(b[ix]) == 0:
            return float("nan"), float("nan")
        r = float(np.corrcoef(a[ix], b[ix])[0, 1])
        return r, spearmanBrown(r)

    out: dict[str, Any] = {"split": split, "cause": cause, "n_players": int(n)}
    r0, s0 = sb(np.arange(n))
    if n >= 3:
        rng = np.random.default_rng(seed)
        bs = np.array([sb(rng.integers(0, n, n)) for _ in range(nboot)])
        ok = bs[~np.isnan(bs[:, 1]), 1]
        lo, hi = (float(np.percentile(ok, 2.5)), float(np.percentile(ok, 97.5))) if len(ok) else (float("nan"),) * 2
    else:
        lo = hi = float("nan")
    out.update({"r_halves": r0, "reliability_SB": s0, "ci95_SB": [lo, hi], "wording": repeatWording(s0, lo)})
    return out


# ---------------------------------------------------------------------------------------------
# Ghost queue vs own-median queue
# ---------------------------------------------------------------------------------------------
def ghostVsMedian(reps: list[Rep]) -> dict[str, Any]:
    """Descriptive: flagged reps under the Combine ghost vs under his own route-type median of PRIOR weeks only.

    Ghost flag: non-excused and a cause tag. Median flag: non-excused, at least MIN_PRIOR_REPS prior same-route reps
    (strictly earlier season/week), and game peak at least GAP_THRESHOLD_YPS below their median. A rep with no
    reference cannot be median-flagged. Excuses are the same in both. Share = reps flagged in exactly one queue / reps
    flagged in either, overall and for rookie reps in weeks 1..ROOKIE_EARLY_WEEKS. Also counts rookie player-weeks in which
    no rep has a reference."""
    rows = []
    for r in reps:
        ex = excuseReason(r)
        g = ex is None and causeTag(r) is not None
        med, n = ownRouteMedian(r, reps, priorOnly=True)
        has_ref = n >= MIN_PRIOR_REPS
        m = ex is None and has_ref and (med - gamePeak(r)) >= GAP_THRESHOLD_YPS
        rows.append((r, g, m, has_ref))

    def block(sel: list[tuple[Rep, bool, bool, bool]]) -> dict[str, Any]:
        union = [x for x in sel if x[1] or x[2]]
        differ = [x for x in union if x[1] != x[2]]
        return {"n_reps": len(sel), "n_flagged_either": len(union), "n_ghost_only": sum(1 for x in union if x[1] and not x[2]),
                "n_median_only": sum(1 for x in union if x[2] and not x[1]), "n_differ": len(differ),
                "share_differ": (len(differ) / len(union)) if union else None}

    rookie = [x for x in rows if x[0].rookie]
    early = [x for x in rookie if x[0].week <= ROOKIE_EARLY_WEEKS]
    weeks: dict[tuple[int, int, int], list[bool]] = {}
    for r, _, _, has_ref in rookie:
        weeks.setdefault((r.nfl_id, r.season, r.week), []).append(has_ref)
    noref = [k for k, v in weeks.items() if not any(v)]
    return {"overall": block(rows), "rookie": block(rookie), "rookie_weeks_1_to_4": block(early),
            "rookie_player_weeks": len(weeks), "rookie_player_weeks_no_reference": len(noref),
            "rookie_player_weeks_no_reference_weeks_1_to_4": sum(1 for k in noref if k[2] <= ROOKIE_EARLY_WEEKS),
            "rookie_player_weeks_weeks_1_to_4": sum(1 for k in weeks if k[2] <= ROOKIE_EARLY_WEEKS)}


# ---------------------------------------------------------------------------------------------
# Data side (post-lock only). Nothing below runs before requireLocked() passes.
# ---------------------------------------------------------------------------------------------
def usableForty(ids: set[int] | None = None, positions: tuple[str, ...] | None = None) -> dict[int, list[np.ndarray]]:
    """COMBINE-ONLY: each player's usable forty attempts (status ok / peak_at_end), trimmed to the run start.

    ids restricts to those nfl_ids; positions restricts to those combine_position values (e.g. ("WR", "TE"))."""
    import json

    import polars as pl
    import viability_combine as vc
    import viability_sg_check as vs

    from bowl.paths import rawDataDir, resultsDir

    merge = json.loads((resultsDir() / "phase-b-counts.json").read_text())["drill_merge_map"]
    raw = rawDataDir()
    keep = pl.read_csv(raw / "combine_results.csv", null_values=["NA"], columns=["nfl_id", "combine_position"])
    if positions is not None:
        keep = keep.filter(pl.col("combine_position").is_in(list(positions)))
    if ids is not None:
        keep = keep.filter(pl.col("nfl_id").is_in(list(ids)))
    trk = (pl.read_csv(raw / "combine_tracking.csv", null_values=["NA"],
                       columns=["nfl_id", "entity_type", "drill_name", "attempt", "event_id", "time", "s"])
           .filter((pl.col("entity_type") == "PLAYER") & pl.col("nfl_id").is_in(keep["nfl_id"].to_list()))
           .with_columns(pl.col("drill_name").replace(merge))
           .filter(pl.col("drill_name") == vc.FORTY).sort(["nfl_id", "event_id", "attempt", "time"]))
    out: dict[int, list[np.ndarray]] = {}
    for (pid, _, _), g in trk.group_by(["nfl_id", "event_id", "attempt"], maintain_order=True):
        s = g.sort("time")["s"].to_numpy()
        if vs.fortyAttempt(s)["status"] in ("ok", "peak_at_end"):
            out.setdefault(int(pid), []).append(trimForty(s, vc.RUN_S, vc.START_S))
    return out


def meanGhost(attempts: list[np.ndarray], dt: float = DT_S) -> np.ndarray:
    """Mean of a player's usable forty attempts on the distance grid (same grid as alignTraces), as a 10 Hz speed trace.

    Speed and time at each grid distance are averaged over attempts up to the shortest attempt's reach (and MAX_ALIGN_YD);
    the result is resampled to frames, so it matches the #11 feature (mean over usable attempts), not the best attempt."""
    reach = min(min(float(cumDist(a, dt)[-1]) for a in attempts), MAX_ALIGN_YD)
    grid = np.arange(0.0, reach + 1e-9, GRID_YD)
    sp, tm = zip(*(_onGrid(a, grid, dt) for a in attempts), strict=True)
    t_mean = np.maximum.accumulate(np.mean(tm, axis=0))
    frames = np.arange(0.0, t_mean[-1] + 1e-9, dt)
    return np.interp(frames, t_mean, np.mean(sp, axis=0))


def attemptTop(a: np.ndarray) -> float:
    """Top speed of one attempt: peak of the centred 5-frame moving mean (the Combine feature's definition)."""
    a = np.asarray(a, dtype=float)
    num = np.convolve(a, np.ones(5), mode="same")
    den = np.convolve(np.ones(len(a)), np.ones(5), mode="same")
    return float(np.max(num / den))


def ghostBand(attempts: list[np.ndarray], dt: float = DT_S) -> dict[str, np.ndarray]:
    """Slowest and fastest usable attempt on the same distance grid as meanGhost (up to the shortest attempt's reach).

    lo/hi are the pointwise min/max of attempt speed at each grid distance and mean their mean, so lo <= mean <= hi."""
    reach = min(min(float(cumDist(a, dt)[-1]) for a in attempts), MAX_ALIGN_YD)
    grid = np.arange(0.0, reach + 1e-9, GRID_YD)
    mat = np.array([_onGrid(a, grid, dt)[0] for a in attempts])
    return {"dist": grid, "lo": mat.min(axis=0), "mean": mat.mean(axis=0), "hi": mat.max(axis=0)}


def aboveCeilingSummary(reps: list[Rep]) -> dict[str, Any]:
    """Descriptive: share of reps and of players with >= 1 above-ceiling rep, by position and season, plus the calibration read."""
    def block(rs: list[Rep]) -> dict[str, Any]:
        players = {r.nfl_id for r in rs}
        hit = {r.nfl_id for r in rs if aboveCeiling(r)}
        return {"n_reps": len(rs), "share_reps": (sum(aboveCeiling(r) for r in rs) / len(rs)) if rs else None,
                "n_players": len(players), "share_players": (len(hit) / len(players)) if players else None}

    rs = [r for r in reps if r.ceiling_yps is not None]
    out: dict[str, Any] = {"overall": block(rs), "by_position": {}, "by_season": {}, "by_position_season": {},
                           "caveat": CALIBRATION_CAVEAT, "calibration_share_cutoff": ABOVE_CEILING_CALIBRATION_SHARE}
    for pos in sorted({r.position for r in rs}):
        out["by_position"][pos] = block([r for r in rs if r.position == pos])
    for se in sorted({r.season for r in rs}):
        out["by_season"][str(se)] = block([r for r in rs if r.season == se])
    for pos in sorted({r.position for r in rs}):
        for se in sorted({r.season for r in rs}):
            out["by_position_season"][f"{pos}_{se}"] = block([r for r in rs if r.position == pos and r.season == se])
    sp = out["overall"]["share_players"]
    out["read_chip_as_calibration"] = bool(sp is not None and sp > ABOVE_CEILING_CALIBRATION_SHARE)
    return out


def ghostTraces(ids: set[int]) -> dict[int, np.ndarray]:
    """COMBINE-ONLY: each player's ghost = the mean of his usable forty attempts (meanGhost), matching the #11 feature."""
    return {p: meanGhost(a) for p, a in usableForty(ids).items()}


def attemptSdAtDistance(attemptsByPlayer: dict[int, list[np.ndarray]], loYd: float = 5.0, hiYd: float = 20.0) -> dict[str, Any]:
    """Pure: within-player attempt-to-attempt SD (ddof=1) of speed at each grid distance in [loYd, hiYd], players with >= 2 attempts.

    Returns the median over players at each distance, the median of those (the noise floor), and the player count.
    Also the median SD in the first STANCE_ALLOW_YD (0.5..STANCE_ALLOW_YD) for reference."""
    grid = np.arange(0.0, MAX_ALIGN_YD + 1e-9, GRID_YD)
    per_player = []
    for att in attemptsByPlayer.values():
        if len(att) < 2:
            continue
        reach = min(float(cumDist(a)[-1]) for a in att)
        mat = np.array([_onGrid(a, grid, DT_S)[0] for a in att])
        sd = np.where(grid <= reach, mat.std(axis=0, ddof=1), np.nan)
        per_player.append(sd)
    if not per_player:
        return {"n_players": 0, "floor": float("nan")}
    sd = np.array(per_player)
    band = (grid >= loYd) & (grid <= hiYd)
    early = (grid >= GRID_YD) & (grid <= STANCE_ALLOW_YD)
    med = np.nanmedian(sd[:, band], axis=0)
    return {"n_players": len(per_player), "distances_yd": grid[band].tolist(), "median_sd_by_distance": med.tolist(),
            "floor": float(np.median(med)), "median_sd_first_stance_allow_yd": float(np.nanmedian(sd[:, early]))}


def gapThresholdFromFloor(floor: float) -> float:
    """Pinned rule: max(1.0, round(2 x floor, 2))."""
    return max(1.0, round(2 * floor, 2))


def computeConstants() -> None:
    """COMBINE-ONLY (no game file opened): noise floor of forty speed over Combine WR/TE with >= 2 usable attempts; writes results/film-queue-constants.json."""
    from bowl.results import writeResults

    res = attemptSdAtDistance(usableForty(positions=("WR", "TE")))
    res["gap_threshold_yps_rule"] = "max(1.0, round(2 x floor, 2))"
    res["gap_threshold_yps_computed"] = gapThresholdFromFloor(res["floor"])
    res["gap_threshold_yps_in_code"] = GAP_THRESHOLD_YPS
    print("floor", round(res["floor"], 4), "-> threshold", res["gap_threshold_yps_computed"], "n", res["n_players"],
          "| early SD", round(res["median_sd_first_stance_allow_yd"], 3))
    print("wrote", writeResults("film-queue-constants", _round(res)).name)


def gameReps(keys: Any, positions: dict[int, str], rookieYear: dict[int, int]) -> list[Rep]:
    """GAME-ONLY: Rep objects (ghost left empty) for the given vertical-route keys; no Combine value is read.

    keys: polars frame with game_id, play_id, nfl_id, season, route_ran. positions/rookieYear: nfl_id maps from id-only tables."""
    import polars as pl
    import reframe_game_structure as gs

    raw = gs.RAW
    fmt = gs.TIME_FMT
    pp = (pl.scan_csv(raw / "player_play.csv", null_values=["NA"], infer_schema_length=20000)
          .select(*gs.KEY, "down", "target", "pass_result", "pass_length", "dropback_duration", "team_coverage_man_zone", "cushion")
          .collect())
    games = pl.read_csv(raw / "games.csv", null_values=["NA"], columns=["game_id", "week"])
    lab = keys.join(pp, on=gs.KEY, how="left").join(games, on="game_id", how="left")
    reps: list[Rep] = []
    for season in sorted(lab["season"].unique().to_list()):
        sub = lab.filter(pl.col("season") == season)
        trk = (pl.scan_csv(raw / f"game_tracking_{season}.csv", null_values=["NA"], schema_overrides={"time": pl.Utf8, "event": pl.Utf8})
               .select(*gs.KEY, "time", "y", "s", "event").join(sub.select(gs.KEY).lazy(), on=gs.KEY, how="semi")
               .with_columns(pl.col("time").str.to_datetime(fmt).dt.epoch("ms").alias("ms")).collect().sort([*gs.KEY, "ms"]))
        info = {(r["game_id"], r["play_id"], r["nfl_id"]): r for r in sub.iter_rows(named=True)}
        for k, g in trk.group_by(gs.KEY, maintain_order=True):
            r = info[k]
            ms, ev = g["ms"].to_numpy(), g["event"].to_list()
            snap = next((m for m, e in zip(ms, ev, strict=True) if e == "ball_snap"), None)
            if snap is None:
                continue
            fwd = next((m for m, e in zip(ms, ev, strict=True) if e == "pass_forward"), None)
            arr = next((m for m, e in zip(ms, ev, strict=True) if e == "pass_arrived"), None)
            end = arr if arr is not None else snap + 6000
            keep = (ms >= snap) & (ms <= end)
            y = g["y"].to_numpy()[keep]
            pid = int(k[2])
            reps.append(Rep(
                game_speed=g["s"].to_numpy()[keep], ghost_speed=np.array([]), route=r["route_ran"], position=positions[pid],
                nfl_id=pid, season=int(season), week=int(r["week"]), play=(int(k[0]), int(k[1])),
                rookie=int(season) == rookieYear.get(pid, -1), target=bool(r["target"]), down=int(r["down"] or 0),
                pass_length=None if r["pass_length"] is None else float(r["pass_length"]), pass_result=r["pass_result"] or "",
                dropback_s=r["dropback_duration"], t_forward=None if fwd is None else (fwd - snap) / 1000,
                t_arrived=None if arr is None else (arr - snap) / 1000,
                sideline_yd=float(min(y[-1], FIELD_WIDTH_YD - y[-1])) if len(y) else None,
                man=None if r["team_coverage_man_zone"] is None else r["team_coverage_man_zone"] == "MAN_COVERAGE",
                cushion=r["cushion"]))
    return reps


def _round(o: Any, nd: int = 4) -> Any:
    if isinstance(o, dict):
        return {k: _round(v, nd) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_round(v, nd) for v in o]
    if isinstance(o, (float, np.floating)):
        return None if not np.isfinite(o) else round(float(o), nd)
    return o


def runPostLock() -> None:
    """Lock check FIRST, then build the real queue, repeatability and ghost-vs-median, and write results/film-queue.json."""
    isDry = dry.isDryRun()
    lock = dry.DRY_LOCK if isDry else requireLocked()
    import polars as pl
    import speed_carry_stage2 as sc

    from bowl.results import writeResults

    ft = sc.featureTable()
    v = sc.verticalRoutes(withValues=False)
    prim = sc.population(ft, sc.routeCounts(v))
    if not isDry:
        requireHash(lock, "carry_idset_sha256", sc.idsetSha(prim["nfl_id"].to_list()))
    ids = set(prim["nfl_id"].to_list())
    keys = v.filter(pl.col("nfl_id").is_in(list(ids)) & pl.col("long_enough") & pl.col("vr_ok")).select(
        "game_id", "play_id", "nfl_id", "season", "route_ran")
    positions = dict(zip(prim["nfl_id"].to_list(), prim["combine_position"].to_list(), strict=True))
    rookieYear = dict(zip(v["nfl_id"].to_list(), v["draft_year"].to_list(), strict=True))
    reps = gameReps(keys, positions, rookieYear)
    scrambleReport: dict[str, Any] = {}
    if isDry:  # each ghost is compared to another same-position player's traces, before any ghost is attached
        owner, scrambleReport = dry.scrambleReps([r.nfl_id for r in reps], positions, dry.dryRng(2), "film queue rep owners")
        for r in reps:
            r.nfl_id = owner[r.nfl_id]
    attempts = usableForty(ids)
    reps = [r for r in reps if r.nfl_id in attempts]
    ghosts = {p: meanGhost(a) for p, a in attempts.items()}
    bands = {p: ghostBand(a) for p, a in attempts.items()}
    ceilings = {p: max(attemptTop(x) for x in a) for p, a in attempts.items()}
    for r in reps:
        r.ghost_speed = ghosts[r.nfl_id]
        r.band = bands[r.nfl_id]
        r.ceiling_yps = ceilings[r.nfl_id]
    for r in reps:
        r.median_peak = ownRouteMedian(r, reps, priorOnly=False)[0]

    byPlayerWeek: dict[tuple[int, int, int], list[Rep]] = {}
    for r in reps:
        byPlayerWeek.setdefault((r.nfl_id, r.season, r.week), []).append(r)
    bySW: dict[int, dict[tuple[int, int], list[Rep]]] = {}
    for (pid, s, w), rs in byPlayerWeek.items():
        bySW.setdefault(pid, {})[(s, w)] = rs
    cards: list[dict[str, Any]] = []
    sizes, rolling, kinds, causes, excuses = [], 0, {"flagged": 0, "best": 0, "excused": 0}, dict.fromkeys(CAUSES, 0), {}
    for (pid, s, w) in byPlayerWeek:
        rs, roll = rollingReps(bySW[pid], s, w)
        q = buildQueue(rs)
        cards += q
        sizes.append(len(q))
        rolling += int(roll)
        for e in q:
            kinds[e["kind"]] += 1
            if e["cause"]:
                causes[e["cause"]] += 1
            if e["excuse"]:
                excuses[e["excuse"]] = excuses.get(e["excuse"], 0) + 1
    nonEx = [(r.nfl_id, r.week, causeTag(r)) for r in reps if excuseReason(r) is None]
    allEx: dict[str, int] = {}
    for r in reps:
        e = excuseReason(r) or "none"
        allEx[e] = allEx.get(e, 0) + 1
    res = {
        "question": "Monday film queue: post-lock descriptive analyses 1 and 2",
        "constants": {k: globals()[k] for k in CONSTANT_NAMES}, "code_commit": lock["code_commit"],
        "carry_idset_sha256": lock["carry_idset_sha256"], "n_players": len(ids), "n_reps": len(reps),
        "n_player_weeks": len(byPlayerWeek), "queue_length": {"median": float(np.median(sizes)), "max": int(max(sizes))},
        "player_weeks_rolling": rolling, "queue_entries_by_kind": kinds, "queue_flagged_by_cause": causes,
        "queue_excused_by_reason": excuses, "reps_by_excuse_reason": allEx,
        "repeatability": {"odd_even": repeatability(nonEx, "oddEven"), "weeks_1_8_vs_9_18": repeatability(nonEx, "earlyLate")},
        "ghost_vs_median": ghostVsMedian(reps), "above_combine_best": aboveCeilingSummary(reps),
        "notes": "descriptive; ghost = mean of each player's usable forty attempts on the distance grid (as the #11 feature); relative to own norm only",
    }
    cardsOut = {"band_step_yd": BAND_STEP_YD, "cards": cards}
    if isDry:
        res["question"] = "Monday film queue SHUFFLED-REP DRY RUN; noise by construction, not a result"
        res["dry_run"] = {"seed": dry.DRYRUN_SEED, "derangement_report": scrambleReport}
        print("wrote", dry.dryWrite(dry.outName(OUT_NAME, True), _round(res)).name)
        print("wrote", dry.dryWrite(dry.outName(OUT_NAME + "-cards", True), _round(cardsOut)).name)
    else:
        print("wrote", writeResults(OUT_NAME, _round(res)).name)
        print("wrote", writeResults(OUT_NAME + "-cards", _round(cardsOut)).name)


def printConstants() -> None:
    for k in CONSTANT_NAMES:
        print(f"{k} = {globals()[k]}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-post-lock", action="store_true")
    ap.add_argument("--compute-constants", action="store_true", help="Combine-only noise floor; no game file is opened, no lock needed")
    a = ap.parse_args()
    if a.compute_constants:
        computeConstants()
        return
    printConstants()
    if a.run_post_lock:
        runPostLock()
    else:
        if not dry.isDryRun():
            requireLocked()
        print("locked (or dry run); pass --run-post-lock to build the queue")


if __name__ == "__main__":
    main()
