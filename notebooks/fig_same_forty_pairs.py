"""Figure 5 (file f5_same_forty_pairs): "Same forty, faster clip: in X of N pairs he peaked higher on Sunday". Static PNG, 700 px wide.
Post-lock, exploratory. Every number is read from results/same-forty-pairs.json (`sunday`: pair_rows, overall); nothing is recomputed except the sort
order and the pair top-speed gap (faster minus slower mean tracked top speed, both stored per pair).

One column per pair, sorted by the Combine top-speed gap: a segment from the slower-clip player's Sunday peak (his ybar, in position-group spread) to the
faster-clip player's, a filled dot on the faster clip, blue when the faster clip is higher and grey when not. Below: the share of pairs the faster clip won
and the mean difference, each with its 95% interval and a reference line (50% and 0).

CLI: python notebooks/fig_same_forty_pairs.py   (writes results/figures/f5_same_forty_pairs.png)
"""

import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.figure import Figure

from bowl import style as S
from bowl.paths import resultsDir

W, H, DPI = 7.0, 6.0, 100  # 700 x 600 px
FS = 11
HIGHER, NOT_HIGHER = S.GAME, S.REFERENCE
MARK = ("Jalen McMillan", "Jamari Thrash")  # the pair of Figure 1, found by name in the pair rows


def top(off: float, h: float = 0.0) -> float:
    return H - off - h


def axT(fig: Figure, l: float, off: float, w: float, h: float) -> Any:
    return fig.add_axes((l / W, top(off, h) / H, w / W, h / H))


def txt(fig: Figure, x: float, off: float, s: str, **kw: Any) -> None:
    kw.setdefault("ha", "left")
    kw.setdefault("va", "top")
    kw.setdefault("fontsize", FS)
    kw.setdefault("color", S.INK)
    kw.setdefault("linespacing", 1.15)
    fig.text(x / W, (H - off) / H, s, **kw)


