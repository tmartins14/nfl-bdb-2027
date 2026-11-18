"""Phase B reframe, deployment check for Speed Carry. GAME-ONLY.

HARD RULE: no Combine measurement column is loaded. combine_results supplies only nfl_id and
combine_position (to define the population), exactly as reframe_game_structure.py does. No Combine
feature is joined to any outcome here, and no player-level rows or speed levels are written.

Question (pre-written): how much of the between-player variance in the two Speed Carry outcomes is
explained by deployment rather than the player?

Outcomes (standardised within season x position, so no speed levels exist downstream):
  T-Vert    WR/TE with >= 10 vertical-route plays (GO/POST/CORNER/WHEEL); play outcome = peak speed from
            snap to pass_arrived (or snap + 6 s), reframe's vmax_route; player summary = mean of per-route
            peaks (z within season x position).
  T-Ceiling WR/TE/DB with >= 100 tracked plays; player-season p95 of per-play post-snap peak speed
            (>= 20 plays in the season, as in the reframe), z within season x position, mean over seasons.

Estimand: deployment share = fraction of the TRUE between-player variance (net of sampling noise)
explained by deployment covariates, two ways:
  (a) player level: adjusted R2 of reliable player means regressed on player-mean deployment covariates,
      divided by the odd/even-week split-half Spearman-Brown reliability of the player means (capped at 1).
  (b) mixed model: player random-intercept variance with vs without deployment fixed effects,
      1 - var_with / var_without. Random-intercept REML is fitted exactly from per-player sufficient
      statistics (profile likelihood over the variance ratio), which makes the player bootstrap affordable.
      T-Vert: rows are routes. T-Ceiling: rows are player-seasons (z of the season p95); a play-level
      vmax proxy (mean peak speed, not the p95) is reported as a sensitivity.
Intervals: player bootstrap, 1,000 replicates, seed 20261118, percentile.
Covariate sets: primary (exogenous deployment); + route depth reached (a mediator, T-Vert only);
+ season; + team (scheme). Season and team are separate sensitivities.
"""

import os
import sys
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reframe_game_structure import (  # noqa: E402  (reuse the reframe's definitions)
    BREAKING,
    KEY,
    MIN_POST_S,
    PKEY,
    SEASONS,
    TIME_FMT,
    VERTICAL,
    eventTimes,
    loadPopulation,
    r6,
)

from bowl.paths import rawDataDir, resultsDir  # noqa: E402
from bowl.results import writeResults  # noqa: E402

RAW = rawDataDir()
SEED = 20261118
NBOOT = int(os.environ.get("DEPLOY_NBOOT", "1000"))
CACHE = Path(
    os.environ.get("DEPLOY_CACHE", str(resultsDir().parent.parent / "reframe-deploy-cache"))
)
MIN_VERT = 10
MIN_PLAYS = 100
MIN_SEASON_PLAYS = 20
MIN_HALF_VERT = 3
MIN_HALF_SEASON_PLAYS = 10
FIELD_W = 53.3


# ------------------------------------------------------------------ data

def loadPlayerPlayDeploy() -> pl.DataFrame:
    """REG, non-nullified player-play rows with play-level deployment labels (no Combine columns)."""
    games = (
        pl.scan_csv(RAW / "games.csv", null_values=["NA"])
        .filter(pl.col("season_type") == "REG")
        .select("game_id", "season", "week")
    )
    return (
        pl.scan_csv(RAW / "player_play.csv", null_values=["NA"], infer_schema_length=20000)
        .filter(pl.col("play_nullified_by_penalty") != "Y")
        .select(
            *KEY, "team_abbr", "possession_team", "lined_up_position", "route_ran", "pass_result",
            "pass_length", "offense_formation", "team_coverage_type", "team_coverage_man_zone", "coverage_assignment",
            "down", "yards_to_go",
        )
        .join(games, on="game_id")
        .collect()
    )


