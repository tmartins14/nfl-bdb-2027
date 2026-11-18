"""Shared Stage-2 lock for the Speed Carry pre-registration (tests #11 and #12).

Stage 2 (the Combine-to-game join) runs only when ALL of these hold:
- the env var SPEED_CARRY_STAGE2 is "1";
- docs/prereg/speed-carry.lock exists and every key appears exactly once, as `key: value` lines;
- `code_commit` is an ancestor of HEAD, and notebooks/ and src/ are byte-identical to that commit,
  both in HEAD and in the working tree. This covers every imported module (outcome windows,
  population builders, deployment covariates), not just the two Stage-2 scripts;
- each script's pinned id/rep-set hashes (checked by the caller) match what it rebuilds.

Lock file keys: code_commit, carry_idset_sha256, h2h_rep_set_sha256, h2h_ge1_rep_set_sha256.
Tyler writes and commits the lock file; agents never do.
"""

import os
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
LOCK_FILE = REPO_ROOT / "docs" / "prereg" / "speed-carry.lock"
LOCK_ENV = "SPEED_CARRY_STAGE2"
LOCK_KEYS = ("code_commit", "carry_idset_sha256", "h2h_rep_set_sha256", "h2h_ge1_rep_set_sha256")
LOCKED_PATHS = ("notebooks", "src")


def readLock() -> dict[str, str]:
    """Parse the lock file; refuse on a missing file, a missing key or a duplicated key."""
    if not LOCK_FILE.exists():
        raise SystemExit(f"refusing Stage 2: lock marker {LOCK_FILE} does not exist")
    found: dict[str, str] = {}
    for line in LOCK_FILE.read_text().splitlines():
        if ":" not in line or line.lstrip().startswith("#"):
            continue
        key, value = (part.strip() for part in line.split(":", 1))
        if key in found:
            raise SystemExit(f"refusing Stage 2: key {key} appears more than once in the lock marker")
        found[key] = value
    missing = [k for k in LOCK_KEYS if k not in found]
    if missing:
        raise SystemExit(f"refusing Stage 2: lock marker is missing {missing}")
    return found


def git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(REPO_ROOT), *args], capture_output=True, text=True, check=False)


def assertCodeLocked(commit: str) -> None:
    """Refuse unless notebooks/ and src/ are unchanged since the locked commit."""
    if git("merge-base", "--is-ancestor", commit, "HEAD").returncode != 0:
        raise SystemExit(f"refusing Stage 2: code_commit {commit} is not an ancestor of HEAD")
    if git("diff", "--quiet", commit, "HEAD", "--", *LOCKED_PATHS).returncode != 0:
        raise SystemExit("refusing Stage 2: notebooks/ or src/ changed in commits after code_commit")
    dirty = git("status", "--porcelain", "--", *LOCKED_PATHS).stdout.strip()
    if dirty:
        raise SystemExit("refusing Stage 2: uncommitted changes in notebooks/ or src/")


def requireLocked() -> dict[str, str]:
    """Run every lock check and return the lock values for the caller's hash comparisons."""
    if os.environ.get(LOCK_ENV) != "1":
        raise SystemExit(f"refusing Stage 2: {LOCK_ENV}=1 is not set")
    lock = readLock()
    assertCodeLocked(lock["code_commit"])
    return lock


def requireHash(lock: dict[str, str], key: str, rebuilt: str) -> None:
    """Refuse unless a rebuilt id/rep-set hash equals the pinned one."""
    if lock[key] != rebuilt:
        raise SystemExit(f"refusing Stage 2: rebuilt {key} does not match the lock marker")
