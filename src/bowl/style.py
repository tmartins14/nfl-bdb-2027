"""The one visual system (film-room clipboard): palette, states, fonts, helpers."""

from __future__ import annotations

from typing import Mapping, Optional

import matplotlib as mpl
from matplotlib import font_manager
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

GAME = "#1450B0"
BEHIND = "#F28C1E"
AHEAD = "#0B2F73"
ON_PACE = "#C9D0D8"
REFERENCE = "#7A8490"
INK = "#1B1F24"
PAPER = "#FFFFFF"
RULE = "#D5D9DE"

# state -> (colour, glyph, word)
STATES: dict[str, tuple[str, str, str]] = {
    "behind": (BEHIND, "▼", "behind pace"),
    "on_pace": (ON_PACE, "●", "on pace"),
    "ahead": (AHEAD, "▲", "ahead of pace"),
    "none": (PAPER, "–", "not scored"),
    "excused": (REFERENCE, "–", "excused"),
}
PHASES: tuple[str, ...] = ("release", "stem", "finish")
PHASE_LETTER: dict[str, str] = {"release": "R", "stem": "S", "finish": "F"}
PHASE_WORD: dict[str, str] = {"release": "release", "stem": "stem", "finish": "finish"}

FONT_CHAIN: tuple[str, ...] = ("Avenir Next Condensed", "Avenir Next", "DejaVu Sans")


def fontChain() -> list[str]:
    """Return the fallback chain with installed families first (DejaVu always last)."""
    have = {f.name for f in font_manager.fontManager.ttflist}
    return [f for f in FONT_CHAIN if f in have or f == "DejaVu Sans"]


def applyClipboardStyle() -> None:
    """Set matplotlib rcParams for paper-white clipboard figures."""
    mpl.rcParams.update({
        "font.family": fontChain(),
        "font.size": 10.5,
        "figure.facecolor": PAPER, "axes.facecolor": PAPER, "savefig.facecolor": PAPER,
        "axes.edgecolor": REFERENCE, "axes.labelcolor": INK, "text.color": INK,
        "xtick.color": INK, "ytick.color": INK,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.titleweight": "bold", "axes.labelsize": 10.5,
        "hatch.linewidth": 0.9, "svg.fonttype": "none", "figure.dpi": 100,
    })


def hatchedRect(ax: Axes, x: float, y: float, w: float, h: float, **kw: object) -> Rectangle:
    """Excused look: grey outline with diagonal hatch on paper."""
    r = Rectangle((x, y), w, h, fc=PAPER, ec=REFERENCE, hatch="////", lw=0.6, **kw)
    ax.add_patch(r)
    return r


def drawMeter(ax: Axes, bins: Mapping[str, Optional[str]], x: float, y: float,
              cell: float = 1.0, labels: bool = True) -> None:
    """Three cells R, S, F in a row at (x, y). A missing or None phase draws '–' (not scored)."""
    for i, ph in enumerate(PHASES):
        st = bins.get(ph) or "none"
        col, glyph, _ = STATES[st]
        ax.add_patch(Rectangle((x + i * cell, y), cell, cell, fc=col, ec=REFERENCE, lw=0.8))
        txt = glyph if st != "none" else "–"
        light = st in ("ahead",)
        ax.text(x + i * cell + cell / 2, y + cell / 2, txt, ha="center", va="center",
                color=PAPER if light else INK, fontsize=9)
        if labels:
            ax.text(x + i * cell + cell / 2, y + cell + 0.12 * cell, PHASE_LETTER[ph],
                    ha="center", va="bottom", fontsize=8, color=REFERENCE)


def drawMiniMeter(ax: Axes, bins: Mapping[str, Optional[str]], x: float, y: float,
                  cell: float = 1.0) -> None:
    """Tiny meter: three stacked squares (release at the bottom, finish on top)."""
    for i, ph in enumerate(PHASES):
        st = bins.get(ph) or "none"
        ax.add_patch(Rectangle((x, y + i * cell), cell, cell, fc=STATES[st][0],
                               ec=PAPER, lw=0.5, hatch="////" if st == "excused" else None))


def sentenceTitle(fig: Figure, text: str, sub: str = "", x: float = 0.02, y: float = 0.985) -> None:
    """Left-aligned sentence title with a grey sub-line, drawn in figure coordinates."""
    fig.text(x, y, text, ha="left", va="top", fontsize=15, fontweight="bold", color=INK)
    if sub:
        fig.text(x, y - 0.40 / fig.get_figheight(), sub, ha="left", va="top", fontsize=10, color=REFERENCE)
