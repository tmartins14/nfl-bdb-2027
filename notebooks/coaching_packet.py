"""Coaching packet: a 9-page letter-landscape PDF from writeup/final/coaching_copy.md and the real figures.

Text comes only from the copy file; figures are the results/figures PNGs plus live film cards (film_card.drawCard).
Writes results/coaching-packet.pdf. Post-lock, exploratory content; no statistics words on the page.
CLI: python notebooks/coaching_packet.py   (needs the film_card bundle; set BDB_DATA_DIR if it isn't cached)
"""

import json
import os
import re
import sys
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

import film_card as fc  # noqa: E402
from bowl import style as S  # noqa: E402
from bowl.paths import resultsDir  # noqa: E402

ROOT = HERE.parent
COPY = ROOT / "writeup" / "final" / "coaching_copy.md"
FIGS = resultsDir() / "figures"
OUT = resultsDir() / "coaching-packet.pdf"
W, H = 11.0, 8.5
EXAMPLE_ID, EXAMPLE_PICK, EXAMPLE_OUT = 57213, "mcmillan-pick", "f7_mcmillan_log"  # Jalen McMillan, the writeup's running example
PREVIEW = Path(os.environ["PACKET_PREVIEW"]) if os.environ.get("PACKET_PREVIEW") else None  # page PNGs for checking layout


def parsePages(text: str) -> list[dict[str, object]]:
    """Split the copy into pages: {'title', 'lines' (text lines), 'fig' (first [FIG: ...] or None), 'tables'}."""
    pages = []
    for block in re.split(r"^## Page \d+ — ", text, flags=re.M)[1:]:
        head, _, body = block.partition("\n")
        figs = re.findall(r"^\[FIG: (.*?)\]$", body, flags=re.M)
        lines = [ln for ln in body.splitlines() if not ln.startswith("[FIG:")]
        pages.append({"title": head.strip(), "lines": lines, "fig": figs[0] if figs else None})
    return pages


def plain(s: str) -> str:
    """Markdown emphasis to plain text (matplotlib draws the weight separately)."""
    return re.sub(r"\*\*(.*?)\*\*", r"\1", s)


def drawText(fig: Figure, lines: list[str], x: float, y: float, width: int, size: float = 11.5) -> float:
    """Draw paragraphs, bullets and markdown tables top-down from (x, y); returns the y below the last line."""
    lh = size * 1.55 / 72 / H
    rows = [ln for ln in lines if ln.startswith("|") and not set(ln.replace("|", "").strip()) <= {"-", " "}]
    for ln in lines:
        if ln.startswith("|") or not ln.strip():
            if not ln.strip():
                y -= lh * 0.45
            continue
        bullet = re.match(r"^(- |\d+\. )", ln)
        txt = plain(ln[bullet.end():] if bullet else ln)
        bold = ln.lstrip("-0123456789. ").startswith("**") and ln.count("**") >= 2 and ln.strip().endswith("**")
        lead = (bullet.group(0).strip() if bullet and bullet.group(0)[0].isdigit() else "•") if bullet else ""
        wrapped = textwrap.wrap(txt, width - (4 if bullet else 0)) or [""]
        for i, wl in enumerate(wrapped):
            if bullet and i == 0:
                fig.text(x, y, lead, fontsize=size, va="top", color=S.INK)
            fig.text(x + (0.025 if bullet else 0), y, wl, fontsize=size, va="top", color=S.INK,
                     fontweight="bold" if bold else "normal")
            y -= lh
    if rows:
        y -= lh * 0.4
        cells = [[plain(c.strip()) for c in r.strip().strip("|").split("|")] for r in rows]
        ncol = len(cells[0])
        colw = (0.92 - x) / ncol
        for ri, r in enumerate(cells):
            wraps = [textwrap.wrap(c, int(width / ncol * 1.05)) or [""] for c in r]
            nl = max(len(wl) for wl in wraps)
            if ri == 0:
                fig.patches.append(plt.Rectangle((x - 0.005, y - nl * lh - 0.004), 0.93 - x, nl * lh + 0.008,
                                                 transform=fig.transFigure, fc=S.ON_PACE, ec="none", zorder=-1))
            for ci, wl in enumerate(wraps):
                for li, t in enumerate(wl):
                    fig.text(x + ci * colw, y - li * lh, t, fontsize=size * 0.95, va="top",
                             fontweight="bold" if ri == 0 else "normal", color=S.INK)
            y -= nl * lh + lh * 0.55
            fig.lines.append(plt.Line2D([x, 0.93], [y + lh * 0.3] * 2, transform=fig.transFigure, color=S.RULE, lw=0.8))
    return y


