# Backend

Python backend (FastAPI, Pydantic). A run has two phases: **extraction** and **analysis**. The
flow, API and checkpoints are in [Pipeline Flow](../docs/backend/pipeline-flow.md).

From the PDFs of a board game, extraction makes the rules text (`rules.md`), the list of components
(`components.json`) and a first game model (`game_model_v1.json`: rules, components, action kinds
and game variables).

The extraction is the `extract-game-components` skill in `.claude/skills/` at the repo root, run in a
Claude Agent SDK session (`app/extraction/skill.py`) set up as the skill's own test runs were. Its
orchestrator makes the judgments; the skill's `extract.py` does the mechanical steps and the bulk
reading. The copy of the skill is the skill's own, except that its reader calls go through the
Agent SDK instead of `claude -p`. One more model call then proposes the game model.

## Only with files you trust

The backend has a model write and run code on this machine, as your user, steered by the files you
give it: the uploaded files, the files you replace at checkpoint A, and the answers and note at
checkpoint B. That code can read and change any file your user can, and reach the network. This holds
for the server and for `python -m app.extraction` and `python -m app.analysis` alike. A guard
(`app/extraction/guard.py`) checks only the paths a tool call names, not the ones code builds at run
time, so it limits this but does not stop it. The analysis session has no cost cap.

Binding the server to `127.0.0.1` keeps other machines out, but not other processes on this machine or
a page open in your browser: the API has no login and no Origin check, so either can start a run. An
upload has no size limit.

Run the backend only on your own machine, and only with files you trust.

## Install

```
uv sync
```

Python 3.13 or newer. The extraction also needs on the PATH:

- `claude`, the Claude Code CLI. The Agent SDK runs it for the skill session and for the calls of
  `extract.py`.
- `nix-shell`. `extract.py` starts its own nix-shell with its Python packages, poppler and
  Tesseract, so the first run takes a while.

## Claude access

With `ANTHROPIC_API_KEY` set, Claude Code uses that key. Without it, Claude Code uses the login of
the local Claude Code installation. This holds for the calls of `extract.py` too.

## Settings

Environment variables:

| Variable                         | Default           | What it sets                                 |
| -------------------------------- | ----------------- | -------------------------------------------- |
| `INNERGAMES_DATA_DIR`            | `~/.innergames`   | Folder with one subfolder per extraction run |
| `INNERGAMES_AGENT_MODEL`         | `opus`            | Model of the extraction skill's orchestrator |
| `INNERGAMES_READER_MODEL`        | `haiku`           | Model of the game model proposal             |
| `INNERGAMES_ANALYSIS_MODEL`      | `claude-opus-5-5` | Model of the analysis session                |
| `INNERGAMES_SUPERVISOR_MODEL`    | `sonnet`          | Model of the Supervisor session              |
| `INNERGAMES_RECORD_SESSIONS_DIR` | not set (off)     | Folder for recorded message streams          |

The skill picks the models of its own calls: Haiku for the bulk reading, Sonnet for the arbiter,
second opinions, rules audit and the handover after Round 3, and Opus for the whole-page reads on
pages without a text layer.

## Run the server

```
uv run uvicorn app.main:app --host 127.0.0.1
```

Read [Only with files you trust](#only-with-files-you-trust) first.

## Test it

Three ways. Run all commands from `backend/`.

**1. Checks and tests.** They never call a real model. Run every check (ADR folder pairs, lock file, Ruff lint and format, strict mypy, pytest, and the frontend checks) from the repository root:

```
./scripts/check.sh
```

`./scripts/check.sh backend` runs only the backend checks. `./scripts/check.sh frontend` runs only the frontend checks; see [`frontend/README.md`](../frontend/README.md).

To run the checks automatically before every commit, enable the repository hook once per clone (the Nix devshell does this automatically):

```
git config core.hooksPath .githooks
```

The hook always blocks game PDFs and `.env` files. It skips the checks with a warning when `uv` or Ruff cannot run, such as in the Nix devshell. It runs only the backend checks when npm or `frontend/node_modules` is missing.

To run only pytest from `backend/`:

```
uv run pytest
```

**2. Command line**, without the server:

```
uv run python -m app.extraction run rules.pdf cards.pdf [--run-dir DIR]
uv run python -m app.extraction propose --run-dir DIR
```

`run` does the whole flow, prints every tool call of the skill session live, then its reply and the
cost. A run costs a few dollars and takes a while: try it on a small game first. `propose` makes the
game model from `results/` of a finished run.

**3. API**, with the server running:

```
curl -F files=@rules.pdf -F files=@cards.pdf http://127.0.0.1:8000/api/v1/extractions
curl http://127.0.0.1:8000/api/v1/extractions
curl http://127.0.0.1:8000/api/v1/extractions/<id>
curl 'http://127.0.0.1:8000/api/v1/extractions/<id>/events?after=0'
curl http://127.0.0.1:8000/api/v1/extractions/<id>/files/results/rules.md
curl -X POST http://127.0.0.1:8000/api/v1/extractions/<id>/cancel
```

PDFs, images (PNG, JPG, WebP and any other format Pillow reads) and plain-text files are accepted.
The contents decide the type, not the name. The skill reads PDFs only, so it gets each image as a
page at 300 dpi and each text file as pages of text. A file the extraction can't read, such as a
damaged or password-protected PDF, is refused before the run starts: the answer is 400 and names
each refused file with the reason. Text in a text file must be UTF-8 and use only the characters
of Windows-1252 (the PDF's standard font), which covers English, Dutch and the other Western
European languages; control characters are refused too. Two files with the same name, or that
become the same PDF for the skill (`board.png` and `board.png.pdf`), are refused. A second upload while a run is running gives 409. The state of a run is
`running`, `done`, `failed`, `cancelled` or `interrupted` (the backend stopped during the run).

## Run folder

`<data dir>/runs/<id>/`:

```
run.json        status of the run
events.jsonl    every tool call and text block of the skill session
input/          the uploaded files
work/skill/     the skill session's folder: the uploads as PDFs, a read-only copy of the skill,
                and what the skill makes in work/ (config.json, renders, crops, reads,
                review.html with each rules region beside its text) and results/
work/proposal.json   the cost of the game model proposal
results/        rules.md, components.json, game_model_v1.json
```
