# Screen Design

The screens of the InnerGames web UI, for the people and agents that build it. Everything here is static: HTML mockups that use `tokens.css` and `components.css`, and a picture of each at 1440 pixels wide. Content comes from the recorded run of Lethal Dungeon in `backend/tests/recorded/`; the other game names are made up.

- `design.png` is the base design, a Figma export (Version 5). Its screens are fixed, except the analysis graphics of the results.
- `tokens.css` holds every colour, font size, spacing, radius, control height and fixed layout width. The frontend copies it as is.
- `components.css` builds the components of the base sheet on the tokens, and has no values of its own.
- `screens/` has one HTML file and one PNG per screen and state. Inline styles in them are only positions computed from data, such as the bars of the play-time chart.

The game pieces drawn in the mockups (tiles, cards, pages) stand for the images the API serves. The build shows those images, not drawings.

## Base design

![The base design](./design.png)

The note in the base names its sources: Carbon, adapted; one 8 px radius; 40 px controls; orange for the primary action and key accents; yellow as a supporting highlight only; white as the main surface; cream boxes for caveats. The note gives #D7592A and #F0BA4B as the orange and the yellow, but the screens are drawn in #FF653F and #FFC85C; `tokens.css` follows the drawn pixels:

| Token | Value | Use |
|---|---|---|
| `--color-orange` | `#FF653F` | primary button, current step, current nav icon |
| `--color-orange-dark` | `#C94218` | accent bars, edge of the current nav item and tab, error text |
| `--color-orange-tint` | `#FFECE8` | fill of the current nav item and tab, done steps |
| `--color-yellow` | `#FFC85C` | supporting highlight: readers, step badges, range bars, a selected game |
| `--color-cream` | `#FFF6E5` | caveat boxes, chips, the target band, changed inputs |
| `--color-text` | `#1E1E1E` | text |
| `--color-text-muted` | `#595959` | secondary text |
| `--color-border-strong` | `#6B6F76` | outline buttons, inputs, thumbnails, caveat boxes |
| `--color-border` | `#8A8F98` | cards, dividers, chips, switches, progress track |

The type is Manrope, read from the shapes of the letters in the image. The frontend loads it from a file in the repository (`frontend/src/assets/fonts/manrope/`, [ADR 0016](../decisions/0016-frontend-tools.md)). The base has no red or green: errors use a cream box with the dark orange accent bar, as its caveats and result cards do.

## Screens

### Start

#### Onboarding

`screens/onboarding.html` · no issue · Base

![Onboarding](./screens/onboarding.png)

#### Saved games, empty

`screens/saved-games-empty.html` · no issue · Base. File type text: PDFs, images and text files.

![Saved games, empty](./screens/saved-games-empty.png)

#### Saved games with earlier runs

`screens/saved-games-runs.html` · issue #74 · New. Every game shows its runs and the state of each. Replaces the filled Saved games of the base.

![Saved games with earlier runs](./screens/saved-games-runs.png)

#### Import a game

`screens/import.html` · issue #138 · Base. PDFs, images and text files; adds "Stop for me to check" (checkpoints A and B).

![Import a game](./screens/import.png)

#### Import, files refused

`screens/import-refused.html` · issue #138 · New. Reason per file.

![Import, files refused](./screens/import-refused.png)

#### Import, another run busy

`screens/import-busy.html` · issue #138 · New. The API answers 409 while another run is running.

![Import, another run busy](./screens/import-busy.png)

### Run progress (Logbook)

#### Reading the files

`screens/run-extraction.html` · issue #138 · New. Replaces "Preparing the review" of the base. One chapter per round, newest on top.

![Reading the files](./screens/run-extraction.png)

#### Stop the run

`screens/run-cancel.html` · issue #138 · New. Confirmation before cancel.

![Stop the run](./screens/run-cancel.png)

#### Waiting at checkpoint A

`screens/run-waiting-a.html` · issue #138 · New

![Waiting at checkpoint A](./screens/run-waiting-a.png)

#### Simulating the game

`screens/run-analysis.html` · issue #138 · New. The analysis has no rounds: one chapter of text lines and tool calls, no time estimate.

![Simulating the game](./screens/run-analysis.png)

#### Reading reused

`screens/run-reused.html` · issue #138 · New. A run on PDFs that were read before, and a run that only simulates again: no rounds, a link to the run whose reading it uses.

![Reading reused](./screens/run-reused.png)

#### Waiting at checkpoint B

`screens/run-waiting-b.html` · issue #138 · New. With B the analysis has two steps: building the game from the rules before B, simulating after it.

![Waiting at checkpoint B](./screens/run-waiting-b.png)

