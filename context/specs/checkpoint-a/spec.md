# Checkpoint A: review the pieces and rules text

Story: #93

Status: done

## Spec

A run that waits at checkpoint A shows what the reading made, so the designer can correct it before the analysis starts.

- Behaviour: the view "Pieces" shows the component file from `GET /api/v1/runs/{id}/components`: one card per kind with its fields as columns, a row per entry with its count, and "N pieces in M entries · back". Three kinds are open, those the readers disagreed on first; the others are one line each with "Open". A card shows five rows, then "and N more"; an added, changed or disputed entry stays in view.
- The designer can edit an entry (name, each field, count), add a piece to a kind and remove a piece. An enum field is a choice of its `enum_values` or "Not printed". A changed value shows as "2, was 1".
- The view "Rules text" shows `results/rules.md` from the files endpoint in a text box, with its length and "edited".
- "Your changes" lists each change in one line ("Fire Exit Card: count 1 to 2", "Rules text: 1 line changed"). The changes stay when the view changes and while the run is loaded again. "Undo my changes" puts back the reading.
- Without changes the button reads "Continue" and sends an empty `continue`. With changes it reads "Send corrections and continue" and sends a multipart `continue` with only the changed files: `rules`, `components` or both.
- Before it sends, the client checks the component file against its format (`export.schema.json` and `docs/extraction/components-file.md`) and refuses an empty rules text. It says what is wrong, per piece, and sends nothing.
- A 409 or 422 from `continue` shows in the words of "Words for API errors", with the answer under "Technical detail". The changes stay. After a successful `continue` the screen goes to the run's progress page.
- From the activity: a picture per entry where exactly one design of its kind has its title, or else, when it has no such design, one of its field values as title (a "Map Tiles" entry with shape "Cross"), "Readers disagreed" on such an entry, "Look at these first" with the flags and the pieces and rules text the readers disagreed on, and the pages of the rulebook next to the rules text. When the activity cannot be read, these are left out and the rest works.
- A run that does not wait at A shows a line and a link to the run.
- Out of scope: the `text` and `back` of an entry (not in the design's table); a link from an entry to its pictures that does not rest on the title (the component file has none, see the design README).

Success criteria:

- [x] The pieces of the recorded run show by kind, with their fields and counts.
- [x] "Continue" without changes sends an empty body and opens the run's progress.
- [x] A changed count sends only `components`; a changed rules text only `rules`; both send both.
- [x] A wrong count or an empty rules text is named and nothing is sent.
- [x] A 409 and a 422 show in words, and the changes stay.

## Plan

- Files: `frontend/src/screens/checkpoint-a/`. Pure parts with their own tests: `componentsFormat.ts` (the format check), `pieceForm.ts` (the inputs of one entry), `piecesDraft.ts` (what changed), `draftState.ts` (the editing steps), `corrections.ts` (what to send), `readingLinks.ts` (pictures and doubts from the activity). Screen: `CheckpointAScreen.tsx`, `CheckpointAReview.tsx` and one file per card or row.
- Constraints: the backend accepts any JSON object at A, so the client check is the only one before the analysis reads the file. A null optional key is left out of the sent file; a null field value stays, as it means "not printed". The joins to the activity are exact; nothing is guessed.
- Shared files: none changed. `StopRunButton` is imported from `screens/run/`.
- Decisions: [0003](../../decisions/0003-frontend-react-typescript.md), [0016](../../decisions/0016-frontend-tools.md).

## Tasks

1. [x] Task: the format check of the component file.
   Check: `componentsFormat.test.ts`.
2. [x] Task: the inputs of an entry, the changes and the changed lines of the rules text.
   Check: `piecesDraft.test.ts`.
3. [x] Task: the screen: kinds, editing, rules text, sending, errors.
   Check: `CheckpointAScreen.test.tsx`.
4. [x] Task: compare the running screen with the mockups at 1440 px.
   Check: screenshots against `docs/design/screens/checkpoint-a-pieces.png` and `checkpoint-a-rules.png`.

## Done

- [x] Every task and its check passes.
- [x] Every success criterion in Spec is met.
- [x] The full test suite passes.
- [x] Status at the top is `done`.
