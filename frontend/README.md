# InnerGames web UI

React and TypeScript, built with Vite. The tools and the reasons are in [ADR 0016](../docs/decisions/0016-frontend-tools.md). The screens follow [`docs/design/README.md`](../docs/design/README.md).

## Run it

You need Node 22.22, 24.15 or later (CI uses 24) and `uv` for the backend.

```sh
cd frontend
npm ci
npm run dev:fixtures   # backend with the fixture runs, and the web UI
npm run dev            # backend with your own runs in ~/.innergames, and the web UI
```

Open the address that Vite prints. Both commands stop both servers on Ctrl+C or when one of them stops.

| Variable              | Default                                                     | Use                                           |
| --------------------- | ----------------------------------------------------------- | --------------------------------------------- |
| `INNERGAMES_API_PORT` | `8000`                                                      | Port of the backend. Vite sends `/api` there. |
| `INNERGAMES_WEB_PORT` | `5173`                                                      | Port of the web UI.                           |
| `INNERGAMES_DATA_DIR` | `~/.innergames`; `frontend/.fixture-data` with `--fixtures` | Folder with the runs.                         |

`npm run dev:fixtures` makes the fixture runs again on each start, so changes to them do not stay. It refuses a data folder with runs that it did not make, such as `~/.innergames`. The fixture backend never calls a model: continuing or replaying a run there uses fakes. Do not continue or start a run with `npm run dev`: that costs model money.

`npm run dev:web` starts only Vite. Without a backend, every API call answers 502 and the screens show "InnerGames is not running".

## Fixture runs

`backend/tests/fixture_runs/make.py` writes one run of each state. The texts are made up.

| Run id                 | State                                                               |
| ---------------------- | ------------------------------------------------------------------- |
| `20261211-130100-d09e` | done, with events over 72 minutes (for replay) and the result files |
| `20261212-091500-a0a1` | waiting at checkpoint A                                             |
| `20261212-101000-b0b2` | waiting at checkpoint B                                             |
| `20261212-111500-fa17` | failed in the analysis                                              |
| `20261212-120500-ca2c` | cancelled while reading                                             |
| `20261212-123000-1a7e` | interrupted in the analysis                                         |
| `20261212-133000-5e0d` | done, with the reading reused from the first run                    |

A running run cannot be a fixture: the backend shows a saved running run as interrupted. To make the folder yourself: `cd backend && uv run python -m tests.fixture_runs.make <folder>`.

## Screens

One route per screen of the design. The states of one screen share its route. Each screen has its own folder in `src/screens/`. A part that shows `Not built yet: issue #NN` is a placeholder: replace the file.

| Route                                                     | Folder or file                                                                                                   | Issue       |
| --------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- | ----------- |
| `/`                                                       | `screens/onboarding/`                                                                                            | #64 (built) |
| `/games`                                                  | `screens/saved-games/`                                                                                           | #74         |
| `/import`                                                 | `screens/import/`                                                                                                | #3, #139    |
| `/runs/:runId`                                            | `screens/run/`, the Logbook in `run/progress/`                                                                   | #138        |
| `/runs/:runId/replay`                                     | `screens/replay/`                                                                                                | #138        |
| `/runs/:runId/checkpoint-a/:view?` (`pieces`, `rules`)    | `screens/checkpoint-a/`                                                                                          | #93         |
| `/runs/:runId/checkpoint-b/:view?` (`durations`, `rules`) | `screens/checkpoint-b/`                                                                                          | #11         |
| `/runs/:runId/results/:tab?`                              | `screens/results/ResultsScreen.tsx` (header, players, tabs, side column)                                         | #64 (built) |
|                                                           | `results/ResultCards.tsx`, `results/HowSureIsThis.tsx`                                                           | #65         |
|                                                           | `results/ResultsNotReady.tsx`                                                                                    | #65         |
|                                                           | `results/OverviewTab.tsx`, `results/PlayTimeChart.tsx`, `results/PlaytimeTab.tsx`                                | #67         |
|                                                           | `results/DetailsTab.tsx`, `results/OutcomeTab.tsx`, `results/WhatToTryNext.tsx`, `results/DetailsBehindThis.tsx` | #66         |
|                                                           | `results/AssumptionsTab.tsx`, `results/AssumptionsCard.tsx`                                                      | #16         |