#### Done

`screens/run-done.html` · issue #138 · New

![Done](./screens/run-done.png)

#### Failed

`screens/run-failed.html` · issue #138 · New

![Failed](./screens/run-failed.png)

#### Cancelled

`screens/run-cancelled.html` · issue #138 · New

![Cancelled](./screens/run-cancelled.png)

#### Interrupted

`screens/run-interrupted.html` · issue #138 · New

![Interrupted](./screens/run-interrupted.png)

#### Replay of a finished run

`screens/run-replay.html` · issue #138 · New

![Replay of a finished run](./screens/run-replay.png)

### Checkpoints

#### Checkpoint A: the pieces

`screens/checkpoint-a-pieces.html` · issue #93 · New. Kinds with their fields, pieces with counts, editing and removing a piece.

![Checkpoint A: the pieces](./screens/checkpoint-a-pieces.png)

#### Checkpoint A: the rules text

`screens/checkpoint-a-rules.html` · issue #93 · New

![Checkpoint A: the rules text](./screens/checkpoint-a-rules.png)

#### Checkpoint B: durations and questions

`screens/checkpoint-b-durations.html` · issue #11 · New. Assumed durations with room for the designer's numbers, timed games, answers, a note.

![Checkpoint B: durations and questions](./screens/checkpoint-b-durations.png)

#### Checkpoint B: how the rules were read

`screens/checkpoint-b-rules.html` · issue #11 · New. The rules dossier D01.

![Checkpoint B: how the rules were read](./screens/checkpoint-b-rules.png)

### Results

#### Overview

`screens/results-overview.html` · issue #138 · Base, graphics adapted. Play-time chart, result cards.

![Overview](./screens/results-overview.png)

#### Playtime tab

`screens/results-playtime.html` · issue #138 · Base, graphics adapted

![Playtime tab](./screens/results-playtime.png)

#### Assumptions tab

`screens/results-assumptions.html` · issue #138 · Base, graphics adapted. The mockup shows a game nobody timed. The chip of each duration row follows its `value_source`: Assumed, Provided or Inferred. The box "Every duration is assumed" shows only when `timings.assumed_share_of_play_time` is 1. When `timings.sessions` has games, a card "Games you timed" lists each one with its players, `observed_play_min` and `simulated_median_play_min`, as a table like the one on the Playtime tab.

![Assumptions tab](./screens/results-assumptions.png)

#### Details tab

`screens/results-details.html` · issue #138 · Base, graphics adapted

![Details tab](./screens/results-details.png)

#### Outcome tab

`screens/results-outcome.html` · issue #138 · Base, graphics adapted

![Outcome tab](./screens/results-outcome.png)

#### Result not ready yet

`screens/results-not-ready.html` · issue #138 · New

![Result not ready yet](./screens/results-not-ready.png)

#### Loading

`screens/results-loading.html` · issue #138 · New

![Loading](./screens/results-loading.png)

#### Result could not be read

`screens/results-error.html` · issue #138 · New

![Result could not be read](./screens/results-error.png)

#### InnerGames not reachable

`screens/api-unreachable.html` · issue #138 · New

![InnerGames not reachable](./screens/api-unreachable.png)

## Adaptations of the base

