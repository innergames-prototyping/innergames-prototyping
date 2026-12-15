# Pipeline Flow

How one run goes through the backend, from upload to results. Code: `backend/app/extraction/` and `backend/app/analysis/`.

## One run

```mermaid
flowchart TD
    start["POST /api/v1/runs<br/>files, optional timings, focus, verify, new_extraction"] --> source{"Source run with the same key?"}
    source -- "no, or new_extraction" --> extraction
    source -- yes --> reuse["Copy rules.md, components.json<br/>from the source run"]
    reuse --> a
    extraction["Extraction<br/>skill session + extract.py"] --> proposal["propose_model<br/>results/game_model_v1.json"]
    proposal --> a{"A in verify?"}
    a -- yes --> waitA["waiting at checkpoint A<br/>rules.md, components.json"]
    waitA -- "continue: approve or replace files" --> copy
    a -- no --> copy["prepare<br/>hash-check kit, copy 00 and 01 files"]
    alone["POST /api/v1/runs/analysis<br/>source_run, optional timings, focus, verify"] --> copy
    copy --> d13["Analysis session<br/>D1 to D3"]
    d13 --> b{"B in verify?"}
    b -- yes --> waitB["waiting at checkpoint B<br/>D01 dossier, D03 duration table"]
    waitB -- "continue: approve or steer<br/>resumes the same session" --> d411
    b -- no --> d411["Analysis session<br/>D4 to D11, report, manifest"]
    d411 --> validate["check_outputs.py on out/"]
    validate -- "exit 0" --> done["done"]
    validate -- "exit 1, fewer than 2 repair rounds" --> repair["Repair round<br/>resumes the same session with the FAIL items"]
    repair --> validate
    validate -- "exit 1 after 2 repair rounds, or exit 2" --> failed["failed"]
```

Uploads must be real PDFs (a `.pdf` name and a `%PDF-` start); any other file gets a 400, as do PNG and JPG files. Any step can end in `failed`. `POST /api/v1/runs/{id}/cancel` ends a running or waiting run as `cancelled`. A run that was `running` when the backend stopped becomes `interrupted`.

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

A run with an analysis does no extraction when an earlier run already extracted the same PDFs (ADR 0014). Code: `backend/app/extraction/reuse.py`.

- Key: a hash of the PDF contents (file names and order ignored), the skill version and the orchestrator model (`INNERGAMES_AGENT_MODEL`). Every run on PDFs records it in `run.json` as `extraction_key`, also a run of `POST /api/v1/extractions`.
- Source run: a run with the same key, a recorded `skill_version` and `agent_model`, and `results/rules.md` and `results/components.json`. Its extraction finished and it went past checkpoint A if it had one: it is in the analysis phase, or it is `done`. How its analysis ended does not matter. A run that waits at A, or whose extraction failed or was cancelled, is never a source run.
- A run with `skill_version` and `agent_model` but no `extraction_key`, saved before keys were recorded, gets its key from the PDFs in its `input/`.
- Choice: a run whose files a person replaced at checkpoint A first (`corrected_at_a` in `run.json`), then the newest.
- Reuse: the run copies `rules.md` and `components.json` of the source run to its own `results/`, records `source_run` and adds an `extraction_reused` event. It does not copy `game_model_v1.json` and does not save the uploaded PDFs, so its `input/` is empty and `reader_model` is not set. `files` lists the names of the uploads.
- Checkpoint A: a run that reuses and has `A` in `verify` waits at A with the copied files. Replaced files change only its own copy. Such a run is a source run only when its files were corrected at A. `POST /api/v1/runs/analysis` still refuses `A`.
- `new_extraction=true` on `POST /api/v1/runs` starts a new extraction although a source run matches. `POST /api/v1/extractions` always extracts.

The lookup reads the `run.json` of every run folder. There is no index.

## Extraction

