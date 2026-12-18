# Pipeline Flow

How one run goes through the backend, from upload to results. Code: `backend/app/extraction/` and `backend/app/analysis/`.

## One run

```mermaid
flowchart TD
    start["POST /api/v1/runs<br/>files, optional timings, focus, verify, new_extraction"] --> source{"Source run with the same key?"}
    source -- "no, or new_extraction" --> extraction
    source -- yes --> reuse["Copy rules.md, components.json<br/>from the source run"]
    reuse --> a
    extraction["Extraction<br/>skill session + extract.py"] --> s1{{"Supervisor"}}
    s1 --> proposal["propose_model<br/>results/game_model_v1.json"]
    proposal --> s2{{"Supervisor"}}
    s2 --> a{"A in verify?"}
    extractions["POST /api/v1/extractions<br/>files"] --> extraction
    s2 -- "extraction-only run" --> done
    a -- yes --> waitA["waiting at checkpoint A<br/>rules.md, components.json"]
    waitA -- "continue: approve or replace files" --> copy
    a -- no --> copy["prepare<br/>hash-check kit, copy 00 and 01 files"]
    alone["POST /api/v1/runs/analysis<br/>source_run, optional timings, focus, verify"] --> copy
    copy --> d13["Analysis session<br/>D1 to D3"]
    d13 --> b{"B in verify?"}
    b -- yes --> s3{{"Supervisor"}}
    s3 --> waitB["waiting at checkpoint B<br/>D01 dossier, D03 duration table"]
    waitB -- "continue: approve or steer<br/>resumes the same session" --> d411
    b -- no --> d411["Analysis session<br/>D4 to D11, report, manifest"]
    d411 --> s4{{"Supervisor"}}
    s4 --> validate["check_outputs.py on out/"]
    validate --> s5{{"Supervisor"}}
    s5 -- "exit 0" --> done["done"]
    s5 -- "exit 1, fewer than 2 repair rounds" --> repair["Repair round<br/>resumes the same session with the FAIL items and the note"]
    repair --> s6{{"Supervisor"}}
    s6 --> validate
    s5 -- "exit 1 after 2 repair rounds, or exit 2" --> failed["failed"]
```

