"""OL success metrics from game data only: which candidates repeat week to week.

Outcome-blind and Combine-blind. combine_results.csv is read only for nfl_id and combine_position;
players.csv only for a drafted flag (draft_overall_pick is turned into is-not-null at load). No
Combine test, Combine tracking, NGS score or pick value is read or joined.

Population: combine_position OL, REG season, play not nullified by penalty. Pass-block snap =
non-null pressure_allowed; plays where any player has unblocked_pressure TRUE are excluded
(rusher-side flag). Context model: play-level OLS fit on every pass-block snap of every player in
the files (they hold Combine players only), no player or Combine feature. A player's adjusted value
is the mean residual. Reliability = odd/even-week split-half Pearson, Spearman-Brown corrected,
with a 2,000-draw player bootstrap interval. All thresholds are constants below, fixed before any
metric value was computed. Output: results/ol-metrics.json.
"""

import math
from typing import Any

import numpy as np
import polars as pl

from bowl.paths import rawDataDir
from bowl.results import writeResults

SEED = 20261111
N_BOOT = 2000
MIN_CELL = 15  # fewest players for which a cell is tested
REPEATS, STRONG = 0.3, 0.6
RAW = rawDataDir()
POPULATIONS = ("drafted", "all")

# Thresholds (min opportunities overall, min per odd/even half), fixed before computing.
THR_ALL = (100, 50)  # whole-season pass-block snaps
THR_SPLIT = (60, 20)  # each side of an early/late, long/quick, down, rusher split
THR_CLOSE = (40, 15)  # late-and-close side (fewer snaps by construction)
THR_GAMES = (4, 2)  # games played (availability metrics)
THR_POS = (100, 50)  # T/G/C-labelled snaps of any kind (run and pass)
POS_FULL_MIN, POS_HALF_MIN = 50, 25  # snaps for a position to count as "used"
LATE_CLOSE_MARGIN = 8
LONG_DROPBACK_S = 2.5
OBVIOUS_YTG = 6
OL_POS = ("T", "G", "C")

BASE_COLS = [
    "game_id",
    "play_id",
    "nfl_id",
    "team_abbr",
    "lined_up_position",
    "quarter",
    "down",
    "yards_to_go",
    "pre_snap_home_score",
    "pre_snap_visitor_score",
    "pass_result",
    "dropback_duration",
    "pass_rushers_encountered",
    "pressure_allowed",
    "peak_pressure_probability_allowed",
    "sack_allowed",
    "time_to_pressure_allowed",
    "unblocked_pressure",
]