Build addresses with `paths` in `src/app/paths.ts`, never by hand. `pathForRun(status)` gives the screen for the state of a run. `?players=3` on a results address picks the player count.

## Where things go

- `src/screens/<screen>/`: the files of one screen. Put a new part of a screen in its own file there.
- A screen never imports from the folder of another screen. What two screens share goes in `src/components/`, `src/run/` or `src/format/`.
- `src/components/`: parts that two or more screens use: `Button`, `ButtonLink`, `Card`, `CaveatBox`, `Chip`, `Dialog`, `ErrorState`, `FileRow`, `LoadingState`, `Markdown`, `OptionSwitch`, `PageHeader`, `Steps`, `StopRunButton`, `Table`, `Tabs`, `TechnicalDetail`. Add one only when a second screen needs it.
- `src/styles/tokens.css` and `src/styles/components.css` are copies of `docs/design/`. Change them there first, then copy them. `scripts/check.sh` fails when they differ. Styles of the app itself go in `src/styles/app.css`.
- `src/api/`: the API client. `src/format/`: numbers, times and durations as the design writes them.
- `src/run/`: loading a run and its events, and what the screens read from them: `runFacts.ts` (times, costs, the state), `headlineCards.ts` (the result cards of a headline, for Results and Saved games). `src/run/progress/`: `RunProgress`, the Logbook with its side cards, live on the run screen and replayed on the replay screen.

## Seams

- `useRunContext()` (`src/run/RunContext.ts`): every screen under `/runs/:runId` gets `{ run, events, title, refreshError, reload }`. `RunLayout` loads the run and polls it every 2 seconds until it has ended. Call `reload()` after a POST that changes the run.
- `useLoad(load, argument)` (`src/api/useLoad.ts`): loads one thing for a screen, such as the headline. It gives `loading`, `failed` or `ready`. Pass a function from `src/api/runs.ts`, not an inline function.
- `src/api/runs.ts`: one function per API call. Add a call here when a screen needs one.
- `describeError(error, { call, run, busyGame })` (`src/api/errorWords.ts`): the words of "Words for API errors" in the design. Show them with `ErrorState`. Never show `error.message` to the user.
- `describeEnding(run)`: the words for a failed, cancelled or interrupted run.

## API types

`src/api/schema.ts` is made from the OpenAPI schema of the backend. It needs no running server.

```sh
npm run generate:api   # after a change to the API in backend/
```

Commit `schema.ts` with the backend change. `npm run check:api`, part of `scripts/check.sh`, fails when the file is out of date. Use the named types in `src/api/types.ts`. Add a name there when you need a new one.

## Tests

Tests sit next to the file they test: `Thing.test.tsx`. They run in Vitest with jsdom and Testing Library.

- `renderRoute('/runs/<id>/results')` (`src/test/renderRoute.tsx`): renders the app at an address, with the real routes and shell.
- `mockApi({ '/api/v1/runs/<id>': run, 'POST /api/v1/runs': apiError(409, 'busy') })` (`src/test/mockApi.ts`): a fake `fetch`. A call without an answer gets 404. It returns the calls made. `mockUnreachableApi()` fails every call as a stopped backend does.
- `src/test/samples.ts`: `RUN_ID`, `sampleRun(changes)`, `sampleEvent(index, kind, changes)`, `sampleHeadline`, `sampleComponents`.
- `src/test/sampleActivity.ts`: `sampleActivity(changes)` and its parts, for the Logbook. `src/test/sampleCheckpointB.ts`: the missing numbers and the rules dossier of checkpoint B.

## Checks

```sh
npm run check   # types, lint, format, tests, build, API types
npm run format  # write the format
```

`./scripts/check.sh frontend`, from the repository root, runs the same checks and compares the CSS copies. `./scripts/check.sh` runs the backend and frontend checks. The pre-commit hook runs it too. CI runs it only on the pull request into `main` and after each push to `staging` and `main`.
