# Run progress

Story: #138

Status: done

## Spec

- Behaviour: the run screen shows the run as a Logbook, newest on top. While the files are read, each round of the reading is a chapter with the game's pieces: the pages, the cut-out designs with their counts, every read with its outcome, the rules blocks and the settled disagreements. The status card gives the round, the time left as a range and the readers' cost. The analysis is a chapter of text lines and tool calls, split in two at checkpoint B. Each state has its view: a waiting run leads to its checkpoint screen, a done run to its review and replay, a failed, cancelled or interrupted run offers "Simulate again" when its reading is kept and "Import the files again" when not. A running or waiting run can be stopped after a question that says what is kept. A finished run can be replayed on a clock in the page, with play, pause, speed and a scrubber.
- Parts of the activity can be missing; the screen shows what there is. When the activity cannot be loaded, the screen still shows the state and its buttons.
- Out of scope: the checkpoint screens, the results, the backend (except the fixture runs).

Success criteria:

- [x] Every state of a run has its view, after the mockups `docs/design/screens/run-*.html`.
- [x] Pictures come from the files endpoint, also for a run that reuses a reading (from `source_run`).
- [x] A missing part or a failed activity call does not break the screen.
- [x] The replay asks the backend at most about once a second while it plays, and keeps the last frame while the next one loads.

## Plan

- Stack and architecture: `frontend/src/screens/run/` (Logbook, chapters, status cards, ending, stop dialog), `frontend/src/screens/replay/` (clock, frame loading, controls). `getActivity` in `src/api/runs.ts` and the activity types in `src/api/types.ts`. The fixture runs get a made-up extraction in `backend/tests/fixture_runs/extraction.py`.
- Constraints: values only from `tokens.css`; files under 300 lines, functions under 40; no material of real runs.
- Decisions: none new.

## Tasks

1. [x] Task: give the fixture runs a made-up extraction.
   Check: `backend/tests/test_fixture_runs.py`.
2. [x] Task: read the activity and the run's events into Logbook lines.
   Check: `src/screens/run/logbook.test.ts`, `src/screens/run/analysisLog.test.ts`.
3. [x] Task: build the run screen for each state, with the stop dialog and the endings.
   Check: `src/screens/run/RunScreen.test.tsx`.
4. [x] Task: build the replay.
   Check: `src/screens/replay/ReplayScreen.test.tsx`.
5. [x] Task: compare each state with its mockup at 1440 px on the fixture runs.
   Check: screenshots, listed in the pull request.

## Done

- [x] Every task and its check passes.
- [x] Every success criterion in Spec is met.
- [x] The full test suite passes.
- [x] Status at the top is `done`.