def seasonDeploy(season: int) -> pl.DataFrame:
    """Per player-play: speeds, snap position, window length, route depth reached, tracked duration."""
    f = CACHE / f"tracking_{season}.parquet"
    if f.exists():
        return pl.read_parquet(f)
    lf = pl.scan_csv(
        RAW / f"game_tracking_{season}.csv", null_values=["NA"],
        schema_overrides={"time": pl.Utf8, "event": pl.Utf8},
    ).select(*KEY, "time", "x", "y", "s", "event")
    ev = eventTimes(lf).with_columns(
        pl.coalesce(pl.col("pass_arrived"), pl.col("snap6")).alias("t_end_str"),
    )
    ev = ev.select(
        *PKEY,
        pl.col("ball_snap").str.to_datetime(TIME_FMT).alias("snap_dt"),
        pl.col("t_end_str").str.to_datetime(TIME_FMT).alias("end_dt"),
        pl.col("pass_arrived").is_not_null().alias("arrived"),
        pl.col("pass_forward").is_not_null().alias("has_fwd"),
    ).with_columns((pl.col("end_dt") - pl.col("snap_dt")).dt.total_milliseconds().alias("win_ms"))
    inwin = pl.col("t") <= pl.col("end_dt")
    out = (
        lf.with_columns(pl.col("time").str.to_datetime(TIME_FMT).alias("t"))
        .join(ev.lazy(), on=PKEY)
        .filter(pl.col("t") >= pl.col("snap_dt"))
        .group_by(KEY)
        .agg(
            pl.col("s").max().alias("vmax"),
            pl.col("s").filter(inwin).max().alias("vmax_route"),
            (pl.col("t").max() >= pl.col("snap_dt").first() + pl.duration(seconds=MIN_POST_S)).alias("long_enough"),
            ((pl.col("t").max() - pl.col("snap_dt").first()).dt.total_milliseconds() / 1000).alias("dur_post"),
            (pl.col("win_ms").first() / 1000).alias("win_s"),
            pl.col("arrived").first().alias("arrived"),
            pl.col("x").sort_by("t").first().alias("x0"),
            pl.col("y").sort_by("t").first().alias("y0"),
            pl.col("x").filter(inwin).sort_by(pl.col("t").filter(inwin)).last().alias("x_end"),
            pl.col("y").filter(inwin).sort_by(pl.col("t").filter(inwin)).last().alias("y_end"),
        )
        .collect(engine="streaming")
        .with_columns(pl.lit(season).alias("season_trk"))
    )
    CACHE.mkdir(parents=True, exist_ok=True)
    out.write_parquet(f)
    return out


def buildPlayTable() -> pl.DataFrame:
    """Combine-population WR/TE/DB tracked plays with outcomes and play-level deployment covariates."""
    pop = loadPopulation().select("nfl_id", "combine_position")
    pp = loadPlayerPlayDeploy()
    sp = pl.concat([seasonDeploy(s) for s in SEASONS]).filter(pl.col("long_enough"))
    allp = sp.join(pp, on=KEY, how="inner")
    # line of scrimmage proxy: mean snap x / y of the offensive interior line (the ball is not tracked)
    los = (
        allp.filter(
            (pl.col("team_abbr") == pl.col("possession_team")) & pl.col("lined_up_position").is_in(["C", "G", "T"])
        )
        .group_by(PKEY)
        .agg(pl.col("x0").mean().alias("los_x"), pl.col("y0").mean().alias("los_y"))
    )
    d = (
        allp.join(pop, on="nfl_id")
        .filter(pl.col("combine_position").is_in(["WR", "TE", "DB"]))
        .join(los, on=PKEY, how="left")
        .with_columns(
            (pl.col("x0") - pl.col("los_x")).abs().alias("depth_los"),
            pl.min_horizontal(pl.col("y0"), FIELD_W - pl.col("y0")).alias("sideline"),
            (pl.col("y0") - pl.col("los_y")).abs().alias("lat_ball"),
            (pl.col("x_end") - pl.col("x0")).abs().alias("dx_end"),
            (pl.col("pass_result") != "").alias("is_pass"),
            pl.col("pass_length").is_null().cast(pl.Float64).alias("pl_null"),
            pl.col("arrived").cast(pl.Float64).alias("arrived_f"),
            (pl.col("week") % 2).alias("par"),
            pl.col("route_ran").is_in(VERTICAL).cast(pl.Float64).alias("f_vert"),
            (pl.col("route_ran") == "GO").cast(pl.Float64).alias("f_go"),
            pl.col("route_ran").is_in(["POST", "CORNER"]).cast(pl.Float64).alias("f_pc"),
            pl.col("route_ran").is_not_null().cast(pl.Float64).alias("f_route"),
            pl.col("lined_up_position").is_in(["SLOT_WR", "SLOT_CB"]).cast(pl.Float64).alias("f_slot"),
            pl.col("lined_up_position").is_in(["WR", "CB"]).cast(pl.Float64).alias("f_wide"),
            (pl.col("team_coverage_man_zone") == "MAN_COVERAGE").cast(pl.Float64).alias("f_man"),
        )
        .drop_nulls(["depth_los", "sideline", "lat_ball", "yards_to_go"])
    )
    print(f"play table: {d.height} rows; LOS missing dropped; positions {d['combine_position'].value_counts().rows()}")
    return d


