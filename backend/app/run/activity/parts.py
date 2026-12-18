"""Which parts of the activity could be read.

The skill and its script change; a run can be reading or writing a file at this moment. So each
reader runs on its own: when its source is missing or in a shape it doesn't know, its part is
empty, the response says why, and the other parts still come.
"""

import logging
from collections.abc import Callable

from pydantic import BaseModel, ValidationError

from .models import Part

log = logging.getLogger(__name__)

READ_ERRORS = (OSError, ValueError, LookupError, TypeError, AttributeError, ArithmeticError)
"""What reading a file of an unknown shape can raise. Pydantic's and JSON errors are ValueErrors."""


class MissingSourceError(Exception):
    """The file a part is read from is not there."""


class Skipped:
    """What a reader left out of its part."""

    def __init__(self) -> None:
        self.reasons: list[str] = []

    def add(self, what: str, error: Exception) -> None:
        self.reasons.append(f"{what}: {explain(error)}")

    def entries[M: BaseModel](self, source: str, raw: object, model: type[M]) -> list[M]:
        """The entries of a list as `model`, without those that don't fit it."""
        if not isinstance(raw, list):
            raise ValueError(f"{source} is not a list")
        found = []
        for number, entry in enumerate(raw):
            try:
                found.append(model.model_validate(entry))
            except ValidationError as error:
                self.add(f"{source} {number}", error)
        return found


class Parts:
    """Runs the readers and keeps how each one went."""

    def __init__(self) -> None:
        self.states: list[Part] = []

    def read[T](self, name: str, reader: Callable[[Skipped], T]) -> T | None:
        """What `reader` gives, or None when its source is missing or cannot be read."""
        skipped = Skipped()
        try:
            found = reader(skipped)
        except MissingSourceError as error:
            self.states.append(Part(name=name, state="missing", reason=str(error)))
            return None
        except READ_ERRORS as error:
            log.warning("activity: cannot read %s: %s", name, explain(error))
            self.states.append(Part(name=name, state="unreadable", reason=explain(error)))
            return None
        reason = _summary(skipped.reasons)
        self.states.append(Part(name=name, state="partial" if reason else "ok", reason=reason))
        return found

    def is_known(self, name: str) -> bool:
        return any(part.name == name and part.state in ("ok", "partial") for part in self.states)


def explain(error: Exception) -> str:
    """The error in one short line."""
    if isinstance(error, ValidationError):
        first = error.errors(include_url=False, include_input=False)[0]
        where = ".".join(str(part) for part in first["loc"]) or "the file"
        return f"{where}: {first['msg']}"
    if isinstance(error, OSError):
        return error.strerror or type(error).__name__
    if isinstance(error, KeyError):
        return f"no {error}"
    return str(error).splitlines()[0][:200] if str(error) else type(error).__name__


def _summary(reasons: list[str]) -> str:
    """The first reasons; the rest only counted."""
    if len(reasons) <= 3:
        return "; ".join(reasons)
    return "; ".join(reasons[:3]) + f"; and {len(reasons) - 3} more"
