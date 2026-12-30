"""Headlines, a thumbnail and a sharp copy of the Figure 1 race for the intro video (no NFL footage). Writes to dist/kaggle/video/parts/ (gitignored).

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
from matplotlib.offsetbox import AnnotationBbox, HPacker, TextArea
from PIL import Image

from bowl import style as S
from bowl.paths import resultsDir

OUT = ROOT / "dist" / "kaggle" / "video" / "parts"
STEP_YD, FRAME_MS, START_MS, END_MS = 0.5, 60, 800, 7000
SUNDAY_LEFT = 0.585  # left edge of the Sunday half of the frame


def strip(name: str, runs: list[tuple[str, str]], size: float = 27, height: float = 1.15) -> None:
    """One 1920-wide headline still, `height` inches tall at 160 dpi; runs are (text, colour), set on one centred line."""
    fig = plt.figure(figsize=(12, height), facecolor=S.PAPER)
    parts = [TextArea(t, textprops={"fontsize": size, "fontweight": "bold", "color": c}) for t, c in runs]
    fig.add_artist(AnnotationBbox(HPacker(children=parts, pad=0, sep=0, align="baseline"), (0.5, 0.42), xycoords="figure fraction", frameon=False))
    fig.savefig(OUT / name, dpi=160, facecolor=S.PAPER)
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
    blue, grey = race.STYLE["faster_clip"][0], race.STYLE["slower_clip"][0]
    first, second = fast["name"].split()[-1], slow["name"].split()[-1]
    strip("ask.png", [("Same forty. Who plays faster on Sunday: ", S.INK), (first, blue), (" or ", S.INK), (second, grey), ("?", S.INK)])
    strip("answer.png", [(first, blue), (". The stopwatch had them even; the tracking clip didn't.", S.INK)])
    strip("close.png", [("The clip says more about his speed, not whether he can play.", S.INK)])
    strip("thumb_top.png", [("Same forty. Different speed.", S.INK)], size=56, height=1.5)
    strip("thumb_names.png", [(f"{fast['name']} {fast['official_forty_s']:.2f} s", blue), ("   vs   ", S.INK), (f"{slow['name']} {slow['official_forty_s']:.2f} s", grey)], size=29, height=0.75)
    race.DPI = 160
    clips = {r: fsf.loadClip(who[r]) for r in race.ROLES}
    sunday = json.loads((resultsDir() / "hero-routes.json").read_text())
    frames = [hideSunday(race.grab(race.frame(pair, chosen, clips, sunday, float(x)))) for x in np.arange(0.0, 40.0, STEP_YD)]
    frames.append(race.grab(race.frame(pair, chosen, clips, sunday, None)))
    palette = frames[-1].quantize(colors=128, method=Image.Quantize.MEDIANCUT)
    q = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    snapped = [v for i in range(0, len(q[0].getpalette()), 3) for v in ((255,) * 3 if min(q[0].getpalette()[i:i + 3]) >= 250 else q[0].getpalette()[i:i + 3])]
    for f in q:  # the palette rounds white to off-white, which would show as a band under the headline
        f.putpalette(snapped)
    times = [START_MS] + [FRAME_MS] * (len(q) - 2) + [END_MS]
    q[0].save(OUT / "race.gif", save_all=True, append_images=q[1:], duration=times, loop=0, disposal=1)
    thumb = Image.new("RGB", (1920, 1080), frames[-1].getpixel((2, 2)))
    for part, y in (("thumb_top.png", 30), ("thumb_names.png", 250)):
        thumb.paste(Image.open(OUT / part).convert("RGB"), (0, y))
    chart = frames[-1].resize((1500, 700), Image.Resampling.LANCZOS)
    thumb.paste(chart, (210, 375))
    thumb.save(OUT.parent / "thumbnail.png")
    print(f"parts: headlines, race.gif ({len(q)} frames, {sum(times) / 1000:.1f} s), thumbnail.png")


if __name__ == "__main__":
    main()
