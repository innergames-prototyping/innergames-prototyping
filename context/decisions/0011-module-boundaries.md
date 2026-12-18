# 0011. Module boundaries of the backend

Status: accepted (2026-12-07)

## Decision

The backend in `backend/app/` has four parts: `run/`, `extraction/`, `analysis/` and the shared modules. Imports go one way: `run/` to `extraction/` and `analysis/`, and all three to the shared modules.

## Why

- The run code serves both phases but lives in `extraction/`, and `extraction/` imports `analysis/` (C4 component diagram, `docs/architecture/c4.md`).
- With one direction, the Supervisor (#148, ADR 0008) has one place, and a phase changes without changes in the other phase.

## Rules

- `run/`: the Run API, `RunManager`, `RunSteps`, the run store, replay, the result models, the cost sum and the work files. The Supervisor (#148, ADR 0008) goes here.
- `extraction/`: the skill session, the game model proposal and the components file model.
- `analysis/`: the analysis kit and the analysis session.
- Shared modules at the top of `app/`: `claude.py`, `settings.py`, `json_types.py`, `workspace.py` (`Workspace`, `ExtractionError`, `save_json`, `refused_files`), `events.py` (`EventKind`), `guard.py` (the `PreToolUse` guard of every session) and `reader.py` (the reader, ADR 0015).
- `main.py` imports only `run/` and the shared modules. This rule covers direct imports only.
- `run/` may import `extraction/`, `analysis/` and the shared modules.
- `extraction/` and `analysis/` import only the shared modules. They do not import each other and do not import `run/`.
- The Run API imports only `run/` and the shared modules. It does not import `extraction/` or `analysis/`. This rule covers direct imports only: through `RunManager` the Run API reaches `analysis/`, and that is allowed.
- Shared modules import only other shared modules.
- The command-line entry points `extraction/__main__.py` and `analysis/__main__.py` follow the rules of their package.
- `import-linter` checks these rules once #112 runs it in CI. Until then, review checks them. Do not add an exception to its contracts without a new ADR.

## Consequences

- The code does not follow these rules yet. One refactor moves the files to `run/` and the shared modules, with no change in behaviour.
- `run/` gets its own steering and error types, or passes on those of `analysis/`, so the Run API does not import `analysis/`.
- `RunManager` creates its default `ClaudeReader` itself, so `main.py` does not import `extraction/`. Today `main.py` imports `ClaudeReader` from the shared `reader.py` (ADR 0015, #176), which these rules allow.
- `import-linter` is a new development dependency of `backend/`. Its contracts are in `backend/pyproject.toml`. The contracts for `main.py` and the Run API set `allow_indirect_imports = true`; a `forbidden` contract counts indirect imports by default. CI runs it (#112).
