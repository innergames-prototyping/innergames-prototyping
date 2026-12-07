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

| Variable                    | Default           | What it sets                                 |
| --------------------------- | ----------------- | -------------------------------------------- |
| `INNERGAMES_DATA_DIR`       | `~/.innergames`   | Folder with one subfolder per extraction run |
| `INNERGAMES_AGENT_MODEL`    | `opus`            | Model of the extraction skill's orchestrator |
| `INNERGAMES_READER_MODEL`   | `haiku`           | Model of the game model proposal             |
| `INNERGAMES_ANALYSIS_MODEL` | `claude-opus-5-5` | Model of the analysis session                |

The skill picks the models of its own calls: Haiku for the bulk reading, Sonnet for the arbiter,
second opinions, rules audit and the handover after Round 3.

## Run the server

```
uv run uvicorn app.main:app --host 127.0.0.1
```

Run it only on your own machine, and only with PDFs you trust. The analysis session runs Python
that the model wrote, on this machine, with Bash, Read, Write and Edit and no guard like the
extraction session's (#156). What the model writes comes from the uploaded PDFs. The API has no
login and no limit on the size of an upload, so keep it bound to `127.0.0.1`.

## Test it

Three ways. Run all commands from `backend/`.

**1. Tests.** They never call a real model.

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

Only PDF files (a `.pdf` that is a real PDF) are accepted, since the skill reads PDFs only; otherwise
the answer is 400 and names the refused files. A second upload while a run is running gives 409. The state of a run is
`running`, `done`, `failed`, `cancelled` or `interrupted` (the backend stopped during the run).

## Run folder

`<data dir>/runs/<id>/`:

```
run.json        status of the run
events.jsonl    every tool call and text block of the skill session
input/          the uploaded PDFs
work/skill/     the skill session's folder: a copy of the PDFs, a read-only copy of the skill,
                and what the skill makes in work/ (config.json, renders, crops, reads,
                review.html with each rules region beside its text) and results/
work/proposal.json   the cost of the game model proposal
results/        rules.md, components.json, game_model_v1.json
```
