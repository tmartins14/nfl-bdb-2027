"""Q5 (scout, 2026-11-20): do film-queue-flagged reps cost separation vs the same player's unflagged reps? POWER SIM ONLY.

Estimand: within-player difference in separation (yd), flagged minus unflagged, over NON-EXCUSED vertical reps of the
79 Speed Carry players, route-type FE + player FE, CR1 cluster-robust SE by player, t(G-1) 95% interval.
Outcomes: separation_at_pass_forward (player_play) and separation at pass_arrived (distance to the nearest tracked
opponent at the pass_arrived frame, computed here from tracking).

OUTCOME-BLIND. Three walled-off parts:
  A  gameVarianceComponents(): separation VALUES on all 10,908 vertical reps, game-only, NO flag / excuse / Combine label.
     Returns scalars (rep-level SD, player and route components) and an anonymous residual vector (no keys).
  B  flagStructure(): the real flag labels (film_queue.excuseReason / causeTag, post-lock rules) plus, per rep, a
     BOOLEAN for whether each separation outcome is available. No separation value is read here.
  C  simulate(): real B structure, outcomes simulated from A's components; planned estimator applied.
Also a "dose" check: within-player flagged-minus-unflagged distance run by pass_forward (game speed only, the same
signal that defines the flag; not the outcome), to bound a plausible separation effect.
"""

from __future__ import annotations

import sys
from typing import Any

import numpy as np
import polars as pl

import film_meter as fm
import film_queue as fq
import reframe_game_structure as gs
import speed_carry_stage2 as sc
from bowl.results import writeResults

SEED = 20261120
N_SIM = 4000
EFFECTS = [0.0, -0.25, -0.5, -0.75, -1.0]
TAU_SLOPE = 0.5  # sensitivity: SD of the player-specific flag effect (yd)
SD_INFLATE = 1.25  # sensitivity: non-excused reps are long-developing throws; residual SD may be larger
LATE_THROW_S = 2.5  # game-only proxy subset for "ball out after runway" when estimating the residual SD


def repStructure() -> tuple[pl.DataFrame, list[fq.Rep], dict[int, str]]:
    ft = sc.featureTable()
    v = sc.verticalRoutes(withValues=False)
    prim = sc.population(ft, sc.routeCounts(v))
    ids = set(prim["nfl_id"].to_list())
    keys = v.filter(pl.col("nfl_id").is_in(list(ids)) & pl.col("long_enough") & pl.col("vr_ok")).select(
        "game_id", "play_id", "nfl_id", "season", "route_ran")
    positions = dict(zip(prim["nfl_id"].to_list(), prim["combine_position"].to_list(), strict=True))
    rookieYear = dict(zip(v["nfl_id"].to_list(), v["draft_year"].to_list(), strict=True))
    reps = fq.gameReps(keys, positions, rookieYear)  # game-only; ghosts empty
    return keys, reps, positions


def arrivedFrames(keys: pl.DataFrame) -> pl.DataFrame:
    """Positions of every tracked player at the pass_arrived frame of the key plays, with team (no distance computed)."""
    plays = keys.select(gs.PKEY).unique()
    team = pl.scan_csv(gs.RAW / "player_play.csv", null_values=["NA"], infer_schema_length=20000).select(
        *gs.KEY, "team_abbr").join(plays.lazy(), on=gs.PKEY, how="semi").collect()
    parts = []
    for s in gs.SEASONS:
        parts.append(pl.scan_csv(gs.RAW / f"game_tracking_{s}.csv", null_values=["NA"],
                                 schema_overrides={"time": pl.Utf8, "event": pl.Utf8})
                     .select(*gs.KEY, "x", "y", "event").filter(pl.col("event") == "pass_arrived")
                     .join(plays.lazy(), on=gs.PKEY, how="semi").collect(engine="streaming"))
    fr = pl.concat(parts).unique(gs.KEY, keep="first").join(team, on=gs.KEY, how="left")
    return fr.drop("event")


