# Run activity

Story: #138

Status: done

## Spec

- Behaviour: while a run works, and after it has ended, the client asks the backend what the extraction has produced so far: what happened per round in plain words, the pages and survey sheets, the cut-out pieces and how identical ones were grouped into designs, the kinds found, every read with its result and the readers' votes, the flags and how they were resolved, the check output, the rules regions with their text next to their picture, the session's messages and tool calls (its subagent's too), the time left, the cost per step and every file. For a finished run it asks the same as it was at any moment, for replay.
- When a file is missing, half-written or in a shape the backend does not know, only its part is left out, and the response says which part and why.
- Out of scope: the screens that show it, the files endpoint, starting or changing a run.

Success criteria:

- [x] `GET /api/v1/runs/{id}/activity` returns one typed response with `schema_version` and the skill version.
- [x] Every entry has its time, and `?elapsed_s=n` gives the activity of a finished run at that moment.
- [x] Every picture and file is a path the files endpoint serves.
- [x] A missing, half-written or unknown file degrades its own part, never the response.
- [x] Files no reader knows are in the file list.
- [x] A call on a folder the size of a real run takes well under a second.

## Plan

- Stack and architecture: `backend/app/extraction/activity/`, one reader per source, put together in `feed.py`; the route in `backend/app/extraction/api.py`; the recording of the session in `backend/app/extraction/session_log.py`, written by `skill.py`.
- Constraints: no model calls in tests; no material of real runs in the repo; the files endpoint is not widened.
- Decisions: [0011](../../decisions/0011-module-boundaries.md) (the activity is part of the extraction module and reads only the run folder, `run.json` and `events.jsonl`), [0012](../../decisions/0012-tests-use-recorded-llm-responses.md) (invented fixtures, no model calls).
- Open questions: none.

## Tasks

1. [x] Task: record the session's texts, tool calls and tool results, the subagent's included, in `work/session.jsonl`.
   Check: `backend/tests/test_session_log.py`, `backend/tests/test_skill.py`.
2. [x] Task: read each source into its part, and report each part's state.
   Check: `backend/tests/test_activity.py` (current layout), `backend/tests/test_activity_parts.py` (missing parts, a file that goes away, half-written and non-JSON files, a changed config shape, an unknown check list).
3. [x] Task: put the parts together into the activity, with rounds, log, counts, time left and cost.
   Check: `backend/tests/test_activity.py`, `backend/tests/test_activity_words.py`.
4. [x] Task: add the route with `elapsed_s`, using the replay clock.
   Check: `backend/tests/test_activity_parts.py` (404, 409 while running, the replay moment, after the end).
5. [x] Task: measure the call on copies of finished runs, and keep parsed files between calls.
   Check: a local script that calls the endpoint on copies of finished runs; the numbers are in `docs/backend/pipeline-flow.md`.
6. [x] Task: document the endpoint, its response and how it degrades.
   Check: `docs/backend/pipeline-flow.md`, Activity.

## Done

- [x] Every task and its check passes.
- [x] Every success criterion in Spec is met.
- [x] The full test suite passes.
- [x] No new decision needs an ADR.
- [x] Status at the top is `done`.
