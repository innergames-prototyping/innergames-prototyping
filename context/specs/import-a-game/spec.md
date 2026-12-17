# Import a game

Story: #3 and #139 (part of #6)

Status: done

## Spec

A designer adds the files of one game and starts a run.

- Behaviour:
  - The designer drops files or folders on the drop zone, or picks files or a folder. A folder gives the files inside it and inside its folders. Hidden files in a folder (`.DS_Store`, `.git`) are left out.
  - The screen lists each file with its name and size. The designer can remove a file. The exact same file added twice shows once.
  - The screen checks each file as the backend does, as far as it can see: a `%PDF-` start, an image by its name or its first bytes, or UTF-8 text. It says per file why it is refused: a HEIC photo, a Word file, an empty text file, another file, or a file named `.pdf` that is no PDF and no image inside. Two files with one name are refused too: the backend refuses them. What the client cannot see (a damaged PDF or image, a character the PDF font lacks) the backend refuses with a 400 that names the file.
  - "Stop for me to check" turns checkpoints A and B on or off. Both are on at the start. They go to `POST /api/v1/runs` as `verify`.
  - "Start the review" works when there are files and none is refused. On success the screen goes to `/runs/<id>`.
  - A 400 the client did not foresee shows the words for it, with the backend's line under "Technical detail".
  - A 409 names the running game, says when it started and links to it. Start stays off until that run no longer runs.
  - When the backend does not answer, the screen says that InnerGames is not running.
- Out of scope:
  - Refusing a damaged or password-protected PDF (#6): the client cannot see that.
  - The empty Saved games screen that links here (#74).

Success criteria:

- [x] Files and folders can be dropped or picked, nested folders too.
- [x] Each refused file says why, and the review can't start until it is removed.
- [x] The run starts with the files and the chosen checkpoints, and the screen goes to its progress.
- [x] A busy backend names the running game and links to it.
- [x] The screen at 1440 px matches `docs/design/screens/import.png`, `import-refused.png` and `import-busy.png`.

## Plan

- Stack and architecture: `frontend/src/screens/import/`. `acceptedFiles.ts` holds the accepted types and their words. `droppedFiles.ts` reads drops and folder pickers. `useAddedFiles.ts` keeps the list and its problems. `useStartRun.ts` and `busyRun.ts` start the run and handle a 409.
- Shared files: `describeError` in `src/api/errorWords.ts` takes `busyStarted`, so a 409 says when the busy game started.
- Constraints: the API decides what it takes; the client repeats its rule so it can name the reason per file. No new dependencies.
- PR #201 adds images and plain text to `POST /api/v1/runs`. Two places follow it: the accepted types and their words in `src/screens/import/acceptedFiles.ts`, and the words for a `startRun` 400 in `src/api/errorWords.ts`. These read its `Refused: <name>: <reason>; ...` detail and list each file; the old `Refused: [...]` detail gets the general sentence.
- Decisions: [0003](../../decisions/0003-frontend-react-typescript.md) and [0016](../../decisions/0016-frontend-tools.md).

## Tasks

1. [x] Check a file as the backend does, with the reason per file.
   Check: `acceptedFiles.test.ts`.
2. [x] Read the files of a drop and of folders, without hidden files.
   Check: `droppedFiles.test.ts`.
3. [x] Build the screen: add, remove, refuse, choose checkpoints, start.
   Check: `ImportScreen.test.tsx`.
4. [x] Show a 400, a 409 with the busy game, and a backend that does not answer.
   Check: `ImportScreen.test.tsx` and `errorWords.test.ts`.

## Done

- [x] Every task and its check passes.
- [x] Every success criterion in Spec is met.
- [x] The full test suite passes.
- [x] Status at the top is `done`.
