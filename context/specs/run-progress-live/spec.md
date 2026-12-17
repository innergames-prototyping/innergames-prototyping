# Run progress: fixes from a real run

Story: #138

Status: done

## Spec

- Behaviour: a real run showed three faults on the run screen. The analysis Logbook showed tool calls as raw JSON, often cut, with a whole file in a file chip. That text made the page wider than the window. A rulebook-only game showed no pieces in the finished "Read the files" chapter, because nothing was cut out of its files.
- Out of scope: the narrow layout of the app shell (sidebar and side column), the "Found so far" card of a rulebook-only reading.

Success criteria:

- [x] The analysis writes its tool calls in the words of the extraction: one shared `describe_tool_call` in `app/claude.py`. A command without a description reads `Bash $ <first line>`.
- [x] The Logbook reads the old JSON form of existing runs, also when it is cut. It never shows JSON or shell text as the line text; that goes under "Technical detail". A call without words, such as a handback, has no line.
- [x] File chips show the base name and end in an ellipsis. Long Logbook text wraps. The page is never wider than the window at 1440 and 1024 px.
- [x] When the activity has no kinds but the reading wrote a component list, the chapter lists its kinds and counts as text.

## Plan

- Backend: `app/claude.py` (shared, ADR 0011), used by `extraction/skill.py` and `analysis/session.py`.
- Frontend: `screens/run/toolCall.ts`, `analysisLog.ts`, `AnalysisChapter.tsx`, `run.css`, `ListedKinds.tsx`, `ReadingSummary.tsx`. The component list comes from the existing `/runs/{id}/components` endpoint.
- Decisions: none new.

## Tasks

1. [x] Task: one shared description of a tool call.
   Check: `tests/test_skill.py`, `tests/test_analysis_session.py`.
2. [x] Task: read old tool call lines without raw JSON.
   Check: `src/screens/run/analysisLog.test.ts`.
3. [x] Task: keep long text and chips inside the page.
   Check: screenshots at 1440, 1024 and 390 px, with the page width measured.
4. [x] Task: list the kinds of the component list.
   Check: `src/screens/run/RunScreen.test.tsx`.

## Done
