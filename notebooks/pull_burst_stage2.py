"""Pull Burst Stage 2: the pre-registered effect test on drafted OL.

Spec: docs/task-history/2026-11-13-pull-burst-prereg.md. Every rule below is that document's, in its
order. Nothing here is run on real outcomes until Tyler locks the pre-registration.

GUARD. The real run reads game outcomes and joins them to Pull Burst. It refuses to start unless the
environment variable PULL_BURST_LOCKED=1 is set. `--dry-run` never reads an outcome: it draws
SIMULATED outcomes (true partial r set by --rho) for the real feature and baseline matrix, runs the
whole pipeline, and writes results/pull-burst-dry-run.json (flagged simulated).

Run (Tyler, after lock):  PULL_BURST_LOCKED=1 uv run python notebooks/pull_burst_stage2.py
Dry run (no outcome):     uv run python notebooks/pull_burst_stage2.py --dry-run

Pipeline
1. Feature build order. Means, missing indicators, z-scores and composite SDs are built on drafted OL
   (89 for the covariates, 71 for the pulls), then cut to the analysis set. Constant columns are
   dropped on the analysis rows and the realised k is reported. First clip per drill (earliest
   timestamp, no fall-back). Pull Burst = mean of the three drills' z-scored top speed.
2. Baseline (k 13): forty, ten_yd_split, short_shuttle, three_cone (each with a missing indicator when
   3 or more are missing), combine_weight, ngs_athleticism_score, ln(draft_overall_pick), draft-year
   fixed effects. NGS_TRACKED moves NGS to a sensitivity (set it before lock if the NGS check says so).
3. Stage 1 gates: feature (standardised alpha net of baseline >= 0.6, point) and outcome (odd/even
   split-half Spearman-Brown of the primary outcome in the analysis set >= 0.3, point). Either fails:
   wording row 0, nothing else is computed. Also reports exclusions by pick tier and the Pull Burst
   distribution of included vs excluded players (feature values only).
4. Primary: OLS of the standardised outcome (mean context-model residual of peak pressure probability
   allowed, ol_metrics.py) on baseline + Pull Burst. Partial r, 95% percentile player bootstrap,
   2,000 draws, unstratified, the whole regression refit in every draw. Hypothesis: negative.
5. Out-of-class gain: leave one draft class out, held-out year effect = mean of the training-year
   effects, pooled n-weighted RMSE (sqrt of the pooled mean squared error) of baseline vs baseline +
   Pull Burst. The delta-RMSE interval comes from a player bootstrap that redoes the whole
   leave-one-class-out run in each draw. "Improves" means the interval is entirely below 0.
6. BH over a 10-test family: the 9 prior p-values (results/angle-vsrp.json bh_family, as
   vsrp_stage2.py read them) plus this primary (two-sided t p).
7. Sensitivities (reported next to the primary, none can rescue a null): lean baseline; + height and
   arm length; + mean path length and duration; main team-season fixed effect; all OL; excluding the
   12 exploratory OL risers. A sign flip of the point estimate in any of them drops the wording one row.
8. Secondary (pass-block snaps per game, hypothesis positive) and companion (plain pressure rate,
   hypothesis negative). Neither can headline or change the wording row.
9. The wording row is chosen by wordingRow() from the fixed table; nothing is chosen by hand.

Seed 20261111 (one generator per task), floats rounded to 6 dp, output is byte-identical.
"""

import argparse
import json
import math
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import combine_stock as cs
import ol_inventory as oi
import ol_metrics as om
import ol_pull_check as opc
import viability_combine as vc

from bowl.paths import rawDataDir, resultsDir
from bowl.results import writeResults

SEED = oi.SEED
N_BOOT = oi.N_BOOT
LOCK_VAR = "PULL_BURST_LOCKED"
NGS_TRACKED = False  # set True before lock only if the NGS check says the score uses tracked speed
PULLS = oi.PULLS
GATE_FEATURE, GATE_OUTCOME = 0.6, 0.3
MIN_BOOT_SHARE = 0.9
PICK_TIERS = [("1-32", 1, 32), ("33-96", 33, 96), ("97+", 97, 10_000)]
PRIOR_P_FILE = "angle-vsrp"
RISER_K = cs.K

TEST_COV = ["forty", "ten_yd_split", "short_shuttle", "three_cone", "combine_weight"]
BASE_COV = [*TEST_COV, *([] if NGS_TRACKED else ["ngs_athleticism_score"]), "log_pick"]
LEAN_COV = [*oi.LEAN_COV, "log_pick"]
EXTRA_COV = ["combine_height", "arm_length"]

