# Real-data sample

A small cut of the competition data so cloud agents and CI can build and test against the real schema without the 2.2 GB download. Made by `scripts/make_fixtures.py` from `data/raw`.

- **Players:** 10, two per Combine position group (DB, DL, OL, TE, WR). Each has Combine tracking for one forty and one position drill, and game snaps.
- **Plays:** the first 3 `player_play` rows per player (30), with that player's tracking frames from the matching `game_tracking_<season>.csv`.
- **Other files:** the same players' rows from `players.csv`, `combine_results.csv` and `player_career_successes.csv`, and the matching `games.csv` rows.

Columns and file names match `data/raw` exactly. Missing values are `NA`, as in the source. Tests that need the full dataset are marked `data` and skip without it.

Regenerate: `python3 scripts/make_fixtures.py data/raw tests/fixtures/sample` (about a minute).