def _pairs(keys: pl.DataFrame, fr: pl.DataFrame) -> pl.DataFrame:
    rec = keys.select(gs.KEY).join(fr, on=gs.KEY, how="inner")
    opp = fr.select(*gs.PKEY, pl.col("nfl_id").alias("o_id"), pl.col("x").alias("ox"), pl.col("y").alias("oy"),
                    pl.col("team_abbr").alias("o_team"))
    return rec.join(opp, on=gs.PKEY).filter(pl.col("o_team") != pl.col("team_abbr"))


def arrivedAvailable(keys: pl.DataFrame, fr: pl.DataFrame) -> pl.DataFrame:
    """BOOLEAN only: receiver tracked at pass_arrived and >= 1 opponent tracked on that frame."""
    return _pairs(keys, fr).select(gs.KEY).unique().with_columns(pl.lit(True).alias("arr_avail"))


def forwardAvailable(keys: pl.DataFrame) -> pl.DataFrame:
    """BOOLEAN only: separation_at_pass_forward non-null (the value never leaves the lazy scan)."""
    return (pl.scan_csv(gs.RAW / "player_play.csv", null_values=["NA"], infer_schema_length=20000)
            .select(*gs.KEY, pl.col("separation_at_pass_forward").is_not_null().alias("fwd_avail"))
            .join(keys.select(gs.KEY).lazy(), on=gs.KEY, how="semi").collect())


# ------------------------------------------------------------------ Part A: game-only values, no labels
def feResiduals(y: np.ndarray, g: np.ndarray, r: np.ndarray, iters: int = 200) -> np.ndarray:
    e = y - y.mean()
    for _ in range(iters):
        e = e - (np.bincount(g, e) / np.bincount(g))[g]
        e = e - (np.bincount(r, e) / np.bincount(r))[r]
    return e


def components(y: np.ndarray, pid: np.ndarray, route: np.ndarray) -> dict[str, Any]:
    _, g = np.unique(pid, return_inverse=True)
    _, r = np.unique(route, return_inverse=True)
    G, R, n = g.max() + 1, r.max() + 1, len(y)
    e = feResiduals(y, g, r)
    sdW = float(np.sqrt((e @ e) / (n - G - R + 1)))
    rr = y - (np.bincount(r, y) / np.bincount(r))[r]  # route-residualised
    ng = np.bincount(g)
    mg = np.bincount(g, rr) / ng
    msb = float(np.sum(ng * (mg - rr.mean()) ** 2) / (G - 1))
    msw = float(np.sum((rr - mg[g]) ** 2) / (n - G))
    n0 = (n - np.sum(ng ** 2) / n) / (G - 1)
    vb = max((msb - msw) / n0, 0.0)
    rm = np.bincount(r, y) / np.bincount(r)
    return {"n": int(n), "n_players": int(G), "n_routes": int(R), "raw_sd": float(np.std(y, ddof=1)),
            "within_sd_player_route_fe": sdW, "player_sd": float(np.sqrt(vb)), "route_means_sd": float(np.std(rm, ddof=1)),
            "icc_player": float(vb / (vb + msw)), "resid_skew": float(np.mean(e ** 3) / np.std(e) ** 3),
            "resid_excess_kurtosis": float(np.mean(e ** 4) / np.var(e) ** 2 - 3)}, e


