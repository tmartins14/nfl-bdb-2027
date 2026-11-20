"""Shuffled-outcome dry run for the Speed Carry Stage-2 scripts (#11, #12 and the film queue).

SPEED_CARRY_DRYRUN=1 (with SPEED_CARRY_STAGE2 unset) lets a Stage-2 script run on the real data WITHOUT
the lock, but only after the game side has been scrambled by a seeded derangement (no unit keeps its own
outcome). The Combine feature stays with its player, so the Combine-to-game link is destroyed before any
estimate exists. Outputs go ONLY to results/<name>-dry-run.json. The estimates are noise by construction.

There is no dry-run path that skips the scramble: each script gets its game side from a function that
scrambles on the way out (scrambleOutcomes, scrambleWithinGroup, scrambleReps).
"""

import os
from typing import Any

import numpy as np
import polars as pl

from bowl.results import writeResults

DRYRUN_ENV = "SPEED_CARRY_DRYRUN"
STAGE2_ENV = "SPEED_CARRY_STAGE2"
DRYRUN_SEED = 20261120
SUFFIX = "-dry-run"
ALLOWED_OUTPUTS = ("speed-carry-dry-run", "h2h-dry-run", "film-queue-dry-run", "film-queue-cards-dry-run")
STAGE2_NAMES = ("speed-carry", "h2h-stage2", "film-queue", "film-queue-cards")
DRY_LOCK = {"code_commit": "DRY-RUN", "carry_idset_sha256": "DRY-RUN", "h2h_rep_set_sha256": "DRY-RUN",
            "h2h_ge1_rep_set_sha256": "DRY-RUN"}


def isDryRun() -> bool:
    """True when SPEED_CARRY_DRYRUN=1. Refuses if the Stage-2 flag is also set (the two modes never mix)."""
    dry = os.environ.get(DRYRUN_ENV) == "1"
    if dry and os.environ.get(STAGE2_ENV) is not None:
        raise SystemExit(f"refusing: {DRYRUN_ENV}=1 together with {STAGE2_ENV}; unset {STAGE2_ENV} for a dry run")
    return dry


def dryRng(offset: int = 0) -> np.random.Generator:
    return np.random.default_rng(DRYRUN_SEED + offset)


def derangement(n: int, rng: np.random.Generator) -> np.ndarray:
    """Permutation p of range(n) with p[i] != i for all i (n >= 2). Rejection sampling, then a cyclic shift fallback."""
    if n < 2:
        raise ValueError("a derangement needs at least 2 units")
    for _ in range(200):
        p = rng.permutation(n)
        if not np.any(p == np.arange(n)):
            return p
    return np.roll(rng.permutation(n), 1)  # cyclic shift of a permutation: no fixed point


def derangeWithin(groups: np.ndarray, rng: np.random.Generator) -> tuple[np.ndarray, dict[str, Any]]:
    """Index array idx so that unit i receives the row of unit idx[i], derangement inside each group.

    Groups of size 1 cannot be deranged: they keep their row and are counted in the report.
    Returns (idx, report) with report["fixed_points"] counting units whose index was unchanged."""
    groups = np.asarray(groups)
    idx = np.arange(len(groups))
    impossible = 0
    for g in sorted(set(groups.tolist())):
        members = np.flatnonzero(groups == g)
        if len(members) < 2:
            impossible += len(members)
            continue
        idx[members] = members[derangement(len(members), rng)]
    fixed = int(np.sum(idx == np.arange(len(groups))))
    return idx, {"units": int(len(groups)), "fixed_points": fixed, "units_in_singleton_groups": impossible,
                 "derangement_held": fixed == impossible}


def assertDerangement(report: dict[str, Any], where: str) -> dict[str, Any]:
    if report["fixed_points"] != report["units_in_singleton_groups"]:
        raise AssertionError(f"{where}: derangement failed ({report})")
    return report


def scrambleWithinGroup(df: pl.DataFrame, cols: list[str], groupCol: str, rng: np.random.Generator,
                        where: str) -> tuple[pl.DataFrame, dict[str, Any]]:
    """Move the `cols` values of each row to another row of the same group; all other columns stay in place."""
    idx, rep = derangeWithin(df[groupCol].to_numpy(), rng)
    assertDerangement(rep, where)
    return df.with_columns([pl.Series(c, df[c].to_numpy()[idx]) for c in cols]), rep


def scrambleOutcomes(out: pl.DataFrame, positions: dict[int, str], rng: np.random.Generator,
                     where: str) -> tuple[pl.DataFrame, dict[str, Any]]:
    """#11: permute every outcome-derived column (all but nfl_id) across players within position."""
    pos = np.array([positions[int(i)] for i in out["nfl_id"].to_list()])
    tmp = out.with_columns(pl.Series("_pos", pos))
    cols = [c for c in out.columns if c != "nfl_id"]
    res, rep = scrambleWithinGroup(tmp, cols, "_pos", rng, where)
    return res.drop("_pos"), rep


def scrambleReps(playerIds: list[int], positions: dict[int, str], rng: np.random.Generator,
                 where: str) -> tuple[dict[int, int], dict[str, Any]]:
    """Queue: map each player (the owner of the game reps) to a different same-position player (the ghost owner).

    Returns ({rep owner -> ghost owner}, report)."""
    ids = np.array(sorted(set(int(i) for i in playerIds)))
    pos = np.array([positions[int(i)] for i in ids])
    idx, rep = derangeWithin(pos, rng)
    assertDerangement(rep, where)
    return {int(ids[i]): int(ids[idx[i]]) for i in range(len(ids))}, rep


def dryWrite(name: str, data: dict) -> Any:
    """Write a dry-run output; refuses any name that is not on the dry-run allowlist (never a Stage-2 name)."""
    if name in STAGE2_NAMES or not name.endswith(SUFFIX) or name not in ALLOWED_OUTPUTS:
        raise SystemExit(f"refusing: dry-run mode may only write {ALLOWED_OUTPUTS}, not {name!r}")
    return writeResults(name, data)


def outName(stage2Name: str, dry: bool) -> str:
    """Stage-2 filename, or its -dry-run twin in dry-run mode."""
    return stage2Name + SUFFIX if dry else stage2Name
