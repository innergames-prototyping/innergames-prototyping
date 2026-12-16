"""What happens in a fixture run, as events at seconds after its start.

The texts follow what the real run writes: `phase_started` names the phase, the checkpoint
events name the checkpoint, tool calls read `<tool> <what it does>`.
"""

from app.extraction.run_models import EventKind

Step = tuple[int, EventKind, str]
"""Seconds after the start of the part, the kind of event, its text."""

EXTRACTION: list[Step] = [
    (5, "phase_started", "extraction"),
    (20, "text", "I look through every page of the three PDFs first."),
    (45, "tool_call", "Bash Render every page of the PDFs"),
    (300, "tool_call", "Bash Cut out the pieces of the card sheet and the tiles"),
    (540, "text", "215 pieces are 40 different designs."),
    (600, "tool_call", "Bash Send 40 designs and 23 rules blocks to the readers"),
    (1500, "tool_call", "Bash Check what the readers agree on"),
    (1980, "tool_call", "Write results/rules.md"),
    (2040, "tool_call", "Write results/components.json"),
    (2100, "text", "The rules text and the component file are ready."),
    (2220, "step_started", "propose_model"),
]
EXTRACTION_END = 2340

ANALYSIS_TO_B: list[Step] = [
    (0, "phase_started", "analysis"),
    (30, "text", "I read the rules text and the component file."),
    (240, "tool_call", "Write D01_rules_dossier.md"),
    (420, "tool_call", "Write D03_duration_table.json"),
]
ANALYSIS_AFTER_B: list[Step] = [
    (600, "tool_call", "Bash Build the game engine"),
    (840, "tool_call", "Bash Simulate 1,000 games per player count"),
    (1020, "tool_call", "Write headline.json"),
    (1140, "tool_call", "Bash Check the output"),
]
ANALYSIS = ANALYSIS_TO_B + ANALYSIS_AFTER_B + [(1200, "text", "The output check passed.")]
ANALYSIS_END = 1260

FAILED_CHECK = "M7, H7"
REPAIRS: list[Step] = [
    (1200, "text", f"The output check failed: {FAILED_CHECK}."),
    (1230, "repair_started", f"repair 1/2: {FAILED_CHECK}"),
    (1500, "tool_call", "Bash Check the output"),
    (1530, "repair_started", f"repair 2/2: {FAILED_CHECK}"),
    (1800, "tool_call", "Bash Check the output"),
]
REPAIR_ERROR = f"the output check still fails after 2 repair rounds: {FAILED_CHECK}"


def shifted(steps: list[Step], seconds: int) -> list[Step]:
    """`steps` starting `seconds` later."""
    return [(at + seconds, kind, text) for at, kind, text in steps]
