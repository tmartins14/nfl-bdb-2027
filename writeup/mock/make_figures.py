"""Mock-up figures for the writeup. Numbers come from results/*.json only;
anything else is drawn as ILLUSTRATIVE and stamped. Run from the repo root."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyBboxPatch

ROOT = Path(__file__).resolve().parents[2]
R = ROOT / "results"
OUT = Path(__file__).resolve().parent / "figs"
OUT.mkdir(exist_ok=True)
BLUE, ORANGE, GREY, LGREY, INK = "#0072B2", "#D55E00", "#7f7f7f", "#d9d9d9", "#222222"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#555", "axes.titleweight": "bold", "figure.facecolor": "white",
                     "axes.facecolor": "white", "hatch.linewidth": 0.8, "svg.fonttype": "none"})
J = lambda n: json.load(open(R / n))
meter, queue, scarry, sim = J("film-meter.json"), J("film-queue.json"), J("speed-carry.json"), J("speed-carry-sim.json")


def stamp(fig, text="Illustrative — mock data"):
    fig.text(0.995, 0.005, text, ha="right", va="bottom", fontsize=9, color=ORANGE, fontweight="bold",
             bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=ORANGE, lw=1))


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------- fig 1
def fig1():
    cards = J("film-queue-cards.json")
    c = next(x for x in cards["cards"] if x["kind"] == "flagged" and x["route"] == "GO")
    d = np.arange(len(c["band_lo"])) * cards["band_step_yd"]
    lo, hi = np.array(c["band_lo"]), np.array(c["band_hi"])
    ghost = (lo + hi) / 2                                    # ILLUSTRATIVE game trace below
    shape = np.interp(d, [0, 8, 20, 28, 40], [0.93, 0.90, 0.87, 0.80, 0.76])
    game = ghost * shape + 0.12 * np.sin(d / 3)
    pf, pa = 28.0, 36.0
    dd = np.linspace(0, 40, 400)
    g, gm = np.interp(dd, d, ghost), np.interp(dd, d, game)

    def pos_at_t(v, ts):
        t = np.concatenate([[0], np.cumsum(np.diff(dd) / ((v[1:] + v[:-1]) / 2))])
        return np.interp(ts, t, dd)
    ts = np.arange(0.5, 5.6, 0.5)
    dg, dm = pos_at_t(g, ts), pos_at_t(gm, ts)

    def xy(dist):  # illustrative GO with a slight outside stem
        return 0.6 * np.sin(np.clip(dist, 0, 40) / 40 * np.pi / 2) * 3 + 0.0 * dist, dist
    fig = plt.figure(figsize=(10.6, 6.6))
    gs = fig.add_gridspec(3, 2, width_ratios=[1, 1.7], height_ratios=[4.4, 1.2, 0.5], hspace=0.5, wspace=0.22, left=0.07, right=0.98, top=0.88, bottom=0.07)
    fig.suptitle("On this go route he finished under his own Combine curve with the ball in the air",
                 x=0.02, ha="left", fontsize=12.5, fontweight="bold")
    a = fig.add_subplot(gs[0, 0])
    ax_, ay_ = xy(dd)
    a.plot(ax_, ay_, color=LGREY, lw=6, solid_capstyle="round", zorder=1)
    for dist, col, mk, lab in [(dg, GREY, "o", "Combine ghost"), (dm, BLUE, "o", "Game")]:
        x, y = xy(dist)
        a.scatter(x + (0.35 if col == GREY else -0.35), y, s=34, c=col, edgecolors="white", lw=0.6, zorder=3, label=lab)
    a.scatter(*[float(v[0]) for v in xy(np.array([pf]))], marker="D", s=40, c="white", edgecolors=INK, zorder=4)
    a.text(1.0, pf - 2, "throw", fontsize=8)
    a.set(xlim=(-5, 5), ylim=(-2, 42), xlabel="across field (yd)", ylabel="yards downfield")
    a.set_aspect("equal"); a.set_title("Path: grey ghost, blue game,\ndots every 0.5 s", fontsize=10, loc="left")
    
    b = fig.add_subplot(gs[0, 1])
    b.add_patch(Rectangle((0, 0), 2, 13, fill=False, hatch="////", ec=LGREY, lw=0))
    b.text(1, 0.4, "stance", rotation=90, fontsize=7, color=GREY, ha="center", va="bottom")
    b.fill_between(d, lo, hi, color=GREY, alpha=0.18, lw=0, label="Forty attempts, min to max band")
    b.plot(dd, g, color=GREY, lw=2.2, label="Ghost: mean of his Combine forties")
    b.fill_between(dd, gm, g, where=g > gm + 0.3, color=ORANGE, alpha=0.5, hatch="..", lw=0, label="Gap: ghost ahead")
    b.plot(dd, gm, color=BLUE, lw=2.6, label="Game rep")
    for x0, lab in [(pf, "pass_forward"), (pa, "pass_arrived")]:
        b.axvline(x0, color=INK, lw=0.8, ls=":"); b.text(x0 + 0.3, 12.3, lab, fontsize=8, rotation=90, va="top")
    b.set(xlim=(0, 40), ylim=(0, 12.5), xlabel="distance from start (yd)", ylabel="speed (yd/s)")
    b.set_title("Speed against distance: where he falls behind his own forty", fontsize=10, loc="left")
    b.legend(loc="lower right", fontsize=8, frameon=False, bbox_to_anchor=(1.0, 0.02))
    # meter
    m = fig.add_subplot(gs[1, :]); m.axis("off"); m.set(xlim=(0, 10), ylim=(0, 1))
    for i, (nm, st, col, hatch) in enumerate([("Release", "on pace", LGREY, None), ("Stem", "on pace", LGREY, None), ("Finish", "behind", ORANGE, "///")]):
        x0 = 0.2 + i * 2.2
        m.add_patch(Rectangle((x0, 0.18), 2.0, 0.64, fc=col, ec="white", hatch=hatch))
        m.text(x0 + 1.0, 0.5, f"{nm}\n{st}", ha="center", va="center", fontsize=10, fontweight="bold",
               color=INK, bbox=dict(fc="white", ec="none", pad=2, alpha=0.85) if col == ORANGE else None)
    m.add_patch(Rectangle((0.2 + 4.4 - 0.07, 0.11), 2.14, 0.78, fill=False, ec=INK, lw=2.4))
    m.text(0.2 + 4.4 + 1.0, 0.95, "focus", ha="center", fontsize=8, fontweight="bold")
    for i, (txt, ec) in enumerate([("cause: speed dropped before the ball", ORANGE), ("man", GREY), ("3rd down", GREY)]):
        m.text(7.0, 0.8 - i * 0.3, txt, fontsize=8.5, va="center",
               bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=ec, lw=1.2))
    t = fig.add_subplot(gs[2, :]); t.axis("off")
    t.text(0.0, 0.5, "Finished under his peers' curve with the ball in the air. Watch: adjusting to the throw, or tracking it late?",
           fontsize=11, style="italic", va="center", transform=t.transAxes)
    fig.text(0.02, 0.005, f"Ghost band: real forty band from one flagged GO card in film-queue-cards.json (season {c['season']}, week {c['week']}).\n"
             "Game trace, path, throw and arrival yards, meter cells: illustrative.", fontsize=7.5, color=GREY)
    stamp(fig); save(fig, "fig1_card")


# ---------------------------------------------------------------- fig 2
def fig2():
    f = meter["D_Q3_funnel"]["unique_rep_funnel"]
    qr = queue["reps_by_excuse_reason"]
    bins = meter["A_meter"]["bin_distribution_by_phase"]
    assert f["vertical_reps"] == 10908 and f["excused"] == sum(qr[k] for k in qr if k != "none") and qr["none"] == f["non_excused"]
    fig = plt.figure(figsize=(10.6, 6.6))
    fig.suptitle("Seven in ten vertical routes never give a receiver the runway to reach his Combine speed",
                 x=0.02, ha="left", fontsize=12.5, fontweight="bold")
    gs = fig.add_gridspec(1, 2, width_ratios=[1.15, 1], wspace=0.55, left=0.03, right=0.98, top=0.88, bottom=0.12)
    a = fig.add_subplot(gs[0]); a.axis("off"); a.set(xlim=(0, 10), ylim=(0, 10))
    tot = f["vertical_reps"]; W = 8.0
    a.add_patch(Rectangle((0, 8.7), W, 0.9, fc=GREY, alpha=0.35, ec="none"))
    a.text(0, 9.8, f"{tot:,} vertical reps (79 WR/TE, 3 seasons)", fontsize=10, fontweight="bold")
    order = [("ball_out_before_runway", "ball out before runway", GREY), ("no_pass", "no pass", GREY),
             ("play_over_elsewhere", "play over elsewhere", GREY), ("back_shoulder_timing", "back-shoulder / timing ball", GREY),
             ("te_chip_release", "TE chip release", GREY)]
    a.text(0, 7.9, f"Excused: {f['excused']:,}  ({f['excused']/tot:.0%})", fontsize=10, fontweight="bold", color="#444")
    ymax, y = 7.3, 7.3
    for i, (k, lab, col) in enumerate(order):
        v = f["excused_by_reason"][k]; w = max(v / tot * W, 0.04)
        a.add_patch(Rectangle((0, y - 0.75), w, 0.6, fc=col, alpha=0.75, ec="none", hatch="//" if i else None))
        a.text(w + 0.15, y - 0.45, f"{v:,}  {lab}" + ("  (" + f"{v/tot:.0%}" + " of reps)" if i == 0 else ""), fontsize=9, va="center")
        y -= 0.85
    a.add_patch(Rectangle((0, 1.5), f["non_excused"] / tot * W + 0.05, 0.8, fc=BLUE, ec="none"))
    a.text(f["non_excused"] / tot * W + 0.3, 1.9, f"Reviewed: {f['non_excused']:,}  ({f['non_excused']/tot:.0%})", fontsize=10, fontweight="bold", color=BLUE, va="center")
    a.text(0, 0.6, "Grey = excused (the play did not allow Combine speed). Bar lengths are to scale.", fontsize=8, color=GREY)
    b = fig.add_subplot(gs[1])
    phases = ["release", "stem", "finish"]; lab = ["Release\n(2–10 yd)", "Stem\n(10 yd to throw)", "Finish\n(throw to arrival)"]
    left = np.zeros(3)
    for key, col, h, nm in [("behind", ORANGE, "///", "behind"), ("on_pace", LGREY, None, "on pace"), ("ahead", BLUE, "\\\\", "ahead")]:
        vals = np.array([bins[p]["peer"][key] for p in phases])
        b.barh(range(3), vals, left=left, color=col, hatch=h, edgecolor="white", label=nm, height=0.6)
        for i, (v, l0) in enumerate(zip(vals, left)):
            b.text(l0 + v / 2 if v > 100 else l0 + v + 10, i - (0 if v > 100 else 0.42), f"{v:,}", ha="center" if v > 100 else "left", va="center", fontsize=9, color=INK, fontweight="bold", bbox=dict(fc="white", ec="none", pad=1, alpha=0.8) if v > 100 else None)
        left += vals
    b.set_yticks(range(3), lab); b.invert_yaxis(); b.set(xlabel="reviewed reps (routes lacking a phase are not counted there)")
    b.set_title("Reviewed reps against peers, by phase", fontsize=10, loc="left")
    b.legend(ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False, fontsize=8.5, bbox_transform=b.transAxes) if False else b.legend(ncol=3, frameon=False, fontsize=8.5, loc="upper center", bbox_to_anchor=(0.5, -0.17))
    fig.text(0.03, 0.02, "Source: results/film-meter.json (D_Q3_funnel, A_meter) and results/film-queue.json. Post-lock, exploratory. Bins at ±1 yd/s vs the position×phase peer median.", fontsize=7.5, color=GREY)
    save(fig, "fig2_funnel")


# ---------------------------------------------------------------- fig 3
def fig3():
    P = scarry["results"]["primary"]; pl = scarry["results"]["speed_carry_metric"]["players"]
    sp = sim["results"]["primary"]["by_rho"]
    lo_s = sp["rho=0.3"]["mean_r"] - sp["rho=0.3"]["r_ci95_halfwidth"]
    hi_s = sp["rho=0.45"]["mean_r"] + sp["rho=0.45"]["r_ci95_halfwidth"]
    fig = plt.figure(figsize=(10.6, 6.4))
    fig.suptitle("Combine top speed carries to vertical routes (r 0.42, lower limit 0.24): wording row R2",
                 x=0.02, ha="left", fontsize=12, fontweight="bold")
    gs = fig.add_gridspec(1, 2, width_ratios=[1, 1.3], wspace=0.55, left=0.07, right=0.98, top=0.86, bottom=0.12)
    a = fig.add_subplot(gs[0])
    for pos, mk, fc in [("WR", "o", BLUE), ("TE", "^", "white")]:
        s = [p for p in pl if p["combine_position"] == pos]
        a.scatter([p["zc"] for p in s], [p["ybar"] for p in s], marker=mk, s=34, fc=fc if pos == "WR" else "none",
                  ec=BLUE, lw=1.4, alpha=0.85, label=f"{pos} (n {len(s)})")
    # within-position fit line: demeaned by position
    x = np.array([p["zc"] for p in pl]); y = np.array([p["ybar"] for p in pl]); g = np.array([p["combine_position"] for p in pl])
    xd, yd = x.copy(), y.copy()
    for k in set(g): xd[g == k] -= x[g == k].mean(); yd[g == k] -= y[g == k].mean()
    slope = (xd * yd).sum() / (xd ** 2).sum()
    xs = np.array([x.min(), x.max()]); a.plot(xs, y.mean() + slope * (xs - x.mean()), color=INK, lw=1.6, label="within-position fit")
    a.set(xlabel="Combine top speed, z within position", ylabel="vertical-route peak outcome (ybar)")
    a.set_title("A. 79 players: faster at the Combine, faster on routes", fontsize=10, loc="left")
    a.legend(frameon=False, fontsize=8.5, loc="lower right", handletextpad=0.3, borderpad=0.2)
    a.text(0.03, 0.97, f"partial r {P['r']:.2f}\n95% CI [{P['r_lo95']:.2f}, {P['r_hi95']:.2f}]", transform=a.transAxes, va="top", fontsize=9)
    sub = gs[1].subgridspec(2, 1, height_ratios=[6, 1.3], hspace=0.12)
    b = fig.add_subplot(sub[0]); c = fig.add_subplot(sub[1], sharex=b)
    rows = [("R1", "carries strongly", "lower limit > 0.30", 0.3, 0.8),
            ("R2", "carries; strength open", "lower in (0, 0.30], rho upper \u2265 0.30", 0.0, 0.3),
            ("R3", "carries weakly", "lower in (0, 0.30], rho upper < 0.30", 0.0, 0.3),
            ("R4", "no detectable carry; open", "interval covers 0, rho upper \u2265 0.30", -0.3, 0.0),
            ("R5", "no detectable carry", "interval covers 0, rho upper < 0.30", -0.3, 0.0),
            ("R6", "negative", "upper limit < 0", -0.8, -0.3)]
    assert P["wording_row"].startswith("R2")
    for i, (rid, nm, rule, x0, x1) in enumerate(rows):
        y0 = len(rows) - i; hl = rid == "R2"
        b.add_patch(Rectangle((x0, y0 - 0.38), x1 - x0, 0.76, fc=BLUE if hl else LGREY, alpha=0.6 if hl else 0.6, ec=INK if hl else "none", lw=2 if hl else 0,
                              hatch="//" if rid in ("R3", "R5") else None))
    b.set_yticks(range(len(rows), 0, -1), [f"{r[0]}  {r[1]}\n{r[2]}" for r in rows], fontsize=8)
    b.get_yticklabels()[1].set_fontweight("bold")
    b.axvline(P["r_lo95"], color=BLUE, lw=1.4, ls="--"); b.text(P["r_lo95"] + 0.01, 6.55, "realised lower limit 0.24", color=BLUE, fontsize=8, va="center")
    b.set(ylim=(0.4, 6.8)); b.tick_params(labelbottom=False); b.spines["left"].set_visible(False)
    b.set_title("B. Six wordings fixed in advance; the lower limit sets the row", fontsize=9.5, loc="right")
    c.axvspan(lo_s, hi_s, color=GREY, alpha=0.22, lw=0)
    c.errorbar(P["r"], 0.5, xerr=[[P["r"] - P["r_lo95"]], [P["r_hi95"] - P["r"]]], fmt="o", color=BLUE, ms=8, capsize=4, lw=2.2, zorder=5)
    c.axvline(P["r_lo95"], color=BLUE, lw=1.4, ls="--")
    c.text(P["r"], 0.95, f"realised r {P['r']:.2f} [{P['r_lo95']:.2f}, {P['r_hi95']:.2f}]", ha="center", va="bottom", fontsize=9, color=BLUE, fontweight="bold")
    c.text(lo_s - 0.02, 0.5, f"grey band: simulated likely\nrange of the 95% interval,\nrho 0.30 to 0.45 ({lo_s:.2f} to {hi_s:.2f})", ha="right", va="center", fontsize=7.5, color="#444")
    c.set(xlim=(-0.8, 0.8), ylim=(0, 1.5), xlabel="r (partial correlation)"); c.set_yticks([]); c.spines["left"].set_visible(False)
    fig.text(0.02, 0.02, "Source: results/speed-carry.json (players, primary), results/speed-carry-sim.json (rho 0.30, 0.45). Row cut-offs from wording_rows; bands show where the interval\u2019s lower limit falls.",
             fontsize=7.2, color=GREY)
    save(fig, "fig3_carry")


# ---------------------------------------------------------------- fig 4
def fig4():
    S = scarry["results"]; F = meter["F_forty_alone"]
    pick = S["rule1_reported_not_partialled"]["log_pick_given_undrafted_flag"]; ngs = S["rule1_reported_not_partialled"]["ngs_athleticism_score"]
    gap = S["sensitivities"]["stopwatch_gap_partial_pick_ngs_forty_ten"]
    rows = [("Tracked top speed (#11 primary)", S["primary"], "pre", BLUE),
            ("Stopwatch forty alone", F["forty_alone"], "post", GREY),
            ("Ten-yard split alone", F["ten_split_alone"], "post", GREY),
            ("Draft pick (log; undrafted flag)", pick, "pre", GREY),
            ("NGS athleticism score", ngs, "pre", GREY),
            ("Tracked top speed beyond pick + NGS + forty + ten split", gap, "pre", BLUE)]
    fig, ax = plt.subplots(figsize=(10.6, 5.2), layout="constrained")
    for i, (nm, v, kind, col) in enumerate(rows):
        y = len(rows) - i
        filled = kind == "pre"
        ax.errorbar(v["r"], y, xerr=[[v["r"] - v["r_lo95"]], [v["r_hi95"] - v["r"]]], fmt="o" if filled else "s", color=col, ms=9,
                    mfc=col if filled else "white", mew=2, capsize=4, lw=2.2, ls="-" if filled else "--")
        ax.text(0.8, y, f"{v['r']:.2f} [{v['r_lo95']:.2f}, {v['r_hi95']:.2f}]", va="center", ha="right", fontsize=9.5)
    ax.axvline(0, color=INK, lw=0.8)
    ax.set_yticks(range(len(rows), 0, -1), [r[0] for r in rows]); ax.set(xlim=(-0.35, 0.82), ylim=(0.4, 6.6), xlabel="partial r with vertical-route speed (95% player-bootstrap CI; n 79, position and class fixed effects)")
    fig.suptitle("What carries to vertical-route speed: tracked top speed does, the draft pick and the NGS score do not", x=0.01, ha="left", fontsize=12, fontweight="bold")
    ax.plot([], [], "o", color=BLUE, label="pre-registered (primary, sensitivity, rule-1 reported)")
    ax.plot([], [], "s", mfc="white", color=GREY, mew=2, label="post-lock, exploratory")
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.45, -0.14), fontsize=9, ncol=2)
    fig.text(0.0, -0.06, "Source: results/speed-carry.json; results/film-meter.json section F. Grey = a comparator; blue = tracked top speed.", fontsize=7.5, color=GREY)
    fig.savefig(OUT / "fig4_compare.png", dpi=150, bbox_inches="tight"); plt.close(fig)


# ---------------------------------------------------------------- fig 5
def fig5():
    A = meter["A_meter"]; pl = {str(p["nfl_id"]): p for p in scarry["results"]["speed_carry_metric"]["players"]}
    cnt = {}
    for k, c in A["cells_by_rep"].items():
        pid = k.rsplit("-", 1)[1]; p = pl.get(pid)
        if p and c["position"] == "WR" and c["season"] == p["draft_year"]:
            cnt[pid] = cnt.get(pid, 0) + 1
    pid = max(cnt, key=lambda k: (cnt[k], k)); yr = pl[pid]["draft_year"]
    strip = {k: v for k, v in A["player_weekly_strip"][pid].items() if k.startswith(str(yr))}
    weeks = sorted(strip, key=lambda s: int(s[5:]))
    fig, axs = plt.subplots(3, 1, figsize=(10.6, 6.2), sharex=True, layout="constrained")
    xs = {w: i for i, w in enumerate(weeks)}
    first = lambda ph, hi, lo: None
    sh = {}
    for ax, ph in zip(axs, ["release", "stem", "finish"]):
        for w in weeks:
            c = strip[w]["cells"][ph]; base = 0
            for key, col, h in [("ahead", BLUE, "\\\\"), ("on_pace", LGREY, None), ("behind", ORANGE, "///")]:
                if c[key]:
                    ax.bar(xs[w], c[key], bottom=base, color=col, hatch=h, edgecolor="white", width=0.7); base += c[key]
            sh.setdefault(ph, []).append((w, c))
        ax.set_ylabel(ph.capitalize() + "\n(reps)"); ax.set_ylim(0, 5.6); ax.set_yticks([0, 2, 4])
    axs[-1].set_xticks(range(len(weeks)), [str(int(w[5:])) for w in weeks]); axs[-1].set_xlabel(f"NFL week, {yr} regular season")
    tot = {ph: {k: sum(c[k] for _, c in sh[ph]) for k in ("behind", "on_pace", "ahead")} for ph in sh}
    fb = tot["finish"]
    early = lambda ph, k, lo, hi: sum(strip[w]["cells"][ph][k] for w in weeks if lo <= int(w[5:]) <= hi)
    mid = int(weeks[len(weeks) // 2][5:])
    tit = (f"WR A, rookie season: release and stem mostly on pace; the finish is where the weeks vary "
           f"({fb['behind']} behind, {fb['on_pace']} on pace, {fb['ahead']} ahead)")
    fig.suptitle(tit, x=0.01, ha="left", fontsize=12, fontweight="bold")
    from matplotlib.patches import Patch
    axs[0].legend(handles=[Patch(fc=BLUE, hatch="\\\\", ec="white", label="ahead"), Patch(fc=LGREY, label="on pace"), Patch(fc=ORANGE, hatch="///", ec="white", label="behind")], ncol=3, frameon=False, loc="lower right", bbox_to_anchor=(1.0, 1.0), fontsize=8.5)
    fig.text(0.0, -0.04, f"WR A = the rookie WR with the most non-excused vertical reps ({cnt[pid]}), chosen by rule. Cells are counts of reps per week vs peer-relative bins; weeks without a non-excused rep show no bar. Source: results/film-meter.json (A_meter).", fontsize=7.5, color=GREY)
    fig.savefig(OUT / "fig5_season.png", dpi=150, bbox_inches="tight"); plt.close(fig)
    print("fig5:", pid and "player chosen", cnt[pid], "reps; weeks", len(weeks), tot)


# ---------------------------------------------------------------- fig 6
def fig6():
    o = queue["repeatability"]["odd_even"]; n = o["n_players"]
    rng = np.random.default_rng(20261120)
    r = o["r_halves"]                                  # ILLUSTRATIVE scatter, half-split r from results
    z = rng.multivariate_normal([0, 0], [[1, r], [r, 1]], size=n)
    sh = np.clip(0.74 + 0.12 * z, 0.35, 1.0)
    fig, ax = plt.subplots(figsize=(6.8, 5.6), layout="constrained")
    ax.scatter(sh[:, 0], sh[:, 1], s=40, color=BLUE, alpha=0.85, ec="white")
    ax.plot([0.35, 1], [0.35, 1], color=GREY, ls="--", lw=1)
    ax.set(xlim=(0.4, 1.02), ylim=(0.4, 1.02), xlabel="late-to-speed share, odd weeks", ylabel="late-to-speed share, even weeks")
    ax.set_aspect("equal")
    fig.suptitle("The same receivers are late to speed in odd and even weeks", x=0.02, ha="left", fontsize=11, fontweight="bold")
    ax.text(0.03, 0.97, f"reliability {o['reliability_SB']:.2f}\n95% CI [{o['ci95_SB'][0]:.2f}, {o['ci95_SB'][1]:.2f}], n {n} players\n(half-split r {o['r_halves']:.2f})",
            transform=ax.transAxes, va="top", fontsize=9)
    stamp(fig); fig.savefig(OUT / "fig6_repeat.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    for f in (fig1, fig2, fig3, fig4, fig5, fig6): f()
