# 0011. Module boundaries of the backend

**Status:** accepted (2026-12-07)

## Context

The backend grew fast in Sprint 4. One run now covers extraction and analysis, with checkpoints, a run store and replay. The code that runs a run (the Run API, `RunManager`, `RunPhases`, `RunStore`, replay and the result models) was added to the `extraction/` package, because the extraction came first. That code serves both phases, so `extraction/` now imports `analysis/`, and the Run API reaches past `RunManager` into the analysis session and kit.

The [C4 component diagram](../architecture/c4.md#level-3-components-of-the-backend) shows this. It is the source for this decision (#105, #109). The run orchestrator (#148) needs a clear place before it is built.

## Decision

The backend in `backend/app/` has four parts, and imports go one way:

```text
main.py  ->  run/  ->  extraction/, analysis/  ->  shared modules
```

| Part | What it holds | May import |
| --- | --- | --- |
| `run/` | Run API, `RunManager`, `RunPhases`, `RunStore`, replay, result models, cost sum, work files; later the run orchestrator (#148) | `extraction/`, `analysis/`, shared modules |
| `extraction/` | Skill session, game model proposal, components file model | Shared modules |
| `analysis/` | Analysis kit, analysis session | Shared modules |
| Shared modules | `claude.py`, `settings.py`, `json_types.py`, `workspace.py`, `events.py` (`EventKind`), `guard.py` (the guard of every session), `reader.py` (the reader, ADR 0015) | Other shared modules |

`extraction/` and `analysis/` do not import each other and do not import `run/`. `main.py` and the Run API import only `run/` and the shared modules. For those two, the rule covers direct imports only: the Run API reaches `analysis/` through `RunManager`, and that is allowed. Once #112 adds the check to CI, `import-linter` checks the rules, so a wrong import fails CI and not only review.

## Options

| Option | For | Against |
| --- | --- | --- |
| Keep the current layout | No refactor | Run code stays in `extraction/`; the orchestrator has no clear place; `extraction/` keeps importing `analysis/` |
| A `run/` package with one-way imports (chosen) | Each phase changes on its own; the orchestrator goes into `run/`; a tool checks the boundaries | One refactor PR; one new development dependency |
| Wait for the architecture review (#162) | The review may find deeper modules | The orchestrator (#148) and new code have no rule in the meantime |

## Consequences

- The code does not follow these rules yet. One refactor moves 11 files from `extraction/` to `run/`, and `workspace.py` and `EventKind` to the shared modules. Behaviour does not change.
- `run/` gets its own steering and error types, or passes on those of `analysis/`, so the Run API no longer imports `analysis/`.
- `RunManager` creates its default `ClaudeReader` itself, so `main.py` no longer imports `extraction/`. Today `main.py` imports `ClaudeReader` from the shared `reader.py` (ADR 0015, #176) to build the `RunManager`, which these rules allow.
- `import-linter` is a new development dependency of `backend/`. Its contracts are in `backend/pyproject.toml`. The contracts for `main.py` and the Run API set `allow_indirect_imports = true`, because by default a `forbidden` contract also counts indirect imports. CI runs it from #112 on. Until then, review checks the rules.
- The review in #162 can still change the parts. A change to a boundary needs a new ADR. PR #157 moved the guard, and ADR 0015 moves the reader, from `extraction/` to the shared modules.

## Sources

- Issue #105 (C4 diagrams) and [C4 Model](../architecture/c4.md).
- Issue #109 (repository layout and module boundaries), #148 (run orchestrator) and #162 (architecture review).

The short version for agents is [`context/decisions/0011-module-boundaries.md`](https://github.com/innergames-prototyping/innergames-prototyping/blob/staging/context/decisions/0011-module-boundaries.md).
