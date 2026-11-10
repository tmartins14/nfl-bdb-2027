"""Tests for bowl.results."""

import json

import pytest

from bowl import results


def test_round_trip(monkeypatch, tmp_path):
    """Written data reads back identical, with sorted keys and 2-space indent."""
    monkeypatch.setattr(results, "resultsDir", lambda: tmp_path)
    data = {"b": 1, "a": {"y": [1, 2], "x": 0.5}}
    path = results.writeResults("summary", data)
    assert path == tmp_path / "summary.json"
    text = path.read_text()
    assert json.loads(text) == data
    assert text.index('"a"') < text.index('"b"')
    assert '\n  "a"' in text


@pytest.mark.parametrize("name", ["a/b", "a\\b", "..", "../x", "x..y", ""])
def test_bad_name_raises(monkeypatch, tmp_path, name):
    """Names with separators or '..' are rejected and nothing is written."""
    monkeypatch.setattr(results, "resultsDir", lambda: tmp_path)
    with pytest.raises(ValueError):
        results.writeResults(name, {})
    assert list(tmp_path.iterdir()) == []