The extraction is the `extract-game-components` skill in `.claude/skills/`, run in one Agent SDK session (`backend/app/extraction/skill.py`). The session's orchestrator makes the judgments in the five rounds of the skill's `SKILL.md`. The skill's `extract.py` does the mechanical steps and the bulk reading: tool-less calls that each see one item or one region. The copy of the skill is its own, except for the code of those reader calls, which go through the Agent SDK instead of `claude -p`. Every session starts from the isolated options in `backend/app/claude.py` (ADR 0013), with the skill's own setup on top, so Claude sees the same prompts and can run the same commands as in the skill's test runs.

- System prompt: the body of `SKILL.md` with a short preface, as the skill's `run.sh` gives it. A copy of `run.sh` is in `backend/tests/skill_run.sh`, and a test runs it as `batch.sh` does and checks that the session starts Claude with the same arguments, apart from how the SDK talks to Claude (`--output-format`, `--input-format`, `--verbose`), the setting sources (none instead of the run folder's, which has none) and the budget written as `12.0`. The environment adds the isolation variables of `claude.py`
- User prompt: the one of the skill's test runs (`batch.sh`, copied to `backend/tests/skill_batch.sh`): `please extract the pdfs in this folder, store the results and mention an estimation of the cost (orchestration + subagents) at the end. Good luck!`
- Model: `INNERGAMES_AGENT_MODEL`, `opus` by default, effort medium. `extract.py` reads with Haiku, uses Sonnet for the arbiter, second opinions and the rules audit, and Opus for the whole-page reads on pages without a text layer, all at effort high as the tested calls got it from the user settings of the machine they ran on; the handover subagent is Sonnet too.
- Tools: `Bash`, `Read`, `Write`, `Edit` and `Agent`, in Claude Code's auto mode as in the skill's test runs (`batch.sh` starts `run.sh` with `--permission-mode auto`): `extract.py` is always allowed, and auto mode decides on other commands. File tools are denied in `.claude/`. No user settings, skills or MCP servers.
- Guard: a `PreToolUse` hook denies every tool call of the session and its subagent that names a path outside `work/skill/` and `/tmp`, or uses `cd` without a folder, and every call it can't check, because the uploaded PDFs can carry instructions and the API serves the run folder. Paths that code or variables build at run time are left to auto mode. `Read` and `Bash` may also open the session's own tool output that Claude Code saved in its `projects` folder. Replayed over 34 of the skill's test runs, it refuses 14 of their 2431 tool calls.
- Budget: 12 dollars, which only stops a run that loops.
- Folder: `work/skill/` of the run, with a copy of the PDFs and a read-only copy of the skill. Its `results/rules.txt` and `results/components.json` are copied to the run's `results/` as `rules.md` and `components.json`.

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

## Analysis

