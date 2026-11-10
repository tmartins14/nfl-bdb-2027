"""Checks that the committed real-data sample stays usable and consistent."""

from pathlib import Path

import polars as pl

SAMPLE = Path(__file__).parent / "fixtures" / "sample"
FILES = [
    "players.csv",
    "combine_results.csv",
    "combine_tracking.csv",
    "player_career_successes.csv",
    "player_play.csv",
    "games.csv",
    "game_tracking_2023.csv",
    "game_tracking_2024.csv",
    "game_tracking_2025.csv",
]


def load(name: str) -> pl.DataFrame:
    """Read one sample file the way the analysis code will."""
    return pl.read_csv(SAMPLE / name, null_values="NA", infer_schema_length=None)


def test_every_file_loads_with_rows():
    """Each sample file parses and is not empty."""
    for name in FILES:
        assert load(name).height > 0, name


def test_all_five_position_groups_present():
    """The sample covers every Combine position group in the competition."""
    positions = set(load("combine_results.csv")["combine_position"])
    assert positions == {"DB", "DL", "OL", "TE", "WR"}


def test_tracking_players_are_in_the_profile():
    """Every tracked player, in the Combine and in games, has a players.csv row."""
    ids = set(load("players.csv")["nfl_id"])
    assert set(load("combine_tracking.csv")["nfl_id"]) <= ids
    game_ids = pl.concat(
        [load(f"game_tracking_{s}.csv").select("nfl_id") for s in (2023, 2024, 2025)]
    )
    assert set(game_ids["nfl_id"]) <= ids


def test_game_frames_match_sampled_plays():
    """Game tracking only holds frames for plays listed in player_play.csv."""
    plays = load("player_play.csv").select("game_id", "play_id", "nfl_id").unique()
    frames = pl.concat(
        [
            load(f"game_tracking_{s}.csv").select("game_id", "play_id", "nfl_id")
            for s in (2023, 2024, 2025)
        ]
    ).unique()
    assert frames.join(plays, on=["game_id", "play_id", "nfl_id"], how="anti").height == 0