def collapse(s: pl.Series, minShare: float = 0.01) -> pl.Series:
    """String levels with null -> NONE and levels under minShare of rows -> other."""
    s = s.cast(pl.Utf8).fill_null("NONE")
    vc = s.value_counts()
    rare = vc.filter(pl.col("count") < minShare * s.len())[s.name].to_list()
    return s.replace(rare, ["other"] * len(rare)) if rare else s


def addDesign(d: pl.DataFrame, cats: list[str], nums: list[str], compactCols: list[str]) -> tuple[pl.DataFrame, dict[str, list[str]]]:
    """Append float design columns; return the frame and the column names by group."""
    cols: dict[str, list[str]] = {"core": []}
    new: list[pl.Series] = []
    for c in cats:
        s = collapse(d[c])
        ref = s.value_counts().sort("count", descending=True)[s.name][0]
        for lvl in sorted(set(s.unique().to_list()) - {ref}):
            nm = f"{c}={lvl}"
            new.append((s == lvl).cast(pl.Float64).alias(nm))
            cols["core"].append(nm)
    for c in nums:
        med = float(d[c].cast(pl.Float64).median())
        new.append(d[c].cast(pl.Float64).fill_null(med).alias(f"num:{c}"))
        cols["core"].append(f"num:{c}")
    # sensitivities
    sea = d["season"].cast(pl.Utf8)
    cols["season"] = []
    for lvl in sorted(sea.unique().to_list())[1:]:
        new.append((sea == lvl).cast(pl.Float64).alias(f"season={lvl}"))
        cols["season"].append(f"season={lvl}")
    tm = collapse(d["team_abbr"], 0.0)
    ref = tm.value_counts().sort("count", descending=True)[tm.name][0]
    cols["team"] = []
    for lvl in sorted(set(tm.unique().to_list()) - {ref}):
        new.append((tm == lvl).cast(pl.Float64).alias(f"team={lvl}"))
        cols["team"].append(f"team={lvl}")
    cols["depth"] = ["num:dx_end"]
    cols["full"] = list(cols["core"])
    new.append(d["dx_end"].cast(pl.Float64).fill_null(float(d["dx_end"].median())).alias("num:dx_end"))
    cols["core"] = list(compactCols)
    return d.with_columns(new), cols


# ------------------------------------------------------------------ statistics

def pruneCols(X: np.ndarray, names: list[str]) -> list[int]:
    """Indices of columns that are non-constant and not (near-)collinear with earlier kept columns."""
    Xc = X - X.mean(axis=0)
    G = Xc.T @ Xc
    keep: list[int] = []
    for j in range(X.shape[1]):
        if G[j, j] <= 1e-9 * max(X.shape[0], 1):
            continue
        if keep:
            Gs = G[np.ix_(keep, keep)]
            resid = G[j, j] - G[j, keep] @ np.linalg.solve(Gs + 1e-10 * np.eye(len(keep)), G[keep, j])
        else:
            resid = G[j, j]
        if resid > 1e-6 * G[j, j]:
            keep.append(j)
    return keep


