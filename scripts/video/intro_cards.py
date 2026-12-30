"""Stills and a sharp copy of the Figure 1 race for the intro video (no NFL footage). Writes to dist/kaggle/video/parts/ (gitignored).

Every number is read from results/. Then: swift scripts/video/side_by_side.swift scripts/video/intro.json
Run: PYTHONPATH=src:notebooks python scripts/video/intro_cards.py
"""

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "notebooks"), str(ROOT / "src")]

import fig_race_sunday as race
import fig_same_forty as fsf
import matplotlib.pyplot as plt
from PIL import Image

from bowl import style as S
from bowl.paths import resultsDir

OUT = ROOT / "dist" / "kaggle" / "video" / "parts"
STEP_YD, FRAME_MS, START_MS, END_MS = 0.5, 60, 800, 7000
SUNDAY_LEFT = 0.585  # left edge of the Sunday half of the frame


def card(name: str, lines: list[tuple[float, str, float, str, str]]) -> None:
    """One 1920x1080 still; each line is (height, text, size, weight, colour)."""
    fig = plt.figure(figsize=(12, 6.75))
    for y, text, size, weight, color in lines:
        fig.text(0.5, y, text, ha="center", va="center", fontsize=size, fontweight=weight, color=color, linespacing=1.35)
    fig.savefig(OUT / name, dpi=160)
    plt.close(fig)


def hideSunday(img: Image.Image) -> Image.Image:
    """Blank the Sunday panel, so the answer appears only when the race ends."""
    x = int(img.width * SUNDAY_LEFT)
    img.paste(img.getpixel((2, 2)), (x, 0, img.width, img.height))
    return img


def main() -> None:
    """Write the two cards and the race GIF."""
    OUT.mkdir(parents=True, exist_ok=True)
    S.applyClipboardStyle()
    pair = fsf.loadJson()
    chosen = fsf.clipChoice(pair)
    who = chosen["clip_choice"]["players"]
    fast, slow = who["faster_clip"], who["slower_clip"]
    carry = json.loads((resultsDir() / "speed-carry.json").read_text())["results"]["primary"]
    blue, grey = race.STYLE["faster_clip"][0], race.STYLE["slower_clip"][0]
    card("open.png", [(0.72, "Same forty.", 46, "bold", S.INK),
                      (0.50, f"{fast['name']}   {fast['official_forty_s']:.2f} s", 30, "bold", blue),
                      (0.39, f"{slow['name']}   {slow['official_forty_s']:.2f} s", 30, "bold", grey),
                      (0.18, "Which one plays faster on Sunday?", 28, "normal", S.INK)])
    card("close.png", [(0.74, "The clip says more about his speed.\nIt doesn't say if he can play.", 38, "bold", S.INK),
                       (0.44, f"Across {carry['n']} receivers and tight ends, Combine top speed\ncarries to Sunday speed (correlation {carry['r']:.2f}).", 22, "normal", S.INK),
                       (0.28, "I found no sign that it brings separation, deep targets or catches.", 22, "normal", S.INK),
                       (0.10, "Read the Clip, Not Just the Stopwatch  ·  NFL Big Data Bowl 2027", 16, "normal", S.REFERENCE)])
    race.DPI = 160
    clips = {r: fsf.loadClip(who[r]) for r in race.ROLES}
    sunday = json.loads((resultsDir() / "hero-routes.json").read_text())
    frames = [hideSunday(race.grab(race.frame(pair, chosen, clips, sunday, float(x)))) for x in np.arange(0.0, 40.0, STEP_YD)]
    frames.append(race.grab(race.frame(pair, chosen, clips, sunday, None)))
    palette = frames[-1].quantize(colors=128, method=Image.Quantize.MEDIANCUT)
    q = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    times = [START_MS] + [FRAME_MS] * (len(q) - 2) + [END_MS]
    q[0].save(OUT / "race.gif", save_all=True, append_images=q[1:], duration=times, loop=0, disposal=1)
    print(f"parts: open.png, race.gif ({len(q)} frames, {sum(times) / 1000:.1f} s), close.png")


if __name__ == "__main__":
    main()
