"""Combine stock: does the draft market over- or under-weight Combine performance, by position group?

No Combine tracking is used. Inputs: Grinding the Mocks EDP snapshots (external/gtm), players.csv,
combine_results.csv (position only), player_career_successes.csv.

Run: uv run python notebooks/combine_stock.py

Definitions (fixed before any outcome was looked at):
- Group = combine_position in DB, DL, OL, WR, TE.
- Pre EDP = "2 Weeks Pre-Combine" else "1 Week Pre-Combine". Post EDP = "2 Weeks Post-Combine"
  else "1 Week Post-Combine". Stock change = ln(pre) - ln(post); positive = rose.
- Drift = ln(EDP 2wk pre) - ln(EDP 1wk pre) over players with both (pooled). Riser > +1.5 SD,
  faller < -1.5 SD, steady otherwise. No pre but a post snapshot = "entered after the Combine".
- Drafted players only. Primary = career_games_started / (2026 - draft_year). Secondary = snaps per
  season (offensive for WR/TE/OL, defensive for DL/DB).
- Expectation = OLS within group of performance ~ ln(pick) + draft_year dummies; residual = outcome
  minus expectation. Partial r = corr of the stock change (with the same controls partialled out)
  and the primary residual. Bootstrap: 2,000 player resamples per group, expectation refit per draw.
- Negative r: risers underperform their new slot (market OVER-weights the Combine). Positive:
  UNDER-weights. Interval covering 0: no evidence either way.
"""

import warnings
from typing import Any

import numpy as np
import openpyxl
import polars as pl

from bowl.paths import rawDataDir
from bowl.results import writeResults

SEED = 20261111
N_BOOT = 2000
GROUPS = ["DB", "DL", "OL", "WR", "TE"]
OFFENSE = {"WR", "TE", "OL"}
PRE = ["2 Weeks Pre-Combine", "1 Week Pre-Combine"]
POST = ["2 Weeks Post-Combine", "1 Week Post-Combine"]
K = 1.5
CLASSES = ["riser", "steady", "faller"]


