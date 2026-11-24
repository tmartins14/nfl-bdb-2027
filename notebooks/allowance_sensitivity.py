"""Rule A (approved 2026-11-24): how the 72% "thrown before his own forty reached 95% of peak + allowance" count moves with the allowance.

POST-LOCK, EXPLORATORY; rule approved before it ran. No outcome is read.
Routes: the 10,908 Speed Carry verticals (writeup_numbers / film_queue set). For a in {0.2, 0.3, 0.4, 0.5} s, a route is counted when it
has a throw with t_forward < (his mean-forty time to 95% of peak) + a. One numerator for everything: no no-pass exclusion.
Shares are over routes with a throw (9,536) and over all routes (10,908). The default a = 0.3 must give 7,815 (7,803 once the 12 no-pass
excuses are dropped), checked against film_queue.excuseReason and writeup_numbers.runwayMargins at their default.
Run: BDB_DATA_DIR=<raw> PYTHONPATH=src:notebooks python notebooks/allowance_sensitivity.py
"""

import numpy as np

import film_queue as fq

LABEL = "post-lock, exploratory; rule approved before it ran"
OUT_NAME = "allowance-sensitivity"
ALLOWANCES_S = (0.2, 0.3, 0.4, 0.5)
TIE_EPS_S = 1e-9  # t_forward and the ghost time sit on the 0.1 s grid, so a tie is exact; strict "<" must not be decided by float noise
EXPECT_DEFAULT = {"all_throws": 7815, "excluding_no_pass": 7803, "with_throw": 9536, "routes": 10908}


def allowanceCounts(tForward: np.ndarray, timeToTop: np.ndarray, allowances: tuple[float, ...] = ALLOWANCES_S) -> list[dict[str, float | int]]:
    """Per allowance: routes with a throw (finite tForward) thrown before timeToTop + a; shares among throws and among all routes.

    tForward uses NaN for no throw. The comparison is the excuse rule's own, strict: t_forward < ghost time + a, with exact ties on the 0.1 s grid not counted
    (TIE_EPS_S keeps float noise from deciding them; film_queue.excuseReason's raw float compare is shown as a check)."""
    t = np.asarray(tForward, dtype=float)
    ttt = np.asarray(timeToTop, dtype=float)
    thrown = np.isfinite(t)
    nThrown, nAll = int(thrown.sum()), len(t)
    out = []
    for a in allowances:
        n = int((thrown & (t < ttt + a - TIE_EPS_S)).sum())
        out.append({"allowance_s": a, "count": n, "share_of_throws": n / nThrown if nThrown else float("nan"),
                    "share_of_all_routes": n / nAll if nAll else float("nan"), "n_throws": nThrown, "n_routes": nAll})
    return out


def main() -> None:
    import film_meter as fm
    import writeup_numbers as wn
    from bowl.results import writeResults

    reps, *_ = fm.buildReps()
    t = np.array([np.nan if r.t_forward is None else r.t_forward for r in reps])
    ttt = np.array([fq.ghostTimeToTop(r.ghost_speed) for r in reps])
    rows = allowanceCounts(t, ttt)
    # default-output checks through the parameterised library functions
    excuse = [fq.excuseReason(r) for r in reps]
    ballOut = int(sum(e == "ball_out_before_runway" for e in excuse))
    noPass = np.array([e == "no_pass" for e in excuse])
    tm = np.array([np.nan if (m := wn.runwayMargins(r.game_speed, r.ghost_speed, r.t_forward))["time_margin_s"] is None else m["time_margin_s"] for r in reps])
    neg = np.isfinite(tm) & (tm < 0)
    excl = int((neg & ~noPass).sum())
    # tie check: same count with times snapped to the 0.1 s grid, to show no float edge case decides a cell
    floatCmp = [int((np.isfinite(t) & (t < ttt + a)).sum()) for a in ALLOWANCES_S]
    robust = [int((np.isfinite(t) & (np.round(t * 10) < np.round(ttt * 10) + round(a * 10))).sum()) for a in ALLOWANCES_S]
    at03 = next(r for r in rows if r["allowance_s"] == 0.3)
    checks = {"default_allowance_s": fq.STANCE_ALLOW_S, "count_all_throws_at_default": at03["count"],
              "negative_time_margin_via_runwayMargins": int(neg.sum()), "ball_out_excuse_via_excuseReason_excluding_earlier_no_pass": ballOut,
              "count_excluding_no_pass_excuse": excl, "n_throws": at03["n_throws"], "n_routes": at03["n_routes"],
              "reproduces_7815": at03["count"] == EXPECT_DEFAULT["all_throws"] and int(neg.sum()) == EXPECT_DEFAULT["all_throws"],
              "reproduces_7803": excl == EXPECT_DEFAULT["excluding_no_pass"] and ballOut == EXPECT_DEFAULT["excluding_no_pass"],
              "reproduces_9536_throws_10908_routes": at03["n_throws"] == 9536 and at03["n_routes"] == 10908,
              "counts_on_integer_tenths_grid": robust, "grid_counts_match": robust == [r["count"] for r in rows],
              "counts_raw_float_compare_no_tolerance": floatCmp,
              "float_compare_note": "raw float t < ttt + a counts exact ties for a != 0.3 (float noise); only a = 0.3 is unaffected, so the default reproduces either way"}
    out = {"label": LABEL, "question": "How does the share of vertical routes thrown before his own forty reached 95% of peak + allowance change with the allowance?",
           "method": __doc__, "table": rows, "checks": checks,
           "note": "One numerator throughout (no no-pass exclusion); an outcome is never read."}
    path = writeResults(OUT_NAME, fq._round(out, 4))
    print(f"wrote {path.name}; default checks 7815 {checks['reproduces_7815']}, 7803 {checks['reproduces_7803']}")
    for r in rows:
        print(f"  a={r['allowance_s']}: {r['count']} = {100 * r['share_of_throws']:.1f}% of {r['n_throws']} throws, {100 * r['share_of_all_routes']:.1f}% of {r['n_routes']}")
    print("  grid counts match:", checks["grid_counts_match"])


if __name__ == "__main__":
    main()
