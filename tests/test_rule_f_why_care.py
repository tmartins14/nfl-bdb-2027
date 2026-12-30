"""Rule F helpers and the Kaggle bundle's file finder."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "notebooks"))

import rule_f_why_care as rf

spec = importlib.util.spec_from_file_location("build_kaggle_bundle", ROOT / "scripts" / "build_kaggle_bundle.py")
bundle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bundle)


def testPartialRRemovesTheThirdVariable():
    """x and y related only through z give about 0; a direct link survives."""
    rng = np.random.default_rng(1)
    z, a, b = rng.standard_normal((3, 4000))
    assert abs(rf.partialR(z + a, z + b, z)) < 0.05
    assert rf.partialR(z + a, z + a, z) == pytest.approx(1.0)


def testSpearmanUsesRanksAndAveragesTies():
    """A monotone curve is 1, and tied values share a rank."""
    x = np.array([1.0, 2.0, 3.0, 4.0])
    assert rf.spearman(x, np.exp(x)) == pytest.approx(1.0)
    assert rf.spearman(x, np.array([1.0, 1.0, 2.0, 2.0])) == pytest.approx(0.8944, abs=1e-4)


def testFilesUsedReadsOnlyPythonCells():
    """Names in prose are ignored; names in code are collected once."""
    text = 'See "prose.json".\n```python\nJ("a.json"); J("a.json"); show("f.png", "g.gif")\n```\n'
    assert bundle.filesUsed(text) == (["a.json"], ["f.png", "g.gif"])


def testEveryFileTheNotebookOpensExists():
    """The Kaggle dataset can't miss a file the notebook reads."""
    results, figures = bundle.filesUsed(bundle.SOURCE.read_text())
    assert results and figures
    assert all((ROOT / "results" / n).exists() for n in results)
    assert all((ROOT / "results" / "figures" / n).exists() for n in figures)


def testWriteupStaysUnderTheLimit():
    """At most 2,000 words, counting tables, captions and image descriptions."""
    assert len((ROOT / "writeup" / "final" / "writeup.md").read_text().split()) <= 2000
