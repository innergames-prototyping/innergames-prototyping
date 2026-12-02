"""The data of a run: its status in `run.json`, its events in `events.jsonl`, and what a
person sends to start or steer it."""

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from ..json_types import JsonObject

RunState = Literal["running", "waiting", "done", "failed", "cancelled", "interrupted"]
Checkpoint = Literal["A", "B"]
RUN_ID = re.compile(r"^[0-9]{8}-[0-9]{6}-[0-9a-f]{4}$")


class RunBusyError(Exception):
    """A run is already running."""


class RunNotFoundError(Exception):
    pass


class RunNotWaitingError(Exception):
    """The run is not at a checkpoint."""


class RunStatus(BaseModel):
    id: str
    state: RunState
    files: list[str]
    started: datetime
    finished: datetime | None = None
    activity: str = ""
    agent_cost_usd: float | None = None
    """What the skill session cost; None until it ends, or when it ended without saying."""
    reads_cost_usd: float | None = 0.0
    """What the reader calls cost; None while a call's cost is unknown."""
    reply: str = ""
    error: str = ""
    results: list[str] = []
    """Files in `results/`, relative to the run folder."""
    phase: Literal["extraction", "analysis"] = "extraction"
    verify: list[Checkpoint] = []
    """The checkpoints where this run waits for a person."""
    checkpoint: Checkpoint | None = None
    checkpoint_files: list[str] = []
    """What the person reviews at the checkpoint, relative to the run folder."""
    source_run: str | None = None
    """The earlier run whose extraction results this analysis uses."""
    analysis_session_id: str | None = None
    analysis_cost_usd: float = 0.0
    analysis_runlog: str | None = None
    analysis_validator: int | None = None
    """Exit code of the kit's validator: 0 passed, 1 failed, 2 could not finish."""


@dataclass(frozen=True)
class AnalysisRequest:
    """The designer numbers for the analysis of a run. Their shape is the analysis kit's."""

    timings: JsonObject | None = None
    focus: JsonObject | None = None


@dataclass(frozen=True)
class CheckpointASteering:
    """Replaced extraction results."""

    rules: bytes | None = None
    components: bytes | None = None


class RunEvent(BaseModel):
    index: int
    """Starts at 1. `events(id, after=n)` returns the events with a higher index."""
    at: datetime
    kind: str
    text: str
