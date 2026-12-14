# Screen Design

The screens of the InnerGames web UI, for the people and agents that build it. Everything here is static: HTML mockups that use `tokens.css` and `components.css`, and a picture of each at 1440 pixels wide. Content comes from the recorded run of Lethal Dungeon in `backend/tests/recorded/`; the other game names are made up.

- `design.png` is the base design, a Figma export (Version 5). Its screens are fixed, except the analysis graphics of the results.
- `tokens.css` holds every colour, font size, spacing, radius and control height. The frontend copies it as is.
- `components.css` builds the components of the base sheet on the tokens.
- `screens/` has one HTML file and one PNG per screen and state.

The game pieces drawn in the mockups (tiles, cards, pages) stand for the images the API serves. The build shows those images, not drawings.

## Base design

![The base design](./design.png)

The note in the base names its sources: Carbon, adapted; one 8 px radius; 40 px controls; orange for the primary action and key accents; yellow as a supporting highlight only; white as the main surface; cream boxes for caveats. The colours in `tokens.css` are read from the image:

| Token | Value | Use |
|---|---|---|
| `--color-orange` | `#FF653F` | primary button, current step, current nav icon |
| `--color-orange-dark` | `#C94218` | accent bars, edge of the current nav item and tab |
| `--color-orange-tint` | `#FFECE8` | fill of the current nav item and tab |
| `--color-yellow` | `#FFC85C` | supporting highlight: readers, step badges, range bars |
| `--color-cream` | `#FFF6E5` | caveat boxes, chips, target band |
| `--color-text` | `#1E1E1E` | text |
| `--color-text-muted` | `#595959` | secondary text |
| `--color-border-strong` | `#6B6F76` | outline buttons, inputs, thumbnails, caveat boxes |
| `--color-border` | `#8A8F98` | cards, dividers, chips, progress track |

The type is Manrope, read from the shapes of the letters in the image. How the frontend loads it, a self-hosted file or a package, is still to decide. The base has no red or green: errors use a cream box with the dark orange accent bar, as its caveats and result cards do.

## Screens

### Start

#### Onboarding

`screens/onboarding.html` · no issue · Base

![Onboarding](./screens/onboarding.png)

#### Saved games, empty

`screens/saved-games-empty.html` · no issue · Base. File type text: PDF only.

![Saved games, empty](./screens/saved-games-empty.png)

#### Saved games with earlier runs

`screens/saved-games-runs.html` · issue #74 · New. Every game shows its runs and the state of each. Replaces the filled Saved games of the base.

![Saved games with earlier runs](./screens/saved-games-runs.png)

#### Import a game

`screens/import.html` · issue #138 · Base. PDF only; adds "Stop for me to check" (checkpoints A and B).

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

#### Waiting at checkpoint B

`screens/run-waiting-b.html` · issue #138 · New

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

`screens/checkpoint-a-pieces.html` · issue #93 · New. Kinds with their fields, pieces with counts, editing.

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

`screens/results-assumptions.html` · issue #138 · Base, graphics adapted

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
| Result card "Inside one lesson" | Now "Fits the target": the share of games that end within the target of the chosen player count. | The analysis has a target per player count (30, 45 and 60 minutes), not one lesson. The value is 1 − `p_play_exceeds_target.typical`. |
| Result card "Verdict" | Shows `verdict` (short, on target, long) with the edge of the target band it is measured against. | Unchanged in meaning; the sub line names the numbers. |
| Results subtitle | "Does one game fit the target time for its player count?" | Same reason as "Fits the target". |
| Playtime tab | Columns Short end, Middle, Long end, Target, Fits the target. | p10, median and p90 of the typical clock, and the target per player count. |
| Assumptions tab | Adds "Durations used", the rows of `duration_table`; "Rules questions still open XX of XX" became "Rules questions tested". | The duration table is the main assumption. The headline has the tested interpretations, not a count of open ones. |
| Details tab | "Checks passed XX of XX" became "Output check: Passed, no repairs"; adds Cost. | The run status has the validator's exit code (`analysis_validator`) and `analysis_repair_rounds`, not a count of checks. Cost is `agent_cost_usd` + `reads_cost_usd` + `analysis_cost_usd`. |
| Outcome tab | "Do the physical pieces last the session" became "Per game": score per player, players who end without points, players who lose all lives. | The analysis does not count whether pieces run out. The new figures are `score_per_player_mean`, `players_with_zero_score_per_game_mean` and `players_reaching_zero_lives_per_game_mean`. |
| Outcome tab, seat and role lines | Fed by `win_share_by_seat` and `win_share_by_role` with their `fair` share. | Unchanged; listed for the data check. |
| What to try next | The ranked `designer_questions` with their measured difference. | The recorded data has one question; a game can have up to five. |
| Saved games and Import | "PDF, PNG, JPG or plain text" became "PDF files only". | The API refuses everything but real PDFs (400). |
| Import | Adds "Stop for me to check" with two choices. | `verify` on `POST /api/v1/runs` takes `A` and `B`; #93 and #11 need a way to turn them on. |
| Preparing the review | Replaced by the run progress screens. | The stub had no data; the Logbook was chosen for the run. |
| Saved games, filled | Each game lists its runs with their state. | #74. |
| Variant switch | Kept. Variant B is another run of the same game. | The base asks for a comparison between variants; the API has runs, but no link between the runs of one game (see below). Hide the switch while a game has one run. |

