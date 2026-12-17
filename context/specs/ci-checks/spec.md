# Pull request CI checks and CodeQL

Story: #112

Status: done

## Spec

GitHub Actions runs the repository checks (formatting, linting, types, tests, docs build) on every pull request into `main` and after each push to `staging` and `main`, and checks the commit format on every pull request except the release pull request from `staging` into `main`. To save Actions minutes, a pull request into `staging` relies on the checks people run locally.

- Behaviour:
  - A CI workflow runs `./scripts/check.sh` (lock file, Ruff lint and format, strict mypy, pytest) and builds `docs-site/` on pull requests into `main` and after each push to `staging` and `main`. On pull requests, except `staging` into `main`, it validates every non-merge commit message against the Conventional Commits rules in `AGENTS.md`.
  - A CodeQL workflow runs static analysis on Python and JavaScript/TypeScript on pull requests, pushes to `staging` and `main`, and a weekly schedule.
- Out of scope:
  - Changing the `protect-main-and-staging` ruleset to require the new checks (user's call once CI is green).
  - `import-linter` contracts from ADR 0011 (waits for the `backend/app/run/` refactor).
  - Frontend application checks (no frontend exists on `staging` yet).

Success criteria:

- [x] `scripts/check_commits.py` accepts valid Conventional Commits from `AGENTS.md` and rejects invalid types, uppercase descriptions, trailing periods, subjects of 72 or more characters, `!` without a `BREAKING CHANGE:` footer, and AI attribution trailers.
- [x] Unit tests in `backend/tests/test_check_commits.py` cover valid and invalid commit messages and pass under `./scripts/check.sh`.
- [x] `.github/workflows/ci.yml` runs the `backend` and `docs-site` jobs on pull requests into `main` and on pushes to `staging` and `main`, and the `commits` job on pull requests.
- [x] `.github/workflows/codeql.yml` runs CodeQL on Python and JavaScript/TypeScript.
- [x] CI and CodeQL are green on this pull request.
- [x] A temporary test pull request proves a bad commit message and a Ruff error each fail CI.

## Plan

- Stack and architecture:
  - `scripts/check_commits.py`: standard-library Python 3 script validating commit messages from a git revision range (`base..head`, skipping merge commits) or `--message`.
  - `backend/tests/test_check_commits.py`: pytest suite covering `scripts/check_commits.py`, stripping inherited `GIT_*` variables so running through `.githooks/pre-commit` inside a linked worktree stays isolated in `tmp_path`.
  - `.github/workflows/ci.yml`: GitHub Actions workflow with `backend` (`./scripts/check.sh`), `docs-site` (`npm ci` when `package-lock.json` is present else `npm install`, then `npm run build`), both on pull requests into `main` and on pushes to `staging` and `main`, and `commits` (`python3 scripts/check_commits.py` on `pull_request`, skipped on `staging` into `main` release PRs).
  - `.github/workflows/codeql.yml`: GitHub Actions CodeQL workflow (`python`, `javascript-typescript`, `build-mode: none`).
- Constraints:
  - Stacked on `chore/local-checks` (#204) because CI invokes `./scripts/check.sh`.
  - Use least-privilege workflow `permissions` and pass GitHub event values through `env:` instead of direct `${{ }}` interpolation in shell scripts.
  - Keep `docs-site` build compatible both before and after PR #203 adds `docs-site/package-lock.json`.
  - No new external dependencies.
- Decisions:
  - [0002](../../decisions/0002-backend-python-fastapi.md) (Python backend).
  - [0011](../../decisions/0011-module-boundaries.md) (`import-linter` deferred until the `run/` refactor).

## Tasks

1. [x] Write unit tests in `backend/tests/test_check_commits.py` and implement `scripts/check_commits.py` (test-first).
   Check: `cd backend && uv run pytest tests/test_check_commits.py -q` and `python3 scripts/check_commits.py origin/staging HEAD` exit 0.
2. [x] Add `.github/workflows/ci.yml` with `backend`, `docs-site`, and `commits` jobs.
   Check: YAML parses cleanly and `./scripts/check.sh` passes.
3. [x] Add `.github/workflows/codeql.yml` for Python and JavaScript/TypeScript.
   Check: YAML parses cleanly with minimal permissions.
4. [x] Open the pull request stacked on `chore/local-checks` (#204) and confirm CI and CodeQL are green on GitHub.
   Check: `gh pr checks` shows all jobs passing.
5. [x] Verify CI fails on a temporary test PR containing a bad commit message and a Ruff error, record the failing run URLs, then close the test PR and delete its branch.
   Check: `commits` fails on the bad commit message and `backend` fails on the Ruff error.

## Done

The story is done when:

- [x] Every task and its check passes.
- [x] Every success criterion in Spec is met.
- [x] `./scripts/check.sh` exits 0.
- [x] CI and CodeQL are green on the pull request.
- [x] Status at the top is `done`.
