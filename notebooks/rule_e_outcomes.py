"""Rule E (docs/task-history/2026-11-25-r7-rule-e.md): the Combine clip against deep targets and completion.

Post-lock, exploratory; rule approved before it ran. Tests 15 and 16 added to the BH family (m = 16).
Order: step 0 (Combine only: clip-forty r, simulated power at rho = 0.3, fixed ID lists) is written to the JSON BEFORE any
outcome is joined to the Combine features; then models, max-T Smith residual-permutation test, player bootstrap, verdicts, BH.

Run: BDB_DATA_DIR=<raw> PYTHONPATH=src:notebooks python notebooks/rule_e_outcomes.py
"""

import json
from typing import Any

import numpy as np
import polars as pl

import outcome_inventory as oi
from bowl.paths import resultsDir
from bowl.results import writeResults
from speed_carry_stage2 import NBOOT, SEED

LABEL = "post-lock, exploratory; rule approved before it ran"
OUT_NAME = "rule-e-outcomes"
N_PERM = 10000
N_SIM = 4000
RHO_TRUE = 0.3
ALPHA = 0.05
OUTCOMES = {"deep_per_vertical_oe": "deep targets per vertical route run, over expected",
            "completion_per_target": "completion per target (QB-context control)"}
STEP0_KEYS = ["clip_forty_correlation", "power_at_rho_0.3", "player_ids"]


def r6(x: Any) -> Any:
    return oi.r6(x)


def verdictOf(adjP: float, alpha: float = ALPHA) -> str:
    """Written-in-advance verdict: family-adjusted p below alpha, else no detectable link."""
    return "the clip adds beyond the forty" if adjP < alpha else "no detectable link"


def designMatrix(cls: np.ndarray, forty: np.ndarray, extra: np.ndarray | None = None) -> np.ndarray:
    """Nuisance design Z: intercept, class dummies (first dropped), forty (+ extra column)."""
    levels = sorted(set(cls.tolist()))
    cols = [np.ones(len(cls))] + [(cls == c).astype(float) for c in levels[1:]] + [forty.astype(float)]
    if extra is not None:
        cols.extend(extra.astype(float).reshape(len(cls), -1).T)
    return np.column_stack(cols)


def clipFit(y: np.ndarray, clip: np.ndarray, Z: np.ndarray) -> tuple[float, float]:
    """OLS y ~ Z + clip; return (clip coefficient, its t statistic) via Frisch-Waugh."""
    zc = np.linalg.lstsq(Z, np.column_stack([clip, y]), rcond=None)[0]
    m = clip - Z @ zc[:, 0]
    ey = y - Z @ zc[:, 1]
    mm = float(m @ m)
    b = float(m @ ey) / mm
    rss = float(ey @ ey) - b * b * mm
    dof = len(y) - Z.shape[1] - 1
    return b, b / np.sqrt(max(rss, 1e-300) / dof / mm)


def inducedPerm(pi: np.ndarray, subset: np.ndarray) -> np.ndarray:
    """Restrict a union permutation (indices sorted by class block, so pi stays inside blocks) to a subset.

    Returns, for each subset position j, the subset position its permuted value comes from: the subset elements ranked
    by pi value. Class blocks stay contiguous, so the induced permutation is within class."""
    return np.argsort(np.argsort(pi[subset]))


