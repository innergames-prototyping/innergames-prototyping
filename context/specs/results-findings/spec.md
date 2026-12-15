# Results findings

Story: #66

Status: done

## Spec

What the analysis found and what to try next, for the player count chosen in the header.

- Behaviour:
  - "What to try next" in the side column lists the designer questions from `GET /api/v1/runs/{id}/designer-questions`, in their rank, each with the measured difference under it.
  - "Details behind this" in the side column opens the limitations (D09) and the data that would make the result sharper (D11), loaded through the files call when the designer opens it.
  - The Outcome tab shows how games end: the mode, the share of games the team wins (cooperative games), tied games and the winning score (competitive games), the win share per seat and per role against its fair share, and the per-game figures.
  - The Details tab shows the games simulated, the engine version, the number of designer questions, the checks, the clock used, when the run finished and its cost; and what was tested and what was not.
- A figure shows its 95% interval where `headline.json` has one (the win shares per seat and role, the team's share).
- A value `headline.json` does not have shows as a dash, never as 0. A cost with an unknown part is "at least" the known parts. A slot that does not apply to the mode of the game shows "n/a".
- A part whose call or file answers 404 says it is not available. Any other failure shows its words in that part only. The rest of the page stays.
- Out of scope: the Assumptions tab and card (#16), the result cards and the note "How sure is this" (#65), the play-time chart and the Playtime tab (#67).

Success criteria:

- [x] The ranked designer questions show in rank order with "Measured:" and the difference.
- [x] No questions, a 404 and a 500 on the questions each show in the card, and the other parts still show.
- [x] "Details behind this" shows D09 and D11 when opened; one missing file does not hide the other.
- [x] The Outcome tab for 4 and 2 players shows the recorded run's figures; a cooperative game shows the team's share and n/a for ties and the winning score.
- [x] Win shares show their interval when both ends are known.
- [x] The Details tab shows the recorded run's facts; the checks read passed, passed after repairs, not passed or unknown.
- [x] The untested items show with their reason.
- [x] At 1440 px and at a narrow width, the page with the real run is not wider than the window.

## Plan

- Files: `frontend/src/screens/results/`: `WhatToTryNext.tsx`, `DetailsBehindThis.tsx`, `RunMarkdownFile.tsx`, `OutcomeTab.tsx`, `outcomeFigures.ts`, `DetailsTab.tsx`, `detailsFacts.ts`, `FactList.tsx`, `isNotFound.ts`, and a test file per part. The mockups `results-details.html` and `results-outcome.html` and their PNGs, and their rows in `docs/design/README.md`.
- Constraints: the figures are placeholders that will be revisited with the simulation's output. `outcomeFigures.ts` and `detailsFacts.ts` are the one place that maps `headline.json` and the run status to what the tabs show. "What was tested" gives counts and the untested items; the tested readings themselves are on the Assumptions tab (#16).
- Decisions: [0003](../../decisions/0003-frontend-react-typescript.md), [0016](../../decisions/0016-frontend-tools.md).

## Tasks

1. [x] Task: "What to try next" with its loading, empty, not available and error states.
   Check: `WhatToTryNext.test.tsx`.
2. [x] Task: "Details behind this" with D09 and D11.
   Check: `DetailsBehindThis.test.tsx`.
3. [x] Task: the Outcome tab.
   Check: `OutcomeTab.test.tsx`.
4. [x] Task: the Details tab.
   Check: `DetailsTab.test.tsx`.
5. [x] Task: the screens next to their mockups, with the fixture run and the real run.
   Check: screenshots at 1440 px and 800 px; the page is never wider than the window.

## Done

- [x] Every task and its check passes.
- [x] Every success criterion in Spec is met.
- [x] The full test suite passes.
- [x] Status at the top is `done`.