def gameVarianceComponents(keys: pl.DataFrame, fr: pl.DataFrame, tFwd: pl.DataFrame) -> tuple[dict[str, Any], dict[str, np.ndarray]]:
    """GAME-ONLY separation values on ALL vertical reps of the 79 (no flag, excuse or Combine label). Scalars + anonymous residuals."""
    pp = (pl.scan_csv(gs.RAW / "player_play.csv", null_values=["NA"], infer_schema_length=20000)
          .select(*gs.KEY, "separation_at_pass_forward").join(keys.select(gs.KEY).lazy(), on=gs.KEY, how="semi").collect())
    fwd = keys.join(pp, on=gs.KEY).drop_nulls("separation_at_pass_forward").join(tFwd, on=gs.KEY, how="left")
    arr = (_pairs(keys, fr).with_columns(((pl.col("x") - pl.col("ox")) ** 2 + (pl.col("y") - pl.col("oy")) ** 2).sqrt().alias("d"))
           .group_by(gs.KEY).agg(pl.col("d").min().alias("sep_arr")))
    arr = keys.join(arr, on=gs.KEY).join(tFwd, on=gs.KEY, how="left")
    out: dict[str, Any] = {}
    resid: dict[str, np.ndarray] = {}
    for nm, t, col in (("fwd", fwd, "separation_at_pass_forward"), ("arr", arr, "sep_arr")):
        for sub, tt in (("all_vertical", t), (f"late_throw_ge_{LATE_THROW_S}s", t.filter(pl.col("t_forward") >= LATE_THROW_S))):
            c, e = components(tt[col].to_numpy().astype(float), tt["nfl_id"].to_numpy(), tt["route_ran"].to_numpy())
            out[f"{nm}_{sub}"] = c
            if sub != "all_vertical":
                resid[nm] = np.random.default_rng(SEED).permutation(e)  # anonymous, key-free
    return out, resid


# ------------------------------------------------------------------ Part B: real labels, availability booleans only
def flagStructure(reps: list[fq.Rep], keys: pl.DataFrame, avail: pl.DataFrame) -> pl.DataFrame:
    ids = {r.nfl_id for r in reps}
    attempts = fq.usableForty(ids)
    ghosts = {p: fq.meanGhost(a) for p, a in attempts.items()}
    rows = []
    reps = [r for r in reps if r.nfl_id in ghosts]
    for r in reps:
        r.ghost_speed = ghosts[r.nfl_id]
    exs = [fq.excuseReason(r) for r in reps]
    gaps = {i: fm.phaseGaps(r) for i, r in enumerate(reps) if exs[i] is None}  # meter cells (film_meter rules)
    ref = fm.referenceMedians([(reps[i].position, ph, g) for i in gaps for ph, g in gaps[i].items() if g is not None])
    for i, r in enumerate(reps):
        ex = exs[i]
        cause = None if ex else fq.causeTag(r)
        peer = fm.peerScores(r.position, gaps[i], ref) if i in gaps else {}
        al = fq.alignTraces(r.game_speed, r.ghost_speed)
        relDur = None
        if len(al["dist"]):
            m = (al["dist"] >= fm.RELEASE_START_YD) & (al["dist"] <= fm.RELEASE_END_YD)
            relDur = float(al["game_t"][m].max() - al["game_t"][m].min()) if int(m.sum()) >= 2 else None
        tEnd = (len(r.game_speed) - 1) * fq.DT_S
        finDur = None if r.t_forward is None else max(tEnd - r.t_forward, 0.0)
        cd = fq.cumDist(r.game_speed)
        iF = None if r.t_forward is None else min(int(round(r.t_forward / fq.DT_S)), len(cd) - 1)
        rows.append({"game_id": r.play[0], "play_id": r.play[1], "nfl_id": r.nfl_id, "route_ran": r.route,
                     "excuse": ex, "cause": cause, "t_forward": r.t_forward,
                     "dist_at_fwd": None if iF is None else float(cd[iF]),
                     "dist_at_2s": float(cd[min(20, len(cd) - 1)]),
                     "release_bin": fm.binGap(peer.get("release")), "finish_bin": fm.binGap(peer.get("finish")),
                     "release_peer": peer.get("release"), "finish_peer": peer.get("finish"),
                     "release_dur_s": relDur, "finish_dur_s": finDur})
    return pl.DataFrame(rows).join(avail, on=gs.KEY, how="left").with_columns(
        pl.col("fwd_avail").fill_null(False), pl.col("arr_avail").fill_null(False))