class Suff:
    """Per-player sufficient statistics for a random-intercept model on rows (y, X with intercept col 0)."""

    def __init__(self, pid: np.ndarray, y: np.ndarray, X: np.ndarray, nPlayers: int) -> None:
        order = np.argsort(pid, kind="stable")
        pid, y, X = pid[order], y[order], X[order]
        bounds = np.searchsorted(pid, np.arange(nPlayers + 1))
        k = X.shape[1]
        self.P, self.k = nPlayers, k
        self.n = np.diff(bounds).astype(float)
        self.Sy = np.zeros(nPlayers)
        self.Syy = np.zeros(nPlayers)
        self.SX = np.zeros((nPlayers, k))
        self.SXy = np.zeros((nPlayers, k))
        self.SXX = np.zeros((nPlayers, k, k))
        for p in range(nPlayers):
            a, b = bounds[p], bounds[p + 1]
            if b == a:
                continue
            xp, yp = X[a:b], y[a:b]
            self.Sy[p], self.Syy[p] = yp.sum(), (yp * yp).sum()
            self.SX[p], self.SXy[p], self.SXX[p] = xp.sum(0), xp.T @ yp, xp.T @ xp
        self.SXSX = (self.SX[:, :, None] * self.SX[:, None, :]).reshape(nPlayers, -1)
        self.SXXf = self.SXX.reshape(nPlayers, -1)
        self.SXSy = self.SX * self.Sy[:, None]


def remlRi(s: Suff, w: np.ndarray) -> tuple[float, float, np.ndarray]:
    """Random-intercept REML with player multiplicities w. Returns (var_player, var_resid, beta)."""
    keep = w > 0
    n, Sy, Syy = s.n[keep], s.Sy[keep], s.Syy[keep]
    wk = w[keep]
    N = float((wk * n).sum())
    if N - s.k <= 1:
        return float("nan"), float("nan"), np.zeros(s.k)
    A0 = (wk @ s.SXXf[keep]).reshape(s.k, s.k)
    c0 = wk @ s.SXy[keep]
    SXSX, SXSy = s.SXSX[keep], s.SXSy[keep]
    yy0 = float(wk @ Syy)
    ridge = 1e-9 * np.trace(A0) / s.k * np.eye(s.k)

    def prof(loglam: float) -> tuple[float, float, np.ndarray, float]:
        lam = np.exp(loglam) if loglam > -30 else 0.0
        wt = wk * lam / (1 + lam * n)
        A = A0 - (wt @ SXSX).reshape(s.k, s.k) + ridge
        c = c0 - wt @ SXSy
        beta = np.linalg.solve(A, c)
        rss = yy0 - float(wt @ (Sy * Sy)) - float(c @ beta)
        dof = N - s.k
        s2 = max(rss / dof, 1e-12)
        sign, ld = np.linalg.slogdet(A)
        ll = -0.5 * (dof * np.log(s2) + float(wk @ np.log1p(lam * n)) + ld)
        return ll, s2 * lam, beta, s2

    # golden-section on log lambda in [-9, 5], compared with the lambda = 0 boundary
    lo, hi = -9.0, 5.0
    g = (np.sqrt(5) - 1) / 2
    x1, x2 = hi - g * (hi - lo), lo + g * (hi - lo)
    f1, f2 = prof(x1)[0], prof(x2)[0]
    for _ in range(28):
        if f1 > f2:
            hi, x2, f2 = x2, x1, f1
            x1 = hi - g * (hi - lo)
            f1 = prof(x1)[0]
        else:
            lo, x1, f1 = x1, x2, f2
            x2 = lo + g * (hi - lo)
            f2 = prof(x2)[0]
    best = (x1 + x2) / 2
    cand = [prof(best), prof(-40.0)]
    ll, vb, beta, s2 = max(cand, key=lambda r: r[0])
    return float(vb), float(s2), beta


