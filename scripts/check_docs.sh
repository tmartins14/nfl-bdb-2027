#!/usr/bin/env bash
# check_docs.sh — documentation and lint gate for nfl-bdb-2027.
#
# Exit 2 with reasons on stderr if anything fails, exit 0 when clean.
# Callers: Claude Code Stop hook, CI.
#   1. Docstrings at 100% on src/bowl (interrogate)
#   2. ruff lint on src/, tests/, scripts/
#   3. Every file in docs/task-history/ other than TEMPLATE.md has frontmatter

set -uo pipefail
shopt -s nullglob
err() { printf '%s\n' "$*" >&2; }
fail=0

if ! command -v uv >/dev/null 2>&1; then
  err "✗ 'uv' not found — cannot run interrogate or ruff"
  exit 2
fi

uv sync --frozen --quiet 1>&2 || { err "✗ uv sync failed"; exit 2; }

if ! uv run interrogate -q --fail-under 100 src/bowl; then
  err "✗ Docstrings below 100% in src/bowl  (detail: uv run interrogate -v src/bowl)"
  fail=1
fi

if ! uv run ruff check src tests scripts 1>&2; then
  err "✗ ruff found problems  (fix: uv run ruff check --fix src tests scripts)"
  fail=1
fi

for doc in docs/task-history/*.md; do
  [ "$(basename "$doc")" = "TEMPLATE.md" ] && continue
  if [ "$(head -n 1 "$doc")" != "---" ]; then
    err "✗ $doc has no frontmatter (copy docs/task-history/TEMPLATE.md)"
    fail=1
  fi
done

if [ "$fail" -ne 0 ]; then
  err ""
  err "Docs gate failed — fix the problems above before finishing."
  exit 2
fi

echo "✓ Docs gate passed."
exit 0
