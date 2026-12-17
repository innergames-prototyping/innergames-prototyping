"""The runs on disk: one folder per run under `settings.runs_dir/<id>`, with its `run.json` and
`events.jsonl` (the paths are in `Workspace`). These functions read and write the files; only
`RunManager` (`runs.py`) decides the state of a run."""

from datetime import UTC, datetime
from pathlib import Path

from ..events import EventKind
from ..workspace import Workspace
from .run_models import RUN_ID, RunEvent, RunNotFoundError, RunStatus


def now() -> datetime:
    """The current time in UTC, as runs record it."""
    return datetime.now(UTC)


def run_folder(runs_dir: Path, run_id: str) -> Workspace:
    """The folder of `run_id`, also when it does not exist."""
    if not RUN_ID.match(run_id):
        raise RunNotFoundError(run_id)
    return Workspace(runs_dir / run_id)


def read_status(workspace: Workspace, run_id: str) -> RunStatus:
    """The saved `run.json` of a run, as it is on disk."""
    path = workspace.status_file
    if not path.exists():
        raise RunNotFoundError(run_id)
    return RunStatus.model_validate_json(path.read_text())


def run_ids(runs_dir: Path) -> list[str]:
    """The ids of the run folders with a `run.json`, newest first."""
    if not runs_dir.exists():
        return []
    ids = sorted(
        (path.name for path in runs_dir.iterdir() if RUN_ID.match(path.name)), reverse=True
    )
    return [run_id for run_id in ids if Workspace(runs_dir / run_id).status_file.exists()]


def read_events(workspace: Workspace, after: int) -> list[RunEvent]:
    """The events of a run with an index above `after`."""
    path = workspace.events_file
    if not path.exists():
        return []
    events = [RunEvent.model_validate_json(line) for line in path.read_text().splitlines()]
    return [event for event in events if event.index > after]


class EventLog:
    """Appends events to `events.jsonl` with a running index."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.count = len(path.read_text().splitlines()) if path.exists() else 0

    def add(self, kind: EventKind, text: str) -> None:
        self.count += 1
        event = RunEvent(index=self.count, at=now(), kind=kind, text=text)
        with self.path.open("a") as file:
            file.write(event.model_dump_json() + "\n")
