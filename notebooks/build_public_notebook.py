"""Build the public Kaggle notebook (the technical packet) from writeup/final/technical.md.

Markdown becomes markdown cells; each ```python fence becomes a code cell. Writes
writeup/final/the-pacer-technical.ipynb (nbformat 4, no outputs). Tyler uploads it; nothing here publishes.
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "writeup" / "final" / "technical.md"
OUT = ROOT / "writeup" / "final" / "the-pacer-technical.ipynb"
FENCE = re.compile(r"```python\n(.*?)```", re.S)


def splitCells(text: str) -> list[tuple[str, str]]:
    """(kind, source) pairs in document order; kind is 'markdown' or 'code'. Empty markdown runs are dropped."""
    cells: list[tuple[str, str]] = []
    pos = 0
    for m in FENCE.finditer(text):
        md = text[pos : m.start()].strip()
        if md:
            cells.append(("markdown", md))
        cells.append(("code", m.group(1).rstrip()))
        pos = m.end()
    tail = text[pos:].strip()
    if tail:
        cells.append(("markdown", tail))
    return cells


def toNotebook(cells: list[tuple[str, str]]) -> dict:
    """An nbformat-4 notebook dict with the given cells and a Python 3 kernel."""
    def cell(kind: str, src: str) -> dict:
        lines = src.splitlines(keepends=True)
        base = {"cell_type": kind, "metadata": {}, "source": lines}
        return base | ({"execution_count": None, "outputs": []} if kind == "code" else {})

    return {
        "cells": [cell(k, s) for k, s in cells],
        "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                     "language_info": {"name": "python"}},
        "nbformat": 4,
        "nbformat_minor": 5,
    }


def main() -> None:
    cells = splitCells(SRC.read_text())
    OUT.write_text(json.dumps(toNotebook(cells), indent=1) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)}: {sum(k == 'code' for k, _ in cells)} code, {sum(k == 'markdown' for k, _ in cells)} markdown cells")


if __name__ == "__main__":
    main()