def r6(x: Any) -> Any:
    """Round floats (recursively) to 6 decimals; non-finite becomes None."""
    if isinstance(x, (float, np.floating)):
        return round(float(x), 6) if math.isfinite(float(x)) else None
    if isinstance(x, dict):
        return {k: r6(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [r6(v) for v in x]
    return x


def scan(name: str) -> pl.LazyFrame:
    """Lazy-scan a raw CSV, reading the string NA as null."""
    return pl.scan_csv(RAW / name, null_values=["NA"], infer_schema_length=20000)


def sb(x: Any) -> Any:
    """Spearman-Brown step-up for a split-half correlation."""
    return 2 * x / (1 + x)


def dummies(df: pl.DataFrame, col: str) -> np.ndarray:
    """Treatment-coded dummies (first level dropped), nulls as their own level."""
    d = df.select(pl.col(col).cast(pl.Utf8).fill_null("unknown")).to_dummies()
    return d.select(d.columns[1:]).to_numpy().astype(float)


def olsResidual(y: np.ndarray, X: np.ndarray) -> tuple[np.ndarray, float]:
    """OLS with intercept via lstsq. Returns residuals and R^2."""
    A = np.column_stack([np.ones(len(y)), X])
    beta, *_ = np.linalg.lstsq(A, y, rcond=None)
    res = y - A @ beta
    return res, float(1 - res.var() / y.var())


# ---------------------------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------------------------
def loadOlPopulation() -> pl.DataFrame:
    """nfl_id and drafted flag for combine_position OL. The only Combine/player columns used."""
    cr = pl.read_csv(
        RAW / "combine_results.csv", null_values=["NA"], columns=["nfl_id", "combine_position"]
    ).filter(pl.col("combine_position") == "OL")
    pk = pl.read_csv(
        RAW / "players.csv", null_values=["NA"], columns=["nfl_id", "draft_overall_pick"]
    ).select("nfl_id", pl.col("draft_overall_pick").is_not_null().alias("drafted"))
    pop = (
        cr.select("nfl_id")
        .join(pk, on="nfl_id", how="left")
        .with_columns(pl.col("drafted").fill_null(False))
        .sort("nfl_id")
    )
    assert pop["nfl_id"].n_unique() == pop.height
    return pop


def loadRows() -> pl.DataFrame:
    """REG, non-nullified player-play rows for all players, with score diff, week, opponent."""
    games = (
        scan("games.csv")
        .filter(pl.col("season_type") == "REG")
        .select("game_id", "season", "week", "home_team_abbr", "visitor_team_abbr")
    )
    pp = (
        scan("player_play.csv")
        .filter(pl.col("play_nullified_by_penalty") != "Y")
        .select(BASE_COLS)
        .join(games, on="game_id")
        .collect()
        .sort("game_id", "play_id", "nfl_id")
    )
    home = pl.col("team_abbr") == pl.col("home_team_abbr")
    return pp.with_columns(
        pl.when(home)
        .then(pl.col("pre_snap_home_score") - pl.col("pre_snap_visitor_score"))
        .otherwise(pl.col("pre_snap_visitor_score") - pl.col("pre_snap_home_score"))
        .alias("score_diff"),
        (
            pl.when(home).then(pl.col("visitor_team_abbr")).otherwise(pl.col("home_team_abbr"))
            + "_"
            + pl.col("season").cast(pl.Utf8)
        ).alias("opp_ts"),
        (pl.col("week") % 2 == 1).alias("odd"),
    )


def passBlockSnaps(pp: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, Any]]:
    """Pass-block snaps for all players with context residuals. Returns table and fit info."""
    ub = pp.filter(pl.col("unblocked_pressure") == True).select("game_id", "play_id").unique()
    blk = (
        pp.filter(
            pl.col("pressure_allowed").is_not_null()
            & pl.col("dropback_duration").is_not_null()
            & pl.col("pass_rushers_encountered").is_not_null()
        )
        .join(ub, on=["game_id", "play_id"], how="anti")
        .with_columns(
            pl.col("pressure_allowed").cast(pl.Float64).alias("pa"),
            pl.col("sack_allowed").cast(pl.Float64).fill_null(0.0).alias("sk"),
            pl.when(pl.col("pressure_allowed") & pl.col("time_to_pressure_allowed").is_not_null())
            .then(pl.col("time_to_pressure_allowed"))
            .otherwise(pl.col("dropback_duration"))
            .alias("expo"),
        )
        .sort("game_id", "play_id", "nfl_id")
    )

    def design(df: pl.DataFrame) -> np.ndarray:
        num = df.select(
            "dropback_duration", "pass_rushers_encountered", "yards_to_go", "score_diff"
        )
        num = num.with_columns(pl.all().fill_null(0).cast(pl.Float64)).to_numpy()
        cats = ["down", "quarter", "lined_up_position", "opp_ts"]
        return np.column_stack([num] + [dummies(df, c) for c in cats])

    X = design(blk)
    res_pa, r2_pa = olsResidual(blk["pa"].to_numpy(), X)
    has = blk["peak_pressure_probability_allowed"].is_not_null().to_numpy()
    res_pk = np.full(blk.height, np.nan)
    pk = blk["peak_pressure_probability_allowed"].to_numpy()[has]
    res_pk[has], r2_pk = olsResidual(pk, X[has])
    blk = blk.with_columns(
        pl.Series("res_pa", res_pa),
        pl.Series("res_pk", res_pk).fill_nan(None),
        pl.col("peak_pressure_probability_allowed").alias("pk"),
    )
    info = {
        "unblocked_pressure_plays_excluded": ub.height,
        "pass_block_snaps_all_players": blk.height,
        "pressure_fit": {"r2": r2_pa, "n_fit_rows": blk.height, "type": "linear probability OLS"},
        "peak_fit": {"r2": r2_pk, "n_fit_rows": int(has.sum()), "type": "OLS"},
        "context": (
            "dropback_duration, pass_rushers_encountered, yards_to_go, score_diff (numeric); "
            "down, quarter, lined_up_position, opponent team-season (categorical)"
        ),
        "pressured_snaps_with_time_to_pressure_allowed_gt_dropback_duration": int(
            blk.filter(pl.col("time_to_pressure_allowed") > pl.col("dropback_duration")).height
        ),
    }
    return blk, info


# ---------------------------------------------------------------------------------------------
# Per-player half tables
# ---------------------------------------------------------------------------------------------
def playerTable(
    rows: pl.DataFrame, num: pl.Expr, den: pl.Expr | None = None, log: bool = False
) -> pl.DataFrame:
    """Per player: n, n_odd, n_even, v, v_odd, v_even. mean(num), or sum(num)/sum(den) [log]."""

    def val(sel: pl.Expr | None) -> pl.Expr:
        n = num if sel is None else num.filter(sel)
        if den is None:
            return n.mean()
        d = den if sel is None else den.filter(sel)
        ratio = n.sum() / d.sum()
        ok = (d.sum() > 0) & (n.sum() > 0 if log else pl.lit(True))
        return pl.when(ok).then(ratio.log() if log else ratio).otherwise(None)

    odd = pl.col("odd")
    return (
        rows.group_by("nfl_id", maintain_order=True)
        .agg(
            pl.len().alias("n"),
            odd.sum().alias("n_odd"),
            (~odd).sum().alias("n_even"),
            val(None).alias("v"),
            val(odd).alias("v_odd"),
            val(~odd).alias("v_even"),
        )
        .sort("nfl_id")
    )


def positionTables(rows: pl.DataFrame) -> dict[str, pl.DataFrame]:
    """Half tables for T/G/C shares, normalised entropy and number of positions used."""
    d = rows.filter(pl.col("lined_up_position").is_in(OL_POS))
    cnt = (
        d.group_by("nfl_id", maintain_order=True)
        .agg(
            pl.len().alias("n"),
            pl.col("odd").sum().alias("n_odd"),
            (~pl.col("odd")).sum().alias("n_even"),
            *[(pl.col("lined_up_position") == p).sum().alias(f"{p}_all") for p in OL_POS],
            *[
                ((pl.col("lined_up_position") == p) & pl.col("odd")).sum().alias(f"{p}_odd")
                for p in OL_POS
            ],
            *[
                ((pl.col("lined_up_position") == p) & ~pl.col("odd")).sum().alias(f"{p}_even")
                for p in OL_POS
            ],
        )
        .sort("nfl_id")
    )
    out: dict[str, pl.DataFrame] = {}
    base = cnt.select("nfl_id", "n", "n_odd", "n_even")
    C = {
        s: np.column_stack([cnt[f"{p}_{s}"].to_numpy() for p in OL_POS]).astype(float)
        for s in ("all", "odd", "even")
    }

    def shares(s: str) -> np.ndarray:
        tot = C[s].sum(1, keepdims=True)
        with np.errstate(all="ignore"):
            return np.where(tot > 0, C[s] / tot, np.nan)

    def entropy(s: str) -> np.ndarray:
        p = shares(s)
        with np.errstate(all="ignore"):
            h = -np.nansum(np.where(p > 0, p * np.log(p), 0.0), axis=1) / math.log(len(OL_POS))
        return np.where(np.isnan(p).any(1), np.nan, h)

    for i, p in enumerate(OL_POS):
        out[f"share_{p}"] = base.with_columns(
            pl.Series("v", shares("all")[:, i]),
            pl.Series("v_odd", shares("odd")[:, i]),
            pl.Series("v_even", shares("even")[:, i]),
        )
    out["entropy_norm"] = base.with_columns(
        pl.Series("v", entropy("all")),
        pl.Series("v_odd", entropy("odd")),
        pl.Series("v_even", entropy("even")),
    )
    out["n_positions_used"] = base.with_columns(
        pl.Series("v", (C["all"] >= POS_FULL_MIN).sum(1).astype(float)),
        pl.Series("v_odd", (C["odd"] >= POS_HALF_MIN).sum(1).astype(float)),
        pl.Series("v_even", (C["even"] >= POS_HALF_MIN).sum(1).astype(float)),
    )
    out["_counts"] = cnt
    return out


# ---------------------------------------------------------------------------------------------
# Reliability
# ---------------------------------------------------------------------------------------------
def reliability(a: np.ndarray, b: np.ndarray) -> dict[str, Any]:
    """Pearson r between halves, Spearman-Brown, and a player-bootstrap 95% interval."""
    n = len(a)
    r = float(np.corrcoef(a, b)[0, 1]) if a.std() > 0 and b.std() > 0 else float("nan")
    idx = np.random.default_rng(SEED).integers(0, n, (N_BOOT, n))
    A, B = a[idx], b[idx]
    A, B = A - A.mean(1, keepdims=True), B - B.mean(1, keepdims=True)
    with np.errstate(all="ignore"):
        boots = (A * B).sum(1) / np.sqrt((A * A).sum(1) * (B * B).sum(1))
    lo, hi = np.nanpercentile(sb(boots), [2.5, 97.5])
    return {
        "raw_r": r,
        "sb": float(sb(r)),
        "sb_ci95": [float(lo), float(hi)],
        "n_boot_nan": int(np.isnan(boots).sum()),
    }


def spearman(a: np.ndarray, b: np.ndarray) -> float:
    """Spearman correlation via average ranks."""
    ra = pl.Series(a).rank("average").to_numpy()
    rb = pl.Series(b).rank("average").to_numpy()
    return float(np.corrcoef(ra, rb)[0, 1])


def passes(t: pl.DataFrame, thr: tuple[int, int]) -> pl.DataFrame:
    """Players meeting the opportunity thresholds with all three values defined."""
    return t.filter(
        (pl.col("n") >= thr[0])
        & (pl.col("n_odd") >= thr[1])
        & (pl.col("n_even") >= thr[1])
        & pl.col("v").is_not_null()
        & pl.col("v_odd").is_not_null()
        & pl.col("v_even").is_not_null()
    )


def diffTable(
    a: pl.DataFrame, b: pl.DataFrame, thr_a: tuple[int, int], thr_b: tuple[int, int]
) -> pl.DataFrame:
    """b minus a for players meeting both sides' thresholds; n is the smaller side's count."""
    j = passes(a, thr_a).join(passes(b, thr_b), on="nfl_id", suffix="_b")
    return j.select(
        "nfl_id",
        pl.min_horizontal("n", "n_b").alias("n"),
        pl.min_horizontal("n_odd", "n_odd_b").alias("n_odd"),
        pl.min_horizontal("n_even", "n_even_b").alias("n_even"),
        (pl.col("v_b") - pl.col("v")).alias("v"),
        (pl.col("v_odd_b") - pl.col("v_odd")).alias("v_odd"),
        (pl.col("v_even_b") - pl.col("v_even")).alias("v_even"),
    )


def cell(
    name: str,
    family: str,
    pop: str,
    t: pl.DataFrame,
    ids: list[int],
    thr: tuple[int, int],
    base: pl.DataFrame,
) -> dict[str, Any]:
    """Reliability, counts and correlation with plain pressure rate for one metric x population."""
    t = t.filter(pl.col("nfl_id").is_in(ids))
    before = t.height
    t = passes(t, thr)
    out: dict[str, Any] = {
        "metric": name,
        "family": family,
        "population": pop,
        "n_players": t.height,
        "n_players_with_any_rows": before,
        "median_opportunities": float(t["n"].median()) if t.height else None,
        "tested": bool(t.height >= MIN_CELL),
    }
    if t.height < MIN_CELL:
        out.update(repeats=False, strong=False)
        return out
    rel = reliability(t["v_odd"].to_numpy(), t["v_even"].to_numpy())
    out.update(rel, repeats=bool(rel["sb"] >= REPEATS), strong=bool(rel["sb"] >= STRONG))
    j = t.select("nfl_id", "v").join(base.select("nfl_id", pl.col("v").alias("pr")), on="nfl_id")
    j = j.filter(pl.col("v").is_not_null() & pl.col("pr").is_not_null())
    out["n_corr"] = j.height
    if j.height >= MIN_CELL and j["v"].std() > 0:
        x, y = j["v"].to_numpy(), j["pr"].to_numpy()
        out["corr_pressure_rate_pearson"] = float(np.corrcoef(x, y)[0, 1])
        out["corr_pressure_rate_spearman"] = spearman(x, y)
    return out


# ---------------------------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------------------------
def main() -> None:
    """Build every candidate OL metric, run every cell, write results/ol-metrics.json."""
    pop = loadOlPopulation()
    ol_ids = pop["nfl_id"].to_list()
    pp = loadRows()
    blk_all, fit = passBlockSnaps(pp)
    blk = blk_all.filter(pl.col("nfl_id").is_in(ol_ids))
    pp_ol = pp.filter(pl.col("nfl_id").is_in(ol_ids))
    c = pl.col

    tabs: dict[
        str, tuple[str, pl.DataFrame, tuple[int, int], str]
    ] = {}  # name -> family, tab, thr, note

    def add(name: str, family: str, t: pl.DataFrame, thr: tuple[int, int], note: str) -> None:
        tabs[name] = (family, t, thr, note)

    # A. Pressure family
    add(
        "pressure_rate",
        "A",
        playerTable(blk, c("pa")),
        THR_ALL,
        "mean pressure_allowed per pass-block snap",
    )
    add(
        "adj_pressure_rate",
        "A",
        playerTable(blk, c("res_pa")),
        THR_ALL,
        "mean residual of context OLS on pressure_allowed",
    )
    pkb = blk.filter(c("pk").is_not_null())
    add(
        "peak_prob",
        "A",
        playerTable(pkb, c("pk")),
        THR_ALL,
        "mean peak_pressure_probability_allowed",
    )
    add(
        "adj_peak_prob",
        "A",
        playerTable(pkb, c("res_pk")),
        THR_ALL,
        "mean residual of context OLS on peak probability",
    )
    add(
        "sack_rate",
        "A",
        playerTable(blk, c("sk")),
        THR_ALL,
        "mean sack_allowed per pass-block snap",
    )
    add(
        "log_clean_pocket_s_per_pressure",
        "A",
        playerTable(blk, c("dropback_duration"), c("pa"), log=True),
        THR_ALL,
        "log(sum dropback_duration / pressures); undefined when a half has 0 pressures (player dropped)",
    )
    add(
        "pressure_hazard_per_s",
        "A",
        playerTable(blk, c("pa"), c("expo")),
        THR_ALL,
        "pressures / sum(time_to_pressure_allowed if pressured else dropback_duration)",
    )

    # B and C. Splits: each side gets raw pressure rate and adjusted peak; plus the difference.
    early, late = c("quarter") <= 2, c("quarter") >= 4
    close = late & (c("score_diff").abs() <= LATE_CLOSE_MARGIN)
    splits: dict[str, dict[str, Any]] = {
        "early": {"fam": "B", "sel": early, "thr": THR_SPLIT},
        "late": {"fam": "B", "sel": late, "thr": THR_SPLIT},
        "late_close": {"fam": "B", "sel": close, "thr": THR_CLOSE},
        "long_dropback": {
            "fam": "C",
            "sel": c("dropback_duration") >= LONG_DROPBACK_S,
            "thr": THR_SPLIT,
        },
        "quick_dropback": {
            "fam": "C",
            "sel": c("dropback_duration") < LONG_DROPBACK_S,
            "thr": THR_SPLIT,
        },
        "obvious_pass_down": {
            "fam": "C",
            "sel": c("down").is_in([3, 4]) & (c("yards_to_go") >= OBVIOUS_YTG),
            "thr": THR_SPLIT,
        },
        "other_down": {
            "fam": "C",
            "sel": c("down").is_not_null()
            & ~(c("down").is_in([3, 4]) & (c("yards_to_go") >= OBVIOUS_YTG)),
            "thr": THR_SPLIT,
        },
        "rushers_2plus": {"fam": "C", "sel": c("pass_rushers_encountered") >= 2, "thr": THR_SPLIT},
        "rushers_1": {"fam": "C", "sel": c("pass_rushers_encountered") == 1, "thr": THR_SPLIT},
    }
    side: dict[str, dict[str, pl.DataFrame]] = {}
    for s, spec in splits.items():
        rows = blk.filter(spec["sel"])
        side[s] = {
            "pr": playerTable(rows, c("pa")),
            "pk": playerTable(rows.filter(c("pk").is_not_null()), c("res_pk")),
        }
        add(
            f"pressure_rate__{s}",
            spec["fam"],
            side[s]["pr"],
            spec["thr"],
            f"raw pressure rate, {s}",
        )
        add(
            f"adj_peak_prob__{s}",
            spec["fam"],
            side[s]["pk"],
            spec["thr"],
            f"context-adjusted peak probability, {s}",
        )
    diffs = {
        "fade_late_minus_early": ("early", "late", "B"),
        "fade_late_close_minus_early": ("early", "late_close", "B"),
        "long_minus_quick": ("quick_dropback", "long_dropback", "C"),
        "obvious_minus_other_down": ("other_down", "obvious_pass_down", "C"),
        "rushers_2plus_minus_1": ("rushers_1", "rushers_2plus", "C"),
    }
    for dn, (a, b, fam) in diffs.items():
        for key, label in (("pr", "pressure_rate"), ("pk", "adj_peak_prob")):
            t = diffTable(side[a][key], side[b][key], splits[a]["thr"], splits[b]["thr"])
            add(
                f"{label}__{dn}",
                fam,
                t,
                (0, 0),
                f"{b} minus {a}, players meeting both sides' thresholds",
            )

    # D. Availability and trust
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
    team_db = (
        blk_all.select("game_id", "play_id", "team_abbr")
        .unique()
        .group_by("game_id", "team_abbr")
        .agg(pl.len().alias("team_dbs"))
    )
    gm = gm.join(team_db, on=["game_id", "team_abbr"], how="left").with_columns(
        c("team_dbs").fill_null(0).cast(pl.Float64)
    )
    add(
        "pass_block_snaps_per_game",
        "D",
        playerTable(gm, c("snaps")),
        THR_GAMES,
        "mean pass-block snaps over games with any row",
    )
    shr = playerTable(gm.filter(c("team_dbs") > 0), c("snaps"), c("team_dbs"))
    add(
        "share_of_team_dropbacks_seen",
        "D",
        shr,
        THR_GAMES,
        "sum snaps / sum team dropbacks seen in his games (upward-biased; see limitations)",
    )

    # E. Versatility
    pos = positionTables(pp_ol)
    cnt = pos.pop("_counts")
    for nm, t in pos.items():
        add(nm, "E", t, THR_POS, "T/G/C-labelled snaps of all types")

    base = tabs["pressure_rate"][1]
    all_ids = ol_ids
    drafted_ids = pop.filter(c("drafted"))["nfl_id"].to_list()
    idsets = {"drafted": drafted_ids, "all": all_ids}
    cells = [
        cell(nm, fam, p, t, idsets[p], thr, base)
        for nm, (fam, t, thr, _) in tabs.items()
        for p in POPULATIONS
    ]
    for cl in cells:
        cl["note"] = tabs[cl["metric"]][3]

    # E. usage summary (players with >= THR_POS[0] T/G/C snaps)
    cu = cnt.filter(c("n") >= THR_POS[0])
    cu_all = np.column_stack([cu[f"{p}_all"].to_numpy() for p in OL_POS]).astype(float)
    top2 = np.sort(cu_all, axis=1)[:, ::-1][:, :2]
    tot = cu_all.sum(1)
    ids_cu = cu["nfl_id"].to_list()
    dr = np.isin(ids_cu, drafted_ids)
    usage = {}
    for p, m in (("all", np.ones(len(cu), bool)), ("drafted", dr)):
        usage[p] = {
            "n_players": int(m.sum()),
            "ge2_positions_with_50_snaps": int((((cu_all[m] >= 50).sum(1)) >= 2).sum()),
            "ge2_positions_with_100_snaps": int((((cu_all[m] >= 100).sum(1)) >= 2).sum()),
            "second_position_share_ge_20pct": int(((top2[m, 1] / tot[m]) >= 0.2).sum()),
            "second_position_share_ge_10pct": int(((top2[m, 1] / tot[m]) >= 0.1).sum()),
        }
    lp = (
        pp_ol.group_by("lined_up_position")
        .agg(
            pl.len().alias("rows"),
            c("pressure_allowed").is_not_null().sum().alias("pass_block_rows"),
        )
        .sort("rows", "lined_up_position", descending=[True, False])
    )
    lp_tab = {str(k): [int(a), int(b)] for k, a, b in lp.iter_rows()}

    # D. diagnostics for the team-dropback estimate
    shr_p = passes(shr, THR_GAMES).filter(c("nfl_id").is_in(ol_ids))
    d_diag = {
        "players_meeting_games_threshold": shr_p.height,
        "share_ge_0.99": int((shr_p["v"] >= 0.99).sum()),
        "median_share": float(shr_p["v"].median()),
        "median_games": float(
            passes(tabs["pass_block_snaps_per_game"][1], THR_GAMES)["n"].median()
        ),
    }

    # F. run-game fields for OL rows on run plays
    run = (
        pp_ol.join(
            scan("player_play.csv")
            .filter(c("play_nullified_by_penalty") != "Y")
            .select(
                "game_id",
                "play_id",
                "nfl_id",
                "rush_yards",
                "tackle",
                "assist",
                "tackle_for_loss",
                "play_description",
            )
            .collect(),
            on=["game_id", "play_id", "nfl_id"],
            how="left",
        )
        .filter(c("pass_result").is_null() | (c("pass_result") == ""))
        .filter(c("lined_up_position").is_in(OL_POS))
    )
    run_nonnull = {
        k: int(run[k].is_not_null().sum())
        for k in (
            "pressure_allowed",
            "dropback_duration",
            "pass_rushers_encountered",
            "peak_pressure_probability_allowed",
            "sack_allowed",
            "unblocked_pressure",
            "rush_yards",
            "tackle",
            "assist",
            "tackle_for_loss",
        )
    }
    run_info = {
        "ol_tgc_rows_on_run_plays": run.height,
        "non_null_counts": run_nonnull,
        "conclusion": (
            "No player-level run-block field exists. Non-null pass-block fields on run plays are "
            "play-action/other dropbacks, not run blocks; rush_yards is the ball carrier's. "
            "No run-block metric was built."
        ),
    }

    tested = [x for x in cells if x["tested"]]
    summary = {
        "cells": len(cells),
        "cells_tested": len(tested),
        "cells_repeats_sb_ge_0.3": sum(x["repeats"] for x in tested),
        "cells_strong_sb_ge_0.6": sum(x["strong"] for x in tested),
    }
    path = writeResults(
        "ol-metrics",
        r6(
            {
                "stage": "OL success metric candidates, game data only",
                "season_type": "REG",
                "seed": SEED,
                "n_boot": N_BOOT,
                "hard_rule": (
                    "combine_results read for nfl_id + combine_position only; players.csv for a drafted flag only; "
                    "no Combine test, Combine tracking, NGS or pick value read or joined"
                ),
                "population": {
                    "ol_players": len(all_ids),
                    "ol_drafted": len(drafted_ids),
                    "ol_players_with_pass_block_snaps": int(blk["nfl_id"].n_unique()),
                    "pass_block_snaps_ol": blk.height,
                    "definition": "combine_position OL; REG; play_nullified_by_penalty != Y; pass-block snap = non-null pressure_allowed (+ non-null dropback_duration, pass_rushers_encountered); plays with any unblocked_pressure TRUE excluded",
                },
                "thresholds_fixed_before_computing": {
                    "min_opportunities_min_per_odd_even_half": {
                        "season_pass_block_snaps": THR_ALL,
                        "split_side_snaps": THR_SPLIT,
                        "late_close_side_snaps": THR_CLOSE,
                        "games": THR_GAMES,
                        "tgc_labelled_snaps": THR_POS,
                    },
                    "difference_metrics": "player must meet both sides' thresholds; n = smaller side",
                    "positions_used": f">= {POS_FULL_MIN} snaps overall, >= {POS_HALF_MIN} in a half",
                    "late": "quarter >= 4 (Q4 + OT)",
                    "early": "quarter <= 2",
                    "late_close": f"quarter >= 4 and |score_diff| <= {LATE_CLOSE_MARGIN}",
                    "long_dropback_s": LONG_DROPBACK_S,
                    "obvious_pass_down": f"down in (3, 4) and yards_to_go >= {OBVIOUS_YTG}",
                    "rushers": "2plus: pass_rushers_encountered >= 2; 1: == 1 (0 excluded)",
                    "min_players_to_test_cell": MIN_CELL,
                    "repeats_flag": f"SB point >= {REPEATS}",
                    "strong_flag": f"SB point >= {STRONG}",
                },
                "context_model": fit,
                "metric_definitions": {k: v[3] for k, v in tabs.items()},
                "cells": cells,
                "summary": summary,
                "E_lined_up_position_rows_and_pass_block_rows_for_OL": lp_tab,
                "E_side": (
                    "lined_up_position has no left/right label. Side can only be approximated from "
                    "tracking y at snap, but tracking holds Combine players only and there is no ball "
                    "or centre reference on most plays, so side was not derived."
                ),
                "E_usage": usage,
                "D_team_dropback_estimate": {
                    **d_diag,
                    "limitation": (
                        "player_play holds Combine (rookie-class) rows only, so team dropbacks are the "
                        "plays on which at least one Combine player of that team has a pass-block record. "
                        "This undercounts true team dropbacks and biases the share upward, most for teams "
                        "with few Combine players."
                    ),
                },
                "F_run_game": run_info,
                "notes": [
                    "Context fit uses every pass-block snap of every player in the files (Combine players only); no player or Combine feature enters.",
                    "Context model includes quarter, dropback_duration and pass_rushers_encountered, so adjusted split metrics remove part of what the split isolates; raw pressure_rate split metrics are unadjusted.",
                    "Clean-pocket time reliability is on log(seconds per pressure); players with 0 pressures in the overall or either half are dropped, which selects against the best blockers.",
                    "Difference metrics use players meeting both sides' thresholds, so n is smaller than either side.",
                    "corr_pressure_rate_* is the full-season correlation with the plain raw pressure rate among the same players.",
                ],
            }
        ),
    )
    print(f"wrote {path.name}; {summary}")
    print(f"OL {len(all_ids)} ({len(drafted_ids)} drafted), pass-block snaps {blk.height}")
    for x in cells:
        if (
            x["population"] == "all"
            and x["tested"]
            and x["family"] in ("A", "D", "E")
            and "sb" in x
        ):
            print(
                f"  {x['metric']:34s} n={x['n_players']:3d} med={x['median_opportunities']:6.0f} "
                f"SB={x['sb']:5.2f} [{x['sb_ci95'][0]:5.2f},{x['sb_ci95'][1]:5.2f}]"
            )


if __name__ == "__main__":
    main()