One Claude Agent SDK session runs the kit in `analysis-pipeline/`. It writes its own engine, simulates the game and writes the output files. The session starts from the isolated options in `backend/app/claude.py` (ADR 0013), with what the kit needs on top, as the earlier `claude -p` runner started it (#128).

- Prompt: `Read 00a_START_HERE.md and follow it.`
- System prompt: the Claude Code preset plus `ENVIRONMENT` in `backend/app/analysis/session.py`, which also tells the session that the `00` and `01` files are read-only and that paths outside its folder and `/tmp` are refused. With B in `verify`, `CHECKPOINT_NOTE` is added.
- Model: `INNERGAMES_ANALYSIS_MODEL`, `claude-opus-5-5` by default, effort high
- Tools: `Bash`, `Read`, `Write`, `Edit`, in `acceptEdits` mode with `Bash` allowed. Unlike the extraction, there is no auto mode: every call the guard lets through runs. No user settings, skills or MCP servers.
- Guard: the extraction's `PreToolUse` hook (`backend/app/guard.py`), for `analysis/` and `/tmp`, because the rules text comes from the uploaded PDFs and the session runs the Python it writes. It is the only check on a tool call. It refuses calls that name a path outside the folder, but it does not see paths that a variable, a symlink or code builds at run time, so a command or script can still reach outside the folder: `cp $HOME/.ssh/id_ed25519 out/k`, `python3 -c "open('../run.json', 'w')"`, or a script written with `Write` and then run. A file copied into `analysis/out/` is served by the files call. Replayed over the one recorded analysis session (the earlier `claude -p` runner, kit v5), it refuses 4 of its 55 tool calls, none of which reaches outside the folder.
- Input: the `00` and `01` files are read-only, but the session can make them writable again. The run fails when the session changed, added or removed one.
- Budget: none, unlike the extraction. The kit's runs go to completion (`AB_prompt_instruments_v5.2.md` §1).

Run the backend only on a trusted machine: an uploaded PDF can carry instructions, and the analysis session can read and copy anything the backend's user can.

```mermaid
flowchart LR
    rules["results/rules.md"] --> r01["01_rules.txt"]
    components["results/components.json"] --> c01["01_components.json"]
    timings["timings"] -.-> t01["01_timings.json"]
    focus["focus"] -.-> f01["01_focus.json"]
    kit["system/00a to 00h<br/>hash-checked"] --> folder["analysis/"]
    r01 --> folder
    c01 --> folder
    t01 -.-> folder
    f01 -.-> folder
    folder --> session["Agent session"]
    session --> out["analysis/out/"]
    out --> check["check_outputs.py<br/>analysis/check.json"]
```

When the output check (`check_outputs.py`) gives exit 1, the run starts a repair round: it resumes the same session with the FAIL items of `analysis/check.json`, each with its `id`, `message` and `fix`, and runs the check again. The session fixes the engine, the runner or the code that writes the output and runs again what it produces, with other parameters if needed. It never edits per-game records, zips, ledger batches or computed numbers by hand, and it regenerates the summary files and `run_manifest.json` from the re-run. A repair reply without a RUNLOG line falls back to the earlier RUNLOG, so the check still runs L1 to L3 and `analysis_runlog` keeps its value. A run gets at most 2 repair rounds, also with `verify` on and after checkpoint B. Exit 2, a session error or a stop at checkpoint B never start one, and neither do WARN items. When items still fail after the second round, the run fails with their ids. The check writes its stderr to `analysis/check.log`; when it gives exit 2, the run fails with the last line of that log, such as the error of a check that crashed. `analysis_repair_rounds` in the status counts the rounds, and `analysis_cost_usd` includes their cost: a resumed session reports the running total of the whole session, so `analysis_cost_usd` is the latest total, not a sum of rounds. When the latest round does not say what it cost, `analysis_cost_usd` is `null`.

`game_model_v1.json` and the original uploads do not go to the analysis. The target play time and player counts are fixed in `00a`.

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
| `tool_call` | A session calls a tool | The tool and its input | |
| `text` | A session writes a text block | The text | |
| `repair_started` | A repair round starts after a failed output check | `repair <n>/2: <failed ids>`, e.g. `repair 1/2: M7, H7` | |
| `run_finished` | The run is done | `done` | |
| `run_failed` | The run failed | The error | |
| `run_cancelled` | The run was cancelled | `cancelled` | |

A run that the backend stopped by a restart has no end event; its status is `interrupted`.

Runs recorded before the kinds were fixed have free-string kinds. The backend reads them as the kinds above: `tool` as `tool_call`, `step` as `step_started`, `phase` as `phase_started`, `phase` with `analysis continues` as `checkpoint_continued` B, `checkpoint` as `checkpoint_reached`, `error` as `run_failed`, `end` as `run_cancelled`, and `warning` as `text`.

`analysis/events.jsonl` is the log of the analysis session only, with `tool_call` and `text` lines. The API does not serve it.

## Replay

A finished run is its own recording: `run.json`, `events.jsonl` and the output files. The client keeps the clock and asks for frames at any speed. Replay calls no model and runs nothing again.

## Run folder

```text
<data dir>/runs/<id>/
  run.json               status
  events.jsonl           events of the whole run
  analysis_request.json  timings and focus from the start
  input/                 uploaded PDFs; empty when the run reuses an extraction
  work/skill/            the skill session: PDFs, skill copy, its work/ and results/; not when the run reuses
  work/proposal.json     cost of the game model proposal; not when the run reuses
  results/               rules.md, components.json, game_model_v1.json; no game_model_v1.json when the run reuses
  analysis/
    00*, 01_*            session input
    events.jsonl         events of the analysis session
    out/                 analysis output
    check.json           validator result
    check.log            validator stderr
```
