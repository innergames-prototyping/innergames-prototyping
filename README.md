# InnerGames Prototyping

This project entails taking InnerGames boardgame project PDFs which contain assets and game rules, digitalising those on the fly and running simulated experiments to test whether there are dead ends and other smells before they're put on paper to be tested by humans.

## Run the extraction app

The app takes a game's PDFs and extracts its rules to `rules.txt` and its components to `components.json`, with the `extract-game-components` skill in `.claude/skills/`. It needs Nix and a logged-in [Claude Code](https://claude.com/claude-code) (`claude`) on the `PATH`. The extraction calls Claude Haiku and takes about 15 minutes for a 12-page rulebook.

The backend's Python packages are in `backend/pyproject.toml`, locked in `backend/uv.lock`. The development shell (`nix develop`, or `direnv allow` once) has uv and Python 3.14; `uv sync` in `backend/` installs the packages in `backend/.venv`. Point your editor's Python interpreter at `backend/.venv` so it finds them.

Start the backend and the frontend in two terminals from the repository root:

```sh
cd backend && uv sync && uv run uvicorn app.main:app
```

```sh
cd frontend && npm install && npm run dev
```

Open http://localhost:5173 and drop the PDFs on the page. Each extraction is a run folder under `~/.innergames/runs/` (see `backend/README.md`): the skill's session works in `work/skill/`, with its log in `claude.jsonl`, and the run's `results/` gets the `rules.txt` and `components.json` it makes, unchanged.

## Run the whole pipeline

`backend/app/pipeline.py` runs the extraction on a folder of PDFs and feeds its `rules.txt` and `components.json` into the v5 simulation in `analysis-pipeline` as `01_rules.txt` and `01_components.json`. The simulation runs headless on Claude Opus with high effort, with no skills, MCP servers or CLAUDE.md, and writes its files to `out/`. `check_outputs.py` then checks them. From `backend/`:

```sh
uv run python -m app.pipeline <folder with the PDFs>
```

The run folder holds the extraction as above, and the simulation in `work/simulation/`: its session log in `claude.jsonl`, its files in `out/` and the check in `check.json`. The simulation plays several thousand games and can take hours.
