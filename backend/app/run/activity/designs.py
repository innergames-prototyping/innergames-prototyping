"""The designs: identical pieces with what the readers made of them."""

from dataclasses import dataclass
from datetime import datetime

from pydantic import JsonValue

from .folder import RunFolder
from .piece_models import Design, Read, ReadState, Vote
from .pieces import Settled
from .reads import SETTLED_READS, tally


@dataclass(frozen=True)
class Found:
    """What the folder has on one design."""

    members: list[str] | None
    """The keys of its pieces; None when the pieces are not grouped, or that can't be read."""
    reads: list[Read]
    final: Settled | None
    at: datetime


def designs(
    folder: RunFolder,
    groups: dict[str, list[str]],
    reads: dict[str, list[Read]],
    settled: dict[str, Settled],
) -> list[Design]:
    """Every design the pieces were grouped into, and every design that only the reads name."""
    found = folder.work("groups.json")
    found_at = found.at if found else folder.clock.started
    names = list(groups) + [name for name in reads if name not in groups]
    found_designs = []
    for name in sorted(names):
        members = groups.get(name)
        final = next((settled[key] for key in members or [] if key in settled), None)
        found_designs.append(
            _design(folder, name, Found(members, reads.get(name, []), final, found_at))
        )
    return found_designs


def _design(folder: RunFolder, name: str, found: Found) -> Design:
    members, reads, final = found.members, found.reads, found.final
    current = [read for read in reads if read.is_current]
    agreed, votes = tally(current) if len(current) >= SETTLED_READS else ([], [])
    first = members[0] if members else (reads[0].image if reads else None)
    values = _values(final, current)
    return Design(
        id=name,
        items=members or [],
        copies=len(members) if members is not None else None,
        image=folder.served(f"items/{first}/front.png") if members else first,
        back=folder.served(f"items/{first}/back.png") if members else None,
        state="agree" if final else _state(current, votes),
        kind=_text(values.get("kind")),
        title=_text(values.get("title")),
        text=_text(values.get("text")),
        fields=_fields(values.get("fields")),
        reads=reads,
        agreed=agreed,
        votes=votes,
        at=min([found.at, *(read.at for read in reads)]),
        read_at=reads[-1].at if reads else None,
    )


def _values(final: Settled | None, current: list[Read]) -> dict[str, JsonValue]:
    """The values the session settled on, or what most current reads say so far."""
    if final is not None:
        return final.model_dump()
    if not current:
        return {}
    most: dict[str, JsonValue] = {}
    for attribute in ("kind", "title", "text"):
        options = [getattr(read, attribute) for read in current]
        most[attribute] = max(options, key=options.count)
    of_kind = [read.fields for read in current if read.kind == most["kind"]]
    most["fields"] = of_kind[-1] if of_kind else {}
    return most


def _text(value: JsonValue) -> str | None:
    return value if isinstance(value, str) else None


def _fields(value: JsonValue) -> dict[str, JsonValue]:
    return value if isinstance(value, dict) else {}


def _state(current: list[Read], votes: list[Vote]) -> ReadState:
    """How far the reads agree before the check has looked."""
    if not current:
        return "unread"
    if len(current) < SETTLED_READS or not all(vote.has_majority for vote in votes):
        return "again"
    return "agree"


def checked(designs: list[Design], doubted: set[str], check_at: datetime | None) -> None:
    """Sets the verdict of the last check on the designs read before it."""
    if check_at is None:
        return
    for design in designs:
        if design.state == "unread" or (design.read_at and design.read_at > check_at):
            continue
        design.state = "disagree" if design.id in doubted else "agree"
