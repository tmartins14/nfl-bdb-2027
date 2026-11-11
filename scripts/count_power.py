"""Count Combine and regular-season facts per combine position. Counts only; no statistics."""

import polars as pl

from bowl.paths import rawDataDir
from bowl.results import writeResults

NULL_VALUES = ["NA", ""]
RESULTS_NAME = "phase-b-counts"
PLAY_COLUMNS = [
    "route_ran",
    "player_get_off",
    "coverage_assignment",
    "pressure_allowed",
    "rush_yards",
]
NOTES = (
    "Files in rawDataDir(): combine_results.csv (draft_year, nfl_id, combine_position, ngs_athleticism_score); "
    "players.csv (nfl_id, draft_overall_pick, left-joined on nfl_id); combine_tracking.csv (nfl_id, draft_year, "
    "drill_name, attempt; only these four columns read; rows with null nfl_id or drill_name dropped); "
    "player_play.csv (game_id, nfl_id, route_ran, player_get_off, coverage_assignment, pressure_allowed, rush_yards), "
    "inner-joined to games.csv (game_id, season, season_type) with season_type == REG. "
    "NA and empty strings read as null. Population is combine_results players; players missing from it are excluded. "
    "Group key is combine_position; a null position is kept as the group 'null'. "
    "n_combine = rows in combine_results. n_with_ngs_athleticism = non-null ngs_athleticism_score. "
    "n_drafted = non-null draft_overall_pick. by_draft_year = counts of combine_results.draft_year. "
    "drills: n_players = distinct nfl_id with a combine_tracking row for that drill_name; "
    "n_players_ge_2_attempts = players whose distinct non-null attempt count for that drill is >= 2. "
    "Plays = rows of player_play joined to REG games (one row per player-play assumed, not checked). "
    "n_any_reg_play = players with >= 1 REG play (players with zero REG plays count as 0 in all threshold counts). "
    "median_reg_plays_per_player = median REG play count over players with >= 1 REG play. "
    "n_ge_100_reg_plays = players with >= 100 REG plays. "
    "n_ge_50_routes = players with >= 50 REG plays where route_ran is non-null; "
    "n_ge_50_pass_rushes = player_get_off non-null, >= 50; "
    "n_ge_50_coverage = coverage_assignment non-null, >= 50; "
    "n_ge_50_pass_block = pressure_allowed non-null, >= 50; "
    "n_ge_30_rushes = rush_yards non-null, >= 30. "
    "reg_seasons = distinct players with >= 1 REG play per season. "
    "forty_drill_names = distinct drill_name values in combine_tracking whose upper-cased text contains '40' or 'FORTY' "
    "(literal match). n_tracked_forty_and_ge_100_reg_plays = players with any matched forty drill row AND >= 100 REG plays. "
    "drill_names = every distinct non-null drill_name in combine_tracking."
)
DRILL_MERGE = {
    "LINE": "LINE_DRILL",
    "OVER_SHOULDER_ADJUST": "OVER_THE_SHOULDER_ADJUST",
    "PASS_PRO-MIRROR_DRILL": "PASS_PRO_MIRROR_DRILL",
    "SPEED_OUT_LEFT": "SPEED_OUT_ROUTE_LEFT",
}
DB_DRILL_TYPE = "SKILL_DRILLS_DB"
NOTES_PHASE_C = (
    "Added keys (Phase C stage 1). Existing keys above are unchanged. "
    "drafted_drill_players = per combine_position and drill_name (merged via drill_merge_map), distinct nfl_id "
    "with non-null draft_overall_pick and >= 1 tracked row for that drill. "
    "value_tabulations = counts per value (null kept as 'null') of coverage_assignment and pressure_allowed, "
    "per combine_position, over REG plays only (same population as the existing counts). "
    "player_play_key_check = all player_play rows (not REG-only) grouped on (game_id, play_id, nfl_id). "
    "drill_merge_map = the merge used. drill_merge_overlap_players = per merged name, players with more than one "
    "original spelling in combine_tracking (their attempt numbers may collide after merging). "
    "drills_merged = drill counts as in 'groups.*.drills' but on merged names. "
    "draft_year_by_season_players = distinct players with >= 1 REG play, by combine_results.draft_year and season. "
    "drill_durations_s = per merged drill and tracking draft_year: each attempt's span = max(time) - min(time) "
    "over rows grouped on (event_id, nfl_id, drill_name, attempt), in seconds; median, p25, p75 (linear) and "
    "n_attempts and n_zero_span (attempts with a single timestamp, span 0). is_db = any row with drill_type SKILL_DRILLS_DB."
)


