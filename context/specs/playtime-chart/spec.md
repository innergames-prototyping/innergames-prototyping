# Play-time chart and Playtime tab

Story: #67

Status: done

## Spec

The results show how long one game takes per player count, against the target time.

- Behaviour:
  - The Overview tab shows "How long a game takes": per player count the 10th to 90th percentile as a bar, the median as a mark, the target as a line and the target ± the tolerance as a shaded band. The chosen player count stands out.
  - On hover and on keyboard focus a row shows its values. Each row has a text alternative with all its values for screen readers.
  - The Playtime tab shows a table per player count: short end, middle, long end, target and the share of games that end in time, with a note on the setup time of the chosen player count.
  - A value the results do not have is shown as unknown (a dash), never as 0. Without a tolerance there is no band; without a target there is no line.
- Out of scope:
  - The result cards and "How sure is this" (#65), the side column (#66, #16).
  - A histogram: `headline.json` has no distribution.

Success criteria:

- [x] The chart and the table show the values of `headline.json` for every player count.
- [x] Values show on hover and on focus, and each row has a text alternative.
- [x] Unknown values are not shown as 0.
- [x] At 1440 px the chart card and the table match `results-overview.png` and `results-playtime.png`.

## Plan

- Stack and architecture: `frontend/src/screens/results/`. `playTimeRows.ts` is the one place that reads the play time out of `headline.json` (the typical clock, as the design README says); the chart and the tab both use it. `playTimeAxis.ts` makes the minute axis, `playTimeWords.ts` the words, `PlayTimeRange.tsx` one row in SVG, `PlayTimeChart.css` the SVG shapes on the tokens.
- Constraints: no chart library. Inline style only for positions from the data. Tokens only.
- Decisions: [0003](../../decisions/0003-frontend-react-typescript.md), [0016](../../decisions/0016-frontend-tools.md).

## Tasks

1. [x] Map `headline.json` to one row per player count.
   Check: `playTimeRows.test.ts`.
2. [x] Make the minute axis from the rows.
   Check: `playTimeAxis.test.ts`.
3. [x] Draw the chart with values on hover and focus.
   Check: `PlayTimeChart.test.tsx`.
4. [x] Show the table on the Playtime tab.
   Check: `PlaytimeTab.test.tsx`.
5. [x] Compare the running screens with the PNGs at 1440 px.
   Check: screenshots of the fixture run `20261211-130100-d09e`.

## Done

- [x] Every task and its check passes.
- [x] Every success criterion in Spec is met.
- [x] The full test suite passes.
- [x] Status at the top is `done`.
