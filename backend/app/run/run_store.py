"""The runs on disk: one folder per run under `settings.runs_dir/<id>`, with its `run.json` and
`events.jsonl` (the paths are in `Workspace`)."""

import logging
from datetime import UTC, datetime
from pathlib import Path

from ..events import EventKind
from ..settings import Settings
from ..workspace import Workspace
from .cost import CostSum
from .run_models import RUN_ID, RunEvent, RunNotFoundError, RunStatus

log = logging.getLogger(__name__)


def now() -> datetime:
    """The current time in UTC, as runs record it."""
    return datetime.now(UTC)


class RunStore:
    """Reads and saves the runs in `settings.runs_dir`."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._active_id: str | None = None
        self._costs = CostSum()

    def get(self, run_id: str) -> RunStatus:
        path = self._folder(run_id).status_file
        if not path.exists():
            raise RunNotFoundError(run_id)
        status = RunStatus.model_validate_json(path.read_text())
        if status.state == "running" and run_id != self._active_id:
            # The backend stopped during this run. Nothing runs it now.
            status.state = "interrupted"
            status.finished = status.finished or now()
            try:
                path.write_text(status.model_dump_json(indent=1))
            except OSError as error:
                log.warning("cannot mark run %s as interrupted: %s", run_id, error)
        return status

    def list_runs(self) -> list[RunStatus]:
        """All runs, newest first."""
        return [self.get(run_id) for run_id in self._run_ids()]

    def _run_ids(self) -> list[str]:
        """The ids of the run folders with a `run.json`, newest first."""
        if not self.settings.runs_dir.exists():
            return []
        ids = sorted(
            (path.name for path in self.settings.runs_dir.iterdir() if RUN_ID.match(path.name)),
            reverse=True,
        )
        return [run_id for run_id in ids if self._folder(run_id).status_file.exists()]

    def events(self, run_id: str, after: int = 0) -> list[RunEvent]:
        self.get(run_id)
        path = self._folder(run_id).events_file
        if not path.exists():
            return []
        events = [RunEvent.model_validate_json(line) for line in path.read_text().splitlines()]
        return [event for event in events if event.index > after]

    def workspace(self, run_id: str) -> Workspace:
        self.get(run_id)
        return self._folder(run_id)

    def _folder(self, run_id: str) -> Workspace:
        """The folder of `run_id`, also when it does not exist."""
        if not RUN_ID.match(run_id):
            raise RunNotFoundError(run_id)
        return Workspace(self.settings.runs_dir / run_id)

    def _save(self, workspace: Workspace, status: RunStatus) -> None:
        status.results = sorted(
            workspace.rel(path) for path in workspace.results.iterdir() if path.is_file()
        )
        status.reads_cost_usd = self._costs.total(workspace)
        workspace.status_file.write_text(status.model_dump_json(indent=1))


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