def scanCsv(name: str) -> pl.LazyFrame:
    """Lazily scan ``<rawDataDir()>/<name>.csv`` with "NA" and empty strings read as null."""
    return pl.scan_csv(
        rawDataDir() / f"{name}.csv", null_values=NULL_VALUES, infer_schema_length=None
    )


def checkUnique(frame: pl.DataFrame, column: str, label: str) -> None:
    """Raise ValueError if ``column`` in ``frame`` has duplicate values."""
    if frame[column].n_unique() != frame.height:
        raise ValueError(f"{label}.{column} is not unique")


def loadCombinePlayers() -> pl.DataFrame:
    """Return one row per combine player with position, draft year, and NGS and draft flags."""
    combine = (
        scanCsv("combine_results")
        .select("nfl_id", "draft_year", "combine_position", "ngs_athleticism_score")
        .collect()
    )
    players = scanCsv("players").select("nfl_id", "draft_overall_pick").collect()
    checkUnique(combine, "nfl_id", "combine_results")
    checkUnique(players, "nfl_id", "players")
    return combine.join(players, on="nfl_id", how="left").with_columns(
        pl.col("combine_position").fill_null("null"),
        pl.col("ngs_athleticism_score").is_not_null().alias("hasNgs"),
        pl.col("draft_overall_pick").is_not_null().alias("isDrafted"),
    )


def loadTracking() -> pl.DataFrame:
    """Return combine_tracking rows with nfl_id, draft_year, drill_name and attempt, nulls in keys dropped."""
    return (
        scanCsv("combine_tracking")
        .select("nfl_id", "draft_year", "drill_name", "attempt")
        .filter(pl.col("nfl_id").is_not_null() & pl.col("drill_name").is_not_null())
        .collect()
    )


def fortyMask() -> pl.Expr:
    """Return a boolean expression true where drill_name contains '40' or 'FORTY' (case-insensitive)."""
    upper = pl.col("drill_name").str.to_uppercase()
    return upper.str.contains("40", literal=True) | upper.str.contains("FORTY", literal=True)


def loadRegPlays() -> pl.DataFrame:
    """Return player_play rows joined to regular-season games, keeping only the needed columns."""
    games = scanCsv("games").select("game_id", "season", "season_type").collect()
    checkUnique(games, "game_id", "games")
    regGames = games.filter(pl.col("season_type") == "REG").lazy()
    return (
        scanCsv("player_play")
        .select("game_id", "nfl_id", *PLAY_COLUMNS)
        .filter(pl.col("nfl_id").is_not_null())
        .join(regGames, on="game_id", how="inner")
        .collect()
    )


def combineCounts(players: pl.DataFrame) -> pl.DataFrame:
    """Return per-position combine, NGS and draft counts."""
    return players.group_by("combine_position").agg(
        pl.len().alias("n_combine"),
        pl.col("hasNgs").sum().alias("n_with_ngs_athleticism"),
        pl.col("isDrafted").sum().alias("n_drafted"),
    )


def draftYearCounts(players: pl.DataFrame) -> dict[str, dict[str, int]]:
    """Return per-position player counts keyed by draft_year string."""
    rows = (
        players.group_by(["combine_position", "draft_year"])
        .agg(pl.len().alias("n"))
        .sort(["combine_position", "draft_year"])
        .iter_rows(named=True)
    )
    out: dict[str, dict[str, int]] = {}
    for row in rows:
        out.setdefault(row["combine_position"], {})[str(row["draft_year"])] = row["n"]
    return out


