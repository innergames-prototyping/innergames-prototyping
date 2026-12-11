# Sessions keep the built-in agents

Story: #167

Status: done

## Spec

Every Claude session the backend starts keeps the built-in agents, also when the backend itself runs with `CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS=1`. The extraction skill's handover subagent (`general-purpose`) then still runs.

- Out of scope: an own agent definition, changes to `SKILL.md`, clearing other inherited variables.

Success criteria:

- [x] The skill session, a reader call and the analysis session have `CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS` set to `"0"` in `env`.
- [x] With the variable at `1` in the process environment, the environment the SDK starts the CLI with has `"0"`; `ANTHROPIC_API_KEY` still passes.
- [x] The skill session keeps `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS=1`.

## Plan

Add the variable to `ISOLATED_ENV` in `backend/app/claude.py`. The skill and analysis sessions build on that dict. Tests in `backend/tests/test_claude.py`.

## Tasks

1. [x] Add the variable to `ISOLATED_ENV`.
   Check: `uv run pytest tests/test_claude.py`

## Done

- [x] The full backend suite and ruff pass.