WORDING: dict[int, tuple[str, str | None]] = {
    0: ("not testable at this sample", None),
    1: ("evidence that, in drafted OL", "the pull drills carry signal mock stock didn't move on"),
    2: ("in-sample association that doesn't predict new classes", None),
    3: ("consistent with, not established", "possibly under-valued"),
    4: ("consistent with, not established; no out-of-class gain", None),
    5: ("pull burst goes with *more* pressure allowed", None),
    6: ("no evidence", None),
}
# "drops one row": the next row down the strength ladder 1, 2, 3, 4, 6. Row 5 is a different finding
# (wrong direction) and stays; row 0 and 6 are the floor.
DROP_ONE = {0: 0, 1: 2, 2: 3, 3: 4, 4: 6, 5: 5, 6: 6}


def rngFor(*key: int) -> np.random.Generator:
    """One seeded generator per task, as in the earlier scripts."""
    return np.random.default_rng([SEED, *key])


# ---------------------------------------------------------------- t p-value, BH (no scipy)


def betacf(a: float, b: float, x: float) -> float:
    """Continued fraction for the incomplete beta function (Numerical Recipes)."""
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c
        c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1) < 3e-16:
            break
    return h


def tTwoSidedP(t: float, df: int) -> float:
    """Two-sided p-value of a Student t statistic (no scipy)."""
    if df <= 0 or not np.isfinite(t):
        return float("nan")
    x = df / (df + t * t)
    a, b = df / 2, 0.5
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    bt = math.exp(lbeta + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1) / (a + b + 2):
        return bt * betacf(a, b, x) / a
    return 1 - bt * betacf(b, a, 1 - x) / b


def bhAdjust(pv: list[float]) -> list[float]:
    """Benjamini-Hochberg adjusted p-values."""
    m = len(pv)
    o = np.argsort(pv)
    adj, run = np.empty(m), 1.0
    for rank in range(m, 0, -1):
        i = o[rank - 1]
        run = min(run, pv[i] * m / rank)
        adj[i] = run
    return adj.tolist()


def ciOfDraws(d: np.ndarray, n_boot: int) -> list[float | None]:
    """95% percentile interval of the finite draws (None when fewer than 90% are finite)."""
    d = d[np.isfinite(d)]
    if len(d) < MIN_BOOT_SHARE * n_boot:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


# ---------------------------------------------------------------- feature side (no outcome)


@dataclass
class Frame:
    """One population's feature side: design, Pull Burst and extras, all built before the cut."""

    ids: np.ndarray
    x: np.ndarray
    keep: np.ndarray
    names: list[str]
    year: np.ndarray
    ts: np.ndarray
    have3: np.ndarray
    pb: np.ndarray
    path: np.ndarray
    dur: np.ndarray
    pick: np.ndarray
    drafted: np.ndarray


