"""Cut a small real-data sample from data/raw into tests/fixtures/sample.

Picks two players per Combine position group who have both Combine tracking
and game snaps, then keeps only their rows: profile, Combine results, career
outcomes, one forty and one position drill from Combine tracking, and their
first few game plays with tracking frames. Standard library only, so it runs
anywhere the raw CSVs are.

Usage: python3 scripts/make_fixtures.py <raw_dir> <out_dir>
"""

import csv
import sys
from pathlib import Path

POSITIONS = ["DB", "DL", "OL", "TE", "WR"]
PLAYERS_PER_POSITION = 2
PLAYS_PER_PLAYER = 3


def readRows(path: Path) -> tuple[list[str], list[dict]]:
    """Return the header and all rows of a small CSV."""
    with path.open(newline="") as f:
        reader = csv.DictReader(f)
        return list(reader.fieldnames or []), list(reader)


def writeRows(path: Path, header: list[str], rows: list[dict]) -> None:
    """Write rows with the original header and quoting style."""
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=header, quoting=csv.QUOTE_MINIMAL)
        writer.writeheader()
        writer.writerows(rows)


def firstPlaysByPlayer(path: Path) -> tuple[list[str], dict[str, list[dict]]]:
    """Map nfl_id to its first few player_play rows, in file order."""
    plays: dict[str, list[dict]] = {}
    with path.open(newline="") as f:
        reader = csv.DictReader(f)
        header = list(reader.fieldnames or [])
        for row in reader:
            kept = plays.setdefault(row["nfl_id"], [])
            if len(kept) < PLAYS_PER_PLAYER:
                kept.append(row)
    return header, plays


def combineDrills(path: Path, candidates: set[str]) -> dict[str, dict[str, set[str]]]:
    """Map nfl_id to drill_type to the event_id/attempt keys seen for it."""
    drills: dict[str, dict[str, set[str]]] = {}
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            if row["nfl_id"] in candidates:
                key = f"{row['event_id']}|{row['attempt']}"
                drills.setdefault(row["nfl_id"], {}).setdefault(row["drill_type"], set()).add(key)
    return drills


def choosePlayers(results: list[dict], plays: dict, drills: dict) -> dict[str, str]:
    """Pick players per position who have a forty, their skill drill and game snaps."""
    chosen: dict[str, str] = {}
    for position in POSITIONS:
        picked = 0
        for row in sorted(results, key=lambda r: int(r["nfl_id"])):
            nflId = row["nfl_id"]
            if row["combine_position"] != position or nflId not in plays:
                continue
            seen = drills.get(nflId, {})
            if "FORTY_YARD_DASH" in seen and f"SKILL_DRILLS_{position}" in seen:
                chosen[nflId] = position
                picked += 1
                if picked == PLAYERS_PER_POSITION:
                    break
    return chosen


def main(rawDir: Path, outDir: Path) -> None:
    """Build the sample and print one line per file written."""
    outDir.mkdir(parents=True, exist_ok=True)

    _, results = readRows(rawDir / "combine_results.csv")
    playHeader, plays = firstPlaysByPlayer(rawDir / "player_play.csv")
    drills = combineDrills(rawDir / "combine_tracking.csv", {r["nfl_id"] for r in results})
    chosen = choosePlayers(results, plays, drills)
    ids = set(chosen)

    for name in ["players.csv", "combine_results.csv", "player_career_successes.csv"]:
        header, rows = readRows(rawDir / name)
        writeRows(outDir / name, header, [r for r in rows if r["nfl_id"] in ids])

    keepEvents = {
        nflId: {
            min(drills[nflId]["FORTY_YARD_DASH"]),
            min(drills[nflId][f"SKILL_DRILLS_{position}"]),
        }
        for nflId, position in chosen.items()
    }
    with (rawDir / "combine_tracking.csv").open(newline="") as f:
        reader = csv.DictReader(f)
        header = list(reader.fieldnames or [])
        rows = [
            r for r in reader
            if r["nfl_id"] in ids and f"{r['event_id']}|{r['attempt']}" in keepEvents[r["nfl_id"]]
        ]
    writeRows(outDir / "combine_tracking.csv", header, rows)

    playRows = [row for nflId in sorted(ids) for row in plays[nflId]]
    writeRows(outDir / "player_play.csv", playHeader, playRows)
    keys = {(r["game_id"], r["play_id"], r["nfl_id"]) for r in playRows}
    gameIds = {r["game_id"] for r in playRows}

    gamesHeader, games = readRows(rawDir / "games.csv")
    writeRows(outDir / "games.csv", gamesHeader, [g for g in games if g["game_id"] in gameIds])

    for season in ["2023", "2024", "2025"]:
        source = rawDir / f"game_tracking_{season}.csv"
        with source.open(newline="") as f:
            reader = csv.DictReader(f)
            header = list(reader.fieldnames or [])
            rows = [r for r in reader if (r["game_id"], r["play_id"], r["nfl_id"]) in keys]
        writeRows(outDir / source.name, header, rows)

    for path in sorted(outDir.glob("*.csv")):
        lines = sum(1 for _ in path.open()) - 1
        print(f"{path.name}: {lines} rows, {path.stat().st_size // 1024} KB")
    print("players:", ", ".join(f"{i} ({p})" for i, p in sorted(chosen.items())))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
