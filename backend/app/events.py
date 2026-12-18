"""The kinds of run event, shared by the run and the sessions that send events."""

from typing import Literal

EventKind = Literal[
    "phase_started",
    "step_started",
    "checkpoint_reached",
    "checkpoint_continued",
    "extraction_reused",
    "tool_call",
    "text",
    "repair_started",
    "supervisor_decision",
    "supervisor_failed",
    "run_finished",
    "run_failed",
    "run_cancelled",
]
"""What a run event says. `docs/backend/pipeline-flow.md` lists what each kind means."""