## Run progress

The Logbook from `scaffold/progress-pages`, restyled in the base: its content model, not its look or wording.

- One chapter per round of the extraction, newest on top, the current one with the accent bar. Older chapters show their latest line and fold the rest.
- The game's pieces get the space: survey sheets of every file, pages with the cut outlines, the cut-out pieces grouped into designs with their count, the kinds found, every read with its outcome (agree, read again, disagree, not read yet), and the flags with both votes and what was kept.
- Text is either taken from the game (piece names, rules text) or a short line. What the AI writes is cut to its first line; commands and outputs are behind "Technical detail".
- Who did what: AI, Readers, Tool, and You for the checkpoints.
- The status card gives the round, the time left as a range, the time it will be ready, the time so far and the cost so far.
- The analysis has no rounds: its chapter lists text lines and tool calls, with an indeterminate bar and no time left. Repair rounds are lines of their own.
- States: running, waiting at A or B (a "Your turn" card leads to the checkpoint), done, failed, cancelled, interrupted, and the replay of a finished run.

## Words for API errors

| Answer | Screen | Words |
|---|---|---|
| No answer | any | InnerGames is not running. Start it again, then try again. |
| 400 on `POST /runs` | Import | Per file: a photo or Word file is not a PDF; a file named .pdf that is not a PDF inside. The client checks the name and the `%PDF-` start itself, so it can name the reason per file. |
| 409 on `POST /runs` | Import | Another game is being read; name it and link to it. |
| 409 on `continue` | Checkpoints | This run is no longer waiting, or another run is busy. |
| 422 on `continue` | Checkpoints | The changes could not be used, with the line from the answer under "Technical detail". |
| 404 on a result | Results | The review is not ready yet. |
| 500 on a result | Results | This review could not be opened; try again in a minute. |
| `failed` | Run | The run stopped, in words for the step that failed, with `error` under "Technical detail". |
| `interrupted` | Run | The run stopped when InnerGames was closed. |

## Data the screens need that the API does not have yet

| Screen | Needs | Now |
|---|---|---|
| Run progress | `GET /api/v1/runs/{id}/activity`: pages, survey sheets, cut-out pieces, designs and their counts, kinds, reads with votes, flags and how they were resolved, rules regions with their text, the time left, cost per step. | Planned; only on `scaffold/progress-pages`. |
| Run progress, replay | The activity as it was at `elapsed_s`. | `replay` serves status and events only. |
| Run progress, analysis | A time estimate for the analysis. | None: the screen says so. |
| Checkpoint A | A link from each entry of `components.json` to its cut-out images. | `components.json` has no sources; the paper trail in `work/skill/work/` has them. |
| Checkpoint B | The interpretations I1..In as data, before B. | Only in the Markdown of `D01_rules_dossier.md`; `headline.interpretations` comes after B. |
| Checkpoint B | The rows of the duration table grouped by `category`, as `timings` takes them. | `missing-numbers` has `category` on each row; the client groups. No change needed. |
| Saved games, variants | Which runs belong to one game, and its title. | `RunStatus` has `files` and `extraction_key` (changes with every new PDF), not a game. The title is in `components.json` and `headline.json`. |
| Saved games | The thumbnail of a game. | Could be the first survey sheet from the activity. |
| Import, busy | The name of the busy game. | `GET /runs` gives the running run, with `files` but no title. |
