"""The five rounds of the skill's SKILL.md: when each began, from the session's commands, or from
the files a round makes when the commands are not known."""

from datetime import datetime

from .clock import Clock
from .models import Round
from .session import Step
from .words import commands

ROUNDS = (
    ("Look through", "Looking through your files"),
    ("Cut out", "Cutting out the pieces"),
    ("Read", "Reading every piece"),
    ("Check", "Checking what the readers found"),
    ("Deliver", "Writing the list of pieces and the rules"),
)
CUTTING = {"crop", "group", "orient", "preview", "lines"}


def round_starts(
    steps: list[Step], marks: list[datetime | None], clock: Clock
) -> list[datetime | None]:
    """When each round began: by the session's commands, else by `marks`, the first file of the
    round. A round never starts before the one before it."""
    began = _by_commands(steps)
    starts: list[datetime | None] = [clock.started]
    for number in range(1, len(ROUNDS)):
        start = began[number] or marks[number]
        if start is not None:
            start = max(start, *(at for at in starts if at is not None))
        starts.append(start)
    # A round the session went past without its own command took no time.
    for number in reversed(range(1, len(ROUNDS) - 1)):
        if starts[number] is None and starts[number + 1] is not None:
            starts[number] = starts[number + 1]
    return starts


def _by_commands(steps: list[Step]) -> list[datetime | None]:
    began: list[datetime | None] = [None] * len(ROUNDS)
    has_read = False
    for step in steps:
        found = set(commands(str(step.input.get("command", "")))) if step.tool == "Bash" else set()
        if found & CUTTING and began[1] is None:
            began[1] = step.at
        if "read" in found:
            has_read = True
            began[2] = began[2] or step.at
        if has_read and began[3] is None and (step.tool == "Agent" or "check" in found - {"read"}):
            began[3] = step.at
        if "assemble" in found and began[4] is None:
            began[4] = step.at
    return began


def rounds(starts: list[datetime | None], clock: Clock) -> list[Round]:
    reached = max(number for number, at in enumerate(starts) if at is not None)
    is_done = not clock.is_extracting
    found = []
    for number, (name, heading) in enumerate(ROUNDS):
        later = [at for at in starts[number + 1 :] if at is not None]
        ended = later[0] if later else (clock.extracted if is_done else None)
        state = (
            "done" if is_done or number < reached else "active" if number == reached else "waiting"
        )
        found.append(
            Round(
                number=number + 1,
                name=name,
                doing=heading,
                state=state,
                started=starts[number],
                ended=ended if state == "done" else None,
            )
        )
    return found


def round_at(starts: list[datetime | None], at: datetime) -> int:
    """The number of the round that was on at `at`."""
    begun = [number for number, start in enumerate(starts) if start is not None and start <= at]
    return 1 + max(begun, default=0)