| Where | What changed | Why |
|---|---|---|
| Overview, play-time chart | A histogram became a range per player count: the 10th to 90th percentile as a bar, the median as a mark, against the target ±tolerance as a shaded band. | `headline.json` holds no distribution, only `play_min.typical.p10`, `median` and `p90` per player count, `targets.min_by_player_count` and `tolerance_pct`. Decided by the user. |
| Result card "Inside one lesson" | Now "Ends in time": the share of games that end within the target of the chosen player count. | The analysis has a target per player count, taken from the playing time the rules state (since kit v5.4; before, every game got 30, 45 and 60 minutes), not one lesson. When the rules state no playing time there is no target, and the card says so. The value is 1 − `p_play_exceeds_target.typical`. It is not "Fits the target": a game far below the target ends in time too, and the Verdict card says it is short. `p_play_within_tolerance` would give the share inside the band instead. |
| Result card "Verdict" | Shows `verdict` (short, on target, long) with the edge of the target band it is measured against. Without a target or a tolerance there is no verdict, and the sub line says why. | Same meaning; the sub line names the numbers. |
| Results subtitle | "Does one game fit the target time for its player count?" | Same reason as "Ends in time". |
| Results, all tabs | "Sessions" became "games". | In the analysis a session is play plus setup; the figures are the play time of one game. |
| Playtime tab | Columns Short end, Middle, Long end, Target, Ends in time. | p10, median and p90 of the typical clock, and the target per player count. |
| Assumptions tab | Adds "Durations used", the rows of `duration_table`; "Rules questions still open XX of XX" became "Rules questions tested". | The duration table is the main assumption. The headline lists the tested `interpretations`, not a count of open ones. |
| Details tab | "Rules questions open" became "Questions for the designer" (the number of `designer_questions`); "Checks passed XX of XX" became "Checks: Passed, no repairs needed"; adds Cost. | The run status has the validator's exit code (`analysis_validator`) and `analysis_repair_rounds`, not a count of checks. Cost is `agent_cost_usd` + `reads_cost_usd` + `analysis_cost_usd`. |
| Details tab, What was tested | Adds the card "What was tested": the `interpretations` with a tested arm, the number of `d8_arms`, and each of `untested` with its reason. | The base had no place for what the analysis left out. The tested readings themselves are on the Assumptions tab. |
| Outcome tab | "Do the physical pieces last the session" became "Per game": score per player, players who end without points, players who lose all lives. | The analysis does not count whether pieces run out. The new figures are `score_per_player_mean`, `players_with_zero_score_per_game_mean` and `players_reaching_zero_lives_per_game_mean`. |
| Outcome tab, seat and role lines | Fed by `win_share_by_seat` and `win_share_by_role` with their `fair` share: the seat and the role that win most and least, with the `ci95` interval in brackets. The card names the `mode`. | Same as the base, plus the interval the headline has. A slot that does not apply to the mode shows n/a. |
| What to try next | Each of the ranked `designer_questions` as two lines: `question`, and `measured_difference` under it. | The base had placeholder slots. Both are strings the analysis writes; the recorded data has placeholder text in them, so the mockup shows a realistic pair. |
| Details behind this | Opens the limitations and the data that would help (D09 and D11, Markdown through the files call). | The base did not say what the items are. |
| Saved games, empty, and Import | "PDF, PNG, JPG or plain text. File types need confirming" became "PDFs, images and text files". | The API takes readable PDFs, images and UTF-8 text files, and refuses any other file with a 400 that names it. |
| Import | File rows show the name and size. Adds "Stop for me to check" with two choices. | A page count needs a PDF parser in the browser. `verify` on `POST /api/v1/runs` takes `A` and `B`; #93 and #11 need a way to turn them on. |
| Preparing the review | Replaced by the run progress screens. | The stub had no data; the Logbook was chosen for the run. |
| Saved games, filled | Each game lists its runs with their state. | #74. |
| Saved games, empty | The drop zone and "Choose files" lead to Import a game; the zone says "Add your first game". | The files are added and checked on Import a game; Saved games does not start a run. |
| Saved games, running run | "Reading the files" or "Simulating the game", without the round. | The round is in the activity of the run; the list has only `GET /runs`. |
| Variant switch | Kept. Variant B is another run of the same game. | The base asks for a comparison between variants; the API has runs, but no link between the runs of one game (see below). Hide the switch while a game has one run. |
| Onboarding | Kept as it is, "inside one lesson" included. | It is the pitch, not a figure: whether a game fits one lesson depends on the target its own rules give. |

## Run progress

The Logbook from `scaffold/progress-pages`, restyled in the base: its content model, not its look or wording.

- One chapter per round of the extraction, newest on top, the current one with the accent bar. Older chapters show their latest line and fold the rest.
- The game's pieces get the space: survey sheets of every file, pages with the cut outlines, the cut-out pieces grouped into designs with their count, the kinds found, every read with its outcome (agree, read again, disagree, not read yet), and the flags with both votes and what was kept.
- Text is either taken from the game (piece names, rules text) or a short line. What the AI writes is cut to its first line; commands and outputs are behind "Technical detail".
- Who did what: AI, Readers, Tool, and You for the checkpoints.
- The status card gives the round, the time left as a range, the time it will be ready, the time so far and the readers' cost so far (`reads_cost_usd`); the AI's cost (`agent_cost_usd`) is known only when the reading ends, and not at all when it is stopped. "Found so far" counts the pieces cut out so far per kind (`Kind.copies`); kinds no file prints show the count the rules give (`Kind.in_rules`).
- The analysis has no rounds: its chapter lists text lines and tool calls, with an indeterminate bar and no time left. Its cost is known only when its session ends (at checkpoint B and at the end), so while it runs the screen shows the cost of the reading. Repair rounds are lines of their own.
- With checkpoint B the analysis is two steps: "Build the game from the rules" (D1 to D3) before B, "Simulate the game" after it. Without B it is one step.
- A finished "Read the files" chapter shows the reading as it was delivered (218 pieces, Room Card ×50); corrections at checkpoint A are a chapter of their own. A run that reuses that reading shows the corrected files it copied (219 pieces, Room Card ×51).
- A run that stopped by a restart has no end event: "Stopped after" uses the time of its last event.

