# Agent instructions and shared path rules

Story: #110

Status: done

## Spec

Every coding agent reads the same check commands and path-scoped rules from `AGENTS.md` and `context/rules/`, so tool-specific folders stay thin symlinks.

- Behaviour:
  - `AGENTS.md` names `./scripts/check.sh` as the command to run before reporting a task done.
  - Path-scoped agent rules live in `context/rules/`, starting with `adr-pairs.md` moved from `.claude/rules/` and `docs.md` moved from the `## Documentation` section of `AGENTS.md`.
  - `.claude/rules` is a relative symlink to `../context/rules`.
  - `AGENTS.md` lists `context/rules/` under `## Context`.
- Out of scope:
  - Changing `CLAUDE.md` (already a symlink to `AGENTS.md`).
  - Adding new path rules beyond moving `adr-pairs.md` and the `## Documentation` section.
  - Implementing `./scripts/check.sh` (#111) or CI workflows (#112).

Success criteria:

- [x] `context/rules/adr-pairs.md` exists with the previous content of `.claude/rules/adr-pairs.md`.
- [x] `.claude/rules` is a git symlink pointing to `../context/rules`, and `.claude/rules/adr-pairs.md` resolves cleanly.
- [x] `AGENTS.md` documents `context/rules/` under `## Context` and `./scripts/check.sh` under `## Workflow`.
- [x] `context/rules/docs.md` holds the former `## Documentation` section of `AGENTS.md` with `paths:` for `docs/**` and `docs-site/**`.
- [x] `CLAUDE.md` still points to `AGENTS.md` and resolves to the updated content.

## Plan

- Stack and architecture:
  - Move `.claude/rules/adr-pairs.md` to `context/rules/adr-pairs.md` and replace `.claude/rules` with symlink `../context/rules`.
  - Move the `## Documentation` section of `AGENTS.md` to `context/rules/docs.md` and point to it under `## Repository`.
  - Edit `AGENTS.md` (`## Context` and `## Workflow`). The docs-site build rule stays in `context/rules/docs.md` only.
- Constraints:
  - Keep `AGENTS.md` short and do not repeat rules from `context/` or `docs/`.
  - Merge after PR #204 (#111) so `./scripts/check.sh` exists on `staging`.
- Decisions:
  - None new.

## Tasks

1. [x] Move `.claude/rules/adr-pairs.md` to `context/rules/adr-pairs.md` and make `.claude/rules` a relative symlink to `../context/rules`.
   Check: `readlink .claude/rules` outputs `../context/rules` and `diff -u context/rules/adr-pairs.md .claude/rules/adr-pairs.md` exits 0.
2. [x] Document `context/rules/` and `./scripts/check.sh` in `AGENTS.md`.
   Check: `readlink CLAUDE.md` outputs `AGENTS.md` and `grep -F './scripts/check.sh' CLAUDE.md` and `grep -F 'context/rules/' CLAUDE.md` both match.
3. [x] Move the `## Documentation` section of `AGENTS.md` to `context/rules/docs.md` with `paths:` for `docs/**` and `docs-site/**`, and point to it from `AGENTS.md`.
   Check: `grep -F 'context/rules/docs.md' AGENTS.md` matches and `grep -c '^## Documentation' AGENTS.md` prints 0.

## Done

The story is done when:

- [x] Every task and its check passes.
- [x] Every success criterion in Spec is met.
- [x] Status at the top is `done`.