def build(J: dict[str, Any]) -> Figure:
    sd = J["sunday"]
    ov = sd["overall"]
    rows = sorted(sd["pair_rows"], key=lambda r: (r["faster_clip_mean_top_ydps"] - r["slower_clip_mean_top_ydps"], r["faster_clip_id"], r["slower_clip_id"]))
    n = len(rows)
    assert n == ov["n_pairs"] == J["n_pairs"] and sum(r["faster_clip_wins"] for r in rows) == ov["wins"]
    assert all(r["faster_clip_wins"] == (r["faster_clip_ybar"] > r["slower_clip_ybar"]) for r in rows)
    gaps = [r["faster_clip_mean_top_ydps"] - r["slower_clip_mean_top_ydps"] for r in rows]
    fig = plt.figure(figsize=(W, H))
    txt(fig, 0.14, 0.08, f"Same forty, faster clip: in {ov['wins']} of {n} pairs he peaked higher on Sunday", fontsize=13, fontweight="bold")
    ax = axT(fig, 1.05, 0.85, 5.75, 2.2)
    ax.set_xlim(-1.5, n + 0.5)
    ax.axhline(0, color=S.REFERENCE, lw=0.9, ls=(0, (3, 2)), zorder=1)
    ax.grid(axis="y", color=S.RULE, lw=0.6, zorder=0)
    for i, r in enumerate(rows):
        hi = r["faster_clip_wins"]
        col = HIGHER if hi else NOT_HIGHER
        mark = (r["faster_clip_name"], r["slower_clip_name"]) == MARK
        if mark:  # dark outline under a thick blue segment, drawn above the other pairs so the whole McMillan-to-Thrash span shows
            ax.plot([i, i], [r["slower_clip_ybar"], r["faster_clip_ybar"]], color=S.INK, lw=6.0, zorder=5, solid_capstyle="butt")
        ax.plot([i, i], [r["slower_clip_ybar"], r["faster_clip_ybar"]], color=col, lw=3.4 if mark else 1.6, zorder=6 if mark else 3, solid_capstyle="butt")
        ax.plot([i], [r["faster_clip_ybar"]], marker="o" if hi else "s", ms=5 if not mark else 8, color=col, mec=S.INK if mark else "white", mew=1.4 if mark else 0.4, zorder=7 if mark else 4)
        ax.plot([i], [r["slower_clip_ybar"]], marker="_", ms=5 if not mark else 12, mew=1 if not mark else 3, color=col if not mark else S.INK, zorder=7 if mark else 4)
        if mark:
            ax.annotate("McMillan and Thrash", xy=(i, r["slower_clip_ybar"] - 0.08), xytext=(i, -1.3), fontsize=FS, color=S.INK, ha="center", va="center", arrowprops={"arrowstyle": "-", "color": S.INK, "lw": 0.9})
    ax.set_xticks([])
    ax.set_xlabel(f"{n} pairs, sorted by the Combine top-speed gap ({min(gaps):.2f} to {max(gaps):.2f} yd/s, left to right)", fontsize=FS, labelpad=3)
    ax.set_ylabel("Sunday peak\n(position-group spread)", fontsize=FS)
    ax.tick_params(labelsize=FS)
    ax.set_ylim(-1.65, 1.15)
    ax.plot([], [], color=HIGHER, lw=1.6, marker="o", ms=5, label="faster clip higher (dot: faster, tick: slower)")
    ax.plot([], [], color=NOT_HIGHER, lw=1.6, marker="s", ms=5, label="not higher")
    ax.legend(loc="lower left", bbox_to_anchor=(-0.02, 1.0), ncol=2, fontsize=FS, frameon=False, handlelength=2.0, columnspacing=1.2, borderaxespad=0.1)

    sh, md = ov["share_ci95"], ov["mean_diff_ci95"]
    a1 = axT(fig, 0.75, 3.55, 2.7, 0.62)
    a1.set_xlim(0, 1)
    a1.set_ylim(-1, 1)
    a1.axvline(0.5, color=S.REFERENCE, lw=1.0, ls=(0, (3, 2)))
    a1.plot(sh, [0, 0], color=HIGHER, lw=4.0, solid_capstyle="butt", zorder=2)
    a1.plot([ov["share_faster_clip_wins"]], [0], marker="D", ms=9, color=HIGHER, mec=S.INK, mew=1.0, zorder=3)
    a1.set_yticks([])
    a1.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    a1.set_xticklabels(["0", "25", "50", "75", "100%"])
    a1.tick_params(labelsize=FS)
    for sp in ("left", "right", "top"):
        a1.spines[sp].set_visible(False)
    txt(fig, 0.75, 3.35, f"Share of pairs the faster clip won: {ov['share_faster_clip_wins'] * 100:.0f}% ({sh[0] * 100:.0f} to {sh[1] * 100:.0f}%)", fontweight="bold")
    a2 = axT(fig, 4.1, 3.55, 2.7, 0.62)
    a2.set_xlim(-0.2, 0.4)
    a2.set_ylim(-1, 1)
    a2.axvline(0, color=S.REFERENCE, lw=1.0, ls=(0, (3, 2)))
    a2.plot(md, [0, 0], color=HIGHER, lw=4.0, solid_capstyle="butt", zorder=2)
    a2.plot([ov["mean_diff_faster_minus_slower_z"]], [0], marker="D", ms=9, color=HIGHER, mec=S.INK, mew=1.0, zorder=3)
    a2.set_yticks([])
    a2.tick_params(labelsize=FS)
    for sp in ("left", "right", "top"):
        a2.spines[sp].set_visible(False)
    txt(fig, 4.1, 3.35, f"Mean difference: {ov['mean_diff_faster_minus_slower_z']:+.3f} ({md[0]:+.3f} to {md[1]:+.3f})", fontweight="bold")
    txt(fig, 4.1, 4.5, "of a position group's spread, faster minus slower", color=S.REFERENCE)
    incl = sh[0] <= 0.5 <= sh[1]
    txt(fig, 0.14, 4.5, ("The range includes 50%, so this alone does not settle it." if incl else "The range excludes 50%."), color=S.INK, fontweight="bold")
    wr = J["pairs"][0]["position"]  # noqa: F841 (pairs are WR and TE; positions are not split in the figure)
    body = (f"Pairs: same position, same Combine class, official forties within 0.02 s; {n} pairs, {ov['n_players']} players. Intervals: 95%, resampling players "
            f"({ov['bootstrap']['draws']} draws). Sunday peak: each player's mean over his vertical routes, in a position group's spread. Post-lock, exploratory. "
            "Source: results/same-forty-pairs.json.") if "bootstrap" in ov else (
            f"Pairs: same position, same Combine class, official forties within 0.02 s; {n} pairs, {ov['n_players']} players. Intervals: 95%, resampling players "
            f"({sd['bootstrap']['draws']} draws). Sunday peak: each player's mean over his vertical routes, in a position group's spread. Post-lock, exploratory. "
            "Source: results/same-forty-pairs.json.")
    import textwrap

    txt(fig, 0.14, 4.85, "\n".join(textwrap.wrap(body, 108)), color=S.REFERENCE)
    return fig


def main() -> None:
    S.applyClipboardStyle()
    J = json.loads((resultsDir() / "same-forty-pairs.json").read_text())
    fig = build(J)
    out = resultsDir() / "figures" / "f5_same_forty_pairs.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=DPI)
    plt.close(fig)
    print(out.name, "700 x 600 px")


if __name__ == "__main__":
    main()
