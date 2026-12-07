# 0011. Module boundaries of the backend

Status: accepted (2026-12-07)

## Decision

The backend in `backend/app/` has four parts: `run/`, `extraction/`, `analysis/` and the shared modules. Imports go one way: `run/` to `extraction/` and `analysis/`, and all three to the shared modules.

## Why

- The run code serves both phases but lives in `extraction/`, and `extraction/` imports `analysis/` (C4 component diagram, `docs/architecture/c4.md`).
- With one direction, the run orchestrator (#148) has one place, and a phase changes without changes in the other phase.

## Rules

- `run/`: the Run API, `RunManager`, `RunPhases`, `RunStore`, replay, the result models, the cost sum and the work files. The run orchestrator (#148) goes here.
- `extraction/`: the skill session, the guard, the reader, the game model proposal and the components file model.
- `analysis/`: the analysis kit and the analysis session.
- Shared modules at the top of `app/`: `claude.py`, `settings.py`, `json_types.py`, `workspace.py` (`Workspace`, `ExtractionError`, `save_json`, `refused_files`) and `events.py` (`EventKind`).
- `main.py` imports only `run/` and the shared modules.
- `run/` may import `extraction/`, `analysis/` and the shared modules.
- `extraction/` and `analysis/` import only the shared modules. They do not import each other and do not import `run/`.
- The Run API imports only `run/` and the shared modules. It does not import `extraction/` or `analysis/`.
- Shared modules import only other shared modules.
- The command-line entry points `extraction/__main__.py` and `analysis/__main__.py` follow the rules of their package.
- `import-linter` checks these rules. Do not add an exception to its contracts without a new ADR.

## Consequences

- The code does not follow these rules yet. One refactor moves the files to `run/` and the shared modules, with no change in behaviour.
- `run/` gets its own steering and error types, or passes on those of `analysis/`, so the Run API does not import `analysis/`.
- `import-linter` is a new development dependency of `backend/`. Its contracts are in `backend/pyproject.toml`, and CI runs it (#112).