def shareB(s: Suff, w: np.ndarray, s0: Suff) -> float:
    """1 - var_player(with covariates) / var_player(intercept only)."""
    v1, _, _ = remlRi(s, w)
    v0, _, _ = remlRi(s0, w)
    return float(1 - v1 / v0) if np.isfinite(v0) and v0 > 1e-9 else float("nan")


def adjR2(y: np.ndarray, X: np.ndarray, nDistinct: int | None = None) -> tuple[float, np.ndarray]:
    """Adjusted R2 and coefficients (intercept first) of y on X (X without intercept)."""
    n = len(y)
    nd = nDistinct if nDistinct is not None else n  # bootstrap resamples: count distinct players for the df
    Z = np.column_stack([np.ones(n), X])
    b, *_ = np.linalg.lstsq(Z, y, rcond=None)
    rss = float(((y - Z @ b) ** 2).sum())
    tss = float(((y - y.mean()) ** 2).sum())
    k = X.shape[1]
    if nd - k - 1 <= 2 or tss <= 0:
        return float("nan"), b
    return 1 - (rss / tss) * (nd - 1) / (nd - k - 1), b


def sbRel(a: np.ndarray, b: np.ndarray) -> float:
    """Spearman-Brown of the correlation between two half-scores."""
    if len(a) < 10 or a.std() == 0 or b.std() == 0:
        return float("nan")
    r = float(np.corrcoef(a, b)[0, 1])
    return 2 * r / (1 + r) if r > -0.99 else float("nan")


def rule(share: float) -> str:
    if not np.isfinite(share):
        return "undetermined"
    if share > 0.5:
        return "Speed Carry needs role adjustment and re-simulation"
    if share >= 0.3:
        return "adjust for deployment in the primary, report unadjusted as sensitivity"
    return "pre-register as designed, deployment as a sensitivity"


