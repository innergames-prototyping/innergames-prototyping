# Results headline

Story: #65

Status: done

## Spec

The top of the results, for the player count chosen in the header.

- Behaviour: three result cards from `GET /api/v1/runs/{id}/headline`: Typical playtime (the median play time of the typical clock, with the 10th to 90th percentile under it when both are known), Ends in time (1 − `p_play_exceeds_target.typical`, against the target of that player count) and Verdict (`short`, `on_target` or `long`, with the edge of the target band it is measured against). The side column has the note "How sure is this": how much of the play time rests on assumed durations, and how many games were simulated.
- A value that `headline.json` does not have shows as a dash, never as 0 or 100%. A verdict the screen does not know shows as a dash too.
- Running or waiting run: the cards show a dash and "after the simulation" under the "not ready yet" box. A failed, cancelled or interrupted run shows how it ended, without the cards.
- Loading: the three cards are grey bars, as on "Results, loading".
- Out of scope: the play-time chart and the tabs (#67, #66, #16); the variant switch and "Open the last review" of the not-ready mockup, because the API does not link the runs of one game.

Success criteria:

- [x] The cards for 4 and for 2 players show the values of the recorded run: 28 min (8 in 10 take 26–30 min), 100%, Short below 48 min; 14 min, within 30 min, below 24 min.
- [x] A missing median, share or verdict shows as unknown.
- [x] The cards say games, not sessions.
- [x] Running and waiting show the empty cards; failed and cancelled do not.

## Plan

- Files: `frontend/src/screens/results/`: `headlineCards.ts` (the one mapping from `headline.json` to the cards), `ResultCard.tsx`, `ResultCards.tsx`, `ResultCardsLoading.tsx`, `HowSureIsThis.tsx`, `ResultsNotReady.tsx`, and one line in `ResultsLoading.tsx` for the grey cards.
- Constraints: the cards are placeholders that will be revisited with the simulation's output: build them as the mockup shows, no more. The range of Typical playtime is p10 to p90 of the typical clock, which the mockup's card leaves out. Ends in time and the verdict have no interval in `headline.json`: `typical` and `sampled` are two clocks, not an interval. `headlineCards.ts` is the one place that maps `headline.json` to the cards.
- Decisions: [0003](../../decisions/0003-frontend-react-typescript.md), [0016](../../decisions/0016-frontend-tools.md).

## Tasks

1. [x] Task: the three cards for the chosen player count, with unknown values as a dash.
   Check: `ResultCards.test.tsx`.
2. [x] Task: the note "How sure is this".
   Check: `HowSureIsThis.test.tsx`.
3. [x] Task: the empty cards on a run that is not done.
   Check: `ResultsNotReady.test.tsx`.
4. [x] Task: grey cards while the headline loads.
   Check: screenshot of the loading state against `docs/design/screens/results-loading.png`.

## Done

- [x] Every task and its check passes.
- [x] Every success criterion in Spec is met.
- [x] The full test suite passes.
- [x] Status at the top is `done`.
