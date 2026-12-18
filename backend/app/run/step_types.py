"""The types of the Steps of a run: the functions behind the Steps, one Step, the decision at a
step boundary, and the run a walk takes the Steps of. `run_steps.py` takes the Steps;
`supervisor.py` asks the Supervisor at the step boundary."""

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path

from ..analysis.kit import AnalysisError
from ..analysis.repair import RoundFix
from ..analysis.session import AnalysisResult, ResumedRound, Steering
from ..claude import NEW_SESSION_COST, RunningCost, SupervisorDecision
from ..events import EventKind
from ..extraction.models import GameModel
from ..extraction.skill import EventSink, SkillResult
from ..json_types import JsonObject
from ..reader import Reader
from ..settings import Settings
from ..workspace import Workspace
from .run_models import AnalysisRequest, Checkpoint, RunEvent, RunStatus, StepName
from .run_store import (
    read_analysis_cost,
    read_supervisor_cost,
    read_supervisor_file,
    write_analysis_cost,
)

SkillFunction = Callable[[Workspace, Settings, EventSink], Awaitable[SkillResult]]
ProposeFunction = Callable[[Workspace, Reader], Awaitable[GameModel]]
AnalysisFunction = Callable[
    [Path, Path, str, JsonObject | None, JsonObject | None, EventSink, bool],
    Awaitable[AnalysisResult],
]
ResumeFunction = Callable[[ResumedRound, Steering], Awaitable[AnalysisResult]]
FixFunction = Callable[[ResumedRound, RoundFix], Awaitable[AnalysisResult]]
RunEventSink = Callable[[EventKind, str], RunEvent]
"""Adds an event to the run and returns it."""


class RunStopped(Exception):
    """The step boundary stopped the run. The message is the reason, the error of the run."""


@dataclass(frozen=True)
class Decision:
    """What the step boundary decided after a Step."""

    decision: SupervisorDecision
    reason: str = ""
    note: str | None = None
    """For a retry: what the Supervisor asks the Step to fix."""


CONTINUE = Decision("continue")


@dataclass(frozen=True)
class StepFailed:
    """A Step that raised a step error instead of giving a result: a session that ended without
    one, a game model proposal that was not valid, or an analysis error such as a missing kit. It
    goes to the step boundary as a Step whose fixed checks fail: the fixed rule stops the run with
    the error."""

    error: Exception


@dataclass(frozen=True)
class Step[T]:
    """One Step: how to take it, the fixed rule that judges its result, what it cost, and how to
    retry it."""

    name: StepName
    take: Callable[[], Awaitable[T]]
    rule: Callable[[T], Decision]
    """The fixed rule of the run: the decision when nothing else decides."""
    cost: Callable[[T], float | None]
    """What the Step cost, for the Supervisor's summary; None when unknown."""
    retry: Callable[[T | StepFailed, str | None], Awaitable[T]] | None = None
    """Takes the Step again, given its last result and the note of the decision. None when the
    Step has no retry: a retry stops the run."""
    can_retry: Callable[[T | StepFailed], bool] = lambda _: True
    """Whether a retry fits the result. When it does not, a retry of the Supervisor leaves the
    decision to the fixed rule."""


@dataclass(frozen=True)
class Entry:
    """Where a walk starts: the start of the run, or the checkpoint a person continued."""

    continued_at: Checkpoint | None = None
    analysis: AnalysisRequest | None = None
    """The designer numbers of a run that has an analysis, for its first analysis round."""
    steering: Steering | None = None
    """What the person gave at checkpoint B."""
    replaced: list[str] = field(default_factory=list)
    """The files the person replaced at checkpoint A, relative to the run folder."""

    def steering_lines(self) -> list[str]:
        """What the person changed at the checkpoint this walk continued at, as lines of the next
        summary, so the Supervisor does not judge the person's files as a Step's own."""
        if self.continued_at is None:
            return []
        lines = [f"the person replaced {name}" for name in self.replaced]
        if self.steering is not None:
            lines += _steering_lines(self.steering)
        if not lines:
            lines = ["the person approved the files as they were"]
        return [f"checkpoint {self.continued_at}: {line}" for line in lines]


def _steering_lines(steering: Steering) -> list[str]:
    lines = []
    if steering.timings is not None:
        lines.append(f"new timings: {json.dumps(steering.timings, ensure_ascii=False)}")
    if steering.focus is not None:
        lines.append(f"new focus: {json.dumps(steering.focus, ensure_ascii=False)}")
    lines += [f"answer to a designer question: {answer}" for answer in steering.answers]
    if steering.note:
        lines.append(f"note: {steering.note}")
    return lines


@dataclass(frozen=True)
class Waiting:
    """The checkpoint a run waits at, and the files the person checks there."""

    checkpoint: Checkpoint
    files: list[str]


@dataclass
class ActiveRun:
    """The run a walk takes the Steps of."""

    workspace: Workspace
    status: RunStatus
    on_event: RunEventSink
    analysis_cost: RunningCost = field(init=False, default=NEW_SESSION_COST)
    """What the analysis session cost so far (ADR 0015)."""
    supervisor_cost: RunningCost = field(init=False, default=NEW_SESSION_COST)
    """What the Supervisor session cost so far (ADR 0015)."""
    is_supervisor_budget_used: bool = field(init=False, default=False)
    """Whether the Supervisor used up its budget for the run: it is not asked again."""
    steering: list[str] = field(init=False, default_factory=list)
    """What the person changed at the checkpoint the run continued at, for the next summary
    the Supervisor gets."""

    def resumed_round(self, model: str) -> ResumedRound:
        """The analysis session of the run, for a round that resumes it."""
        session_id = self.status.analysis_session_id
        if session_id is None:
            raise AnalysisError("the run has no analysis session to continue")
        folder, runlog = self.workspace.analysis, self.status.analysis_runlog
        return ResumedRound(folder, model, session_id, self.on_event, runlog)

    def keep_analysis_cost(self, reported: float | None) -> None:
        """Records the running total the latest analysis round reported, None when it did not
        say (ADR 0015). The largest total is saved too, for the walk after checkpoint B."""
        self.analysis_cost = self.analysis_cost.after(reported)
        self.status.analysis_cost_usd = self.analysis_cost.total_usd
        write_analysis_cost(self.workspace, self.analysis_cost)

    def __post_init__(self) -> None:
        self.analysis_cost = read_analysis_cost(self.workspace, self.status)
        self.supervisor_cost = read_supervisor_cost(self.workspace, self.status)
        saved = read_supervisor_file(self.workspace)
        self.is_supervisor_budget_used = saved is not None and saved.is_budget_used
