# Saved games

Story: #74

Status: done

## Spec

The earlier runs, grouped per game, so a designer finds a game again and opens a run where it stands.

- Behaviour: Saved games lists the runs of `GET /api/v1/runs` per game, the game with the newest run first. Each game shows its name, its last review (`28 min at 4 players, short`), its number of runs, the state of its newest run and an Open link to that run. The chosen game (at first the newest) shows its runs, newest first: start time, state, result, cost and a link. The side column has the two main figures of the chosen game's last review and, while a run is running, the note that only one game runs at a time.
- A run opens where it stands: a waiting run at its checkpoint, a done run at its results, any other at its progress (`pathForRun`).
- A done run shows its review figures at the largest player count, the count its results open on. A run whose headline is missing or does not read shows its state and "No figures to show", never 0 and never an error for the whole page.
- Grouping: the backend has no game yet (#72, #73). A game is the name of its uploaded files, as `gameName` makes it, the name the run screens show without a title. A run that only simulates again has no files; it belongs to the game of its `source_run`. The game shows the title in the component file of its newest run that has one, as the run screens do; without it, the file name. `extraction_key` is not used: it changes with every new export of a PDF and with the skill version, so one game would split into many.
- No runs: the screen leads to Import a game.
- Out of scope: thumbnails (no data), the round of a running reading (only in the activity of a run), the variant switch.

Success criteria:

- [x] A game shows the title of its component file, also when the file names do not have it.
- [x] Runs on files with the same name are one game; a run from `POST /runs/analysis` joins the game of its source run.
- [x] A done run shows `28 min at 4 players, short` for the recorded headline; one with a failing headline shows Done and "No figures to show".
- [x] Each run links to its checkpoint, results or progress.
- [x] The empty state links to Import a game.
- [x] Every fixture run state looks as `saved-games-runs.png` at 1440 px.

## Plan

- Files: `frontend/src/screens/saved-games/`. `games.ts` groups the runs, `reviews.ts` loads the headlines and maps them with `headlineCards` from `screens/results/` (not changed), `runWords.ts` has the state chips, result lines and costs.
- Constraints: one `useLoad` for all headlines; each headline fails on its own. The list polls while a run is running.
- Design: `docs/design/screens/saved-games-runs.html` and `saved-games-empty.html`. The empty mockup now leads to Import a game, and the running row has no round; both PNGs are made again.
- Decisions: [0003](../../decisions/0003-frontend-react-typescript.md), [0016](../../decisions/0016-frontend-tools.md).

## Tasks

1. [x] Task: group the runs per game, with the runs of the chosen game.
   Check: `SavedGamesScreen.test.tsx`, grouping and analysis-only run.
2. [x] Task: the review figures of done runs, and a done run without them.
   Check: `SavedGamesScreen.test.tsx`.
3. [x] Task: the links, the running note and the empty state.
   Check: `SavedGamesScreen.test.tsx`.
4. [x] Task: compare with the PNGs at 1440 px.
   Check: screenshots of the fixture runs, and of intercepted lists for several games, running and empty.

## Done

- [x] Every task and its check passes.
- [x] Every success criterion in Spec is met.
- [x] The full test suite passes.
- [x] Status at the top is `done`.
