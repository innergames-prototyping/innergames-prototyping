# Backend

Python backend (FastAPI, Pydantic). It has one phase for now: **extraction**. From the PDFs of a
board game it makes the rules text (`rules.txt`), the list of components (`components.json`) and
a first game model (`game_model_v1.json`: rules, components, action kinds and game variables).

A run starts the `extract-game-components` skill (`.claude/skills/`) in a headless Claude Code
session on Haiku, the way the skill's own test runs start it (`app/extraction/skill.py`), and
delivers its `rules.txt` and `components.json` unchanged. One tool-less reader call then proposes
the game model from them. `app/extraction/` also holds a port of the skill to the Claude Agent SDK
(`agent.py`, `tools.py` and the steps), which the command line's `run` and `tool` still use.

## Install

```
uv sync
```

Python 3.14 or newer, `claude` on the PATH, and Nix: the skill's `extract.py` starts its own
nix-shell with its packages and Tesseract.

## Claude access

With `ANTHROPIC_API_KEY` set, Claude Code uses that key. Without it, Claude Code uses the login of
the local Claude Code installation.

## Settings

Environment variables:

| Variable                    | Default         | What it sets                                 |
| --------------------------- | --------------- | -------------------------------------------- |
| `INNERGAMES_DATA_DIR`       | `~/.innergames` | Folder with one subfolder per extraction run |
| `INNERGAMES_AGENT_MODEL`    | `haiku`         | Model of the agent session of the port       |
| `INNERGAMES_READER_MODEL`   | `haiku`         | Model of the game model proposal             |
| `INNERGAMES_PARALLEL_READS` | `12`            | Reader calls of the port at the same time    |

## Run the server

```
uv run uvicorn app.main:app --host 127.0.0.1
```

## Test it

Four ways. Run all commands from `backend/`.

**1. Tests.** They never call a real model.

```
uv run pytest
```

**2. Command line**, without the server:

```
uv run python -m app.extraction run rules.pdf cards.pdf [--run-dir DIR]
uv run python -m app.extraction tool render_pdfs --run-dir DIR
uv run python -m app.extraction tool update_config --run-dir DIR '{"changes": {"game": {"title": "X"}}}'
uv run python -m app.extraction propose --run-dir DIR
```

`run` does the whole flow of the port, prints every tool call live, then the agent's reply and the
cost.
`tool` runs one step by hand and prints what the agent would see. `propose` makes the game model
from `results/` of a finished run.

**3. The whole pipeline**: an extraction run as the API starts it, then the v5 simulation in
`analysis-pipeline/` from its `rules.txt` and `components.json`, then `check_outputs.py`:

```
uv run python -m app.pipeline <folder with the PDFs>
```

The simulation runs headless on Claude Opus with high effort and can take hours.

**4. API**, with the server running:

```
curl -F files=@rules.pdf -F files=@cards.pdf http://127.0.0.1:8000/api/extractions
curl http://127.0.0.1:8000/api/extractions
curl http://127.0.0.1:8000/api/extractions/<id>
curl 'http://127.0.0.1:8000/api/extractions/<id>/events?after=0'
curl http://127.0.0.1:8000/api/extractions/<id>/files/results/rules.txt
curl -X POST http://127.0.0.1:8000/api/extractions/<id>/cancel
```

Only real PDFs are accepted; otherwise the answer is 400 and names the refused files. A second upload while a run is running gives 409. The state of a run is
`running`, `done`, `failed`, `cancelled` or `interrupted` (the backend stopped during the run).

## Run folder

`<data dir>/runs/<id>/`:

```
run.json        status of the run
events.jsonl    every tool call and text block of the session
input/          the uploaded files
work/skill/     the skill session's folder: the PDFs, its read-only copy of the skill, its log in
                claude.jsonl, and what extract.py makes in work/ and results/ (review.html in
                work/ shows each rules region beside its text, for a person to check)
work/simulation/  the simulation, when the run was started by app.pipeline
results/        rules.txt, components.json, game_model_v1.json
```
