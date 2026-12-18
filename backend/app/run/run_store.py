"""The runs on disk: one folder per run under `settings.runs_dir/<id>`, with its `run.json` and
`events.jsonl` (the paths are in `Workspace`). These functions read and write the files; only
`RunManager` (`runs.py`) decides the state of a run."""

from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel

from ..claude import RunningCost
from ..events import EventKind
from ..workspace import Workspace, save_json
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

    def add(self, kind: EventKind, text: str) -> RunEvent:
        self.count += 1
        event = RunEvent(index=self.count, at=now(), kind=kind, text=text)
        with self.path.open("a") as file:
            file.write(event.model_dump_json() + "\n")
        return event


class SupervisorFile(BaseModel):
    """`work/supervisor.json`: what the run keeps of its Supervisor session besides `run.json`,
    so that it survives a restart."""

    largest_cost_usd: float | None = None
    """The largest running total of the session, also when the latest is unknown."""
    is_budget_used: bool = False
    """Whether the session used up its budget for the run: the run does not ask it again."""


def read_supervisor_file(workspace: Workspace) -> SupervisorFile | None:
    """The run's `work/supervisor.json`; None before the first Supervisor turn."""
    if not workspace.supervisor.exists():
        return None
    return SupervisorFile.model_validate_json(workspace.supervisor.read_text())


def read_supervisor_cost(workspace: Workspace, status: RunStatus) -> RunningCost:
    """What the Supervisor session cost so far. `run.json` has the latest total; the largest total
    is in `work/supervisor.json`, so that it survives a restart when the latest is unknown."""
    saved = read_supervisor_file(workspace)
    largest = status.supervisor_cost_usd if saved is None else saved.largest_cost_usd
    return RunningCost(status.supervisor_cost_usd, largest)


class AnalysisCostFile(BaseModel):
    """`work/analysis_cost.json`: the largest running total of the analysis session, so that it
    survives checkpoint B and a restart when the latest total is unknown (ADR 0015)."""

    largest_cost_usd: float | None = None


def read_analysis_cost(workspace: Workspace, status: RunStatus) -> RunningCost:
    """What the analysis session cost so far: the latest total from `run.json`, the largest from
    `work/analysis_cost.json`. A run without that file had at most one round, so its latest
    total is its largest."""
    stored = status.analysis_cost_usd
    if not workspace.analysis_cost.exists():
        return RunningCost(stored, stored)
    saved = AnalysisCostFile.model_validate_json(workspace.analysis_cost.read_text())
    return RunningCost(stored, saved.largest_cost_usd)


def write_analysis_cost(workspace: Workspace, cost: RunningCost) -> None:
    save_json(
        workspace.analysis_cost, AnalysisCostFile(largest_cost_usd=cost.largest_usd).model_dump()
    )


def write_supervisor_file(workspace: Workspace, cost: RunningCost, is_budget_used: bool) -> None:
    saved = SupervisorFile(largest_cost_usd=cost.largest_usd, is_budget_used=is_budget_used)
    save_json(workspace.supervisor, saved.model_dump(mode="json"))
