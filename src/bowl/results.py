"""Write small analysis outputs to the committed results/ folder."""

import json
from pathlib import Path

from bowl.paths import resultsDir


def writeResults(name: str, data: dict) -> Path:
    """Write ``data`` as pretty JSON to ``results/<name>.json`` and return the path.

    The JSON uses sorted keys and a 2-space indent. Raises ValueError if
    ``name`` is empty, contains a path separator, or contains "..".
    """
    if not name or "/" in name or "\\" in name or ".." in name:
        raise ValueError(f"Invalid results name: {name!r}")
    path = resultsDir() / f"{name}.json"
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
    return path
