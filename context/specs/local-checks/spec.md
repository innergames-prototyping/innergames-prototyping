# Local checks, strict mypy and pre-commit hook

Story: #111

Status: done

## Spec

Every contributor and coding agent runs the same set of checks with one command before opening a pull request, and the pre-commit hook runs those checks before each commit.

- Behaviour:
  - Running `./scripts/check.sh` from anywhere in the repository checks that `context/decisions/` and `docs/decisions/` hold the same ADR files (`docs/decisions/meta.json` excepted), checks that the backend lock file matches `pyproject.toml`, runs the Python linter, checks formatting, runs strict type checking on `backend/app/`, and runs the backend test suite.
  - The pre-commit hook blocks game PDFs and `.env` files first, then runs `./scripts/check.sh`. When `uv` or Ruff cannot run on the machine, the hook warns and skips the script, so that the file guard never needs `--no-verify`.
  - The session guard denies a tool call that it cannot read (`tool_name` not a string, or `tool_input` not an object).
  - `backend/README.md` documents how to enable the hook and run the checks.
- Out of scope:
  - TypeScript formatter, linter and type checker (no frontend exists on `staging` yet).
  - Expanding Ruff rules beyond `E`, `F`, `I`, `B`, `UP` (waits for team agreement on #107).
  - `import-linter` contracts from ADR 0011 (waits for the `backend/app/run/` refactor).
  - Strict mypy on `backend/tests/` (only `backend/app/` is type-checked; generated `app/extraction/components_file.py` stays excluded, matching Ruff).
  - CI workflows (#112) and `AGENTS.md` updates (#110).
  - Root `README.md` changes (open PR #202 already rewrites `README.md`; add a one-line reference to `./scripts/check.sh` after #202 merges).

Success criteria:

- [x] `./scripts/check.sh` exits 0 on a clean checkout from both the repository root and a subdirectory.
- [x] `./scripts/check.sh` exits non-zero on an ADR file that exists in only one decision folder, a Ruff error, a format error, a mypy strict error, a lock file mismatch, or a failing test.
- [x] `cd backend && uv run mypy` passes with 0 errors and no bare `# type: ignore`.
- [x] `.githooks/pre-commit` blocks staged `.pdf` and `.env` files, also with non-ASCII paths, and runs `./scripts/check.sh` when `uv` and Ruff can run.
- [x] `backend/README.md` explains how to enable the pre-commit hook and run `./scripts/check.sh`.

## Plan

- Stack and architecture:
  - `backend/pyproject.toml` and `backend/uv.lock`: add `mypy` to dev dependencies (MIT license, released within the last 12 months); add `[tool.mypy]` with `strict = true`, `plugins = ["pydantic.mypy"]`, `files = ["app"]`, `exclude = ["app/extraction/components_file.py"]`, and a module override with `ignore_errors = true` for imported `app.extraction.components_file`.
  - `backend/tests/test_skill.py`: pass a stub `cli_path` in `test_the_session_starts_claude_as_run_sh_does` so `./scripts/check.sh` passes without `claude` on `PATH`.
  - Fix the 8 existing mypy strict errors in 7 files under `backend/app/`: `analysis/kit.py`, `analysis/__main__.py`, `guard.py`, `extraction/skill.py`, `extraction/models.py`, `extraction/run_phases.py`, and `extraction/api.py`.
  - `scripts/check.sh`: executable POSIX shell script resolving the repo root, comparing the file lists of `context/decisions/` and `docs/decisions/`, and running `uv lock --check`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy`, and `uv run pytest -q` in `backend/`.
  - `.githooks/pre-commit`: keep the PDF and `.env` guard, then run `scripts/check.sh`.
  - `backend/README.md`: add a short Checks section documenting `./scripts/check.sh` and `git config core.hooksPath .githooks`.
- Constraints:
  - Keep Ruff rules at `E`, `F`, `I`, `B`, `UP` and line length 100.
  - Do not change runtime behaviour in `backend/app/` while fixing the 8 type errors, except that the session guard fails closed.
  - All existing backend tests keep passing.
- Decisions:
  - [0002](../../decisions/0002-backend-python-fastapi.md) (Python and FastAPI backend).
  - [0011](../../decisions/0011-module-boundaries.md) (`import-linter` deferred until the `run/` refactor).

## Tasks

1. [x] Add `mypy` to `backend/pyproject.toml` dev dependencies, update `backend/uv.lock`, and configure `[tool.mypy]` in strict mode with `pydantic.mypy` on `app/` (excluding `app/extraction/components_file.py`).
   Check: `cd backend && uv lock --check && uv run mypy --version` exits 0.
2. [x] Fix the 8 strict mypy errors in `backend/app/` without changing runtime behaviour, except that the session guard fails closed.
   Check: `cd backend && uv run mypy && uv run pytest -q` exits 0.
3. [x] Add executable `scripts/check.sh` comparing the ADR folders and running `uv lock --check`, Ruff check, Ruff format check, mypy, and pytest in `backend/`.
   Check: `./scripts/check.sh` exits 0 from the repo root and from `backend/`, and exits non-zero when a temporary Ruff or mypy error or a one-sided ADR file is introduced.
4. [x] Update `.githooks/pre-commit` to run `scripts/check.sh` after the PDF and `.env` check.
   Check: the hook blocks a staged `.pdf` file, blocks a staged Ruff error, and exits 0 on a clean staged change.
5. [x] Document `./scripts/check.sh` and `git config core.hooksPath .githooks` in `backend/README.md`.
   Check: `backend/README.md` contains both commands and `./scripts/check.sh` exits 0.

## Done

The story is done when:

- [x] Every task and its check passes.
- [x] Every success criterion in Spec is met.
- [x] `./scripts/check.sh` exits 0 (including all backend tests).
- [x] Status at the top is `done`.