def cleanValue(o: Any) -> Any:
    """Recursively convert numpy types, round floats to 6 dp, non-finite to None."""
    if isinstance(o, dict):
        return {str(k): cleanValue(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [cleanValue(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else round(float(o), 6)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def loadSnapshots() -> pl.DataFrame:
    """Read the GTM workbook (read-only, dimensions reset for the broken drawing ref)."""
    path = rawDataDir() / "external" / "gtm" / "gtm_edp_combine_snapshots.xlsx"
    wb = openpyxl.load_workbook(path, read_only=True)
    ws = wb[wb.sheetnames[0]]
    ws.reset_dimensions()
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    head = rows[0]
    df = pl.DataFrame([dict(zip(head, r, strict=True)) for r in rows[1:]], infer_schema_length=None)
    df = df.select("name", "nfl_id", "edp", "snapshot_note").drop_nulls("nfl_id")
    df = df.with_columns(
        pl.col("nfl_id").cast(pl.Float64).cast(pl.Int64), pl.col("edp").cast(pl.Float64)
    )
    return df.sort(["nfl_id", "snapshot_note"], maintain_order=True)


def pickEdp(snap: pl.DataFrame, notes: list[str], col: str) -> pl.DataFrame:
    """One EDP per player: first available snapshot in the order given by notes."""
    out = []
    for rank, note in enumerate(notes):
        s = snap.filter(pl.col("snapshot_note") == note).group_by("nfl_id", maintain_order=True)
        out.append(s.agg(pl.col("edp").first()).with_columns(pl.lit(rank).alias("rk")))
    allr = pl.concat(out).sort(["nfl_id", "rk"], maintain_order=True)
    return allr.group_by("nfl_id", maintain_order=True).agg(pl.col("edp").first().alias(col))


def loadPlayers(snap: pl.DataFrame) -> tuple[pl.DataFrame, dict[str, Any]]:
    d = rawDataDir()
    res = pl.read_csv(d / "combine_results.csv", null_values=["NA"]).select(
        "nfl_id", "combine_position"
    )
    ply = pl.read_csv(d / "players.csv", null_values=["NA"]).select(
        "nfl_id", "draft_year", "draft_overall_pick"
    )
    car = pl.read_csv(d / "player_career_successes.csv", null_values=["NA"]).select(
        "nfl_id", "career_offensive_snaps", "career_defensive_snaps", "career_games_started"
    )
    pre = pickEdp(snap, PRE, "pre_edp")
    post = pickEdp(snap, POST, "post_edp")
    names = snap.group_by("nfl_id", maintain_order=True).agg(pl.col("name").first())
    both = (
        snap.filter(pl.col("snapshot_note") == PRE[0])
        .select("nfl_id", pl.col("edp").alias("e2"))
        .join(
            snap.filter(pl.col("snapshot_note") == PRE[1]).select(
                "nfl_id", pl.col("edp").alias("e1")
            ),
            on="nfl_id",
        )
        .sort("nfl_id")
    )
    drift = (both["e2"].log() - both["e1"].log()).to_numpy()
    df = (
        res.join(ply, on="nfl_id", how="left")
        .join(car, on="nfl_id", how="left")
        .join(pre, on="nfl_id", how="left")
        .join(post, on="nfl_id", how="left")
        .join(names, on="nfl_id", how="left")
        .sort("nfl_id")
    )
    drift_info = {
        "drift_sd": float(np.std(drift, ddof=1)),
        "drift_mean": float(np.mean(drift)),
        "n_drift_players": len(drift),
        "n_snapshot_players_matched": int(df.filter(pl.col("name").is_not_null()).height),
    }
    return df, drift_info


def design(lp: np.ndarray, yr: np.ndarray, levels: list[int]) -> np.ndarray:
    cols = [np.ones(len(lp)), lp] + [(yr == y).astype(float) for y in levels[1:]]
    return np.column_stack(cols)


def resid(y: np.ndarray, x: np.ndarray) -> np.ndarray:
    return y - x @ np.linalg.lstsq(x, y, rcond=None)[0]


def groupStats(g: dict[str, np.ndarray], idx: np.ndarray) -> dict[str, Any]:
    """All statistics for the group players at idx (rows may repeat in a bootstrap draw)."""
    lp, yr = g["lp"][idx], g["yr"][idx]
    levels = sorted({int(v) for v in np.unique(yr)})
    x = design(lp, yr, levels)
    out: dict[str, Any] = {}
    sc, cls = g["sc"][idx], g["cls"][idx]
    has = ~np.isnan(sc)
    for name in ("prim", "sec"):
        y = g[name][idx]
        ok = ~np.isnan(y)
        r = np.full(len(y), np.nan)
        r[ok] = resid(y[ok], x[ok])
        m = ok & has
        if m.sum() > len(levels) + 3:
            rs = resid(sc[m], x[m])
            ry = r[m]
            out[f"{name}_r"] = (
                float(np.corrcoef(rs, ry)[0, 1]) if rs.std() > 0 and ry.std() > 0 else np.nan
            )
        else:
            out[f"{name}_r"] = np.nan
        for c in CLASSES:
            mc = ok & (cls == c)
            out[f"{name}_{c}"] = float(r[mc].mean()) if mc.any() else np.nan
            out[f"{name}_{c}_n"] = int(mc.sum())
        ml = ok & (cls == "late")
        out[f"{name}_late"] = float(r[ml].mean()) if ml.any() else np.nan
        out[f"{name}_late_n"] = int(ml.sum())
        out[f"{name}_resid"] = r
    return out


def ci(draws: list[float]) -> list[float | None]:
    a = np.array(draws, dtype=float)
    a = a[np.isfinite(a)]
    if len(a) < 100:
        return [None, None]
    return [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))]


def main() -> None:
    warnings.filterwarnings("ignore")
    snap = loadSnapshots()
    df, dinfo = loadPlayers(snap)
    sd = dinfo["drift_sd"]
    thr = K * sd
    df = df.filter(
        pl.col("combine_position").is_in(GROUPS) & pl.col("draft_overall_pick").is_not_null()
    ).with_columns(
        (pl.col("pre_edp").log() - pl.col("post_edp").log()).alias("sc"),
        (2026 - pl.col("draft_year")).alias("seasons"),
    )
    n_all_group = int(
        pl.read_csv(rawDataDir() / "combine_results.csv", null_values=["NA"])
        .filter(pl.col("combine_position").is_in(GROUPS))
        .height
    )
    df = df.with_columns(
        (pl.col("career_games_started") / pl.col("seasons")).alias("prim"),
        pl.when(pl.col("combine_position").is_in(sorted(OFFENSE)))
        .then(pl.col("career_offensive_snaps"))
        .otherwise(pl.col("career_defensive_snaps"))
        .truediv(pl.col("seasons"))
        .alias("sec"),
        pl.when(pl.col("sc").is_not_null() & (pl.col("sc") > thr))
        .then(pl.lit("riser"))
        .when(pl.col("sc").is_not_null() & (pl.col("sc") < -thr))
        .then(pl.lit("faller"))
        .when(pl.col("sc").is_not_null())
        .then(pl.lit("steady"))
        .when(pl.col("pre_edp").is_null() & pl.col("post_edp").is_not_null())
        .then(pl.lit("late"))
        .otherwise(pl.lit("none"))
        .alias("cls"),
        (pl.col("draft_overall_pick").log() - pl.col("post_edp").log()).abs().alias("err_post"),
        (pl.col("draft_overall_pick").log() - pl.col("pre_edp").log()).abs().alias("err_pre"),
    )
    rng = np.random.default_rng(SEED)
    groups: dict[str, Any] = {}
    for gname in GROUPS:
        gd = df.filter(pl.col("combine_position") == gname).sort("nfl_id")
        g = {
            "lp": np.log(gd["draft_overall_pick"].to_numpy().astype(float)),
            "yr": gd["draft_year"].to_numpy(),
            "sc": gd["sc"].fill_null(float("nan")).to_numpy().astype(float),
            "cls": gd["cls"].to_numpy(),
            "prim": gd["prim"].fill_null(float("nan")).to_numpy().astype(float),
            "sec": gd["sec"].fill_null(float("nan")).to_numpy().astype(float),
        }
        n = gd.height
        point = groupStats(g, np.arange(n))
        boots = [groupStats(g, rng.integers(0, n, n)) for _ in range(N_BOOT)]
        entry: dict[str, Any] = {
            "n_drafted": n,
            "n_with_snapshot_in_file": int(gd.filter(pl.col("name").is_not_null()).height),
            "n_stock_change": int((g["cls"] != "late").sum() - (g["cls"] == "none").sum()),
            "n_late_entrants": int((g["cls"] == "late").sum()),
            "n_no_pre_no_post": int((g["cls"] == "none").sum()),
            "class_counts": {c: int((g["cls"] == c).sum()) for c in [*CLASSES, "late", "none"]},
        }
        for name in ("prim", "sec"):
            blk: dict[str, Any] = {
                "partial_r": point[f"{name}_r"],
                "partial_r_ci95": ci([b[f"{name}_r"] for b in boots]),
            }
            for c in [*CLASSES, "late"]:
                blk[f"mean_resid_{c}"] = point[f"{name}_{c}"]
                blk[f"mean_resid_{c}_ci95"] = ci([b[f"{name}_{c}"] for b in boots])
                blk[f"n_{c}"] = point[f"{name}_{c}_n"]
            entry["primary" if name == "prim" else "secondary"] = blk
        w = gd.filter(pl.col("err_post").is_not_null() & pl.col("err_pre").is_not_null())
        entry["pick_vs_market"] = {
            "n": w.height,
            "median_abs_ln_pick_minus_post_edp": float(w["err_post"].median())
            if w.height
            else None,
            "median_abs_ln_pick_minus_pre_edp": float(w["err_pre"].median()) if w.height else None,
        }
        rp = point["prim_resid"]
        gd = gd.with_columns(pl.Series("prim_resid", rp))
        mv = gd.filter(pl.col("sc").is_not_null())
        movers = {}
        for label, desc in (("biggest_risers", True), ("biggest_fallers", False)):
            top = mv.sort("sc", descending=desc, maintain_order=True).head(5)
            movers[label] = [
                {
                    "name": r["name"],
                    "pre_edp": r["pre_edp"],
                    "post_edp": r["post_edp"],
                    "pick": r["draft_overall_pick"],
                    "stock_change": r["sc"],
                    "primary_residual": r["prim_resid"],
                }
                for r in top.iter_rows(named=True)
            ]
        entry["movers"] = movers
        groups[gname] = entry
    out = {
        "question": "Does the draft market over- or under-weight Combine performance, by group?",
        "uses_combine_tracking": False,
        "seed": SEED,
        "n_boot": N_BOOT,
        "threshold_ln": thr,
        "threshold_multiplier": K,
        **dinfo,
        "interpretation_rule": (
            "negative partial r = risers underperform their new slot = market OVER-weights the "
            "Combine; positive = UNDER-weights; interval covering 0 = no evidence either way"
        ),
        "groups": groups,
        "caveats": [
            "career data may include playoffs",
            "starts follow draft capital (handled by the ln(pick) + draft_year expectation)",
            "97 competition players are missing from the GTM file (413 of 510 matched)",
            "2025 class has one season; per-season rates are noisy for recent classes",
            f"{n_all_group} competition players have a group position among DB/DL/OL/WR/TE",
            "file text treated as data; names appear in movers only",
        ],
    }
    path = writeResults("combine-stock", cleanValue(out))
    print(
        f"wrote {path.name}; drift SD {sd:.4f}, threshold {thr:.4f}, n drift {dinfo['n_drift_players']}"
    )
    for gname in GROUPS:
        e = groups[gname]
        p = e["primary"]
        print(
            f"{gname} n={e['n_stock_change']} r={p['partial_r']:.3f} {[round(v, 3) for v in p['partial_r_ci95']]} "
            f"R/S/F={p['n_riser']}/{p['n_steady']}/{p['n_faller']} late={e['n_late_entrants']}"
        )


if __name__ == "__main__":
    main()