Uploads are PDFs, images and plain-text files. The image types are those the import screen takes: AVIF, BMP, GIF, ICO, JPEG, PNG, PNM, PSD, QOI, TGA, TIFF and WebP. The contents decide the type, not the name. The skill reads PDFs only, so the session folder gets each image as a page that renders at 300 dpi with the image's own pixels, each page of a multi-page TIFF as a page of its own (an animation gives its first frame only), and each text file as pages of text in Courier. The upload check runs outside the event loop. An upload the extraction can't read gets a 400 that names it and says why: a damaged or password-protected PDF, a damaged image, an image or TIFF page above 89 megapixels (Pillow's own limit) or a multi-page TIFF above 178 megapixels in all or above 100 pages (all read from the headers before decoding), a PostScript or EPS file, an SVG, a text file that is empty, isn't UTF-8 or has characters outside Windows-1252 or control characters, or any other file. Two uploads with the same name, or that become the same PDF (`board.png` and `board.png.pdf`), get a 400 too. Any step can end in `failed`. `POST /api/v1/runs/{id}/cancel` ends a running or waiting run as `cancelled`. A run that was `running` when the backend stopped becomes `interrupted`.

Each `Supervisor` node is a step boundary: the run asks the Supervisor after the step, see [Supervisor](#supervisor). At each of them a `stop` of the Supervisor ends the run as `failed`; the diagram leaves those arrows out.

## Supervisor

After every step the run asks the Supervisor whether to continue, retry or stop (ADR 0008). The steps are the extraction session, the game model proposal, each analysis round (the first, the one after checkpoint B, each repair round) and the output check. A checkpoint is not a step. Code: `backend/app/run/supervisor.py`; the step order and the step boundary are in `backend/app/run/run_steps.py`.

- Fixed checks first: the run checks the files the step must leave (`rules.md` and `components.json` after the extraction session, `game_model_v1.json` after the proposal: they exist, and JSON parses) and applies its fixed rule, the one described below for each step. A file that is missing or does not parse makes the fixed rule `stop`, with the failed checks as the reason, such as `results/rules.md: missing; results/components.json: missing`.
- A step that raises an error, such as a session that ends without a result, a game model proposal that is not valid after two tries or an analysis error (a kit that does not match, a `check.json` that cannot be read), goes to the boundary as a step whose fixed checks fail: the fixed rule stops the run with that error, its cost is unknown, and the Supervisor can still ask for a retry. A cancel ends the run at once.
- Summary: the run then sends the Supervisor the step, its outcome (the fixed rule's decision and reason), the fixed checks, the step's cost and the files the step wrote or changed in the run folder (at most 40 names).
- Checkpoints: before a checkpoint the Supervisor decides as at any other boundary. A waiting run shows its last reason as the last entry of `supervisor_decisions`. After the person continues, the next summary also lists the steering: the files replaced at A, or the new `timings` and `focus`, the answers and the note at B, or that the person approved the files as they were. The Supervisor has no decision that makes a run wait: a run waits only at a checkpoint in `verify`. Cancel also ends a run while the Supervisor decides.
- Session: one Supervisor session per run, started at the first boundary and resumed at every later one. Its id is `supervisor_session_id` in `run.json`. The session kind `supervisor` in `backend/app/claude.py` gives it `Read`, `Grep` and `Glob` on the run folder behind the guard, no other tools, effort medium and a budget of 2 dollars per run: each resumed turn gets what is left after the largest running total the session reported. A turn that does not say what it cost, such as one that crashed or timed out, counts as having spent all it was given, so nothing is left; `supervisor_cost_usd` is then `null`. An answer whose cost goes over the budget is a failure (`the Supervisor went over its budget of $2 for the run: the session cost $2.15`), not a decision. Model: `INNERGAMES_SUPERVISOR_MODEL`, `sonnet` by default. Its brief, with a short check list per step, is `backend/app/run/supervisor_prompt.md`.
- Answer: `decision` (`continue`, `retry` or `stop`), `reason` (not blank) and an optional `note`. Each answer is a `supervisor_decision` event and an entry in `supervisor_decisions`; `run.json` is saved with the entry when the event is written.
- Stop: the run ends as `failed`, with the Supervisor's `reason` as `error` and a `run_failed` event, and no later step starts. This holds after any step, also after one that passed its fixed checks, for example when the components do not fit the rules text, and also when the fixed rule would start a repair round. A stop is not a new run state.
- Retry: the run takes the step again and asks the Supervisor again after it, within a retry limit per step that the run code enforces (`backend/app/run/retries.py`):

  | Step | Retry | Limit |
  | --- | --- | --- |
  | Extraction session | Starts it again with the same prompt, without the note. The first session's `work/skill/` moves to `work/earlier/skill/`, and its `rules.md` and `components.json` leave `results/`. | 1 |
  | Game model proposal | Runs it again. The first `work/proposal.json` moves to `work/earlier/proposal.json`, and the first `results/game_model_v1.json` is removed. A proposal that is not valid writes `work/proposal.json` too, so its reader calls count. | 1 |
  | Analysis round | Resumes the same analysis session with the note. A first round of a run that verifies at B may stop at checkpoint B again. A first round that raised started no session, so a `retry` follows the fixed rule there. | 1 |
  | Output check | A repair round with the FAIL items and the note, see [Analysis](#analysis). Only after exit 1. | 2 |

  The limit counts per step: each analysis round (the first, the one after checkpoint B, each repair round) gets its own retry. A retry past the limit ends the run as `failed`, with an error that names the step and its limit, such as `analysis_round reached its retry limit of 1, and the Supervisor asked for another retry: <reason>`. The cost of a first try still counts: `agent_cost_usd` adds both skill sessions (unknown when one of them raised), and `reads_cost_usd` includes the reader calls and the proposal in `work/earlier/`. The activity counts those reader calls as the cost step `earlier`, and does not list the first session's copies of the uploads. After an output check that passed (exit 0) or could not run (exit 2) there are no FAIL items to repair, so a `retry` follows the fixed rule there: the Supervisor asks for a second try of the analysis round at the boundary before the output check. A `retry` past two repair rounds gives `output_check reached its retry limit of 2, and the Supervisor asked for another retry: <reason>`.
- For `continue` the run follows its fixed rule.
- Fallback: the Supervisor fails when its session crashes, times out, answers outside its schema or uses up its budget, and on any other error of the Supervisor, such as a recording that cannot start or a brief that cannot be read (`the Supervisor failed: <error type>: <error>`). Only a cancel passes through. The run then records a `supervisor_failed` event with the cause and follows the fixed rule of today: continue after a step that passed its fixed checks, a repair round after a failed output check within the limit of two, stop after an error or a failed fixed check. A failure is not a decision: it is not in `supervisor_decisions`. The next boundary asks the Supervisor again and resumes the same session, unless it used up its budget: by its reported cost, or by a turn that did not say what it cost (kept in `work/supervisor.json`, so it survives a restart). Then the run does not ask it again, and each later boundary records `supervisor_failed` with `the Supervisor used up its budget of $2 for the run`. A run whose Supervisor fails at every boundary ends as a run without a Supervisor does.
- Run kinds: every run has a Supervisor. A run with a source run does not check the extraction again: it has no extraction boundary, and its first boundary is after the first analysis round.

  | Run kind | Started by | Boundaries |
  | --- | --- | --- |
  | Full run | `POST /api/v1/runs` | extraction session, game model proposal, each analysis round, output check |
  | Run that reuses an extraction | `POST /api/v1/runs`, with a source run (see [Reuse of an extraction](#reuse-of-an-extraction)) | each analysis round, output check |
  | Analysis-only run | `POST /api/v1/runs/analysis` | each analysis round, output check |
  | Extraction-only run | `POST /api/v1/extractions` | extraction session, game model proposal |

- Source run: the summary that starts the Supervisor session of a run with a source run names that run, and says that its `rules.md` and `components.json` are copies in `results/`. The Supervisor cannot read the source run's folder. When the first turn starts no session, the next summary names the source run again.
- Cost: `supervisor_cost_usd` is the latest running total the session reported, as for the analysis session (ADR 0015); `null` when the latest turn reported none. The largest total is also kept in `work/supervisor.json`, so a run that waits at a checkpoint keeps it across a restart. The run's total cost in the frontend includes `supervisor_cost_usd`.

## Run states

```mermaid
stateDiagram-v2
    [*] --> running
    running --> waiting: checkpoint A or B
    waiting --> running: continue
    waiting --> cancelled: cancel
    running --> done: validator passed
    running --> failed
    running --> cancelled: cancel
    running --> interrupted: backend stopped
```

A waiting run frees the one-run slot and survives a restart. `continue` returns 409 when the run is not waiting or another run is busy.

## Reuse of an extraction

A run with an analysis does no extraction when an earlier run already extracted the same uploads (ADR 0014). Code: `backend/app/run/reuse.py`.

- Key: a hash of the contents of the uploads (file names and order ignored), the skill version and the orchestrator model (`INNERGAMES_AGENT_MODEL`). Every run on uploads records it in `run.json` as `extraction_key`, also a run of `POST /api/v1/extractions`.
- Source run: a run with the same key, a recorded `skill_version` and `agent_model`, and `results/rules.md` and `results/components.json`. Its extraction finished and it went past checkpoint A if it had one: it is in the analysis phase, or it is `done`. How its analysis ended does not matter. A run that waits at A, or whose extraction failed or was cancelled, is never a source run.
- A run with `skill_version` and `agent_model` but no `extraction_key`, saved before keys were recorded, gets its key from the uploads in its `input/`.
- Choice: a run whose files a person replaced at checkpoint A first (`corrected_at_a` in `run.json`), then the newest.
- Reuse: the run copies `rules.md` and `components.json` of the source run to its own `results/`, records `source_run` and adds an `extraction_reused` event. It does not copy `game_model_v1.json` and does not save the uploads, so its `input/` is empty and `reader_model` is not set. `files` lists the names of the uploads.
- Checkpoint A: a run that reuses and has `A` in `verify` waits at A with the copied files. Replaced files change only its own copy. Such a run is a source run only when its files were corrected at A. `POST /api/v1/runs/analysis` still refuses `A`.
- `new_extraction=true` on `POST /api/v1/runs` starts a new extraction although a source run matches. `POST /api/v1/extractions` always extracts.

The lookup reads the `run.json` of every run folder. There is no index.

## Extraction

The extraction is the `extract-game-components` skill in `.claude/skills/`, run in one Agent SDK session (`backend/app/extraction/skill.py`). The session's orchestrator makes the judgments in the five rounds of the skill's `SKILL.md`. The skill's `extract.py` does the mechanical steps and the bulk reading: tool-less calls that each see one item or one region. The copy of the skill is its own, except for the code of those reader calls, which go through the Agent SDK instead of `claude -p`. Every session starts from the isolated options in `backend/app/claude.py` (ADR 0013), with the skill's own setup on top, so Claude sees the same prompts and can run the same commands as in the skill's test runs.

- System prompt: the body of `SKILL.md` with a short preface, as the skill's `run.sh` gives it. A copy of `run.sh` is in `backend/tests/skill_run.sh`, and a test runs it as `batch.sh` does and checks that the session starts Claude with the same arguments, apart from how the SDK talks to Claude (`--output-format`, `--input-format`, `--verbose`), the setting sources (none instead of the run folder's, which has none) and the budget written as `12.0`. The environment adds the isolation variables of `claude.py`
- User prompt: the one of the skill's test runs (`batch.sh`, copied to `backend/tests/skill_batch.sh`): `please extract the pdfs in this folder, store the results and mention an estimation of the cost (orchestration + subagents) at the end. Good luck!`
- Model: `INNERGAMES_AGENT_MODEL`, `opus` by default, effort medium. `extract.py` reads with Haiku, uses Sonnet for the arbiter, second opinions and the rules audit, and Opus for the whole-page reads on pages without a text layer, all at effort high as the tested calls got it from the user settings of the machine they ran on; the handover subagent is Sonnet too.
- Tools: `Bash`, `Read`, `Write`, `Edit` and `Agent`, in Claude Code's auto mode as in the skill's test runs (`batch.sh` starts `run.sh` with `--permission-mode auto`): `extract.py` is always allowed, and auto mode decides on other commands. File tools are denied in `.claude/`. No user settings, skills or MCP servers.
- Guard: a `PreToolUse` hook denies every tool call of the session and its subagent that names a path outside `work/skill/` and `/tmp`, or uses `cd` without a folder, and every call it can't check, because the uploaded files can carry instructions and the API serves the run folder. Paths that code or variables build at run time are left to auto mode. `Read` and `Bash` may also open the session's own tool output that Claude Code saved in its `projects` folder. Replayed over 34 of the skill's test runs, it refuses 14 of their 2431 tool calls.
- Budget: 12 dollars, which only stops a run that loops.
- Folder: `work/skill/` of the run, with the uploads as PDFs (`board.png` becomes `board.png.pdf`) and a read-only copy of the skill. Its `results/rules.txt` and `results/components.json` are copied to the run's `results/` as `rules.md` and `components.json`.

```mermaid
sequenceDiagram
    participant R as RunManager
    participant O as Orchestrator (Opus)
    participant X as extract.py
    participant M as Reader calls
    participant S as Subagent (Sonnet)
    R->>O: SKILL.md + "please extract the pdfs in this folder, ..."
    O->>X: render
    O->>X: inventory
    Note over O,X: Round 1, survey and inventory
    O->>X: crop, group, orient, preview
    X->>M: orientation reads
    Note over O,X: Round 2, layout and rules regions
    O->>X: read
    X->>M: every design and rules region until a majority, then arbiter and second opinions
    M-->>X: votes
    X-->>O: flags
    Note over O,X: Round 3, kinds and reading
    O->>S: work/notes.md, Rounds 4 and 5
    S->>X: check, rules, assemble, cost
    X->>M: rules audit
    Note over S,X: Round 4, resolve flags
    S-->>O: Round 5 reply
    O->>X: check, assemble
    O-->>R: reply and cost
    R->>M: propose_model on the rules text
    M-->>R: results/game_model_v1.json
```

The last call is not `extract.py`'s: `propose_model` is one reader call through the Agent SDK, with `INNERGAMES_READER_MODEL` (`haiku` by default).

| `extract.py` command | What it does |
| --- | --- |
| `render` | Renders page images, previews, survey sheets and the text layer |
| `inventory` | Checks `work/inventory.json`, what the game has as the orchestrator wrote it from the documents, against the documents' words |
| `stitch` | Joins pages into one picture, such as a board printed in parts |
| `lines` | Prints the cut lines of a grid page |
| `crop` | Cuts out every item |
| `group` | Groups identical fronts into designs and matches backs |
| `orient` | Finds which way each design's text runs |
| `preview` | Draws the rules regions, flags uncovered text and cut region edges |
| `read` | Reads all designs and rules regions, reads picture and mark fields once more with the whole page in view on pages without a text layer, then runs `check` |
| `rules` | Reads changed rules regions again |
| `check` | Prints every flag |
| `assemble` | Writes and validates the results, then runs the rules audit |
| `audit` | Runs the rules audit alone |
| `export` | Writes `results/components.json` from `work/components.json` |
| `cost` | Prints the cost of the calls so far, per step |

The run fails when the session changed its copy of the skill. Cancelling a run stops `extract.py` and its calls too.

The backend records the session in `work/session.jsonl`, outside `work/skill/`, so the session cannot change it (`backend/app/extraction/session_log.py`): one line per text block, tool call and tool result, with its time, the tool's input and its output. Texts longer than 20,000 characters are cut, pictures and thinking are left out. Lines of the handover subagent carry the id of the `Agent` call that started it (`parent`); the session gets `forward_subagent_text` so that the subagent's texts come too. They are only in the recording: not in `events.jsonl`, and never the session's reply. A message the backend cannot record, for example on a full disk, is left out with a warning; the run goes on. The first such message writes its time and error to `work/session.failed`, and from then on the activity's `log` part is `partial` with that reason.

## Analysis

One Claude Agent SDK session runs the kit in `analysis-pipeline/`. It writes its own engine, simulates the game and writes the output files. The session starts from the isolated options in `backend/app/claude.py` (ADR 0013), with what the kit needs on top, as the earlier `claude -p` runner started it (#128).

- Prompt: `Read 00a_START_HERE.md and follow it.`
- System prompt: the Claude Code preset plus `ENVIRONMENT` in `backend/app/analysis/session.py`, which also tells the session that the `00` and `01` files are read-only and that paths outside its folder and `/tmp` are refused. With B in `verify`, `CHECKPOINT_NOTE` is added.
- Model: `INNERGAMES_ANALYSIS_MODEL`, `claude-opus-5-5` by default, effort high
- Tools: `Bash`, `Read`, `Write`, `Edit`, in `acceptEdits` mode with `Bash` allowed. Unlike the extraction, there is no auto mode: every call the guard lets through runs. No user settings, skills or MCP servers.
- Guard: the extraction's `PreToolUse` hook (`backend/app/guard.py`), for `analysis/` and `/tmp`, because the rules text comes from the uploaded files and the session runs the Python it writes. It is the only check on a tool call. It refuses calls that name a path outside the folder, but it does not see paths that a variable, a symlink or code builds at run time, so a command or script can still reach outside the folder: `cp $HOME/.ssh/id_ed25519 out/k`, `python3 -c "open('../run.json', 'w')"`, or a script written with `Write` and then run. A file copied into `analysis/out/` is served by the files call. Replayed over the one recorded analysis session (the earlier `claude -p` runner, kit v5), it refuses 4 of its 55 tool calls, none of which reaches outside the folder.
- Input: the `00` and `01` files are read-only, but the session can make them writable again. The run fails when the session changed, added or removed one.
- Budget: none, unlike the extraction. The kit's runs go to completion ([Analysis Kit Instruments v5.2](../project/AnalysisKit-Instruments-v5.2.md) §1, held constant since then).

Run the backend only on a trusted machine: an uploaded file can carry instructions, and the analysis session can read and copy anything the backend's user can.

```mermaid
flowchart LR
    rules["results/rules.md"] --> r01["01_rules.txt"]
    components["results/components.json"] --> c01["01_components.json"]
    timings["timings"] -.-> t01["01_timings.json"]
    focus["focus"] -.-> f01["01_focus.json"]
    kit["system/00a to 00i<br/>hash-checked"] --> folder["analysis/"]
    r01 --> folder
    c01 --> folder
    t01 -.-> folder
    f01 -.-> folder
    folder --> session["Agent session"]
    session --> out["analysis/out/"]
    out --> check["check_outputs.py<br/>analysis/check.json"]
```

When the output check (`check_outputs.py`) gives exit 1, the Supervisor chooses a repair round (`retry`) or a stop. When it answers `continue` or fails, the fixed rule starts a repair round. A repair round resumes the same session with the FAIL items of `analysis/check.json`, each with its `id`, `message` and `fix`, and the Supervisor's note when it gave one, and runs the check again. The session fixes the engine, the runner or the code that writes the output and runs again what it produces, with other parameters if needed. It never edits per-game records, zips, ledger batches or computed numbers by hand, and it regenerates the summary files and `run_manifest.json` from the re-run. A repair reply without a RUNLOG line falls back to the earlier RUNLOG, so the check still runs L1 to L3 and `analysis_runlog` keeps its value. A run gets at most 2 repair rounds, also with `verify` on and after checkpoint B. Exit 2, a session error or a stop at checkpoint B never start one, and neither do WARN items. When items still fail after the second round, the run fails with their ids, or with the retry limit when the Supervisor asks for a third round. The check writes its stderr to `analysis/check.log`; when it gives exit 2, the run fails with the last line of that log, such as the error of a check that crashed. `analysis_repair_rounds` in the status counts the rounds, and `analysis_cost_usd` includes their cost: a resumed session reports the running total of the whole session, so `analysis_cost_usd` is the latest total, not a sum of rounds. When the latest round does not say what it cost, `analysis_cost_usd` is `null`. The largest total is kept in `work/analysis_cost.json`, so a round after checkpoint B that reports less, after a retried round that reported nothing, does not make the cost smaller.

`game_model_v1.json` and the original uploads do not go to the analysis. The player counts and any target play time come from the rules text.

| Deliverable | Output | Written |
| --- | --- | --- |
| D1 rules dossier | `D01_rules_dossier.md`, `D01_board_layout.json` | Before B |
| D2 rules engine | `D02_engine_v<n>.py`, `D02_run.py` | Before B, later versions after |
| D3 playtime model | `D03_playtime_model.md`, `D03_duration_table.json` | Before B |
| D4 to D8 simulations | `D04` to `D08`, per-game and event zips | After B |
| D9 limitations | `D09_limitations.md` | After B |
| D10 designer questions | `D10_designer_questions.md` | After B |
| D11 data needed | `D11_data_needed.md` | After B |
| Summary | `REPORT.md`, `headline.json`, `summary.json`, `run_manifest.json` | After B |

## Checkpoints

| Checkpoint | The person sees | `continue` body |
| --- | --- | --- |
| A, after extraction | `results/rules.md`, `results/components.json` | Empty, or multipart with `rules` and/or `components` |
| B, before the simulation | `analysis/out/D01_rules_dossier.md`, `analysis/out/D03_duration_table.json` | Empty, or JSON with `timings`, `focus`, `answers`, `note` |

At B, new `timings` merge into `01_timings.json` and new `focus` replaces `01_focus.json`. The steering goes to the session as its next message.

## API

The run API is under `/api/v1`. `/openapi.json` describes every call and response model; generate the frontend's TypeScript types from it.

| Call | What it does |
| --- | --- |
| `POST /api/v1/runs` | Starts extraction and analysis, or reuses the extraction of a source run; `new_extraction=true` forces an extraction |
| `POST /api/v1/runs/analysis` | Starts the analysis on an earlier run's results |
| `GET /api/v1/runs` | Lists runs |
| `GET /api/v1/runs/{id}` | Returns the status |
| `GET /api/v1/runs/{id}/events?after=n` | Returns the events after index `n` |
| `GET /api/v1/runs/{id}/files/{path}` | Returns a file from the run folder |
| `POST /api/v1/runs/{id}/continue` | Approves or steers a waiting run |
| `POST /api/v1/runs/{id}/cancel` | Cancels a running or waiting run |
| `GET /api/v1/runs/{id}/replay?elapsed_s=n` | Returns a finished run as it was `n` seconds after its start |
| `GET /api/v1/runs/{id}/activity` | Returns everything the extraction produced; with `?elapsed_s=n`, as it was `n` seconds after the start |
| `GET /api/v1/runs/{id}/headline` | Returns `analysis/out/headline.json` |
| `GET /api/v1/runs/{id}/components` | Returns `results/components.json` |
| `GET /api/v1/runs/{id}/designer-questions` | Returns the D10 designer questions from `headline.json` |
| `GET /api/v1/runs/{id}/missing-numbers` | Returns the assumed and inferred rows of `D03_duration_table.json`, written before B |

The last four return typed JSON with a `schema_version` and the `run_id`. They give 404 while the run has not written the file yet, and 500 when the file does not match its model, which can also happen for a moment while the session writes it. The Markdown files (`D10_designer_questions.md`, `D11_data_needed.md`, `REPORT.md`) stay available through the files call.

## Events

Every event has `index`, `at`, `kind` and `text`. `kind` is one of the kinds below; `/openapi.json` lists them under `RunEvent`. `text` is a line for people.

| Kind | When | `text` | Typed field |
| --- | --- | --- | --- |
| `phase_started` | The extraction or the analysis starts | The phase | `phase`: `extraction` or `analysis` |
| `step_started` | The game model proposal starts after the skill session | `propose_model` | |
| `checkpoint_reached` | The run waits at a checkpoint | The checkpoint | `checkpoint`: `A` or `B` |
| `checkpoint_continued` | A person approved or steered the run | The checkpoint | `checkpoint`: `A` or `B` |
| `extraction_reused` | The run uses the extraction of a source run instead of its own | The id of the source run | |
| `tool_call` | A session calls a tool | The tool and what it does, see below | |
| `text` | A session writes a text block | The text | |
| `repair_started` | A repair round starts after a failed output check | `repair <n>/2: <failed ids>`, e.g. `repair 1/2: M7, H7` | |
| `supervisor_decision` | The Supervisor decided at a step boundary | `<step>: <decision>: <reason>`, e.g. `output_check: retry: M7 is a naming error the session can fix` | |
| `supervisor_failed` | The Supervisor gave no decision at a step boundary; the run followed its fixed rule | The cause, e.g. `the session failed: no answer after 600 s` | |
| `run_finished` | The run is done | `done` | |
| `run_failed` | The run failed | The error | |
| `run_cancelled` | The run was cancelled | `cancelled` | |

A run that the backend stopped by a restart has no end event; its status is `interrupted`.

The `text` of a `tool_call` is the same in both phases. `describe_tool_call` in `backend/app/claude.py` writes it:

- A call with a file: `<Tool> <file name>`, without the folder, e.g. `Write notes.md`.
- A `Bash` call with a description: `Bash <description>`. Without one: `Bash $ <first line of the command>`, cut at 120 characters, so a reader can tell the shell text from the words. `Bash` alone when the command is empty.
- Another call with a description: `<Tool> <description>`.
- Any other call: the tool name only.

The input itself is not in the event. In an analysis recorded before this format, the text is the tool and the first 300 characters of its input as JSON.

Runs recorded before the kinds were fixed have free-string kinds. The backend reads them as the kinds above: `tool` as `tool_call`, `step` as `step_started`, `phase` as `phase_started`, `phase` with `analysis continues` as `checkpoint_continued` B, `checkpoint` as `checkpoint_reached`, `error` as `run_failed`, `end` as `run_cancelled`, and `warning` as `text`.

`analysis/events.jsonl` is the log of the analysis session only, with `tool_call` and `text` lines. The API does not serve it.

## Replay

A finished run is its own recording: `run.json`, `events.jsonl` and the output files. The client keeps the clock and asks for frames at any speed. Replay calls no model and runs nothing again. A frame's `supervisor_decisions` come from the `supervisor_decision` events up to that moment, so the last frame has the same decisions as `run.json`. `activity?elapsed_s=n` gives the files of the extraction at the same moment (see Activity).

## Activity

`GET /api/v1/runs/{id}/activity` gives what the extraction of a run produced, in one typed response: the Logbook of the run screens. The client polls it every few seconds while the run works. Code: `backend/app/run/activity/`.

The response (`ActivityFeed` in `/openapi.json`) has a `schema_version` (now 1), the `skill_version` and `agent_model` from `run.json`, the `source_run` and the game's `title`, and:

| Field | What it holds |
| --- | --- |
| `moment` | The moment shown: `started`, `shown`, `elapsed_s`, `duration_s` (`null` while the run has not ended), `ended` |
| `parts` | Per part whether it could be read: `ok`, `partial`, `missing` or `unreadable`, with the reason |
| `rounds` | The five rounds of SKILL.md with their state, start and end |
| `time_left` | A range in minutes, the times it will be ready, and where the range comes from; `null` when the extraction has ended |
| `counts` | Pages, pieces, designs, designs read, rules regions, regions read, open flags; `null` when their part could not be read |
| `log` | The Logbook, oldest first: the session's texts and tool calls with command, output and their result in plain words, one line per design and rules region the readers read, and pictures |
| `documents` | Per uploaded PDF its pages (page, preview, outlines of the pieces and of the rules regions) and survey sheets |
| `items` | Every cut-out piece with its document, page, row, column, pictures and design |
| `designs` | Identical pieces: copies, pictures, the settled or most-read kind, title, text and fields, every read with its result, the attributes all reads agree on, the votes where they differ, and a state: `unread`, `again`, `disagree` or `agree` |
| `kinds` | The kinds of component, with the designs and pieces found so far and the number the rules give |
| `regions` | Every rules region with its document, page, picture, text, reads and state |
| `flags` | Every flag, open or resolved: what is in doubt, the readers' versions, and for a resolved one what settled it (`second_model`, `word_image` or `ai`), the value and the reason |
| `check_output` | What the last `check` printed |
| `cost` | Per step as `extract.py cost` counts it, the readers together and the session itself |
| `results` | `results/components.json` with its number of pieces and `results/rules.md` with its number of characters |
| `files` | Every file of the extraction, with its size and time |

Every entry has its time (`at`). Every path is relative to the run folder: fetch it with `GET /api/v1/runs/{id}/files/{path}`, with each segment URL-encoded, since file names can hold spaces.

A run that reused an extraction has no `work/skill/`: its parts are missing, part `extraction` names the source run, and the client asks for the activity of `source_run`.

### Parts

The skill and `extract.py` change, and while a run works a file can be half-written. So one small reader reads each source, and a source costs only its own part:

| Part | Source in `work/skill/work/` | Fills |
| --- | --- | --- |
| `documents` | `pages/`, `preview/`, `survey/` | `documents` |
| `groups` | `groups.json` | the pieces and copies of `designs` |
| `items` | `items.json`, `items/` | `items` |
| `reads` | `reads/<design>/<n>.json` | the reads, votes and states of `designs` |
| `settled` | `components.json` | the final values of `designs` |
| `open_flags` | `check.json`, `rules_conflicts.json`, `second.json`, `audit.json` | the open `flags` |
| `decided_flags` | `calls/arbiter/`, `calls/opinion/`, `calls/rules_arbiter/` | the flags the second model settled |
| `word_flags` | `spell/`, the `fixed` words of `rules_conflicts.json` | the flags a word read alone settled |
| `ai_flags` | `overrides`, `rules_fixes` and `inventory_waive` in `config.json` | the flags the session settled itself |
| `region_reads`, `regions` | `rules/reads/`, `rules/region_NN.png` and `.txt`, `rules_regions` in `config.json`, `rules/regions.json` | `regions` |
| `title`, `kinds` | `config.json` | `title`, `kinds` |
| `log` | `work/session.jsonl` of the run, and `work/session.failed` when the recording stopped; for a run recorded before it, the `tool_call` and `text` events of the extraction, without output | `log`, `rounds`, `check_output` |
| `cost` | the files `extract.py cost` counts | `cost` |
| `results` | `results/` of the run | `results` |

- A source that is not there: its part is `missing` and empty. The other parts still come.
- A file that is half-written, not UTF-8 JSON, or in a shape this version does not know: its part is `unreadable` and empty, or, when only some entries or files are wrong, `partial` without them. The reason names the first three. The response is never a 500 because of a file of the run.
- A list in `check.json` this version does not know still gives flags, with the list's name as their type. A folder in `calls/` it does not know is a cost step of its own. Files no reader knows are in `files`.
- When `groups.json` is missing, the reads still name the designs (`copies` is `null`), and the folders in `items/` still give the pieces.

The response lists only plain files in `work/` and `results/`: no symlinks, no folders whose name starts with a dot (the copy of the skill), no PDFs of the uploads in `work/skill/` (`board.png` as `board.png.pdf`). A path that the session wrote (such as the pictures in `check.json`) is only given when it is such a file. The files endpoint is unchanged.

### Votes and states

The readers' votes are counted, not settled again: the activity does not repeat `extract.py`'s rules (text layer, spelling, second model). A read counts when it is of the piece's present cut (the script's hash of its pictures) and of the present description of its kind (the newest `kind_def` for that kind). For each attribute (`kind`, `title`, `text`, `back_text`, `fields.<name>`) the reads give the same value (`agreed`, spaces ignored) or `votes` lists the versions, most first, with `has_majority` when one has 2 or more reads and the most. A design's state: `unread` without reads; `agree` once `components.json` has it; after a check that came after its last read, `disagree` when the check still lists it (`conflicts`, `text_uncertain`) and `agree` when not; before that, `agree` when every attribute has a majority and `again` when not. A rules region is `agree` when its merged text (`region_NN.txt`) is newer than its last read, when 2 reads have the same words, or when one read has the words of Tesseract or of the PDF's text layer.

### Times

| Source | `at` |
| --- | --- |
| The recording and the events | Their own time |
| A read or call file: written once | When it was written |
| `items.json`, `groups.json`, `config.json`, `items/`, `contact/`, `preview/`, `rules/regions.json`, the region pictures: written again as the session goes on | The earlier of their last write and the first read: every read needs them |
| `check.json`, `rules_conflicts.json`, `second.json`, `audit.json`, the decisions in `config.json` | Their last write: their flags show from the last check on |
| Every file | Kept between the run's start and the end of the extraction: a copied run folder has the times of the copy |

### Replay

`elapsed_s` uses the clock of `replay`: 409 while the run has not ended, and the whole activity once `elapsed_s` reaches the run's duration. Before that, entries whose `at` is later are left out, and the counts, rounds, votes, states and cost come from what is left. The time left is the estimate at that moment. Files that are written again hold their last version, which a replay cannot rewind: the kinds and the session's decisions in `config.json`, the merged rules text, and the pictures the files endpoint serves. A read of an earlier cut counts as long as no read of the present cut is there.

### Time left

From how long the rounds took in 31 earlier runs of the skill: the median and spread of the first two rounds, and for reading and what follows a fit on the number of designs and rules regions. While the readers read and have done at least 15% of the reads (2 per design, 1 per region), the reading pace so far gives the rest of the round. `is_over` says the round takes longer than the earlier runs did.

### Speed

Each call lists the folder once. A file that is parsed is kept, by its time and size, for the next call; so are the hashes of the piece pictures. On copies of finished runs of the skill, a call takes about 100 to 120 ms the first time and 50 ms after that, for 450 to 600 KiB of JSON. The recording changes at every poll, so it is read again each time: with a recording of 1 MiB that grows between calls, a call takes about 90 ms. The files are read in a thread, so other calls go on meanwhile.

## Run folder

```text
<data dir>/runs/<id>/
  run.json               status
  events.jsonl           events of the whole run
  analysis_request.json  timings and focus from the start
  input/                 uploaded files; empty when the run reuses an extraction
  work/skill/            the skill session: PDFs, skill copy, its work/ and results/; not when the run reuses
  work/session.jsonl     the recording of the skill session; not when the run reuses
  work/session.failed    when a message could not be recorded: its time and error
  work/proposal.json     cost of the game model proposal; not when the run reuses
  work/supervisor.json   the largest running total of the Supervisor session, and whether it used up its budget
  work/analysis_cost.json  the largest running total of the analysis session, so that it survives checkpoint B
  work/earlier/          the first try of a step the Supervisor retried: skill/, proposal.json
  results/               rules.md, components.json, game_model_v1.json; no game_model_v1.json when the run reuses
  analysis/
    00*, 01_*            session input
    events.jsonl         events of the analysis session
    out/                 analysis output
    check.json           validator result
    check.log            validator stderr
```