def designSpec(t: pl.DataFrame, cov: list[str]) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Design as oi.buildDesign (mean fill + missing indicator, year dummies, z-score on kept rows)
    but constant columns are not dropped here: that happens on the analysis rows."""
    n = t.height
    keep = np.ones(n, dtype=bool)
    cols: list[np.ndarray] = []
    names: list[str] = []
    for c in cov:
        v = oi.arr(t, c)
        miss = np.isnan(v)
        m = int(miss.sum())
        if m == 0:
            cols.append(v)
            names.append(c)
        elif oi.MIN_MISS <= m <= n - oi.MIN_MISS:
            cols += [np.where(miss, v[~miss].mean(), v), miss.astype(float)]
            names += [c, f"{c}_missing"]
        elif m < oi.MIN_MISS:
            keep &= ~miss
            cols.append(np.where(miss, np.nanmean(v), v))
            names.append(c)
    yr = t["draft_year"].to_numpy()
    for lv in sorted({int(a) for a in np.unique(yr)})[1:]:
        cols.append((yr == lv).astype(float))
        names.append(f"fe_{lv}")
    x = np.column_stack(cols)
    mu, sd = x[keep].mean(axis=0), x[keep].std(axis=0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    return (x - mu) / sd, keep, names


def firstClipMats(players: pl.DataFrame) -> dict[str, np.ndarray]:
    """First-clip top speed, path length and duration per pull drill for every OL (N, 3)."""
    ids = players["nfl_id"].to_numpy()
    clips = opc.loadPullClips(ids.tolist())
    return {
        "ids": ids,
        "ts": opc.firstClipMatrix(clips, ids, "top_speed"),
        "path": opc.firstClipMatrix(clips, ids, "path_yd"),
        "dur": opc.firstClipMatrix(clips, ids, "dur_s"),
    }


def zOver(v: np.ndarray, rows: np.ndarray) -> np.ndarray:
    """Z-score v with the mean and SD of the given rows (NaN elsewhere stays NaN)."""
    mu, sd = v[rows].mean(), v[rows].std()
    return (v - mu) / sd


def buildFrame(
    players: pl.DataFrame, mats: dict[str, np.ndarray], population: str, cov: list[str]
) -> Frame:
    """Feature side for 'drafted' or 'all' OL: composite z-scored over players with all 3 pulls."""
    t = players.filter(pl.col("drafted")) if population == "drafted" else players
    ids = t["nfl_id"].to_numpy()
    pos = {int(i): j for j, i in enumerate(mats["ids"])}
    ix = np.array([pos[int(i)] for i in ids])
    ts, pa, du = mats["ts"][ix], mats["path"][ix], mats["dur"][ix]
    have3 = np.isfinite(ts).all(axis=1)
    mu, sd = ts[have3].mean(axis=0), ts[have3].std(axis=0)
    pb = np.where(have3, ((ts - mu) / sd).mean(axis=1), np.nan)
    path = np.where(have3, pa.mean(axis=1), np.nan)
    dur = np.where(have3, du.mean(axis=1), np.nan)
    x, keep, names = designSpec(t, cov)
    return Frame(
        ids=ids,
        x=x,
        keep=keep,
        names=names,
        year=t["draft_year"].to_numpy(),
        ts=ts,
        have3=have3,
        pb=pb,
        path=zOver(path, have3),
        dur=zOver(dur, have3),
        pick=oi.arr(t, "draft_overall_pick"),
        drafted=t["drafted"].to_numpy(),
    )


def featureGate(fr: Frame, n_boot: int, rng: np.random.Generator) -> dict[str, Any]:
    """Standardised alpha of the three drill top speeds net of the full baseline (Stage 0 gate)."""
    rows = fr.have3 & fr.keep
    n = int(rows.sum())
    xx = oi.dropConst(fr.x[rows])
    y = fr.ts[rows]
    est = float(oi.alphaBatch(oi.residBatch(y, xx, np.arange(n)[None]))[0])
    draws = oi.alphaBatch(oi.residBatch(y, xx, rng.integers(0, n, (n_boot, n))))
    return {
        "alpha_net_of_baseline": est,
        "ci95": ciOfDraws(draws, n_boot),
        "n": n,
        "k_realised": int(xx.shape[1]),
        "threshold": GATE_FEATURE,
        "pass": bool(est >= GATE_FEATURE),
    }


def olRiserIds(players: pl.DataFrame) -> set[int]:
    """Drafted OL whose Combine stock change is above 1.5 SD of the pre-Combine drift (stock only)."""
    snap = cs.loadSnapshots()
    both = (
        snap.filter(pl.col("snapshot_note") == cs.PRE[0])
        .select("nfl_id", pl.col("edp").alias("e2"))
        .join(
            snap.filter(pl.col("snapshot_note") == cs.PRE[1]).select(
                "nfl_id", pl.col("edp").alias("e1")
            ),
            on="nfl_id",
        )
        .sort("nfl_id")
    )
    drift_sd = float(np.std((both["e2"].log() - both["e1"].log()).to_numpy(), ddof=1))
    pre = cs.pickEdp(snap, cs.PRE, "pre_edp")
    post = cs.pickEdp(snap, cs.POST, "post_edp")
    j = pre.join(post, on="nfl_id").with_columns(
        (pl.col("pre_edp").log() - pl.col("post_edp").log()).alias("sc")
    )
    risers = set(j.filter(pl.col("sc") > RISER_K * drift_sd)["nfl_id"].to_list())
    drafted = set(players.filter(pl.col("drafted"))["nfl_id"].to_list())
    return risers & drafted


def mainTeamSeason(ids: list[int]) -> dict[int, str]:
    """Team-season with the most pass-block snaps per player (opportunity counts only, no values).

    Pass-block snap as in ol_metrics.py: pressure_allowed, dropback_duration and
    pass_rushers_encountered non-null, play not nullified, no unblocked-pressure play. Ties go to the
    earlier season, then the team abbreviation.
    """
    raw = rawDataDir()
    games = (
        pl.scan_csv(raw / "games.csv", null_values=["NA"], infer_schema_length=20000)
        .filter(pl.col("season_type") == "REG")
        .select("game_id", "season")
    )
    pp = (
        pl.scan_csv(raw / "player_play.csv", null_values=["NA"], infer_schema_length=20000)
        .filter(pl.col("play_nullified_by_penalty") != "Y")
        .select(
            "game_id",
            "play_id",
            "nfl_id",
            "team_abbr",
            (
                pl.col("pressure_allowed").is_not_null()
                & pl.col("dropback_duration").is_not_null()
                & pl.col("pass_rushers_encountered").is_not_null()
            ).alias("blk"),
            (pl.col("unblocked_pressure") == True).alias("ub"),
        )
        .join(games, on="game_id")
        .collect()
    )
    ub = pp.filter(pl.col("ub")).select("game_id", "play_id").unique()
    cnt = (
        pp.filter(pl.col("blk") & pl.col("nfl_id").is_in(ids))
        .join(ub, on=["game_id", "play_id"], how="anti")
        .group_by("nfl_id", "team_abbr", "season")
        .agg(pl.len().alias("n"))
        .sort(["nfl_id", "n", "season", "team_abbr"], descending=[False, True, False, False])
        .group_by("nfl_id", maintain_order=True)
        .first()
    )
    return {
        int(i): f"{t}_{int(s)}"
        for i, t, s in zip(cnt["nfl_id"], cnt["team_abbr"], cnt["season"], strict=True)
    }


# ---------------------------------------------------------------- analysis sets


def analysisSet(
    fr: Frame,
    yvals: dict[int, float],
    mask: np.ndarray | None = None,
    extra: np.ndarray | None = None,
    extra_names: list[str] | None = None,
) -> dict[str, Any]:
    """Cut a frame to players with all 3 pulls, a usable design row, an outcome (and mask); drop
    columns that are constant on those rows; standardise the outcome (ddof 1) over them."""
    has_y = np.array([int(i) in yvals for i in fr.ids])
    rows = fr.have3 & fr.keep & has_y
    if mask is not None:
        rows = rows & mask
    cols = fr.x[rows]
    names = list(fr.names)
    if extra is not None:
        cols = np.column_stack([cols, extra[rows]])
        names += list(extra_names or [])
    ok = cols.std(axis=0) > 1e-12
    cols = cols[:, ok]
    names = [nm for nm, o in zip(names, ok, strict=True) if o]
    y_raw = np.array([yvals[int(i)] for i in fr.ids[rows]], dtype=float)
    isfe = np.array([nm.startswith(("fe_", "te_")) for nm in names], dtype=bool)
    return {
        "rows": rows,
        "ids": fr.ids[rows],
        "y": (y_raw - y_raw.mean()) / y_raw.std(ddof=1),
        "y_raw": y_raw,
        "x": cols,
        "xz": cols[:, ~isfe],
        "names": names,
        "pb": fr.pb[rows],
        "year": fr.year[rows],
        "n": int(rows.sum()),
        "k": int(cols.shape[1]),
    }


# ---------------------------------------------------------------- estimation


def partialRFit(
    y: np.ndarray, x: np.ndarray, pb: np.ndarray, n_boot: int, rng: np.random.Generator
) -> dict[str, Any]:
    """Partial r of pb with y net of x, t p-value, and a percentile player-bootstrap interval.

    The whole regression is refit in every draw (residuals of y and pb on x, per resample).
    Unstratified: players are resampled with replacement over the full analysis set.
    """
    n = len(y)
    yy = np.column_stack([y, pb])
    res = oi.residBatch(yy, x, np.arange(n)[None])[0]
    r0 = float(np.corrcoef(res[:, 0], res[:, 1])[0, 1])
    rank = int(np.linalg.matrix_rank(np.column_stack([np.ones(n), x, pb])))
    df = n - rank
    t = r0 * math.sqrt(df / max(1 - r0 * r0, 1e-12)) if df > 0 else float("nan")
    out: dict[str, Any] = {"partial_r": r0, "t": t, "df": df, "p_two_sided": tTwoSidedP(t, df)}
    if n_boot > 0:
        rb = oi.corrBatch(oi.residBatch(yy, x, rng.integers(0, n, (n_boot, n))))[:, 0, 1]
        out["ci95"] = ciOfDraws(rb, n_boot)
        out["n_boot_finite"] = int(np.isfinite(rb).sum())
    return out


def locoSse(
    y: np.ndarray,
    xz: np.ndarray,
    pb: np.ndarray | None,
    year: np.ndarray,
    ix: np.ndarray,
    classes: list[int],
) -> tuple[float, int]:
    """Squared error of leave-one-class-out predictions over resampled rows ix.

    Each fold fits OLS on the other classes with one intercept per training year (no shared
    intercept); the held-out class gets the mean of the training-year intercepts.
    """
    yb, xb, yrb = y[ix], xz[ix], year[ix]
    a = xb if pb is None else np.column_stack([xb, pb[ix]])
    sse, cnt = 0.0, 0
    for c in classes:
        te = yrb == c
        tr = ~te
        if not te.any() or not tr.any():
            continue
        yrs = np.unique(yrb[tr])
        d = (yrb[tr][:, None] == yrs[None, :]).astype(float)
        beta = np.linalg.lstsq(np.column_stack([a[tr], d]), yb[tr], rcond=None)[0]
        pred = a[te] @ beta[: a.shape[1]] + beta[a.shape[1] :].mean()
        sse += float(((yb[te] - pred) ** 2).sum())
        cnt += int(te.sum())
    return sse, cnt


def locoDelta(
    y: np.ndarray,
    xz: np.ndarray,
    pb: np.ndarray,
    year: np.ndarray,
    n_boot: int,
    rng: np.random.Generator,
) -> dict[str, Any]:
    """Pooled leave-one-class-out RMSE, baseline vs baseline + Pull Burst, and the delta bootstrap."""
    n = len(y)
    classes = sorted(int(c) for c in np.unique(year))
    full = np.arange(n)

    def pooled(ix: np.ndarray) -> tuple[float, float]:
        s0, c0 = locoSse(y, xz, None, year, ix, classes)
        s1, c1 = locoSse(y, xz, pb, year, ix, classes)
        return math.sqrt(s0 / c0), math.sqrt(s1 / c1)

    b0, f0 = pooled(full)
    draws = np.full(n_boot, np.nan)
    for i in range(n_boot):
        try:
            b, f = pooled(rng.integers(0, n, n))
            draws[i] = f - b
        except (ZeroDivisionError, np.linalg.LinAlgError):
            continue
    per = {}
    for c in classes:
        s0, c0 = locoSse(y, xz, None, year, full, [c])
        s1, c1 = locoSse(y, xz, pb, year, full, [c])
        per[str(c)] = {
            "n": c0,
            "rmse_baseline": math.sqrt(s0 / c0) if c0 else float("nan"),
            "rmse_with_pull_burst": math.sqrt(s1 / c1) if c1 else float("nan"),
        }
    d_ci = ciOfDraws(draws, n_boot)
    return {
        "rmse_baseline": b0,
        "rmse_with_pull_burst": f0,
        "delta_rmse": f0 - b0,
        "delta_rmse_ci95": d_ci,
        "per_class": per,
        "k_train_columns_pull_burst_model": int(xz.shape[1] + 1),
        "improves": bool(d_ci[1] is not None and d_ci[1] < 0),
    }


def primaryCore(an: dict[str, Any], n_boot: int, key: tuple[int, ...] = (10,)) -> dict[str, Any]:
    """Primary partial r with interval and the out-of-class delta RMSE, for one analysis set."""
    out = partialRFit(an["y"], an["x"], an["pb"], n_boot, rngFor(*key, 0))
    out.update(n=an["n"], k_realised=an["k"], design_columns=an["names"])
    out["loco"] = locoDelta(an["y"], an["xz"], an["pb"], an["year"], n_boot, rngFor(*key, 1))
    return out


# ---------------------------------------------------------------- wording


def wordingRow(stop: bool, r: float, ci: list[float | None], d_ci: list[float | None]) -> int:
    """Row of the wording table, from the primary only (hypothesised direction is negative)."""
    if stop:
        return 0
    lo, hi = ci
    dhi = d_ci[1]
    if lo is None or hi is None or dhi is None:
        raise ValueError("wordingRow needs finite intervals")
    gain = dhi < 0
    if hi < 0:
        return 1 if gain else 2
    if lo > 0:
        return 5
    if r < 0:
        return 3 if gain else 4
    return 6


# ---------------------------------------------------------------- outcomes


@dataclass
class Outcomes:
    """Per-player outcome values keyed by nfl_id, plus odd/even halves of the primary."""

    primary: dict[int, float]
    halves: dict[int, tuple[float, float]]
    companion: dict[int, float]
    secondary: dict[int, float]
    source: str


def loadRealOutcomes(ol_ids: list[int]) -> Outcomes:
    """Real game outcomes (ol_metrics.py definitions). Refuses unless the pre-registration is locked."""
    if os.environ.get(LOCK_VAR) != "1":
        raise SystemExit(f"refusing to read game outcomes: {LOCK_VAR}=1 is not set")
    c = pl.col
    pp = om.loadRows()
    blk_all, _fit = om.passBlockSnaps(pp)
    blk = blk_all.filter(c("nfl_id").is_in(ol_ids))
    pkb = blk.filter(c("pk").is_not_null())
    tab = om.passes(om.playerTable(pkb, c("res_pk")), om.THR_ALL)
    primary = {int(i): float(v) for i, v in zip(tab["nfl_id"], tab["v"], strict=True)}
    halves = {
        int(i): (float(a), float(b))
        for i, a, b in zip(tab["nfl_id"], tab["v_odd"], tab["v_even"], strict=True)
    }
    pr = om.playerTable(blk, c("pa"))
    companion = {
        int(i): float(v)
        for i, v in zip(pr["nfl_id"], pr["v"], strict=True)
        if int(i) in primary and v is not None
    }
    pp_ol = pp.filter(c("nfl_id").is_in(ol_ids))
    gm = (
        pp_ol.group_by("nfl_id", "game_id", "week", "odd", "team_abbr", maintain_order=True)
        .agg(pl.len().alias("rows"))
        .join(
            blk.group_by("nfl_id", "game_id").agg(pl.len().alias("snaps")),
            on=["nfl_id", "game_id"],
            how="left",
        )
        .with_columns(c("snaps").fill_null(0).cast(pl.Float64))
    )
    sec = om.passes(om.playerTable(gm, c("snaps")), om.THR_GAMES)
    secondary = {int(i): float(v) for i, v in zip(sec["nfl_id"], sec["v"], strict=True)}
    return Outcomes(primary, halves, companion, secondary, "real, locked")


def simulateOutcomes(
    q_primary: set[int],
    q_secondary: set[int],
    pb_by_id: dict[int, float],
    rho: float,
    rng: np.random.Generator,
) -> Outcomes:
    """SIMULATED outcomes for the dry run: no game value is read. Primary falls with Pull Burst
    (true r = -rho), secondary rises with it, companion tracks the primary. Reliability about 0.6."""
    rel = 0.611
    prim: dict[int, float] = {}
    halves: dict[int, tuple[float, float]] = {}
    comp: dict[int, float] = {}
    for i in sorted(q_primary):
        z = pb_by_id.get(i, float("nan"))
        z = 0.0 if not np.isfinite(z) else z
        true = math.sqrt(rel) * (-rho * z + math.sqrt(1 - rho**2) * rng.standard_normal())
        e = math.sqrt(2 * (1 - rel))
        a, b = true + e * rng.standard_normal(), true + e * rng.standard_normal()
        halves[i] = (a, b)
        prim[i] = (a + b) / 2
        comp[i] = 0.7 * prim[i] + 0.7 * rng.standard_normal()
    sec = {
        i: 0.3 * (pb_by_id.get(i, 0.0) if np.isfinite(pb_by_id.get(i, 0.0)) else 0.0)
        + rng.standard_normal()
        for i in sorted(q_secondary)
    }
    return Outcomes(prim, halves, comp, sec, "SIMULATED (dry run), no game outcome read")


def outcomeGate(halves: dict[int, tuple[float, float]], ids: np.ndarray) -> dict[str, Any]:
    """Odd/even split-half Spearman-Brown reliability of the primary in the analysis set."""
    a = np.array([halves[int(i)][0] for i in ids])
    b = np.array([halves[int(i)][1] for i in ids])
    r = float(np.corrcoef(a, b)[0, 1])
    sb = oi.sbUp(r)
    return {
        "n": len(ids),
        "split_half_r": r,
        "spearman_brown": sb,
        "threshold": GATE_OUTCOME,
        "pass": bool(np.isfinite(sb) and sb >= GATE_OUTCOME),
    }


# ---------------------------------------------------------------- stage 1 reports (feature only)


def pickTier(p: float) -> str:
    """Pick tier label for a draft_overall_pick."""
    for name, lo, hi in PICK_TIERS:
        if lo <= p <= hi:
            return name
    return "unknown"


def stage1Reports(fr: Frame, included: np.ndarray) -> dict[str, Any]:
    """Exclusions by pick tier and the Pull Burst distribution, included vs excluded (no outcome)."""
    pool = fr.have3 & fr.keep
    inc = pool & np.isin(fr.ids, included)
    exc = pool & ~inc
    tiers = {
        name: {
            "included": int((inc & (fr.pick >= lo) & (fr.pick <= hi)).sum()),
            "excluded": int((exc & (fr.pick >= lo) & (fr.pick <= hi)).sum()),
        }
        for name, lo, hi in PICK_TIERS
    }

    def dist(m: np.ndarray) -> dict[str, Any]:
        v = fr.pb[m]
        q = np.percentile(v, [25, 50, 75]) if len(v) else [np.nan] * 3
        return {
            "n": int(m.sum()),
            "mean": float(v.mean()) if len(v) else float("nan"),
            "sd": float(v.std(ddof=1)) if len(v) > 1 else float("nan"),
            "q25_med_q75": [float(a) for a in q],
        }

    return {
        "pool": "drafted OL with all 3 pulls and a usable design row",
        "tiers_by_pick": tiers,
        "pull_burst_included": dist(inc),
        "pull_burst_excluded": dist(exc),
        "mean_difference_included_minus_excluded": float(fr.pb[inc].mean() - fr.pb[exc].mean())
        if exc.any()
        else float("nan"),
    }


# ---------------------------------------------------------------- the whole pipeline


def sensitivityFit(
    name: str, an: dict[str, Any], primary_r: float, key: int, n_boot: int
) -> dict[str, Any]:
    """Partial r with interval for one sensitivity, and whether the sign flipped."""
    out = partialRFit(an["y"], an["x"], an["pb"], n_boot, rngFor(key))
    out.update(name=name, n=an["n"], k_realised=an["k"])
    out["sign_flipped_vs_primary"] = bool(np.sign(out["partial_r"]) != np.sign(primary_r))
    return out


def runPipeline(
    players: pl.DataFrame,
    mats: dict[str, np.ndarray],
    outcomes: Outcomes,
    n_boot: int,
    mode: str,
) -> dict[str, Any]:
    """Stage 1 gates, primary, out-of-class gain, BH, sensitivities, secondary, companion, wording."""
    fr = buildFrame(players, mats, "drafted", BASE_COV)
    out: dict[str, Any] = {
        "meta": {
            "mode": mode,
            "outcome_source": outcomes.source,
            "seed": SEED,
            "n_boot": n_boot,
            "ngs_tracked_flag": NGS_TRACKED,
            "baseline_covariates": BASE_COV,
            "hypothesis_primary": "negative partial r (lower adjusted peak pressure probability)",
        }
    }
    gate_f = featureGate(fr, n_boot, rngFor(1))
    an = analysisSet(fr, outcomes.primary)
    gate_o = outcomeGate(outcomes.halves, an["ids"])
    stop = not (gate_f["pass"] and gate_o["pass"])
    out["stage1"] = {
        "feature_gate": gate_f,
        "outcome_gate": gate_o,
        "reports": stage1Reports(fr, an["ids"]),
        "stop": stop,
        "n_primary": an["n"],
        "n_primary_by_class": {
            str(int(c)): int((an["year"] == c).sum()) for c in np.unique(an["year"])
        },
    }
    if stop:
        out["wording"] = {
            "row": 0,
            "text": WORDING[0][0],
            "under_valued_sentence": None,
            "reason": "Stage-1 gate failed; no effect was computed",
        }
        return out

    prim = primaryCore(an, n_boot)
    out["primary"] = prim
    r0 = prim["partial_r"]

    prior = [
        (row["angle"], float(row["p"]))
        for row in json.loads((resultsDir() / f"{PRIOR_P_FILE}.json").read_text())["bh_family"][
            "table"
        ]
    ]
    ps = [p for _, p in prior] + [prim["p_two_sided"]]
    adj = bhAdjust(ps)
    out["bh"] = {
        "m": len(ps),
        "prior_source": f"results/{PRIOR_P_FILE}.json bh_family.table",
        "tests": [
            {"test": nm, "p": p, "bh_adjusted_p": a}
            for (nm, _), p, a in zip([*prior, ("Pull Burst", 0)], ps, adj, strict=True)
        ],
        "primary_bh_adjusted_p": adj[-1],
        "note": "primary p is the two-sided t p; adjusted p is reported, not required",
    }

    # sensitivities
    sens: list[dict[str, Any]] = []
    yp = outcomes.primary
    fr_lean = buildFrame(players, mats, "drafted", LEAN_COV)
    sens.append(sensitivityFit("lean_baseline", analysisSet(fr_lean, yp), r0, 20, n_boot))
    fr_ext = buildFrame(players, mats, "drafted", [*BASE_COV, *EXTRA_COV])
    sens.append(sensitivityFit("plus_height_arm_length", analysisSet(fr_ext, yp), r0, 21, n_boot))
    an_pd = analysisSet(
        fr, yp, extra=np.column_stack([fr.path, fr.dur]), extra_names=["path", "dur"]
    )
    sens.append(sensitivityFit("plus_clip_path_and_duration", an_pd, r0, 22, n_boot))
    team = mainTeamSeason([int(i) for i in fr.ids])
    labels = np.array([team.get(int(i), "none") for i in fr.ids])
    lv_all, lv_n = np.unique(labels[an["rows"]], return_counts=True)
    levels = [str(lv) for lv, c in zip(lv_all, lv_n, strict=True) if c >= 2]
    dum = np.column_stack([(labels == lv).astype(float) for lv in levels])
    an_tm = analysisSet(fr, yp, extra=dum, extra_names=[f"te_{lv}" for lv in levels])
    s_tm = sensitivityFit("main_team_season_fixed_effect", an_tm, r0, 23, n_boot)
    s_tm["n_team_season_levels_with_dummy"] = len(levels)
    s_tm["n_players_in_singleton_team_seasons_reference"] = int((lv_n[lv_n < 2]).sum())
    s_tm["note"] = (
        "team-seasons with 2+ analysis players get a dummy; singletons share the reference"
    )
    sens.append(s_tm)
    fr_all = buildFrame(players, mats, "all", BASE_COV)
    an_all = analysisSet(fr_all, yp)
    s_all = sensitivityFit("all_ol_FAILS_FEATURE_GATE_0p558", an_all, r0, 24, n_boot)
    s_all["note"] = "undrafted OL carry a missing-pick indicator; feature gate on all OL is 0.558"
    sens.append(s_all)
    risers = olRiserIds(players)
    keep_mask = ~np.isin(fr.ids, sorted(risers))
    an_nr = analysisSet(fr, yp, mask=keep_mask)
    s_nr = sensitivityFit("excluding_exploratory_ol_risers", an_nr, r0, 25, n_boot)
    s_nr["n_risers_in_drafted_ol"] = len(risers)
    s_nr["n_risers_in_primary_set"] = int(np.isin(an["ids"], sorted(risers)).sum())
    sens.append(s_nr)
    if NGS_TRACKED:
        fr_ngs = buildFrame(players, mats, "drafted", [*BASE_COV, "ngs_athleticism_score"])
        sens.append(sensitivityFit("plus_ngs_athleticism", analysisSet(fr_ngs, yp), r0, 26, n_boot))
    out["sensitivities"] = sens

    # secondary and companion (cannot headline or change the row)
    an_s = analysisSet(fr, outcomes.secondary)
    sec = partialRFit(an_s["y"], an_s["x"], an_s["pb"], n_boot, rngFor(30))
    sec.update(n=an_s["n"], k_realised=an_s["k"], hypothesis="positive", label="playing time")
    out["secondary_pass_block_snaps_per_game"] = sec
    an_c = analysisSet(fr, outcomes.companion)
    comp = partialRFit(an_c["y"], an_c["x"], an_c["pb"], n_boot, rngFor(31))
    comp.update(n=an_c["n"], k_realised=an_c["k"], hypothesis="negative")
    out["companion_plain_pressure_rate"] = comp

    # wording, from the primary only
    row = wordingRow(False, r0, prim["ci95"], prim["loco"]["delta_rmse_ci95"])
    flipped = [s["name"] for s in sens if s["sign_flipped_vs_primary"]]
    final = DROP_ONE[row] if flipped else row
    out["wording"] = {
        "row_from_primary": row,
        "sensitivities_flipping_sign": flipped,
        "row": final,
        "text": WORDING[final][0],
        "under_valued_sentence": WORDING[final][1],
        "rule": "primary decides; a sensitivity sign flip drops the row one step (1,2,3,4,6 ladder)",
    }
    return out


# ---------------------------------------------------------------- main


def main() -> None:
    """Dry run on simulated outcomes, or the locked real run."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dry-run", action="store_true", help="simulated outcomes, no outcome read")
    ap.add_argument("--rho", type=float, default=0.2, help="dry run: true partial r (magnitude)")
    ap.add_argument("--n-boot", type=int, default=N_BOOT)
    args = ap.parse_args()
    if not args.dry_run and os.environ.get(LOCK_VAR) != "1":
        raise SystemExit(
            f"refusing to run: the pre-registration is not locked ({LOCK_VAR}=1 not set). "
            "Use --dry-run for a simulated-outcome check."
        )

    players = opc.loadPlayers()
    mats = firstClipMats(players)
    ol_ids = [int(i) for i in players["nfl_id"].to_list()]
    if args.dry_run:
        q = opc.qualifyingSets(ol_ids)  # opportunity id sets only, no outcome value
        fr_all = buildFrame(players, mats, "all", BASE_COV)
        pb_by_id = {int(i): float(v) for i, v in zip(fr_all.ids, fr_all.pb, strict=True)}
        outcomes = simulateOutcomes(
            q["adj_peak_prob"], q["pass_block_snaps_per_game"], pb_by_id, args.rho, rngFor(99)
        )
        mode, name = "dry_run_simulated", "pull-burst-dry-run"
    else:
        outcomes = loadRealOutcomes(ol_ids)
        mode, name = "locked_real", "pull-burst"
    out = runPipeline(players, mats, outcomes, args.n_boot, mode)
    out["meta"]["dry_run_true_r_magnitude"] = args.rho if args.dry_run else None
    out["meta"]["choices_not_fixed_by_prereg"] = [
        "pick tiers for the Stage-1 exclusion report: 1-32, 33-96, 97+",
        "all-OL sensitivity: undrafted OL get a missing-pick indicator (oi mean-fill rule), composite z-scored over all OL",
        "team fixed effect: dummies for every main team-season level (drop first), pinv fit",
        "'drops the wording one row' = next row on the ladder 1,2,3,4,6; row 5 stays",
        "outcome gate is the point split-half Spearman-Brown >= 0.3 in the analysis set",
        "primary p for BH is the two-sided t p; prior 9 p read from results/angle-vsrp.json",
        "path and duration extras: mean over the three first clips, z-scored on drafted players with 3 pulls",
        "pooled n-weighted RMSE = sqrt of the pooled mean squared error across held-out classes",
    ]
    path = writeResults(name, vc.cleanValue(out))
    st = out["stage1"]
    print(f"wrote {path.name} ({mode}); stop={st['stop']}")
    print(
        f"feature gate {st['feature_gate']['alpha_net_of_baseline']:.3f} (n {st['feature_gate']['n']},"
        f" k {st['feature_gate']['k_realised']}); outcome gate {st['outcome_gate']['spearman_brown']:.3f}"
        f" (n {st['outcome_gate']['n']})"
    )
    if not st["stop"]:
        p = out["primary"]
        print(
            f"primary partial r {p['partial_r']:.3f} {np.round(p['ci95'], 3).tolist()} "
            f"n {p['n']} k {p['k_realised']}; dRMSE {p['loco']['delta_rmse']:.4f} "
            f"{np.round(p['loco']['delta_rmse_ci95'], 3).tolist()}; "
            f"BH-adj p {out['bh']['primary_bh_adjusted_p']:.3f}"
        )
        print(
            "sensitivity partial r:",
            {s["name"][:12]: round(s["partial_r"], 3) for s in out["sensitivities"]},
        )
    print("wording row", out["wording"]["row"], "-", out["wording"]["text"])


if __name__ == "__main__":
    main()
