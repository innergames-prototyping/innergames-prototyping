"""The backend on the fixture runs, with fake sessions: starting, continuing and stopping a run
work, and no model is called, so nothing costs money. From `backend/`:

    export INNERGAMES_DATA_DIR=<data folder>
    uv run uvicorn --factory tests.fixture_runs.server:create_fixture_app --port 8000

`npm run dev:fixtures` in `frontend/` makes the data folder and starts this with the frontend.
A fake run reads and simulates in a few seconds, and gives the results of the fixture runs.
"""

import asyncio
import os
from pathlib import Path

from fastapi import FastAPI

from app.analysis.kit import AnalysisError
from app.analysis.repair import CheckItem
from app.analysis.session import AnalysisResult, Steering
from app.extraction.skill import EventSink, SkillResult
from app.json_types import JsonObject
from app.main import create_app
from app.reader import Reader, RecordedReader
from app.run.runs import RunManager
from app.settings import Settings, load_settings
from app.workspace import Workspace, save_json

from . import make
from . import timeline as t

PAUSE_S = float(os.environ.get("INNERGAMES_FIXTURE_PAUSE_S", "1.5"))
"""Seconds between two events of a fake session."""

SESSION = "fixture-session"


async def _play(steps: list[t.Step], on_event: EventSink) -> None:
    """Sends the session's own events of `steps`; the run adds its phase and step events."""
    for _, kind, text in steps:
        if kind in ("text", "tool_call"):
            await asyncio.sleep(PAUSE_S)
            on_event(kind, text)


def _write(root: Path, files: dict[str, Path | str]) -> None:
    for relative, source in files.items():
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(source.read_text() if isinstance(source, Path) else source)


async def skill(workspace: Workspace, settings: Settings, on_event: EventSink) -> SkillResult:
    await _play(t.EXTRACTION, on_event)
    _write(workspace.root, make.READING)
    return SkillResult("The rules text and the component file are ready.", 1.37, is_error=False)


async def propose(workspace: Workspace, reader: Reader) -> None:
    """The game model proposal: no screen shows it, so the file only passes the fixed check."""
    save_json(workspace.game_model, {"fixture": "no game model"})


async def _simulate(folder: Path, on_event: EventSink) -> AnalysisResult:
    await _play(t.ANALYSIS_AFTER_B, on_event)
    _write(folder.parent, {**make.ANALYSIS, f"{make.OUT}/headline.json": make.headline()})
    return AnalysisResult(SESSION, "Done.", 4.87, False, "RUNLOG: fixture", 0)


async def analyse(
    results: Path,
    folder: Path,
    model: str,
    timings: JsonObject | None,
    focus: JsonObject | None,
    on_event: EventSink,
    stop_at_b: bool = False,
) -> AnalysisResult:
    await _play(t.ANALYSIS_TO_B, on_event)
    _write(folder.parent, make.TO_B)
    if stop_at_b:
        return AnalysisResult(SESSION, "CHECKPOINT B", 1.62, False, None, None, True)
    return await _simulate(folder, on_event)


async def resume(
    folder: Path, model: str, session_id: str, steering: Steering, on_event: EventSink
) -> AnalysisResult:
    return await _simulate(folder, on_event)


async def repair(
    folder: Path,
    model: str,
    session_id: str,
    failed: list[CheckItem],
    on_event: EventSink,
    runlog: str | None,
) -> AnalysisResult:
    """Never called: the fake output check passes. A real repair would call a model."""
    raise AnalysisError("the fixture server does not repair")


def create_fixture_app() -> FastAPI:
    """The app, on the data folder in `INNERGAMES_DATA_DIR`. Never on `~/.innergames`."""
    if "INNERGAMES_DATA_DIR" not in os.environ:
        raise SystemExit("Set INNERGAMES_DATA_DIR to the folder of the fixture runs.")
    settings = load_settings()
    reader = RecordedReader(lambda *_: {})
    runs = RunManager(settings, reader, skill, propose, analyse, resume, repair)
    return create_app(settings, runs)
