"""The response of `GET /api/v1/runs/{id}/activity`: its envelope, the log and the progress.

Every path is relative to the run folder, as the files endpoint takes it (the client encodes it).
Every `at` is a time in the run. None means unknown, never zero.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from ..run_models import RunState
from .piece_models import Cost, Design, Flag, Item, Kind, Region

RoundState = Literal["done", "active", "waiting"]


class ActivityModel(BaseModel):
    """A model whose fields are all in every response, also those with a default."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)


class Part(BaseModel):
    """Whether one part of the response could be read."""

    name: str
    """What was read: `docs/backend/pipeline-flow.md` lists the parts and what each one fills."""
    state: Literal["ok", "partial", "missing", "unreadable"]
    """`partial`: some entries were left out. `missing`: its file is not there, or not yet.
    `unreadable`: the file is there, but half-written or in a shape this version doesn't know."""
    reason: str
    """Why, for people. Empty when `ok`."""


class Moment(BaseModel):
    """The moment the response shows."""

    started: datetime
    shown: datetime
    elapsed_s: float
    """Seconds from `started` to `shown`."""
    duration_s: float | None
    """Of the whole run; None while it has not ended."""
    ended: bool
    """The response shows everything there is, and the run adds nothing to it."""


class Round(BaseModel):
    """One of the five rounds of the extraction."""

    number: int
    name: str
    doing: str
    """What happens in it, as a heading: "Reading every piece"."""
    state: RoundState
    started: datetime | None
    ended: datetime | None


class TimeLeft(BaseModel):
    """How long the extraction still takes: a range, from earlier runs or this run's own pace."""

    low_min: float
    high_min: float
    ready_from: datetime
    ready_to: datetime
    basis: str
    """Where the range comes from, in a sentence."""
    is_over: bool
    """The round takes longer than it did in the earlier runs."""


class Counts(BaseModel):
    """Totals of what the response lists. None when the part it counts could not be read."""

    pages: int | None
    items: int | None
    designs: int | None
    designs_read: int | None
    regions: int | None
    regions_read: int | None
    flags_open: int | None


class LogEntry(ActivityModel):
    """One line of the Logbook."""

    at: datetime
    until: datetime | None = None
    """When the tool call ended; None for other entries and for a call that still runs."""
    round: int
    actor: Literal["ai", "readers", "tool"]
    is_subagent: bool = False
    """The session's helper did this, not the session itself."""
    kind: Literal["message", "tool_call", "read", "files"]
    text: str
    """What happened, in plain words."""
    result: str = ""
    """What came out of a tool call, in plain words; empty when its output says nothing known."""
    tool: str | None = None
    commands: list[str] = []
    """The `extract.py` commands in the call."""
    input: str = ""
    """The command or file of the call, for "Technical detail"."""
    output: str = ""
    is_cut: bool = False
    """`input` or `output` is longer than what is here; `work/session.jsonl` has more."""
    is_error: bool = False
    target: str | None = None
    """The design (`d001`) or region (`region 3`) of a `read`."""
    images: list[str] = []


class Page(BaseModel):
    number: int
    image: str
    preview: str | None
    """A smaller picture of the page."""
    outlines: str | None
    """The page with the outlines of the pieces cut from it."""
    rules_outlines: str | None
    """The page with the outlines of its rules regions."""
    at: datetime


class Sheet(BaseModel):
    image: str
    at: datetime


class Document(BaseModel):
    """An uploaded PDF, or pages joined into one picture, as images."""

    name: str
    pages: list[Page]
    survey_sheets: list[Sheet]
    """The pages side by side, 12 to a sheet."""


class ResultFile(BaseModel):
    """One of the two files the extraction delivers."""

    path: str
    at: datetime
    size: int
    entries: int | None
    """The pieces in `components.json`, or the characters in `rules.md`."""


class FileEntry(BaseModel):
    path: str
    size: int
    at: datetime
    """When it was last written."""


class ActivityFeed(ActivityModel):
    schema_version: Literal[1] = 1
    run_id: str
    state: RunState
    """Of the run now, also when the response shows an earlier moment."""
    source_run: str | None
    """The run whose extraction this one uses: ask for that run's activity."""
    skill_version: str | None
    """The version of the extraction skill that made this run's files."""
    agent_model: str | None
    title: str | None
    """The name of the game, once the session has written it down."""
    moment: Moment
    parts: list[Part]
    rounds: list[Round]
    time_left: TimeLeft | None
    """None when the extraction has ended, also at a moment in the replay after its end."""
    counts: Counts
    log: list[LogEntry]
    """Oldest first."""
    documents: list[Document]
    items: list[Item]
    designs: list[Design]
    kinds: list[Kind]
    regions: list[Region]
    flags: list[Flag]
    check_output: str | None
    """What the last `check` printed."""
    cost: Cost
    results: list[ResultFile]
    files: list[FileEntry]
    """Every file the extraction wrote, also those no other part knows."""