def pageFrame(title: str, n: int) -> Figure:
    fig = plt.figure(figsize=(W, H))
    fig.text(0.05, 0.94, title, fontsize=22, fontweight="bold", va="top", color=S.INK)
    fig.lines.append(plt.Line2D([0.05, 0.95], [0.875, 0.875], transform=fig.transFigure, color=S.INK, lw=1.2))
    fig.text(0.05, 0.03, "Pacer film clips · a Monday film aid for rookie receivers · prototype", fontsize=8.5, color=S.REFERENCE)
    fig.text(0.95, 0.03, f"{n}", fontsize=9, ha="right", color=S.REFERENCE)
    return fig


def placeImage(fig: Figure, name: str, rect: tuple[float, float, float, float]) -> None:
    ax = fig.add_axes(rect)
    ax.imshow(plt.imread(FIGS / name))
    ax.set_axis_off()


def build() -> Path:
    S.applyClipboardStyle()
    pages = parsePages(COPY.read_text())
    pick = json.loads((resultsDir() / f"{EXAMPLE_PICK}.json").read_text())["pick"]  # the writeup's running example (Figure 6), round 9
    b = fc.prepBundleV2({"game_id": pick["game_id"], "play_id": pick["play_id"], "nfl_id": EXAMPLE_ID}, f"bundle_{EXAMPLE_OUT}.pkl")
    rep, geo, cell, hdr = fc.heroBits(b, b["heroKey"])
    with PdfPages(OUT) as pdf:
        for i, pg in enumerate(pages, start=1):
            fig = pageFrame(str(pg["title"]), i)
            lines = list(pg["lines"])
            fg = pg["fig"] or ""
            if i == 1:
                fig.texts[0].set_text(plain(lines[0]) if lines and lines[0].startswith("**") else str(pg["title"]))
                drawText(fig, lines[1:], 0.05, 0.84, 120, 11.5)
                fc.drawCard(fig, (0.05, 0.08, 0.90, 0.52), rep, geo, cell, hdr, compact=True)
            elif fg.startswith("one card with"):
                y = drawText(fig, lines[:1], 0.05, 0.85, 120)
                fc.drawCard(fig, (0.05, 0.33, 0.90, 0.47), rep, geo, cell, hdr, compact=True)
                for num, (cx, cy) in enumerate([(0.035, 0.775), (0.035, 0.58), (0.375, 0.69), (0.375, 0.41), (0.375, 0.345)], start=1):
                    fig.text(cx, cy, str(num), fontsize=11, fontweight="bold", color=S.PAPER, ha="center", va="center",
                             bbox=dict(boxstyle="circle,pad=0.25", fc=S.BEHIND, ec="none"))
                drawText(fig, lines[1:], 0.05, 0.30, 140, 10.5)
            elif i == 3:
                y = 0.84
                states = ["on_pace", "behind", "ahead", None]
                paras = [ln for ln in lines if ln.startswith("- ")]
                for st, para in zip(states, paras, strict=False):
                    ax = fig.add_axes((0.05, y - 0.10, 0.09, 0.09))
                    ax.set_xlim(0, 1)
                    ax.set_ylim(0, 1)
                    ax.axis("off")
                    if st is None:
                        S.hatchedRect(ax, 0, 0, 1, 1)
                        ax.text(0.5, 0.5, "–", ha="center", va="center", fontsize=16)
                    else:
                        S.drawMeterCell(ax, 0, 0, 1, 1, st, fontsize=14, word=True)
                    drawText(fig, [para[2:]], 0.17, y - 0.01, 95, 11.5)
                    y -= 0.135
                drawText(fig, [ln for ln in lines if ln.startswith("**What")], 0.05, y - 0.02, 125, 11.5)
            elif fg.startswith("F2"):
                y = drawText(fig, lines, 0.05, 0.85, 70, 11.5)
                placeImage(fig, "f2_runway_coach.png", (0.47, 0.10, 0.50, 0.74))
            elif fg.startswith("F5"):
                drawText(fig, lines, 0.05, 0.85, 140, 11)
                placeImage(fig, "f5_monday_page_coach.png", (0.03, 0.06, 0.94, 0.72))
            elif fg.startswith("F7"):
                drawText(fig, lines, 0.05, 0.85, 140, 11)
                placeImage(fig, "f7_season_strip_coach.png", (0.03, 0.06, 0.94, 0.60))
            else:
                drawText(fig, lines, 0.05, 0.84, 120, 12)
            pdf.savefig(fig)
            if PREVIEW:
                PREVIEW.mkdir(parents=True, exist_ok=True)
                fig.savefig(PREVIEW / f"page{i}.png", dpi=60)
            plt.close(fig)
        meta = pdf.infodict()
        meta["Title"] = "Pacer film clips: a Monday film aid for rookie receivers"
    return OUT


if __name__ == "__main__":
    p = build()
    print(f"wrote {p.relative_to(ROOT)} ({p.stat().st_size // 1024} KB)")
