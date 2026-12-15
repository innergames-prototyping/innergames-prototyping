# Results: assumptions tab

Story: #16 (the web part; the report part stays open)

Status: done

## Spec

The Assumptions tab of the results: what the estimate rests on.

- Behaviour: from `GET /api/v1/runs/{id}/headline`, the tab shows:
  - "What this estimate rests on": the player counts, the target per game, the tolerance, the timing source (from `timings.categories_provided`, `categories_inferred` and `categories_assumed`), the scale factors when they are not 1, the games simulated and the number of rules questions tested (interpretations with a tested arm).
  - "Durations used": each row of `duration_table` with fast, typical and slow, and a chip for its `value_source`: Assumed (cream, so it stands out), Provided or Inferred.
  - The box "Every duration is assumed" when `timings.assumed_share_of_play_time` is 1.
  - "Games you timed" when `timings.sessions` has games: players, the timed play time and the simulated middle game.
  - "How the rules were read": each interpretation with its topic, the reading used and a chip for its tag: [G] Assumed, [L] Inferred, [C] From the rules.
  - "Limitations": `analysis/out/D09_limitations.md` through the files call, as Markdown, without its own top heading. A 404 says the limitations are not available; any other error shows in this card only, with "Try again".
- A missing value is "not known" or a dash, never 0. A source or tag the screen does not know shows "Not known", never "Assumed".
- Out of scope: an assumptions card in the side column (no design shows one; `AssumptionsCard.tsx` stays empty), the report part of #16, the missing-numbers call.

Success criteria:

- [x] The fixture run shows the lines and rows of the mockup, with the Assumed chips and the box.
- [x] Provided, Inferred, unknown sources, unknown values and timed games show as above.
- [x] A missing D09 does not turn the page into an error.
- [x] A real run with 30 durations, 28 readings and a long D09 stays readable at 1440 px.

## Plan

- Files: `frontend/src/screens/results/`: `assumptionFacts.ts` (the one mapping from `headline.json` to the tab), `AssumptionsTab.tsx`, `DurationsUsed.tsx`, `TimedGames.tsx`, `RuleReadings.tsx`, `SourceChip.tsx`, `Limitations.tsx`, and a comment in `AssumptionsCard.tsx`.
- Constraints: the mapping lives in `assumptionFacts.ts` only. Components from `src/components/`, values from `tokens.css`.
- Decisions: [0003](../../decisions/0003-frontend-react-typescript.md), [0016](../../decisions/0016-frontend-tools.md).

## Tasks

1. [x] Task: the tab from the headline, with unknown values and sources.
   Check: `AssumptionsTab.test.tsx`.
2. [x] Task: the limitations, with 404 and other errors per card.
   Check: `AssumptionsTab.test.tsx`.
3. [x] Task: compare with `docs/design/screens/results-assumptions.png` and a real run.
   Check: screenshots at 1440 px.

## Done

- [x] Every task and its check passes.
- [x] Every success criterion in Spec is met.
- [x] The full test suite passes.
- [x] Status at the top is `done`.