# ------------------------------------------------------------------ estimator
def tQuantile975(df: int) -> float:
    """t(df) 0.975 quantile, Cornish-Fisher expansion (error < 1e-3 for df >= 10; no scipy in the venv)."""
    z = 1.959964
    return float(z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2)
                 + (3 * z ** 7 + 19 * z ** 5 + 17 * z ** 3 - 15 * z) / (384 * df ** 3))


class FeDesign:
    """Player + route FE projection for a fixed rep structure; flag regressor x. Within OLS, CR1 by player, t(G-1)."""

    def __init__(self, pid: np.ndarray, route: np.ndarray, x: np.ndarray):
        _, self.g = np.unique(pid, return_inverse=True)
        _, r = np.unique(route, return_inverse=True)
        self.G = int(self.g.max() + 1)
        D = np.zeros((len(x), self.G + r.max()))
        D[np.arange(len(x)), self.g] = 1
        for k in range(1, r.max() + 1):
            D[r == k, self.G + k - 1] = 1
        self.Q, _ = np.linalg.qr(D)
        self.n, self.k = len(x), D.shape[1] + 1
        self.xt = x - self.Q @ (self.Q.T @ x)
        self.sxx = float(self.xt @ self.xt)
        self.tcrit = tQuantile975(self.G - 1)

    def fit(self, Y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        My = Y - self.Q @ (self.Q.T @ Y)
        b = (self.xt @ My) / self.sxx
        E = My - np.outer(self.xt, b)
        S = np.zeros((self.G, Y.shape[1]))
        np.add.at(S, self.g, self.xt[:, None] * E)
        adj = self.G / (self.G - 1) * (self.n - 1) / (self.n - self.k)
        se = np.sqrt(adj * np.sum(S ** 2, axis=0)) / self.sxx
        return b, se


def realFit(t: pl.DataFrame, y: str, x: np.ndarray) -> dict[str, Any]:
    d = FeDesign(t["nfl_id"].to_numpy(), t["route_ran"].to_numpy(), x)
    b, se = d.fit(t[y].to_numpy().astype(float)[:, None])
    return {"est": float(b[0]), "ci95": [float(b[0] - d.tcrit * se[0]), float(b[0] + d.tcrit * se[0])], "G": d.G}


def simulate(t: pl.DataFrame, x: np.ndarray, comp: dict[str, Any], resid: np.ndarray, rng: np.random.Generator) -> dict[str, Any]:
    pid, route = t["nfl_id"].to_numpy(), t["route_ran"].to_numpy()
    d = FeDesign(pid, route, x)
    _, gi = np.unique(pid, return_inverse=True)
    _, ri = np.unique(route, return_inverse=True)
    sdW = comp["within_sd_player_route_fe"]
    out: dict[str, Any] = {"n_reps": int(len(x)), "n_flagged": int(x.sum()), "G_all": d.G,
                           "sxx_within": d.sxx, "n_equiv_balanced": 4 * d.sxx,
                           "analytic_se_iid": sdW / np.sqrt(d.sxx), "scenarios": {}}
    nb = np.bincount(gi, x)
    tot = np.bincount(gi)
    out["G_both"] = int(np.sum((nb > 0) & (nb < tot)))
    scen = {"normal": (sdW, 0.0, "normal"), f"normal_sd_x{SD_INFLATE}": (sdW * SD_INFLATE, 0.0, "normal"),
            f"normal_tau_slope_{TAU_SLOPE}": (sdW, TAU_SLOPE, "normal"), "empirical_resid": (sdW, 0.0, "emp")}
    for nm, (sd, tau, kind) in scen.items():
        res = {}
        for beta in EFFECTS:
            u = rng.normal(0, comp["player_sd"], (d.G, N_SIM))[gi]
            v = rng.normal(0, comp["route_means_sd"], (ri.max() + 1, N_SIM))[ri]
            sl = beta + rng.normal(0, tau, (d.G, N_SIM))[gi] if tau else beta
            e = rng.normal(0, sd, (len(x), N_SIM)) if kind == "normal" else rng.choice(resid, (len(x), N_SIM)) * sd / np.std(resid)
            Y = u + v + sl * x[:, None] + e
            b, se = d.fit(Y)
            lo, hi = b - d.tcrit * se, b + d.tcrit * se
            res[str(beta)] = {"mean_est": float(b.mean()), "sd_est": float(b.std()), "median_halfwidth": float(np.median(hi - b)),
                              "p_ci_excludes_0": float(np.mean((lo > 0) | (hi < 0))), "p_ci_below_0": float(np.mean(hi < 0)),
                              "coverage": float(np.mean((lo <= beta) & (hi >= beta)))}
        out["scenarios"][nm] = res
    return out


def main() -> None:
    rng = np.random.default_rng(SEED)
    keys, reps, _ = repStructure()
    tFwd = pl.DataFrame({"game_id": [r.play[0] for r in reps], "play_id": [r.play[1] for r in reps],
                         "nfl_id": [r.nfl_id for r in reps], "t_forward": [r.t_forward for r in reps]},
                        schema_overrides={"t_forward": pl.Float64})
    fr = arrivedFrames(keys)
    comps, resid = gameVarianceComponents(keys, fr, tFwd)  # Part A: no labels
    avail = forwardAvailable(keys).join(arrivedAvailable(keys, fr), on=gs.KEY, how="left")
    fs = flagStructure(reps, keys, avail)  # Part B: labels + booleans, no separation values
    ne = fs.filter(pl.col("excuse").is_null()).with_columns(pl.col("cause").is_not_null().alias("flagged"))
    counts: dict[str, Any] = {"n_reps": fs.height, "n_non_excused": ne.height,
                              "non_excused_flagged": int(ne["flagged"].sum()),
                              "non_excused_by_cause": {str(k): int(v) for k, v in ne.group_by("cause").len().iter_rows()}}
    designs: dict[str, Any] = {}
    for oc in ("fwd", "arr"):
        a = ne.filter(pl.col(f"{oc}_avail"))
        for lab, sub, xcol in (("any_flag", a, "flagged"),
                               ("late_to_speed_only", a.filter(pl.col("cause").is_null() | (pl.col("cause") == fq.LATE)), "flagged")):
            x = sub[xcol].to_numpy().astype(float)
            pc = sub.group_by("nfl_id").agg(pl.col(xcol).sum().alias("f"), pl.len().alias("n"))
            both = pc.filter((pl.col("f") > 0) & (pl.col("f") < pl.col("n")))
            key = f"{oc}_{lab}"
            designs[key] = {"n_flagged_avail": int(x.sum()), "n_unflagged_avail": int(len(x) - x.sum()),
                            "players_contributing": sub["nfl_id"].n_unique(), "players_with_both": both.height,
                            "reps_in_both_players": int(both["n"].sum()), "flagged_in_both_players": int(both["f"].sum()),
                            "by_cause": {str(k): int(v) for k, v in sub.group_by("cause").len().iter_rows()}}
            designs[key]["sim"] = simulate(sub, x, comps[f"{oc}_late_throw_ge_{LATE_THROW_S}s"], resid[oc], rng)
    # meter contrasts (coordinator 2026-11-20): peer-relative bin "behind" vs on pace / ahead, same estimator
    for oc in ("fwd", "arr"):
        a = ne.filter(pl.col(f"{oc}_avail"))
        for ph in ("finish", "release"):
            sub = a.filter(pl.col(f"{ph}_bin").is_not_null()).with_columns((pl.col(f"{ph}_bin") == fm.BEHIND).alias("hit"))
            x = sub["hit"].to_numpy().astype(float)
            pc = sub.group_by("nfl_id").agg(pl.col("hit").sum().alias("f"), pl.len().alias("n"))
            both = pc.filter((pl.col("f") > 0) & (pl.col("f") < pl.col("n")))
            key = f"{oc}_{ph}_behind_vs_rest"
            designs[key] = {"n_flagged_avail": int(x.sum()), "n_unflagged_avail": int(len(x) - x.sum()),
                            "players_contributing": sub["nfl_id"].n_unique(), "players_with_both": both.height,
                            "reps_in_both_players": int(both["n"].sum()), "flagged_in_both_players": int(both["f"].sum()),
                            "by_bin": {str(k): int(v) for k, v in sub.group_by(f"{ph}_bin").len().iter_rows()}}
            designs[key]["sim"] = simulate(sub, x, comps[f"{oc}_late_throw_ge_{LATE_THROW_S}s"], resid[oc], rng)
    meterDose = {}
    for ph in ("finish", "release"):
        z = ne.filter(pl.col(f"{ph}_bin").is_not_null() & pl.col(f"{ph}_dur_s").is_not_null()).with_columns(
            (pl.col(f"{ph}_peer") * pl.col(f"{ph}_dur_s")).alias("yd_vs_peers"),
            (pl.col(f"{ph}_bin") == fm.BEHIND).cast(pl.Float64).alias("hit"))
        meterDose[ph] = {"peer_gap_yps": realFit(z, f"{ph}_peer", z["hit"].to_numpy()),
                         "yd_vs_peers_over_phase": realFit(z, "yd_vs_peers", z["hit"].to_numpy()),
                         "median_phase_dur_s": float(z[f"{ph}_dur_s"].median()),
                         "t_forward_s": realFit(z, "t_forward", z["hit"].to_numpy())}
    # dose: distance run (yd) flagged minus unflagged, within player + route FE (game speed only; not the outcome)
    dz = ne.drop_nulls("dist_at_fwd")
    xd = dz["flagged"].to_numpy().astype(float)
    dose = {"dist_at_pass_forward_yd": realFit(dz, "dist_at_fwd", xd), "dist_at_2s_yd": realFit(dz, "dist_at_2s", xd),
            "t_forward_s": realFit(dz, "t_forward", xd),
            "by_cause_dist_at_fwd": {c: realFit(dz.filter(pl.col("cause").is_null() | (pl.col("cause") == c)), "dist_at_fwd",
                                                dz.filter(pl.col("cause").is_null() | (pl.col("cause") == c))["flagged"].to_numpy().astype(float))
                                     for c in fq.CAUSES}}
    res = {"question": "Q5: flagged vs same-player unflagged non-excused vertical reps, separation (yd); power sim only",
           "estimand": "within-player flagged-minus-unflagged separation, player FE + route FE, CR1 by player, t(G-1) 95% CI",
           "outcome_blind": "separation values used only in Part A (no flag/excuse/Combine labels, all 10,908 vertical reps); "
                            "flags joined only to availability booleans; outcomes simulated",
           "seed": SEED, "n_sim": N_SIM, "effects_yd": EFFECTS, "counts": counts, "variance_components_game_only": comps,
           "designs": designs, "dose_game_speed_only": dose, "meter_dose_game_speed_only": meterDose,
           "disclose": ["flag labels are post-lock (film_queue.py rules locked in docs/prereg/speed-carry.lock, run 2026-11-20)",
                        "separation_at_pass_forward used in VSP / A2 and in #12 H2H (speed-carry-stage1, h2h-stage2)",
                        "same 79-player, 10,908-rep vertical set as #11 Speed Carry and the film queue"]}
    print("wrote", writeResults("q5-power-sim", fq._round(res)).name)
    print("counts", counts)
    for k, dd in designs.items():
        s = dd["sim"]["scenarios"]["normal"]
        print(k, {kk: dd[kk] for kk in ("n_flagged_avail", "n_unflagged_avail", "players_with_both")},
              "hw", round(s["-0.5"]["median_halfwidth"], 3), "P(CI<0)", [round(s[str(b)]["p_ci_below_0"], 2) for b in EFFECTS])
    print("dose", {k: v for k, v in dose.items() if k != "by_cause_dist_at_fwd"})
    print("meterDose", meterDose)


if __name__ == "__main__":
    sys.exit(main())
