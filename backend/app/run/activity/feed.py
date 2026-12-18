"""Puts the activity of a run together from its readers."""

from dataclasses import dataclass
from datetime import datetime

from ...workspace import Workspace
from ..run_models import RunEvent, RunStatus
from . import costs, documents, files, kinds, pieces, reads, regions, session
from .clock import Clock
from .designs import checked, designs
from .flags import doubted, flags
from .folder import RunFolder
from .log import Logbook
from .models import ActivityFeed, Counts, Document, LogEntry, Part, TimeLeft
from .parts import Parts
from .piece_models import Cost, Design, Flag, Item, Region
from .rounds import round_starts, rounds
from .session import Step
from .time_left import Progress, time_left
from .words import commands


@dataclass(frozen=True)
class Found:
    """What the readers found in the folder."""

    documents: list[Document]
    items: list[Item]
    designs: list[Design]
    regions: list[Region]
    flags: list[Flag]


def activity(
    workspace: Workspace, status: RunStatus, events: list[RunEvent], clock: Clock
) -> ActivityFeed:
    """Everything the extraction of the run had produced at the clock's moment."""
    folder, parts = RunFolder(workspace, clock), Parts()
    if status.source_run is not None:
        reason = f"the run uses the extraction of run {status.source_run}"
        parts.states.append(Part(name="extraction", state="missing", reason=reason))
    found = _found(folder, parts)
    steps = parts.read("log", lambda skipped: session.recorded(folder, skipped)) or []
    if not parts.is_known("log"):
        steps = session.from_events(events, clock)
    starts = round_starts(steps, _marks(folder, found), clock)
    return ActivityFeed(
        run_id=status.id,
        state=status.state,
        source_run=status.source_run,
        skill_version=status.skill_version,
        agent_model=status.agent_model,
        title=parts.read("title", lambda _: kinds.title(folder)),
        moment=clock.moment(),
        parts=parts.states,
        rounds=rounds(starts, clock),
        time_left=_time_left(clock, starts, found),
        counts=_counts(parts, found),
        log=_log(Logbook(folder, starts), steps, found, has_recording=parts.is_known("log")),
        documents=found.documents,
        items=found.items,
        designs=found.designs,
        kinds=parts.read("kinds", lambda _: kinds.kinds(folder, found.designs)) or [],
        regions=found.regions,
        flags=found.flags,
        check_output=_check_output(steps),
        cost=_cost(folder, parts, status),
        results=parts.read("results", lambda skipped: files.results(folder, skipped)) or [],
        files=files.files(folder, status.files),
    )


def _found(folder: RunFolder, parts: Parts) -> Found:
    pages = parts.read("documents", lambda skipped: documents.documents(folder, skipped)) or []
    grouped = parts.read("groups", lambda skipped: pieces.groups(folder, skipped)) or {}
    items = parts.read("items", lambda skipped: pieces.items(folder, grouped, skipped)) or []
    read = parts.read("reads", lambda skipped: reads.reads(folder, skipped)) or {}
    final = parts.read("settled", lambda skipped: pieces.settled(folder, skipped)) or {}
    found_designs = designs(folder, grouped, read, final)
    found_flags = flags(folder, parts, found_designs)
    check = folder.work("check.json")
    checked(found_designs, doubted(found_flags), check.written if check else None)
    transcribed = (
        parts.read("region_reads", lambda skipped: regions.region_reads(folder, skipped)) or {}
    )
    found_regions = (
        parts.read("regions", lambda skipped: regions.regions(folder, transcribed, skipped)) or []
    )
    return Found(pages, items, found_designs, found_regions, found_flags)


def _marks(folder: RunFolder, found: Found) -> list[datetime | None]:
    """The first file of each round, for when the session's commands are not known."""
    reads = [design.reads[0].at for design in found.designs if design.reads]
    reads += [region.reads[0].at for region in found.regions if region.reads]
    delivered = folder.work("components.json")
    return [
        None,
        min((item.at for item in found.items), default=None),
        min(reads, default=None),
        None,
        delivered.written if delivered else None,
    ]


def _log(book: Logbook, steps: list[Step], found: Found, has_recording: bool) -> list[LogEntry]:
    log = book.steps(steps, found.documents) + book.designs_read(found.designs)
    log += book.regions_read(found.regions)
    if not has_recording:
        log += book.files_made(found.documents, found.designs)
    return sorted(log, key=lambda entry: entry.at)


def _time_left(clock: Clock, starts: list[datetime | None], found: Found) -> TimeLeft | None:
    if not clock.is_extracting:
        return None
    current = max(number for number, at in enumerate(starts) if at is not None)
    began = starts[current] or clock.started
    first_reads = [design.reads[0].at for design in found.designs if design.reads]
    first_reads += [region.reads[0].at for region in found.regions if region.reads]
    first_read = min(first_reads, default=None)
    progress = Progress(
        round=current + 1,
        in_round_min=_minutes(began, clock.shown),
        designs=len(found.designs),
        regions=len(found.regions),
        reads_done=sum(min(len(_current(design)), 2) for design in found.designs)
        + sum(1 for region in found.regions if region.reads),
        reading_min=_minutes(first_read, clock.shown) if first_read else None,
    )
    return time_left(progress, clock.shown)


def _current(design: Design) -> list[object]:
    return [read for read in design.reads if read.is_current]


def _minutes(start: datetime, end: datetime) -> float:
    return max(0.0, (end - start).total_seconds() / 60)


def _counts(parts: Parts, found: Found) -> Counts:
    def known(part: str, value: int) -> int | None:
        return value if parts.is_known(part) else None

    flag_parts = ("open_flags", "decided_flags", "word_flags", "ai_flags")
    open_flags = sum(flag.state == "open" for flag in found.flags)
    return Counts(
        pages=known("documents", sum(len(document.pages) for document in found.documents)),
        items=known("items", len(found.items)),
        designs=known("groups", len(found.designs)),
        designs_read=known("reads", sum(design.state != "unread" for design in found.designs)),
        regions=known("regions", len(found.regions)),
        regions_read=known("region_reads", sum(bool(region.reads) for region in found.regions)),
        flags_open=open_flags if any(parts.is_known(part) for part in flag_parts) else None,
    )


def _check_output(steps: list[Step]) -> str | None:
    """The output of the last call that ran `check` (`read` runs it too)."""
    for step in reversed(steps):
        found = commands(str(step.input.get("command", "")))
        if step.output and ({"check", "read"} & set(found)):
            return step.output
    return None


def _cost(folder: RunFolder, parts: Parts, status: RunStatus) -> Cost:
    steps = parts.read("cost", lambda skipped: costs.cost_steps(folder, skipped)) or []
    is_known = all(step.cost_usd is not None for step in steps) and parts.is_known("cost")
    known = sum(step.known_usd for step in steps)
    session_cost = None if folder.clock.is_extracting else status.agent_cost_usd
    return Cost(
        steps=steps,
        readers_usd=known if is_known else None,
        readers_known_usd=known,
        session_usd=session_cost,
    )