def maxTSmith(ys: list[np.ndarray], clips: list[np.ndarray], Zs: list[np.ndarray], subsets: list[np.ndarray],
                     classUnion: np.ndarray, nPerm: int, rng: np.random.Generator) -> dict[str, Any]:
    """Max-T Smith (residual-permutation) test across outcomes: the clip's residual on the nuisance design is permuted within class. Per permutation, within class: clip* = Z gamma + permuted (clip - Z gamma),
    every outcome's model refit, T* = max over outcomes of |t|. Adjusted p_j = (1 + #{T* >= |t_j|}) / (nPerm + 1).
    Also the unadjusted per-outcome permutation p. subsets index the union (sorted by class)."""
    k = len(ys)
    obs = np.array([abs(clipFit(ys[j], clips[j], Zs[j])[1]) for j in range(k)])
    parts = []
    for j in range(k):
        g = np.linalg.lstsq(Zs[j], clips[j], rcond=None)[0]
        parts.append((Zs[j] @ g, clips[j] - Zs[j] @ g))
    blocks = [np.where(classUnion == c)[0] for c in sorted(set(classUnion.tolist()))]
    tStar = np.empty((nPerm, k))
    for b in range(nPerm):
        pi = np.arange(len(classUnion))
        for ix in blocks:
            pi[ix] = rng.permutation(ix)
        for j in range(k):
            sig = inducedPerm(pi, subsets[j])
            tStar[b, j] = abs(clipFit(ys[j], parts[j][0] + parts[j][1][sig], Zs[j])[1])
    mx = tStar.max(1)
    return {"t_obs_abs": obs, "p_adjusted": np.array([(1 + (mx >= obs[j]).sum()) / (nPerm + 1) for j in range(k)]),
            "p_unadjusted": np.array([(1 + (tStar[:, j] >= obs[j]).sum()) / (nPerm + 1) for j in range(k)])}


def bhAdjust(p: list[float]) -> list[float]:
    """Benjamini-Hochberg adjusted p (step-up, monotone)."""
    m = len(p)
    o = np.argsort(p)
    adj = np.minimum.accumulate((np.array(p)[o] * m / (np.arange(m) + 1))[::-1])[::-1]
    out = np.empty(m)
    out[o] = np.minimum(adj, 1.0)
    return out.tolist()


def simPower(Z: np.ndarray, clip: np.ndarray, rel: float, rho: float, nSim: int, rng: np.random.Generator) -> dict[str, float]:
    """Power of the clip t test at true corr rho between clip and the true outcome, observed outcome with reliability rel.
    Critical |t| are the empirical null quantiles (same design), so no t table is needed."""
    z = (clip - clip.mean()) / clip.std()
    n = len(clip)

    def tAbs(effect: float) -> np.ndarray:
        out = np.empty(nSim)
        for s in range(nSim):
            true = effect * z + np.sqrt(1 - effect ** 2) * rng.standard_normal(n)
            y = np.sqrt(rel) * true + np.sqrt(1 - rel) * rng.standard_normal(n)
            out[s] = abs(clipFit(y, clip, Z)[1])
        return out

    null, alt = tAbs(0.0), tAbs(rho)
    res = {}
    for a in (0.05, 0.025):
        crit = float(np.quantile(null, 1 - a))
        res[f"alpha_{a}"] = float((alt > crit).mean())
    return res


def qbContext(pp: pl.DataFrame, ids: list[int]) -> dict[int, float]:
    """Season completion rate on targets to his teammates (excluding him) on his team-season, weighted by his targets."""
    tgt = (pp.filter(pl.col("offense") & pl.col("route_ran").is_not_null() & pl.col("target"))
           .with_columns((pl.col("pass_result") == "C").cast(pl.Float64).alias("c")))
    league = float(tgt["c"].mean())
    team = tgt.group_by("possession_team", "season").agg(pl.col("c").count().alias("T"), pl.col("c").sum().alias("C"))
    pl_ = (tgt.filter(pl.col("nfl_id").is_in(ids)).group_by("nfl_id", "possession_team", "season")
           .agg(pl.col("c").count().alias("Tp"), pl.col("c").sum().alias("Cp"))
           .join(team, on=["possession_team", "season"])
           .with_columns(pl.when(pl.col("T") - pl.col("Tp") > 0).then((pl.col("C") - pl.col("Cp")) / (pl.col("T") - pl.col("Tp")))
                         .otherwise(league).alias("rate"),
                         (pl.col("T") - pl.col("Tp") <= 0).alias("fallback")))
    qbContext.nFallbackTeamSeasons = int(pl_["fallback"].sum())
    qbContext.nTeamSeasons = pl_.height
    g = pl_.group_by("nfl_id").agg(((pl.col("rate") * pl.col("Tp")).sum() / pl.col("Tp").sum()).alias("ctx"),
                                   ((pl.col("fallback").cast(pl.Float64) * pl.col("Tp")).sum() / pl.col("Tp").sum()).alias("flag"))
    qbContext.flag = dict(zip(g["nfl_id"].to_list(), g["flag"].to_list(), strict=True))
    return dict(zip(g["nfl_id"].to_list(), g["ctx"].to_list(), strict=True))


