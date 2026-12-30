"""Collect what Tyler uploads to Kaggle into dist/kaggle/ (gitignored): the results dataset and the notebook. Publishes nothing.

Run: python scripts/build_kaggle_bundle.py
The dataset holds only the results/*.json files and figures the notebook opens, plus the coaching packet.
"""

import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "writeup" / "final" / "the-pacer-technical.ipynb"
SOURCE = ROOT / "writeup" / "final" / "technical.md"
OUT = ROOT / "dist" / "kaggle"
FENCE = re.compile(r"```python\n(.*?)```", re.DOTALL)


def filesUsed(text: str) -> tuple[list[str], list[str]]:
    """(results JSON names, figure names) opened by the python cells of the notebook source."""
    code = "\n".join(FENCE.findall(text))
    return sorted(set(re.findall(r'"([\w-]+\.json)"', code))), sorted(set(re.findall(r'"([\w-]+\.(?:png|gif))"', code)))


def main() -> None:
    """Rebuild the dataset folder and notebook in dist/kaggle/ from the committed files; stops if any named file is missing."""
    results, figures = filesUsed(SOURCE.read_text())
    data = OUT / "read-the-clip-results"
    if data.exists():
        shutil.rmtree(data)  # only this folder: finished videos live beside it in dist/kaggle/video/
    (data / "figures").mkdir(parents=True)
    for name in results:
        shutil.copy2(ROOT / "results" / name, data / name)
    for name in figures:
        shutil.copy2(ROOT / "results" / "figures" / name, data / "figures" / name)
    shutil.copy2(ROOT / "results" / "coaching-packet.pdf", data / "coaching-packet.pdf")
    shutil.copy2(NOTEBOOK, OUT / NOTEBOOK.name)
    size = sum(f.stat().st_size for f in [*data.rglob("*"), OUT / NOTEBOOK.name] if f.is_file()) / 1e6
    print(f"dist/kaggle: {len(results)} results files, {len(figures)} figures, coaching packet, notebook ({size:.1f} MB)")


if __name__ == "__main__":
    main()