class Cell:
    """One outcome x position: main rows, half rows, and the estimators for one covariate set."""

    def __init__(self, name: str, main: pl.DataFrame, half: pl.DataFrame, colGroups: dict[str, list[str]]) -> None:
        pids = np.sort(main["nfl_id"].unique().to_numpy())
        self.name, self.pids, self.P = name, pids, len(pids)
        self.pmap = {p: i for i, p in enumerate(pids)}
        self.main, self.half, self.groups = main, half, colGroups
        self.pid = np.array([self.pmap[p] for p in main["nfl_id"].to_list()])
        self.y = main["y"].to_numpy().astype(float)

    def playerMeans(self, df: pl.DataFrame, cols: list[str], by: list[str]) -> pl.DataFrame:
        return df.group_by(by).agg(pl.col("y").mean().alias("ybar"), *[pl.col(c).mean() for c in cols])

    def analyse(self, setName: str, rng: np.random.Generator, nboot: int) -> dict[str, Any]:
        cols = list(self.groups["core"])
        if setName == "full":
            cols = list(self.groups["full"])
        elif setName == "nodur":
            cols = [c for c in cols if c != "num:dur_post"]  # play length is arguably not deployment
        elif setName in ("season", "team", "depth"):
            cols += self.groups[setName]
        X0 = self.main.select(cols).to_numpy().astype(float)
        keep = pruneCols(X0, cols)
        cols = [cols[i] for i in keep]
        X = X0[:, keep]
        k = len(cols)
        # ---------------- (b) random-intercept share
        Z = np.column_stack([np.ones(len(self.y)), X])
        s1 = Suff(self.pid, self.y, Z, self.P)
        s0 = Suff(self.pid, self.y, Z[:, :1], self.P)
        w1 = np.ones(self.P)
        v1, e1, _ = remlRi(s1, w1)
        v0, e0, _ = remlRi(s0, w1)
        shareBPoint = 1 - v1 / v0 if np.isfinite(v0) and v0 > 1e-9 else float("nan")
        # ---------------- (a) player level
        pm = self.playerMeans(self.main, cols, ["nfl_id"]).sort("nfl_id")
        ybar, Xbar = pm["ybar"].to_numpy(), pm.select(cols).to_numpy()
        adj, bA = adjR2(ybar, Xbar)
        hv = self.halfArrays(cols)
        relRaw = sbRel(hv["y0"][hv["ok"]], hv["y1"][hv["ok"]])
        r0 = hv["y0"] - (bA[0] + hv["X0"] @ bA[1:])
        r1 = hv["y1"] - (bA[0] + hv["X1"] @ bA[1:])
        relAdj = sbRel(r0[hv["ok"]], r1[hv["ok"]])
        shareAPoint = min(adj / relRaw, 1.0) if np.isfinite(relRaw) and relRaw > 0.05 else float("nan")
        # ---------------- bootstrap players
        bA_s, bB_s, rawS, adjS, adjR2S = [], [], [], [], []
        for _ in range(nboot):
            cnt = rng.multinomial(self.P, np.full(self.P, 1 / self.P)).astype(float)
            bB_s.append(shareB(s1, cnt, s0))
            idx = np.repeat(np.arange(self.P), cnt.astype(int))
            a_, b_ = adjR2(ybar[idx], Xbar[idx], int((cnt > 0).sum()))
            okb = hv["ok"][idx]
            rr = sbRel(hv["y0"][idx][okb], hv["y1"][idx][okb])
            rawS.append(rr)
            adjR2S.append(a_)
            bA_s.append(min(a_ / rr, 1.0) if np.isfinite(rr) and rr > 0.05 else float("nan"))
            q0 = hv["y0"][idx] - (b_[0] + hv["X0"][idx] @ b_[1:])
            q1 = hv["y1"][idx] - (b_[0] + hv["X1"][idx] @ b_[1:])
            adjS.append(sbRel(q0[okb], q1[okb]))

        def ci(v: list[float]) -> list[float | None]:
            a = np.array(v, dtype=float)
            a = a[np.isfinite(a)]
            return [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))] if len(a) > 50 else [None, None]

        return {
            "covariate_set": setName,
            "n_covariate_columns": k,
            "n_players": self.P,
            "n_rows": int(len(self.y)),
            "n_players_in_reliability_halves": int(hv["ok"].sum()),
            "reliability_outcome_split_half_SB": relRaw,
            "reliability_outcome_ci95": ci(rawS),
            "reliability_deployment_adjusted_outcome_SB": relAdj,
            "reliability_adjusted_ci95": ci(adjS),
            "a_player_level": {
                "adjusted_R2_of_player_means": adj,
                "adjusted_R2_ci95": ci(adjR2S),
                "share": shareAPoint,
                "share_ci95": ci(bA_s),
                "rule": rule(shareAPoint),
            },
            "b_random_intercept": {
                "var_player_without": v0,
                "var_player_with": v1,
                "var_resid_without": e0,
                "var_resid_with": e1,
                "share": shareBPoint,
                "share_ci95": ci(bB_s),
                "rule": rule(shareBPoint),
            },
        }

    def halfArrays(self, cols: list[str]) -> dict[str, np.ndarray]:
        out: dict[str, Any] = {}
        h = self.half
        for par in (0, 1):
            t = (
                h.filter(pl.col("par") == par)
                .group_by("nfl_id")
                .agg(pl.col("y").mean().alias("ybar"), pl.col("w").sum().alias("nh"), *[pl.col(c).mean() for c in cols])
            )
            full = pl.DataFrame({"nfl_id": self.pids}).join(t, on="nfl_id", how="left")
            out[f"y{par}"] = full["ybar"].fill_null(0.0).to_numpy()
            out[f"X{par}"] = full.select(cols).fill_null(0.0).to_numpy().astype(float)
            out[f"n{par}"] = full["nh"].fill_null(0).to_numpy()
        out["ok"] = (out["n0"] >= 1) & (out["n1"] >= 1)
        return out


# ------------------------------------------------------------------ cells

VERT_CATS = ["route_ran", "lined_up_position", "team_coverage_type", "offense_formation", "down"]
VERT_NUMS = ["pass_length", "pl_null", "yards_to_go", "win_s", "arrived_f", "depth_los", "sideline", "lat_ball"]
# compact (primary) sets: sized to ~50 players per cell; binary flags are shares at player level
VERT_COMPACT = ["f_go", "f_pc", "f_slot", "f_man", "num:pass_length", "num:win_s", "num:depth_los", "num:sideline"]
CEIL_COMPACT = ["f_vert", "f_route", "f_slot", "f_wide", "f_man", "num:is_pass_f", "num:dur_post", "num:depth_los",
                "num:sideline", "num:lat_ball"]