def playerMeans(units: pl.DataFrame, wr: set[int], minHalf: int = oi.MIN_HALF) -> dict[int, float]:
    """The inventory's player mean over all units, for board WRs with >= minHalf units in each odd/even half."""
    d = units.filter(pl.col("nfl_id").is_in(list(wr)))
    h = (d.with_columns((pl.col("week") % 2 == 1).alias("odd")).group_by("nfl_id").agg(
        pl.col("odd").sum().alias("no"), (~pl.col("odd")).sum().alias("ne"), pl.col("y").mean().alias("ybar"))
         .filter((pl.col("no") >= minHalf) & (pl.col("ne") >= minHalf)))
    return dict(zip(h["nfl_id"].to_list(), h["ybar"].to_list(), strict=True))


def bootClip(y: np.ndarray, clip: np.ndarray, Z: np.ndarray, nBoot: int, rng: np.random.Generator) -> np.ndarray:
    n = len(y)
    out = np.empty(nBoot)
    for b in range(nBoot):
        ix = rng.integers(0, n, n)
        zb = Z[ix]
        keep = np.abs(zb).sum(0) > 0
        zb = zb[:, keep]
        out[b] = clipFit(y[ix], clip[ix], zb)[0] if np.linalg.matrix_rank(zb) == zb.shape[1] else np.nan
    return out