def drillCounts(
    players: pl.DataFrame, tracking: pl.DataFrame
) -> dict[str, dict[str, dict[str, int]]]:
    """Return per-position, per-drill player counts and players with 2 or more distinct attempts."""
    tracked = tracking.join(players.select("nfl_id", "combine_position"), on="nfl_id", how="inner")
    perPlayer = tracked.group_by(["combine_position", "drill_name", "nfl_id"]).agg(
        pl.col("attempt").drop_nulls().n_unique().alias("n_attempts"),
    )
    counts = perPlayer.group_by(["combine_position", "drill_name"]).agg(
        pl.len().alias("n_players"),
        (pl.col("n_attempts") >= 2).sum().alias("n_players_ge_2_attempts"),
    )
    out: dict[str, dict[str, dict[str, int]]] = {}
    for row in counts.iter_rows(named=True):
        out.setdefault(row["combine_position"], {})[row["drill_name"]] = {
            "n_players": row["n_players"],
            "n_players_ge_2_attempts": row["n_players_ge_2_attempts"],
        }
    return out


def playerRegCounts(
    players: pl.DataFrame, plays: pl.DataFrame, tracking: pl.DataFrame
) -> pl.DataFrame:
    """Return one row per combine player with REG play counts and a forty-drill flag."""
    perPlayer = plays.group_by("nfl_id").agg(
        pl.len().alias("n_reg_plays"),
        pl.col("route_ran").is_not_null().sum().alias("n_routes"),
        pl.col("player_get_off").is_not_null().sum().alias("n_pass_rushes"),
        pl.col("coverage_assignment").is_not_null().sum().alias("n_coverage"),
        pl.col("pressure_allowed").is_not_null().sum().alias("n_pass_block"),
        pl.col("rush_yards").is_not_null().sum().alias("n_rushes"),
    )
    countCols = [
        "n_reg_plays",
        "n_routes",
        "n_pass_rushes",
        "n_coverage",
        "n_pass_block",
        "n_rushes",
    ]
    base = (
        players.select("nfl_id", "combine_position")
        .join(perPlayer, on="nfl_id", how="left")
        .with_columns(pl.col(countCols).fill_null(0))
    )
    fortyPlayers = (
        tracking.filter(fortyMask())
        .select("nfl_id")
        .unique()
        .with_columns(pl.lit(True).alias("hasForty"))
    )
    return base.join(fortyPlayers, on="nfl_id", how="left").with_columns(
        pl.col("hasForty").fill_null(False)
    )


def regSummary(base: pl.DataFrame) -> pl.DataFrame:
    """Return per-position regular-season counts from the per-player table."""
    return base.group_by("combine_position").agg(
        (pl.col("n_reg_plays") > 0).sum().alias("n_any_reg_play"),
        pl.col("n_reg_plays")
        .filter(pl.col("n_reg_plays") > 0)
        .median()
        .alias("median_reg_plays_per_player"),
        (pl.col("n_reg_plays") >= 100).sum().alias("n_ge_100_reg_plays"),
        (pl.col("n_routes") >= 50).sum().alias("n_ge_50_routes"),
        (pl.col("n_pass_rushes") >= 50).sum().alias("n_ge_50_pass_rushes"),
        (pl.col("n_coverage") >= 50).sum().alias("n_ge_50_coverage"),
        (pl.col("n_pass_block") >= 50).sum().alias("n_ge_50_pass_block"),
        (pl.col("n_rushes") >= 30).sum().alias("n_ge_30_rushes"),
        (pl.col("hasForty") & (pl.col("n_reg_plays") >= 100))
        .sum()
        .alias("n_tracked_forty_and_ge_100_reg_plays"),
    )


def seasonCounts(players: pl.DataFrame, plays: pl.DataFrame) -> dict[str, dict[str, int]]:
    """Return per-position distinct REG player counts keyed by season string."""
    rows = (
        plays.select("nfl_id", "season")
        .unique()
        .join(players.select("nfl_id", "combine_position"), on="nfl_id", how="inner")
        .group_by(["combine_position", "season"])
        .agg(pl.len().alias("n"))
        .sort(["combine_position", "season"])
        .iter_rows(named=True)
    )
    out: dict[str, dict[str, int]] = {}
    for row in rows:
        out.setdefault(row["combine_position"], {})[str(row["season"])] = row["n"]
    return out


def mergeDrillName() -> pl.Expr:
    """Return an expression mapping drill_name spellings to their canonical names per DRILL_MERGE."""
    return pl.col("drill_name").replace(DRILL_MERGE)