CEIL_CATS = ["route_ran", "lined_up_position", "team_coverage_type", "offense_formation", "down", "coverage_assignment"]
CEIL_NUMS = ["is_pass_f", "pass_length", "pl_null", "yards_to_go", "depth_los", "sideline", "lat_ball", "dur_post"]


def zWithin(df: pl.DataFrame, col: str, over: list[str]) -> pl.DataFrame:
    return df.with_columns(((pl.col(col) - pl.col(col).mean().over(over)) / pl.col(col).std().over(over)).alias("y"))


def tVertCell(d: pl.DataFrame, pos: str) -> tuple[Cell, dict[str, Any]]:
    v = d.filter(
        (pl.col("combine_position") == pos) & pl.col("route_ran").is_in(VERTICAL) & pl.col("vmax_route").is_not_null()
    )
    cnt = v.group_by("nfl_id").len().filter(pl.col("len") >= MIN_VERT)
    v = v.join(cnt.select("nfl_id"), on="nfl_id")
    v = zWithin(v, "vmax_route", ["season"])
    v, groups = addDesign(v, VERT_CATS, VERT_NUMS, VERT_COMPACT)
    half = v.with_columns(pl.lit(1.0).alias("w"))
    # reliability needs >= MIN_HALF_VERT routes in each half
    nh = v.group_by("nfl_id", "par").len().pivot(on="par", index="nfl_id", values="len").fill_null(0)
    okIds = nh.filter((pl.col("0") >= MIN_HALF_VERT) & (pl.col("1") >= MIN_HALF_VERT))["nfl_id"]
    half = half.filter(pl.col("nfl_id").is_in(okIds.to_list()))
    cell = Cell(f"T-Vert/{pos}", v, half, groups)
    info = {"eligible_players": int(cnt.height), "routes": int(v.height),
            "min_routes_per_half_for_reliability": MIN_HALF_VERT}
    return cell, info


def ceilingCells(d: pl.DataFrame, pos: str) -> tuple[Cell, Cell, dict[str, Any]]:
    p = d.filter(pl.col("combine_position") == pos)
    cnt = p.group_by("nfl_id").len().filter(pl.col("len") >= MIN_PLAYS)
    p = p.join(cnt.select("nfl_id"), on="nfl_id").with_columns(pl.col("is_pass").cast(pl.Float64).alias("is_pass_f"))
    p, groups = addDesign(p, CEIL_CATS, CEIL_NUMS, CEIL_COMPACT)
    allCols = sorted({c for g in groups.values() for c in g})

    def seasonRows(by: list[str], minM: int) -> pl.DataFrame:
        r = p.group_by(*by).agg(
            pl.col("vmax").quantile(0.95).alias("p95"), pl.len().alias("m"), pl.col("season").first().alias("season_"),
            *[pl.col(c).mean() for c in allCols],
        ).filter(pl.col("m") >= minM)
        over = ["season_"] + (["par"] if "par" in by else [])
        return zWithin(r, "p95", over).drop_nulls("y")

    main = seasonRows(["nfl_id", "season"], MIN_SEASON_PLAYS)
    half = seasonRows(["nfl_id", "season", "par"], MIN_HALF_SEASON_PLAYS).with_columns(pl.lit(1.0).alias("w"))
    half = half.filter(pl.col("nfl_id").is_in(main["nfl_id"].unique().to_list()))
    cellP95 = Cell(f"T-Ceiling-p95/{pos}", main, half, groups)
    # sensitivity: play-level peak speed (mean, not p95)
    pl_main = zWithin(p, "vmax", ["season"]).drop_nulls("y")
    pl_half = pl_main.with_columns(pl.lit(1.0).alias("w"))
    cellPlay = Cell(f"T-Ceiling-playlevel-vmax/{pos}", pl_main, pl_half, groups)
    info = {"eligible_players_ge100_plays": int(cnt.height), "player_seasons_ge20_plays": int(main.height),
            "plays": int(p.height)}
    return cellP95, cellPlay, info