def main() -> None:
    ids = oi.loadIdSets()
    wrIds = set(ids["board_wr_94"])
    units, _, _, _ = oi.buildOutcomes()
    means = {k: playerMeans(units[k], wrIds) for k in OUTCOMES}
    union = sorted(set().union(*[set(m) for m in means.values()]))
    # --- STEP 0 (Combine only; no outcome value is joined) -----------------------------------------------------------
    board = {int(p["nfl_id"]): p for p in json.loads((resultsDir() / "same-forty-board.json").read_text())["players"]
             if int(p["nfl_id"]) in set(union)}
    order = sorted(union, key=lambda i: (board[i]["class"], i))
    pos = {i: j for j, i in enumerate(order)}
    step0Path = resultsDir() / "rule-e-step0.json"
    if step0Path.exists():
        step0 = json.loads(step0Path.read_text())
    else:
        rng = np.random.default_rng(SEED)
        reliab = json.loads((resultsDir() / "outcome-inventory.json").read_text())["outcomes"]
        step0 = {"player_ids": {k: sorted(means[k]) for k in OUTCOMES}, "clip_forty_correlation": {},
                                 "power_at_rho_0.3": {}}
        for k in OUTCOMES:
            sid = sorted(means[k])
            clip = np.array([board[i]["mean_clip_top_speed_ydps"] for i in sid])
            ft = np.array([board[i]["official_forty_s"] for i in sid])
            cls = np.array([board[i]["class"] for i in sid])
            r = float(np.corrcoef(clip, ft)[0, 1])
            ix = [rng.integers(0, len(sid), len(sid)) for _ in range(NBOOT)]
            rb = np.array([np.corrcoef(clip[i], ft[i])[0, 1] for i in ix])
            zc = designMatrix(cls, np.zeros(len(sid)))[:, :-1]
            rc = float(np.corrcoef(clip - zc @ np.linalg.lstsq(zc, clip, rcond=None)[0],
                                   ft - zc @ np.linalg.lstsq(zc, ft, rcond=None)[0])[0, 1])
            step0["clip_forty_correlation"][k] = {"n": len(sid), "r": r, "ci95_player_bootstrap": np.percentile(rb, [2.5, 97.5]).tolist(),
                                                 "r_within_class": rc}
            rel = reliab[k]["by_set"]["board_wr_94"]["reliability_SB"]
            step0["power_at_rho_0.3"][k] = {"n": len(sid), "outcome_reliability_SB": rel,
                                           **simPower(designMatrix(cls, ft), clip, rel, RHO_TRUE, N_SIM, rng),
                                           "note": "design = class FE + forty + clip; QB-context control not in the sim; critical |t| = empirical null quantile"}
        step0 = {"label": LABEL, "stage": "step 0 as first written, before any outcome join (not rewritten by later runs)", **step0}
        writeResults("rule-e-step0", r6(step0))
    pre = {"label": LABEL, **{k: step0[k] for k in STEP0_KEYS}, "step0_file": "results/rule-e-step0.json"}
    # --- JOIN AND MODELS ---------------------------------------------------------------------------------------------
    outPath = resultsDir() / f"{OUT_NAME}.json"
    superseded: dict[str, Any] | None = None
    if outPath.exists():
        old = json.loads(outPath.read_text())
        superseded = old.get("superseded_first_run") or (
            {"status": "superseded: first run counted targets with no pass_result in the QB-context denominator (pl.len()); "
                       "an implementation fix, not a rule change",
             "completion_per_target": old["outcomes"]["completion_per_target"],
             "bh_adjusted_p_m16": {t["test"]: t["bh_adjusted_p"] for t in old["bh_family_m16"]["tests"]
                                   if "#11" in t["test"] or "Rule E" in t["test"]}} if "outcomes" in old else None)
    pp = oi.loadPlayerPlay()
    ctx = qbContext(pp, union)
    classUnion = np.array([board[i]["class"] for i in order])
    ys, clips, Zs, subs, info = [], [], [], [], {}
    for k in OUTCOMES:
        sid = sorted(means[k], key=lambda i: pos[i])
        cls = np.array([board[i]["class"] for i in sid])
        ft = np.array([board[i]["official_forty_s"] for i in sid])
        extra = np.array([ctx[i] for i in sid]) if k == "completion_per_target" else None
        Z = designMatrix(cls, ft, extra)
        y = np.array([means[k][i] for i in sid])
        c = np.array([board[i]["mean_clip_top_speed_ydps"] for i in sid])
        ys.append(y), clips.append(c), Zs.append(Z), subs.append(np.array([pos[i] for i in sid]))
        info[k] = (sid, cls)
        if k == "completion_per_target":
            flagSid = sid
    test = maxTSmith(ys, clips, Zs, subs, classUnion, N_PERM, np.random.default_rng(SEED + 1))
    rows = {}
    for j, k in enumerate(OUTCOMES):
        y, c, Z = ys[j], clips[j], Zs[j]
        X = np.column_stack([Z, c])
        beta = np.linalg.lstsq(X, y, rcond=None)[0]
        b = clipFit(y, c, Z)[0]
        bd = bootClip(y, c, Z, NBOOT, np.random.default_rng(SEED + 2 + j))
        lo, hi = np.nanpercentile(bd, [2.5, 97.5])
        fortyIx = Z.shape[1] - 1 - (1 if k == "completion_per_target" else 0)
        rows[k] = {"description": OUTCOMES[k], "n": len(y), "outcome_sd_across_players": float(y.std(ddof=1)),
                   "clip_sd_ydps": float(c.std(ddof=1)),
                   "clip_coef_per_0.1_ydps": b * 0.1, "clip_coef_per_0.1_ydps_ci95_player_bootstrap": [lo * 0.1, hi * 0.1],
                   "clip_coef_per_SD": b * float(c.std(ddof=1)),
                   "clip_coef_per_SD_ci95_player_bootstrap": [lo * float(c.std(ddof=1)), hi * float(c.std(ddof=1))],
                   "forty_coef_per_s": float(beta[fortyIx]), "t_clip": clipFit(y, c, Z)[1],
                   "p_unadjusted_permutation": float(test["p_unadjusted"][j]),
                   "p_family_adjusted_maxT": float(test["p_adjusted"][j]),
                   "verdict": verdictOf(float(test["p_adjusted"][j])), "n_boot_valid": int(np.isfinite(bd).sum())}
        sdY = float(y.std(ddof=1))
        sdLo, sdHi = lo * float(c.std(ddof=1)) / sdY, hi * float(c.std(ddof=1)) / sdY
        rows[k]["effect_bounds_outcome_sd_per_clip_sd"] = {
            "ci95": [sdLo, sdHi],
            "statement": f"excludes positive effects above {sdHi:+.2f} outcome-SD per clip-SD and negative effects below {sdLo:+.2f}"}
    # labelled check: add a missing-QB-context flag (share of his targets in team-seasons using the league-rate fallback)
    j = list(OUTCOMES).index("completion_per_target")
    cls = np.array([board[i]["class"] for i in flagSid])
    ft = np.array([board[i]["official_forty_s"] for i in flagSid])
    extra2 = np.column_stack([[ctx[i] for i in flagSid], [qbContext.flag[i] for i in flagSid]])
    Zf = designMatrix(cls, ft, extra2)
    bf, tf = clipFit(ys[j], clips[j], Zf)
    bdf = bootClip(ys[j], clips[j], Zf, NBOOT, np.random.default_rng(SEED + 10))
    flo, fhi = np.nanpercentile(bdf, [2.5, 97.5])
    sdc, sdy = float(clips[j].std(ddof=1)), float(ys[j].std(ddof=1))
    flagCheck = {"label": "labelled check alongside the primary; does not replace it",
                 "model": "primary completion model plus the share of his targets in fallback team-seasons",
                 "n": len(ys[j]), "n_players_with_any_fallback": int(sum(qbContext.flag[i] > 0 for i in flagSid)),
                 "clip_coef_per_0.1_ydps": bf * 0.1, "clip_coef_per_0.1_ydps_ci95_player_bootstrap": [flo * 0.1, fhi * 0.1],
                 "effect_bounds_outcome_sd_per_clip_sd_ci95": [flo * sdc / sdy, fhi * sdc / sdy], "t_clip": tf,
                 "verdict_note": "no separate permutation test run for the check"}
    # --- BH, m = 16 --------------------------------------------------------------------------------------------------
    fam = json.loads((resultsDir() / "bh-family.json").read_text())["alongside_m13"]["tests"]
    s2r = json.loads((resultsDir() / "speed-to-result.json").read_text())["bh"]["family"]["tests"]
    base = [(t["test"], t["p"]) for t in fam] + [(t["test"], t["p"]) for t in s2r if t["test"].startswith("Speed to completion #14")]
    new = [("Rule E deep targets per vertical route #15 (post-lock, exploratory)", rows["deep_per_vertical_oe"]["p_unadjusted_permutation"]),
           ("Rule E completion per target #16 (post-lock, exploratory)", rows["completion_per_target"]["p_unadjusted_permutation"])]
    allT = base + new
    adj = bhAdjust([p for _, p in allT])
    bh = [{"test": t, "p": p, "bh_adjusted_p": a} for (t, p), a in zip(allT, adj, strict=True)]
    payload = {**pre, "stage": "complete", "question": "Does the Combine clip add to the forty for deep targets and completion?",
               "method": __doc__, "seed": SEED, "n_boot": NBOOT, "n_perm": N_PERM, "alpha": ALPHA,
               "outcomes": rows, "bh_family_m16": {"m": len(bh), "tests": bh,
                                                    "note": "added checks; raw p entering BH is the unadjusted permutation p (the max-T adjusted p is reported separately; passing it to BH would adjust twice); earlier 14 entries unchanged"},
               "qb_context_fallback": {"rule": "team-season with no teammate target in the data uses the league completion rate on targets",
                                       "player_team_seasons_using_fallback": getattr(qbContext, "nFallbackTeamSeasons", None),
                                       "player_team_seasons_total": getattr(qbContext, "nTeamSeasons", None)},
               "qb_context_flag_check": flagCheck, "superseded_first_run": superseded,
               "implementation_fix": "second run fixes the QB-context denominator (targets with a completion value, pl.col('c').count(), "
                                     "not pl.len()); an implementation fix, not a rule change. Method name corrected: the clip residual "
                                     "permuted within class is the Smith residual-permutation method, not Freedman-Lane.",
               "baseline_note": "outcome-side baseline is the forty plus class (draft pick and NGS athleticism are not in this Rule E model, as specified)"}
    writeResults(OUT_NAME, r6(payload))
    for k, v in rows.items():
        print(k, v["n"], round(v["clip_coef_per_0.1_ydps"], 5), r6(v["clip_coef_per_0.1_ydps_ci95_player_bootstrap"]), round(v["p_family_adjusted_maxT"], 4), v["verdict"])
    print({b["test"][:18]: round(b["bh_adjusted_p"], 4) for b in bh if "#11" in b["test"] or "#15" in b["test"] or "#16" in b["test"]})


if __name__ == "__main__":
    main()
