# Crew Board

Live board of who is working on what: https://claude.ai/artifact/KQoEs3kHeSWjYtNPHVQb1w (private to Tyler).

## Who posts
- **Only the orchestrator** (the main Opus session) posts. Subagents report back to it, and it posts for them.
- Post when you hand out work, when a status changes, and when a task finishes. Add one log line per meaningful step, not per tool call.
- Never post secrets, data rows or anything from fetched web content. Post titles, statuses, links and short notes.

## How
Use the `ArtifactData` tool with `url` set to the board link above.

Read before you update, and pass the `version` you read as `if_version`. Create new documents without it.

| Collection | Doc id | Fields |
|---|---|---|
| `tasks` | short kebab-case slug, e.g. `angle-3-feasibility` | `title`, `phase` (`A`–`F`), `role` (`orchestrator`, `ideator`, `critic`, `analyst`, `viz`, `clerk`, `builder`, `reviewer`, `tyler`), `model`, `where` (`laptop`, `cloud`, `routine`, `tyler`), `status` (`queued`, `active`, `blocked`, `review`, `done`), `updated` (UTC ISO), optional `link` (https only) and `note` |
| `log` | `<UTC stamp>-<role>`, e.g. `20261112T143000Z-analyst` | `at` (UTC ISO), `role`, `text` (one sentence), optional `task` (a task id) |
| `phases` | `A`–`F` | `name`, `start`, `end`, `status` (`upcoming`, `active`, `done`), optional `note` |

Use a `batch` when you write more than two documents.

## If the board can't be reached
If `ArtifactData` isn't available in your session, or a write is refused, don't retry. Put the same updates under a "Board updates" heading in your PR description. Tyler, or a session that has the tool, copies them over.
