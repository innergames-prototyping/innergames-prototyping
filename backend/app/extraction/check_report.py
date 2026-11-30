"""The report of the checks after the reads, as `check.py` builds it and saves it."""

from dataclasses import dataclass, field
from typing import Required, TypedDict

from .work_types import SpellingFlag, UnresolvedSpan, Votes


class Conflict(TypedDict):
    """A design with a value its reads give no majority for."""

    design: str
    image: str
    unsettled: list[str]
    votes: Votes
    members: list[str]


class TextUncertain(TypedDict):
    """A design whose text or back has passages the reads could not settle."""

    design: str
    image: str
    spans: list[UnresolvedSpan]


class DesignSpelling(SpellingFlag, total=False):
    """A spelling flag of a design."""

    design: Required[str]
    image: Required[str]


class DescriptionFlag(TypedDict):
    """A kind whose description most of its reads say does not match the image."""

    kind: str
    reads: int
    mismatch: int
    examples: list[str | None]


class Candidate(TypedDict):
    """A component as the count checks see it."""

    kind: str | None
    title: str | None
    fields: dict[str, object]


@dataclass
class CheckReport:
    """What is still open. `run_check` saves all but the summary numbers to `work/check.json`."""

    conflicts: list[Conflict] = field(default_factory=list)
    text_uncertain: list[TextUncertain] = field(default_factory=list)
    spelling: list[DesignSpelling] = field(default_factory=list)
    description: list[DescriptionFlag] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)
    back_checks: list[str] = field(default_factory=list)
    count_checks: list[str] = field(default_factory=list)
    orientation: list[str] = field(default_factory=list)
    # for the summary line of the text, not saved
    design_count: int = 0
    settled: int = 0
    unanimous: int = 0
    overridden: int = 0
    back_groups: dict[str, dict[str | None, int]] = field(default_factory=dict)
