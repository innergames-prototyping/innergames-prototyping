"""Replays a finished run from its saved status and events, at any speed.

The client keeps the clock and asks for the state at `elapsed_s` seconds into the recording.
Nothing runs again and no model is called. Files come from the normal files endpoint.
"""

from datetime import timedelta

from pydantic import BaseModel

from .run_models import (
    Checkpoint,
    RunEvent,
    RunState,
    RunStatus,
    SupervisorDecisionRecord,
    supervisor_decision,
)

ENDED: tuple[RunState, ...] = ("done", "failed", "cancelled", "interrupted")


class ReplayFrame(BaseModel):
    run_id: str
    elapsed_s: float
    duration_s: float
    ended: bool
    state: RunState
    phase: str
    checkpoint: Checkpoint | None
    activity: str
    events: list[RunEvent]
    """Every event up to `elapsed_s`. Each event's `at` is the original time."""
    supervisor_decisions: list[SupervisorDecisionRecord]
    """The Supervisor's decisions up to `elapsed_s`, from its `supervisor_decision` events."""


def frame(status: RunStatus, events: list[RunEvent], elapsed_s: float) -> ReplayFrame:
    """The run as it was `elapsed_s` seconds after it started."""
    if status.state not in ENDED or status.finished is None:
        raise ValueError(f"run {status.id} is {status.state}")
    duration = (status.finished - status.started).total_seconds()
    elapsed = min(max(elapsed_s, 0.0), duration)
    ended = elapsed >= duration
    cutoff = status.started + timedelta(seconds=elapsed)
    visible = events if ended else [event for event in events if event.at <= cutoff]

    # A run with a source run and no PDFs of its own (no key) does only the analysis.
    is_analysis_only = status.source_run is not None and status.extraction_key is None
    phase = "analysis" if is_analysis_only else "extraction"
    checkpoint: Checkpoint | None = None
    activity = "start"
    for event in visible:
        activity = f"{event.kind}: {event.text}"[:200]
        if event.phase is not None:
            phase, checkpoint = event.phase, None
        elif event.kind == "checkpoint_reached":
            checkpoint = event.checkpoint
        elif event.kind == "checkpoint_continued":
            checkpoint = None
    return ReplayFrame(
        run_id=status.id,
        elapsed_s=elapsed,
        duration_s=duration,
        ended=ended,
        state=status.state if ended else "waiting" if checkpoint else "running",
        phase=status.phase if ended else phase,
        checkpoint=None if ended else checkpoint,
        activity=status.activity if ended else activity,
        events=visible,
        supervisor_decisions=[
            decision for event in visible if (decision := supervisor_decision(event)) is not None
        ],
    )
