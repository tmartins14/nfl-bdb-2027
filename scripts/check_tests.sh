#!/usr/bin/env bash
# check_tests.sh — test gate for nfl-bdb-2027.
#
# Exit 2 with reasons on stderr if any test fails, exit 0 when green.
# Callers: Claude Code Stop hook, CI. Tests marked "data" skip themselves
# when the competition data is not downloaded.

set -uo pipefail
err() { printf '%s\n' "$*" >&2; }

if ! command -v uv >/dev/null 2>&1; then
  err "✗ 'uv' not found — cannot run pytest"
  exit 2
fi

uv sync --frozen --quiet 1>&2 || { err "✗ uv sync failed"; exit 2; }

if ! uv run pytest -q; then
  err "✗ Python tests failed  (detail: uv run pytest -v)"
  err ""
  err "Test gate failed — fix the failing tests above before finishing."
  exit 2
fi

echo "✓ Test gate passed."
exit 0