def main() -> None:
    rng = np.random.default_rng(SEED)
    d = buildPlayTable()
    results: dict[str, Any] = {}
    plan: list[tuple[str, Cell, dict, list[str]]] = []
    for pos in ("WR", "TE"):
        c, info = tVertCell(d, pos)
        plan.append((f"T-Vert/{pos}", c, info, ["core", "full", "depth", "season", "team"]))
    for pos in ("WR", "TE", "DB"):
        c1, c2, info = ceilingCells(d, pos)
        plan.append((f"T-Ceiling/{pos}", c1, info, ["core", "nodur", "full", "season", "team"]))
        plan.append((f"T-Ceiling-playlevel-vmax-sensitivity/{pos}", c2, {}, ["core", "nodur", "full"]))
    for name, cell, info, sets in plan:
        results[name] = {"eligibility": info, "sets": {}}
        for sname in sets:
            res = cell.analyse(sname if sname != "core" else "core", rng, NBOOT)
            results[name]["sets"]["primary" if sname == "core" else sname] = res
            a, b = res["a_player_level"], res["b_random_intercept"]
            print(f"{name:44s} {sname:7s} n={res['n_players']:4d} k={res['n_covariate_columns']:3d} "
                  f"relSB={res['reliability_outcome_split_half_SB']:.2f} "
                  f"shareA={a['share']:.2f} {a['share_ci95']} shareB={b['share']:.2f} {b['share_ci95']}", flush=True)
    payload = {
        "question": "How much of the between-player variance in the two Speed Carry outcomes is explained by "
                    "deployment rather than the player?",
        "hard_rule": "game-only; no Combine measurement column loaded; combine_results read for nfl_id and "
                     "combine_position only; no player-level rows or speed levels written",
        "method": __doc__,
        "decision_rule": {
            ">0.5": "Speed Carry needs role adjustment and re-simulation",
            "0.3-0.5": "adjust for deployment in the primary, report unadjusted as sensitivity",
            "<0.3": "pre-register as designed, deployment as a sensitivity",
        },
        "definitions": {"vertical_routes": VERTICAL, "breaking_routes": BREAKING, "bootstrap_reps": NBOOT,
                        "seed": SEED, "min_vertical_routes": MIN_VERT, "min_plays_ceiling": MIN_PLAYS,
                        "min_season_plays_ceiling": MIN_SEASON_PLAYS},
        "covariates": {
            "primary_compact_set": {
                "T-Vert": VERT_COMPACT, "T-Ceiling": CEIL_COMPACT,
                "why": "about 50 players per cell cannot support a 30-column design; compact set fixed after a first "
                       "full-set pass showed the full design saturated the player-level regression (disclosed). The "
                       "full set is reported as the 'full' covariate set.",
                "flags": "f_go/f_pc route GO or POST/CORNER (WHEEL baseline); f_vert/f_route vertical or any route; "
                         "f_slot/f_wide slot or wide alignment; f_man man coverage; binary flags are shares at player level",
            },
            "T-Vert_play_level": {"categorical": VERT_CATS, "numeric": VERT_NUMS,
                                  "depth_sensitivity": ["dx_end (route depth reached; a mediator)"]},
            "T-Ceiling_play_level": {"categorical": CEIL_CATS, "numeric": CEIL_NUMS},
            "sensitivities": ["season dummies/shares", "team dummies/shares (scheme)"],
            "notes": "pass_length = play-level air yards (null filled with median, plus null flag); win_s = snap to "
                     "pass_arrived (or +6 s); depth_los / lat_ball from the interior-line snap mean (ball untracked); "
                     "dur_post = tracked seconds after the snap",
        },
        "cells": results,
    }
    path = writeResults("reframe-deployment-check", r6(payload))
    print("wrote", path.name)


if __name__ == "__main__":
    main()
