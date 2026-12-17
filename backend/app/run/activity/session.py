"""What the skill session did, as calls with their output: from its recording
(`work/session.jsonl`), or from the run's events for a run recorded before it."""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import PurePosixPath

from pydantic import ValidationError

from ...extraction.session_log import SessionLine
from ...json_types import JsonObject
from ...workspace import Workspace
from ..run_models import RunEvent
from .clock import Clock
from .folder import RunFolder
from .parts import MissingSourceError, Skipped

RECORDING = Workspace.SESSION_LOG
FAILURE_NOTE = str(PurePosixPath(RECORDING).with_suffix(".failed"))
"""Where `SessionLog.failure_note` is."""
"""Written by `SessionLog` when it could not record a message: the recording misses lines."""


@dataclass
class Step:
    """One text block, or one tool call with its result."""

    at: datetime
    is_subagent: bool
    text: str = ""
    """The text block, or for a run without a recording the event's line."""
    tool: str | None = None
    input: JsonObject = field(default_factory=dict)
    output: str | None = None
    """None while the call runs, and for a run without a recording."""
    until: datetime | None = None
    is_error: bool = False


def recorded(folder: RunFolder, skipped: Skipped) -> list[Step]:
    """The steps in the recording, up to the moment shown."""
    file = folder.files.get(RECORDING)
    if file is None:
        raise MissingSourceError(f"no {RECORDING}")
    steps: list[Step] = []
    calls: dict[str, Step] = {}
    lines = folder.text_of(file).splitlines()
    for number, line in enumerate(lines, 1):
        try:
            entry = SessionLine.model_validate_json(line)
        except ValidationError as error:
            if number < len(lines):  # the last line can be half-written
                skipped.add(f"line {number}", error)
            continue
        if folder.clock.shows(entry.at):
            _add(entry, steps, calls)
    if (note := folder.files.get(FAILURE_NOTE)) is not None:
        skipped.reasons.append(f"the recording stopped: {folder.text_of(note).strip()}")
    return steps


def _add(entry: SessionLine, steps: list[Step], calls: dict[str, Step]) -> None:
    is_subagent = entry.parent is not None
    if entry.type == "text":
        steps.append(Step(at=entry.at, is_subagent=is_subagent, text=entry.text))
    elif entry.type == "tool_call":
        step = Step(at=entry.at, is_subagent=is_subagent, tool=entry.tool, input=entry.input)
        calls[entry.id] = step
        steps.append(step)
    elif (call := calls.get(entry.id)) is not None:
        call.output, call.until, call.is_error = entry.text, entry.at, entry.is_error


def from_events(events: list[RunEvent], clock: Clock) -> list[Step]:
    """The steps a run recorded before `work/session.jsonl` existed: the `tool_call` and `text`
    events of its extraction, each with one line and without output."""
    steps = []
    for event in events:
        if not clock.shows(event.at) or (clock.extracted and event.at > clock.extracted):
            continue
        if event.kind == "text":
            steps.append(Step(at=event.at, is_subagent=False, text=event.text))
        elif event.kind == "tool_call":
            tool, _, said = event.text.partition(" ")
            steps.append(Step(at=event.at, is_subagent=False, text=said, tool=tool))
    return steps
