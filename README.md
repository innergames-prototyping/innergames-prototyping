# InnerGames Prototyping

A local tool for InnerGames that reads the files of a board game prototype (rules, card sheets,
boards) and simulates the game, to find dead ends, imbalance and other problems before the game is
printed and played by people.

A run has two phases. The **extraction** turns the PDFs into a rules text and a list of every
component in the box. The **analysis** builds a model of the game from those two files, simulates
it and writes a report. Both phases are Claude sessions started by the backend.

## Quickstart

### 1. Install the tools

- [Git](https://git-scm.com)
- Python 3.13 or newer, and [uv](https://docs.astral.sh/uv/)
- [Claude Code](https://docs.claude.com/en/docs/claude-code), logged in, or an Anthropic API key
- [Nix](https://nixos.org/download/): the extraction's `extract.py` starts its own `nix-shell` with
  poppler and Tesseract

On Windows, work inside WSL 2: Nix doesn't run on Windows itself.

### 2. Install the backend

```
git clone https://github.com/innergames-prototyping/innergames-prototyping.git
cd innergames-prototyping/backend
uv sync
```

To use an API key instead of your Claude Code login, set it once in your shell profile:

```
export ANTHROPIC_API_KEY=sk-ant-...
```

### 3. Start the backend

```
uv run uvicorn app.main:app --host 127.0.0.1
```

Run it only on your own machine and only with files you trust: the sessions write and run code as
your user ([why](backend/README.md#only-with-files-you-trust)).

### 4. Run a first analysis

In a second terminal, upload the files of one game:

```
curl -F files=@rules.pdf -F files=@cards.pdf http://127.0.0.1:8000/api/v1/runs
```

The answer has the run's `id`. Follow the run with:

```
curl http://127.0.0.1:8000/api/v1/runs/<id>
```

A run uses Claude and takes a while: the extraction about 10 to 15 minutes and a few dollars, the
analysis longer and more (one measured analysis cost $14, #191). Try a small game first. When the state is `done`, the report is at
`~/.innergames/runs/<id>/analysis/out/REPORT.md`.

The API, the checkpoints where a run waits for you, and the settings are in the
[backend README](backend/README.md) and [Pipeline Flow](docs/backend/pipeline-flow.md).

### 5. Run the tests

```
cd backend
uv run pytest
```

The tests never call a model.

## Repository

| Folder | What it holds |
| --- | --- |
| `backend/` | The Python backend (FastAPI) that runs the extraction and the analysis |
| `.claude/skills/extract-game-components/` | The extraction skill the backend runs |
| `analysis-pipeline/` | The analysis kit the analysis session works from |
| `docs/` | Documentation for people, published by `docs-site/` |
| `context/` | Decisions (ADRs) and specs, for people and coding agents |

## Contributing

Read the [Development Workflow](docs/project/DevelopmentWorkflow.md) and [AGENTS.md](AGENTS.md).
Branch from `staging` and open pull requests into `staging`.

With Nix, `nix develop` (or [direnv](https://direnv.net) with the `.envrc`) gives the dev shell and
turns on the git hook that keeps game PDFs and env files out of git. Without it, turn the hook on
once per clone:

```
git config core.hooksPath .githooks
```

The documentation site: `cd docs-site && npm install && npm run dev` (see
[docs-site/README.md](docs-site/README.md)).
