# Checkpoint B: check durations and rules questions

Story: #11

Status: done

## Spec

- Behaviour: a run waiting at checkpoint B shows how the analysis read the game before it simulates. The "Durations and questions" view lists the durations it assumed or inferred, one row per duration category, with their source and two fields for the designer's own fast and slow time. Under it the designer can add games they timed, answer the points where the rules leave a choice (I1..In from the rules dossier) and write a note. The "How the rules were read" view shows the rules dossier. "Your input" sums up what the designer gave. "Start the simulation" continues the run: without input it approves the checkpoint, with input it sends the steering. Afterwards the screen goes to the run's progress page.
- The client checks the designer's numbers before it sends them: minutes and seconds, above zero, fast not above slow, both or neither, and within sensible limits. A timed game needs players and play minutes. A 409 or 422 from the backend shows in the designer's words, with the backend's line under "Technical detail".
- A run that is not waiting at checkpoint B goes to the screen for its state.
- Out of scope: `focus` (the design has no room for it), the backend, the run progress screen.

Success criteria:

- [x] The durations come from `missing-numbers`, grouped by `category`, with Assumed or Inferred.
- [x] The dossier `analysis/out/D01_rules_dossier.md` shows as Markdown.
- [x] The interpretations are read from the dossier, as a table or as a list.
- [x] An empty form sends an empty `continue`; a filled one sends JSON with `timings` in the kit's format (`timings_v1`), `answers` with their id in front, and `note`.
- [x] Numbers that are wrong are named next to their field, and nothing is sent.
- [x] A 409 or 422 shows the words of "Words for API errors".

## Plan

- Stack and architecture: `frontend/src/screens/checkpoint-b/`. Pure modules for the durations (grouping, `m:ss`), the interpretations (from the dossier Markdown) and the steering (form to `continue` body, with the checks). The screen keeps the form, so it stays when the designer switches views. It uses `StopRunButton` from `screens/run/` as it is.
- Constraints: values only from `tokens.css`; files under 300 lines, functions under 40.
- Decisions: none new.

## Tasks

1. [x] Task: group the duration rows and read `m:ss`.
   Check: `durations.test.ts`.
2. [x] Task: read the interpretations from the dossier.
   Check: `interpretations.test.ts`.
3. [x] Task: turn the form into a `continue` body, with the checks.
   Check: `steering.test.ts`.
4. [x] Task: build both views, the side column and the send.
   Check: `CheckpointBScreen.test.tsx`.
5. [x] Task: compare both views with their mockups at 1440 px on the fixture run.
   Check: screenshots, listed in the pull request.

## Done

- [x] Every task and its check passes.
- [x] Every success criterion in Spec is met.
- [x] The full test suite passes.
- [x] Status at the top is `done`.