def loadTrackingTimes() -> pl.DataFrame:
    """Return combine_tracking rows with timestamps, drill_type and merged drill_name, nulls in keys dropped."""
    return (
        scanCsv("combine_tracking")
        .select("event_id", "nfl_id", "draft_year", "drill_type", "drill_name", "attempt", "time")
        .filter(
            pl.col("nfl_id").is_not_null()
            & pl.col("drill_name").is_not_null()
            & pl.col("attempt").is_not_null()
        )
        .with_columns(
            mergeDrillName(),
            pl.col("time").str.to_datetime(format="%Y-%m-%dT%H:%M:%S%.f"),
        )
        .collect()
    )


def draftedDrillCounts(players: pl.DataFrame, tracking: pl.DataFrame) -> dict[str, dict[str, int]]:
    """Return per-position, per-drill distinct drafted player counts with the drill tracked."""
    drafted = players.filter(pl.col("isDrafted")).select("nfl_id", "combine_position")
    counts = (
        tracking.select("nfl_id", "drill_name")
        .unique()
        .join(drafted, on="nfl_id", how="inner")
        .group_by(["combine_position", "drill_name"])
        .agg(pl.col("nfl_id").n_unique().alias("n"))
        .sort(["combine_position", "drill_name"])
    )
    out: dict[str, dict[str, int]] = {}
    for row in counts.iter_rows(named=True):
        out.setdefault(row["combine_position"], {})[row["drill_name"]] = row["n"]
    return out


def valueTabulations(
    players: pl.DataFrame, plays: pl.DataFrame
) -> dict[str, dict[str, dict[str, int]]]:
    """Return per-column, per-position counts of each value (null kept as 'null') over REG plays."""
    positions = players.select("nfl_id", "combine_position")
    joined = plays.select("nfl_id", "coverage_assignment", "pressure_allowed").join(
        positions, on="nfl_id", how="inner"
    )
    out: dict[str, dict[str, dict[str, int]]] = {}
    for column in ["coverage_assignment", "pressure_allowed"]:
        rows = (
            joined.with_columns(pl.col(column).cast(pl.String).fill_null("null").alias("value"))
            .group_by(["combine_position", "value"])
            .agg(pl.len().alias("n"))
            .sort(["combine_position", "value"])
            .iter_rows(named=True)
        )
        table: dict[str, dict[str, int]] = {}
        for row in rows:
            table.setdefault(row["combine_position"], {})[row["value"]] = row["n"]
        out[column] = table
    return out


def playerPlayKeyCheck() -> dict[str, int | bool]:
    """Return row and duplicate-key counts for player_play on (game_id, play_id, nfl_id)."""
    keys = scanCsv("player_play").select("game_id", "play_id", "nfl_id").collect()
    counts = keys.group_by(["game_id", "play_id", "nfl_id"]).agg(pl.len().alias("n"))
    dup = counts.filter(pl.col("n") > 1)
    excess = int(dup["n"].sum() - dup.height) if dup.height else 0
    return {
        "n_rows": keys.height,
        "n_distinct_keys": counts.height,
        "n_duplicate_keys": dup.height,
        "n_excess_rows": excess,
        "n_null_nfl_id": keys["nfl_id"].null_count(),
        "one_row_per_key": dup.height == 0,
    }


def mergeOverlapCounts(tracking: pl.DataFrame) -> dict[str, int]:
    """Return, per merged drill name, players with more than one original spelling in combine_tracking."""
    overlap = (
        tracking.with_columns(mergeDrillName().alias("merged"))
        .group_by(["merged", "nfl_id"])
        .agg(pl.col("drill_name").n_unique().alias("n_names"))
        .filter(pl.col("n_names") > 1)
        .group_by("merged")
        .agg(pl.len().alias("n"))
        .sort("merged")
    )
    return {row["merged"]: row["n"] for row in overlap.iter_rows(named=True)}


def draftYearSeasonCounts(players: pl.DataFrame, plays: pl.DataFrame) -> dict[str, dict[str, int]]:
    """Return distinct REG player counts keyed by combine draft_year, then season."""
    rows = (
        plays.select("nfl_id", "season")
        .unique()
        .join(players.select("nfl_id", "draft_year"), on="nfl_id", how="inner")
        .group_by(["draft_year", "season"])
        .agg(pl.len().alias("n"))
        .sort(["draft_year", "season"])
        .iter_rows(named=True)
    )
    out: dict[str, dict[str, int]] = {}
    for row in rows:
        out.setdefault(str(row["draft_year"]), {})[str(row["season"])] = row["n"]
    return out


