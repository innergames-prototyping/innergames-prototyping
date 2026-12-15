# Frontend foundation

Story: #64 (part of #138)

Status: done

## Spec

The web UI has a base that the screen issues fill in at the same time, each in its own files.

- Behaviour:
  - The app shows the sidebar (Onboarding, Saved games, Import a game) and one route per screen of `docs/design/README.md`. The states of one screen share a route.
  - Onboarding is built. Every other screen shows a placeholder that names its issue.
  - The results page shows the game header, the player-count switch, the tabs Overview, Playtime, Assumptions, Details and Outcome, the side column and the foot actions. Each tab, side card and result part is its own empty component.
  - A run screen loads the run and its events and polls until the run has ended.
  - API errors show the words of "Words for API errors". When the backend does not answer, a screen shows "InnerGames is not running".
  - One command starts the backend and the web UI, with real runs or with fixture runs of each state.
- Out of scope:
  - The screens themselves, except Onboarding (#65, #66, #67, #16, #74, #3, #139, #93, #11 and #138).
  - The variant switch on the results page: the API has no link between runs of one game.
  - A fixture run that is running: the backend shows a saved running run as interrupted.

Success criteria:

- [x] Each route renders its own folder in `frontend/src/screens/`, and `frontend/README.md` lists route, folder and issue.
- [x] `npm run generate:api` makes `src/api/schema.ts` without a running server, and `scripts/check.sh` fails when the committed file is out of date.
- [x] Each fixture run loads through the real backend in its state.
- [x] Onboarding at 1440 px matches `docs/design/screens/onboarding.png`.
- [x] `scripts/check.sh`, the pre-commit hook and CI run type check, lint, format, tests and build of the frontend.

## Plan

- Stack and architecture: `frontend/` (Vite, React, React Router, TypeScript strict, Vitest, ESLint, Prettier, react-markdown, openapi-typescript). `backend/tests/fixture_runs/` makes the fixture runs and serves them with fake model calls. `scripts/check.sh`, `.githooks/pre-commit` and `.github/workflows/ci.yml` run the frontend checks.
- Constraints: no component or chart library. Manrope ships from the repo with its OFL licence, with no CDN at runtime. `tokens.css` and `components.css` are exact copies of `docs/design/`. No client material in fixtures or tests.
- Decisions: [0003](../../decisions/0003-frontend-react-typescript.md) and [0016](../../decisions/0016-frontend-tools.md).

## Tasks

1. [x] Set up the Vite app with type check, lint, format, tests and build.
   Check: `npm run check` passes.
2. [x] Add the typed API client, run polling and the error words.
   Check: the tests of `src/api/` and `src/run/` pass.
3. [x] Add the shell, the shared components and one route per screen; build Onboarding.
   Check: `src/app/routes.test.tsx` passes; the Onboarding screenshot matches its PNG.
4. [x] Add the fixture runs and the fixture server.
   Check: `backend/tests/test_fixture_runs.py` passes; each run loads through the backend and the Vite proxy.
5. [x] Start backend and frontend with one command.
   Check: `npm run dev:fixtures` serves the runs on its own ports and stops both servers when one stops.
6. [x] Run the frontend checks in `scripts/check.sh`, the hook and CI.
   Check: `./scripts/check.sh` passes; `backend/tests/test_pre_commit_hook.py` passes.
7. [x] Write ADR 0016 and `frontend/README.md`.
   Check: the ADR pair check in `scripts/check.sh` passes.

## Done

- [x] Every task and its check passes.
- [x] Every success criterion in Spec is met.
- [x] `./scripts/check.sh` passes.
- [x] ADR 0016 is in `context/decisions/` and `docs/decisions/`.
- [x] Status at the top is `done`.
