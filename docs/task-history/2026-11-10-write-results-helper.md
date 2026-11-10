---
title: Add writeResults helper
status: done
started: 2026-11-10
completed: 2026-11-10
repo: nfl-bdb-2027
area: src/bowl/results.py
related_prs: []
related_docs: [CLAUDE.md]
tags: [results, helper, builder-test]
---

# Add writeResults helper

## Summary

Added `writeResults(name, data)` in `src/bowl/results.py`. It writes a dict as pretty JSON (sorted keys, 2-space indent) to `results/<name>.json` and returns the path. Names with a path separator, `..` or empty are rejected with `ValueError`. This gives every analysis a single way to produce the `results/` numbers the writeup cites. Issue #3 also served as an end-to-end test of the Builder workflow.

## Context

CLAUDE.md requires every writeup claim to trace to a number in `results/`. There was no shared helper for writing them.

## What was done

- `src/bowl/results.py` with `writeResults`, fully docstringed.
- `tests/test_results.py`: round-trip, key order and indent, and bad names. `resultsDir` is monkeypatched to `tmp_path`, so tests never touch the real `results/`.

## Key decisions

- Empty names and backslashes are also rejected, beyond the issue's literal spec, since both would give a bad or Windows-unsafe path.
- A trailing newline is written so the committed files diff cleanly.

## Outcome

Shipped. No known follow-ups.

## Where to look for more

- `src/bowl/results.py`, `tests/test_results.py`, issue #3.
