"""The data of a run: its status in `run.json`, its events in `events.jsonl`, and what a
person sends to start or steer it."""

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, model_validator

from ..analysis.kit import AnalysisError as AnalysisError
from ..analysis.session import Steering as Steering
from ..claude import SupervisorDecision
from ..events import EventKind
from ..json_types import JsonObject

RunState = Literal["running", "waiting", "done", "failed", "cancelled", "interrupted"]
Checkpoint = Literal["A", "B"]
StepName = Literal["extraction_session", "game_model_proposal", "analysis_round", "output_check"]
RUN_ID = re.compile(r"^[0-9]{8}-[0-9]{6}-[0-9a-f]{4}$")


class RunBusyError(Exception):
    """A run is already running."""


class RunNotFoundError(Exception):
    pass


class RunNotWaitingError(Exception):
    """The run is not at a checkpoint."""


class SupervisorDecisionRecord(BaseModel):
    """One decision of the Supervisor at a step boundary (ADR 0008)."""

    step: StepName
    decision: SupervisorDecision
    reason: str
    at: datetime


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
    """The earlier run whose extraction results this run uses instead of its own extraction."""
    extraction_key: str | None = None
    """Hash of the upload contents, skill version and orchestrator model (`reuse.extraction_key`).
    None in runs that do only the analysis, and in runs saved before keys were recorded."""
    corrected_at_a: datetime | None = None
    """When a person replaced `rules.md` or `components.json` at checkpoint A."""
    analysis_session_id: str | None = None
    analysis_cost_usd: float | None = 0.0
    """What the analysis session cost: the latest running total its rounds reported, the larger
    one when a round reports less; None when the latest round reports none."""
    analysis_runlog: str | None = None
    analysis_validator: int | None = None
    """Exit code of the kit's validator: 0 passed, 1 failed, 2 could not finish."""
    analysis_repair_rounds: int = 0
    """Repair rounds after a failed output check: resumed sessions that fix the failed items."""
    # What made the run's results. None when the run did not use it, and in runs saved before
    # these were recorded.
    skill_version: str | None = None
    """Hash of the extraction skill's files (`skill.skill_version`)."""
    agent_model: str | None = None
    """Model of the skill session's orchestrator."""
    reader_model: str | None = None
    """Model of the game model proposal."""
    kit_version: str | None = None
    """The analysis kit's version in its `kit_hashes.json`."""
    analysis_model: str | None = None
    """Model of the analysis session."""
    supervisor_decisions: list[SupervisorDecisionRecord] = []
    """Every decision of the Supervisor, in order; the same as its `supervisor_decision` events."""
    supervisor_session_id: str | None = None
    """The Supervisor session, resumed at every step boundary of the run."""
    supervisor_model: str | None = None
    """Model of the Supervisor session; None until the run first asks it."""
    supervisor_cost_usd: float | None = 0.0
    """What the Supervisor session cost: the latest running total it reported, the larger one when
    a turn reports less; None when the latest turn reported none (ADR 0015)."""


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


Phase = Literal["extraction", "analysis"]

_OLD_KINDS: dict[str, EventKind] = {
    "tool": "tool_call",
    "step": "step_started",
    "phase": "phase_started",
    "checkpoint": "checkpoint_reached",
    "error": "run_failed",
    "end": "run_cancelled",
}
"""The free-string kinds of runs recorded before the kinds were fixed."""


def _from_old_kind(event: dict[str, object]) -> dict[str, object]:
    """An event of an old recording, with its kind from `EventKind`."""
    kind, text = event.get("kind"), event.get("text")
    if kind == "phase" and text == "analysis continues":
        return {**event, "kind": "checkpoint_continued", "text": "B"}
    if kind == "warning":
        return {**event, "kind": "text", "text": f"warning: {text}"}
    if kind in _OLD_KINDS:
        return {**event, "kind": _OLD_KINDS[kind]}
    return event


class RunEvent(BaseModel):
    index: int
    """Starts at 1. `events(id, after=n)` returns the events with a higher index."""
    at: datetime
    kind: EventKind
    text: str
    """A line for people: the tool call, the text block, the error, or the phase or checkpoint."""
    phase: Phase | None = None
    """Set for `phase_started`."""
    checkpoint: Checkpoint | None = None
    """Set for `checkpoint_reached` and `checkpoint_continued`."""

    @model_validator(mode="before")
    @classmethod
    def _payload_from_text(cls, data: object) -> object:
        """Maps an old kind, and sets `phase` or `checkpoint` from the text of its kind."""
        if not isinstance(data, dict):
            return data
        event = _from_old_kind(data)
        if event.get("kind") == "phase_started":
            return {"phase": event.get("text"), **event}
        if event.get("kind") in ("checkpoint_reached", "checkpoint_continued"):
            return {"checkpoint": event.get("text"), **event}
        return event


def supervisor_decision(event: RunEvent) -> SupervisorDecisionRecord | None:
    """The decision a `supervisor_decision` event records: its text is `<step>: <decision>:
    <reason>`. None for an event of another kind."""
    if event.kind != "supervisor_decision":
        return None
    step, decision, reason = event.text.split(": ", 2)
    return SupervisorDecisionRecord.model_validate(
        {"step": step, "decision": decision, "reason": reason, "at": event.at}
    )