def drillDurations(timed: pl.DataFrame) -> dict[str, dict[str, object]]:
    """Return per merged drill and tracking draft_year: attempt span quantiles in seconds."""
    spans = timed.group_by(
        ["event_id", "nfl_id", "draft_year", "drill_type", "drill_name", "attempt"]
    ).agg(
        ((pl.col("time").max() - pl.col("time").min()).dt.total_milliseconds() / 1000).alias(
            "span_s"
        )
    )
    summary = (
        spans.group_by(["drill_name", "draft_year", "drill_type"])
        .agg(
            pl.len().alias("n_attempts"),
            pl.col("span_s").median().alias("median_s"),
            pl.col("span_s").quantile(0.25, interpolation="linear").alias("p25_s"),
            pl.col("span_s").quantile(0.75, interpolation="linear").alias("p75_s"),
            (pl.col("span_s") == 0).sum().alias("n_zero_span"),
        )
        .sort(["drill_name", "draft_year", "drill_type"])
    )
    out: dict[str, dict[str, object]] = {}
    for row in summary.iter_rows(named=True):
        entry = out.setdefault(row["drill_name"], {"drill_types": [], "is_db": False, "by_draft_year": {}})
        if row["drill_type"] not in entry["drill_types"]:
            entry["drill_types"].append(row["drill_type"])
        entry["is_db"] = entry["is_db"] or row["drill_type"] == DB_DRILL_TYPE
        entry["by_draft_year"][str(row["draft_year"])] = {
            "n_attempts": row["n_attempts"],
            "median_s": row["median_s"],
            "p25_s": row["p25_s"],
            "p75_s": row["p75_s"],
            "n_zero_span": row["n_zero_span"],
        }
    return out


def buildGroups(
    players: pl.DataFrame,
    tracking: pl.DataFrame,
    plays: pl.DataFrame,
) -> dict[str, dict[str, object]]:
    """Assemble the per-position result dictionaries."""
    years = draftYearCounts(players)
    drills = drillCounts(players, tracking)
    seasons = seasonCounts(players, plays)
    base = playerRegCounts(players, plays, tracking)
    summary = combineCounts(players).join(regSummary(base), on="combine_position", how="left")
    groups: dict[str, dict[str, object]] = {}
    for row in summary.sort("combine_position").iter_rows(named=True):
        pos = row["combine_position"]
        entry: dict[str, object] = {k: v for k, v in row.items() if k != "combine_position"}
        entry["by_draft_year"] = years.get(pos, {})
        entry["drills"] = drills.get(pos, {})
        entry["reg_seasons"] = seasons.get(pos, {})
        groups[pos] = entry
    return groups


def main() -> None:
    """Run every count, write results/phase-b-counts.json, and print a short confirmation."""
    players = loadCombinePlayers()
    tracking = loadTracking()
    plays = loadRegPlays()
    groups = buildGroups(players, tracking, plays)
    drillNames = tracking["drill_name"].unique().sort().to_list()
    fortyNames = tracking.filter(fortyMask())["drill_name"].unique().sort().to_list()
    trackingMerged = tracking.with_columns(mergeDrillName())
    keyCheck = playerPlayKeyCheck()
    data = {
        "groups": groups,
        "drill_names": drillNames,
        "forty_drill_names": fortyNames,
        "notes": NOTES,
        "drafted_drill_players": draftedDrillCounts(players, trackingMerged),
        "value_tabulations": valueTabulations(players, plays),
        "player_play_key_check": keyCheck,
        "drill_merge_map": DRILL_MERGE,
        "drill_merge_overlap_players": mergeOverlapCounts(tracking),
        "drills_merged": drillCounts(players, trackingMerged),
        "draft_year_by_season_players": draftYearSeasonCounts(players, plays),
        "drill_durations_s": drillDurations(loadTrackingTimes()),
        "notes_phase_c": NOTES_PHASE_C,
    }
    path = writeResults(RESULTS_NAME, data)
    print(f"wrote {path}")
    print(f"groups: {len(groups)}, drill_names: {len(drillNames)}, forty_drill_names: {fortyNames}")
    print(f"player_play duplicate keys: {keyCheck['n_duplicate_keys']}, excess rows: {keyCheck['n_excess_rows']}")


if __name__ == "__main__":
    main()