### What each ending offers

| How the run ended | Where | Buttons |
|---|---|---|
| Done | | Read the review, Replay the run |
| Failed, cancelled or interrupted | during the reading | Import the files again (the reading is not kept) |
| Failed, cancelled or interrupted | during the analysis | Simulate again: `POST /api/v1/runs/analysis` with this run as `source_run`, which keeps the reading |

The cancel dialog says what is kept in the same terms. A run that reuses a reading or only simulates again shows the reading as one done chapter with a link to the run it came from: take that run from `source_run`. Only a run from `POST /api/v1/runs` that reuses a reading has the event `extraction_reused`; a run from `POST /api/v1/runs/analysis` starts in the analysis with `source_run` set and has no such event.

## Words for API errors

| Answer | Screen | Words |
|---|---|---|
| No answer | any | InnerGames is not running. Start it again, then try again. |
| 400 on `POST /runs` | Import | Per file: a photo or Word file is not a PDF; a file named .pdf that is not a PDF inside. The client checks the name and the `%PDF-` start itself, so it can name the reason per file. When the answer names each file with its reason (`Refused: a.bin: not a PDF; b.pdf: …`), the screen lists those lines; otherwise one sentence. |
| 409 on `POST /runs` or `POST /runs/analysis` | Import, Run | Another game is being read; name it and link to it. |
| 404 on `POST /runs/analysis` | Run | That run is gone; import the files again. |
| 422 on `POST /runs/analysis` | Run | The reading of that run can't be used, with the line from the answer under "Technical detail". |
| 409 on `continue` | Checkpoints | This run is no longer waiting, or another run is busy. |
| 422 on `continue` | Checkpoints | The changes could not be used, with the line from the answer under "Technical detail". |
| 409 on `replay` | Run | A replay can start when the run has finished. |
| 404 on a result | Results | Check the run's `state` first. Running or waiting: the review is not ready yet. Failed, cancelled or interrupted: show the run's ending instead. |
| 404 on a result of a done run | Results | The review file is missing: the run finished, but its result file is not in the run folder. |
| 500 on a result | Results | This review could not be opened; try again in a minute. |
| Any other error on `activity` | Run | The Logbook of the reading could not be loaded; this does not change the run. Try again. |
| `failed` | Run | The run stopped, in words for the step that failed, with `error` under "Technical detail". |
| `interrupted` | Run | The run stopped when InnerGames was closed. |

## Data the screens need that the API does not have yet

| Screen | Needs | Now |
|---|---|---|
| Run progress | `GET /api/v1/runs/{id}/activity`. | In the API (`docs/backend/pipeline-flow.md`, Activity), with the readers' votes per read, each flag with how it was resolved, the text of each rules region next to its image, and the cost per step. |
| Run progress, reading | The cost of the AI session while it runs. | Only `reads_cost_usd` moves; `agent_cost_usd` is set when the session ends and stays empty when the run is stopped. The screens call the running figure the readers' cost. |
| Run progress, replay | The activity as it was at `elapsed_s`. | `activity?elapsed_s=n`. Files the session writes again (the kinds, the merged rules text, the pictures) show their last version. |
| Run progress, analysis | A time estimate, and the cost while the session runs. | Neither: the screen says so. `analysis_cost_usd` is set when the session ends. |
| Run progress, after checkpoint A | What the designer changed at checkpoint A. | Only `corrected_at_a`: whether corrections were sent, not which. The chapter says that much. |
| Checkpoint A | A link from each entry of `components.json` to its cut-out images, and the flags per entry for "Look at these first". | `components.json` has no sources; the paper trail in `work/skill/work/` has them. |
| Checkpoint B | The interpretations I1..In as data, before B. | Only in the Markdown of `D01_rules_dossier.md`; `headline.interpretations` comes after B. The answers go back as strings in `answers`, so the client writes the id in front. |
| Checkpoint B | The duration rows per `category`, as `timings` takes them (`min_s` and `max_s` per category). | `missing-numbers` has `category` on each row; the client groups and converts minutes and seconds. No change needed. |
| Saved games, variants | Which runs belong to one game, and its title. | `RunStatus` has `files` and `extraction_key` (it changes with every new PDF), not a game. The title is in `components.json` and `headline.json`. |
| Saved games | The thumbnail of a game. | Could be the first survey sheet from the activity. |
| Import, busy | The name of the busy game. | `GET /runs` gives the running run, with `files` but no title. |
