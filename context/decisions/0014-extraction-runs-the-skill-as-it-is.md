# 0014. The extraction runs the skill as it is

Status: proposed (2026-11-30)

## Decision

The backend runs the `extract-game-components` skill in `.claude/skills/` unchanged, in an Agent SDK session. The `claude -p` calls of its `extract.py` are an exception to ADR 0013.

## Why

- The port of the skill lagged it by ten optimizer generations; one implementation can't lag.
- The skill's tests and the optimizer cover the skill as it is, not a fork of it.

## Rules

- Do not change the files in `.claude/skills/extract-game-components/` from the backend. Update them as a copy of the skill.
- The exception covers `extract.py` only. Start every other Claude call through the Agent SDK with `backend/app/claude.py`.
- Keep the `PreToolUse` guard in `skill.py` that denies tool calls outside the run's `work/skill/`: the session works on uploaded PDFs, and the API serves every file in the run folder. It is the one addition to the setup of `run.sh`.

## Consequences

- `claude` and `nix-shell` must be on the PATH.
- The skill picks the models of its own calls (Haiku, Sonnet), not `settings.py`.
- The cost of the skill's calls is read from the files `extract.py` writes.
