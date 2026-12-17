"""The pieces, rules text, flags and cost in the response of the activity endpoint."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, JsonValue

ReadState = Literal["unread", "again", "disagree", "agree"]
"""`unread`: no read yet. `again`: the reads so far have no majority, so it is read again.
`disagree`: the check ran and still found no majority. `agree`: the value is settled."""


class Item(BaseModel):
    """One cut-out piece."""

    id: str
    document: str | None
    """The name of the document it was cut from; None when only its picture is known."""
    page: int | None
    row: int | None
    column: int | None
    front: str | None
    back: str | None
    design: str | None
    """The design it is a copy of; None before the pieces are grouped."""
    at: datetime


class Read(BaseModel):
    """One call of one reader on one design: what it saw."""

    id: str
    at: datetime
    model: str | None
    image: str | None
    """The piece it read; None when that piece is gone."""
    is_current: bool
    """False for a read of an earlier cut or an earlier description of the kind: it has no vote."""
    kind: str | None
    title: str | None
    text: str | None
    back_text: str | None
    fields: dict[str, JsonValue]
    mismatch: str
    """What the reader says does not fit the description of the kind."""
    misspelled: list[str]
    unreadable: str
    observations: str
    cost_usd: float | None


class Version(BaseModel):
    value: JsonValue
    reads: list[str]
    """The ids of the reads with this value."""


class Vote(BaseModel):
    """One attribute the current reads give more than one value for."""

    attribute: str
    """`kind`, `title`, `text`, `back_text` or `fields.<name>`."""
    versions: list[Version]
    """Most votes first."""
    has_majority: bool


class Design(BaseModel):
    """Identical pieces, and what the readers made of them."""

    id: str
    items: list[str]
    copies: int | None
    """None when the pieces could not be read and only the reads name the design."""
    image: str | None
    back: str | None
    state: ReadState
    kind: str | None
    """The id of its kind: settled, or what most reads say so far."""
    title: str | None
    text: str | None
    fields: dict[str, JsonValue]
    reads: list[Read]
    agreed: list[str]
    """The attributes all current reads give the same value for."""
    votes: list[Vote]
    at: datetime
    """When it was found."""
    read_at: datetime | None
    """The last read."""


class Kind(BaseModel):
    """A kind of component the session decided on."""

    id: str
    name: str
    description: str
    designs: int
    copies: int
    """The pieces cut out of the files that are of this kind, so far."""
    in_rules: int | None
    """The number the rules give, for a kind or pieces that no file shows."""
    image: str | None
    at: datetime


class RegionRead(BaseModel):
    """One transcription of a rules region by one reader."""

    id: str
    at: datetime
    model: str | None
    text: str
    cost_usd: float | None


class Region(BaseModel):
    """One block of rules text."""

    number: int
    document: str | None
    page: int | None
    image: str | None
    text: str | None
    """The transcription; before the script has merged the reads, what the last read says."""
    is_final: bool
    """`text` is the merged transcription, not one read."""
    state: ReadState
    reads: list[RegionRead]
    at: datetime
    read_at: datetime | None


class Flag(BaseModel):
    """Something the check or the readers were not sure of, and how it ended."""

    id: str
    type: str
    """The list it comes from, such as `conflicts` or `spelling`; a new list gives a new type."""
    text: str
    """What is in doubt, in plain words."""
    target: str | None
    """The design, region (`region 3`) or kind it is about."""
    attribute: str | None
    versions: list[JsonValue]
    """What the readers said; the value that was kept comes first when the source says so."""
    state: Literal["open", "resolved"]
    resolved_by: Literal["second_model", "word_image", "ai"] | None
    """`second_model`: the arbiter decided from the image. `word_image`: the word was read alone.
    `ai`: the session wrote the value down itself, with a reason."""
    resolution: JsonValue
    """The value that was chosen."""
    reason: str
    image: str | None
    at: datetime


class CostStep(BaseModel):
    """What one step of the extraction cost."""

    id: str
    name: str
    calls: int
    cost_usd: float | None
    """None when the cost of one of its calls is unknown."""
    known_usd: float
    """The calls whose cost is known."""


class Cost(BaseModel):
    steps: list[CostStep]
    readers_usd: float | None
    """All steps together; None when the cost of a call is unknown."""
    readers_known_usd: float
    session_usd: float | None
    """The session itself; known only when it has ended, and None when it ended without saying."""
