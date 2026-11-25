"""Scaffolding for the progress pages: what happened in a run, in plain words, and how long is left.

`GET /api/extractions/<id>/activity` gives the pages in `frontend/src/progress-pages/` a feed of
everything the skill session and `extract.py` did (from `claude.jsonl` and the mtimes of the files
in `work/`), the kinds of component the session decided on, and an estimate of the time left.
"""

import json
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from .progress import COMMAND, IMAGE_SUFFIXES, SETTLED_READS, STAGES, Progress, progress
from .workspace import Workspace, load_json

PLAIN = {
    "render": "turning every PDF page into an image",
    "crop": "cutting the cards, tiles and boards out of the pages",
    "lines": "finding the cutting lines on the sheets",
    "group": "putting identical cards together",
    "orient": "checking which way up each card is",
    "preview": "drawing outlines on the pages to check the cuts",
    "read": "sending every card to the readers",
    "rules": "transcribing the rulebook",
    "check": "comparing what the readers found",
    "assemble": "building the list of components",
    "cost": "adding up the cost",
    "export": "writing rules.txt and components.json",
}
FLAGS = {
    "conflicts": "readers disagree",
    "text_uncertain": "text the readers weren't sure of",
    "spelling": "possible spelling mistakes",
    "description": "a kind that doesn't match its cards",
    "checks": "values to check",
    "back_checks": "backs to check",
    "count_checks": "counts that differ from the rules",
    "orientation": "cards that may be upside down",
    "layer": "words in the PDF the readers didn't read",
}
FOLDERS = {
    "survey": ("survey sheet", "survey sheets"),
    "contact": ("contact sheet", "contact sheets"),
    "preview": ("page with outlines", "pages with outlines"),
    "items": ("cut-out card", "cut-out cards"),
    "rules": ("rules block", "rules blocks"),
    "pages": ("page", "pages"),
    "orient": ("card", "cards"),
}
CUT = re.compile(r": (\d+) items in \d+ rows")
READERS = re.compile(r"reading with (\d+) parallel readers")

# Minutes per stage, from the finished runs of the extraction-skill repo (19 to 23 Nov, 17 games):
# (20th percentile, median, 80th percentile) of 31 runs for the first two rounds; for reading and
# for what comes after it, a least-squares fit on the size of the game over 36 runs, with the
# 10th and 90th percentile of the real time as a share of the fit: the error grows with the game.
SURVEY = (1.5, 2.3, 3.8)
LAYOUT = (1.3, 2.5, 3.6)
READ_UNKNOWN = (0.2, 2.6, 5.6)
READ_FIT = (1.76, 0.041, -0.015)
"""Minutes from `read` to its output: 1.76 + 0.041 per design - 0.015 per rules region."""
READ_SPREAD = (0.61, 1.79)
AFTER_UNKNOWN = (0.7, 3.2, 5.9)
AFTER_FIT = (0.73, 0.030, 0.084)
"""Minutes from the output of `read` to the end: checking, re-reading and delivering."""
AFTER_SPREAD = (0.2, 1.87)
DELIVER_SHARE = 0.2
"""The part of the time after reading that delivering takes; checking takes the rest."""
EARLIER_RUNS = 31


class Event(BaseModel):
    at: datetime
    stage: int
    kind: Literal[
        "says", "runs", "result", "looks", "notes", "files", "reads", "check", "delivered"
    ]
    text: str
    detail: str = ""
    images: list[str] = []
    target: str | None = None


class Kind(BaseModel):
    id: str
    name: str
    description: str
    designs: int
    copies: int
    examples: list[str]
    in_rules: int | None = None


class StageTime(BaseModel):
    low: float
    mid: float
    high: float
    """Expected minutes; for a finished stage all three are what it took."""
    took: float | None = None


class Estimate(BaseModel):
    elapsed: float
    """Minutes since the session started."""
    low: float
    high: float
    """Minutes left: a range."""
    basis: str
    """Where the range comes from, in a sentence."""
    stages: list[StageTime]
    over: bool = False
    """The run takes longer than runs like it usually do."""


class Source(BaseModel):
    name: str
    pages: int
    image: str | None
    """Its first survey sheet."""


class Activity(BaseModel):
    title: str | None
    sources: list[Source]
    events: list[Event]
    kinds: list[Kind]
    estimate: Estimate
    readers: int | None = None
    model: str | None = None


def activity(ws: Workspace, now: datetime | None = None) -> Activity:
    now = now or datetime.now(UTC)
    p = progress(ws)
    root = ws.skill
    work = root / "work"
    session = _session(ws, root)
    events = session.events + _file_events(ws, work, p)
    starts = _stage_starts(p, events)
    for e in events:
        e.stage = max((i for i, at in enumerate(starts) if at and at <= e.at), default=0)
    events.sort(key=lambda e: e.at)
    start = session.start or (events[0].at if events else now)
    end = session.end if p.finished and session.end else now
    config = load_json(work / "config.json", {}) or {}
    return Activity(
        title=(config.get("game") or {}).get("title"),
        sources=_sources(ws, work),
        events=events,
        kinds=_kinds(work, p),
        estimate=_estimate(p, starts, start, end, _first_read(events)),
        readers=session.readers,
        model=session.model,
    )


class _Session:
    def __init__(self) -> None:
        self.events: list[Event] = []
        self.start: datetime | None = None
        self.end: datetime | None = None
        self.readers: int | None = None
        self.model: str | None = None


def _session(ws: Workspace, root: Path) -> _Session:
    s = _Session()
    path = root / "claude.jsonl"
    if not path.exists():
        return s
    bash: dict[str, list[str]] = {}
    look_message, looks, looked = None, None, []
    for line in path.open("rb"):
        is_result = b'"tool_result"' in line and b'"type":"image"' not in line
        if not (b'"type":"assistant"' in line or is_result or b'"subtype":"init"' in line):
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("subtype") == "init":
            s.model = event.get("model")
            continue
        at = _time(event.get("timestamp"))
        if at is None:
            continue
        s.start = s.start or at
        s.end = at
        message = event.get("message", {})
        if event.get("type") == "user":
            for block in message.get("content", []):
                if isinstance(block, dict) and block.get("tool_use_id") in bash:
                    s.events.append(_result(at, _text(block.get("content")), s))
            continue
        for block in message.get("content", []):
            if block.get("type") == "text" and block["text"].strip():
                s.events.append(Event(at=at, stage=0, kind="says", text=block["text"].strip()))
            if block.get("type") != "tool_use":
                continue
            name, args = block.get("name"), block.get("input", {})
            if name == "Bash":
                command = args.get("command", "")
                commands = [c for c in COMMAND.findall(command) if c in PLAIN]
                if commands:
                    bash[block.get("id")] = commands
                    plain = ", then ".join(dict.fromkeys(PLAIN[c] for c in commands))
                    text = plain[0].upper() + plain[1:]
                else:
                    text = args.get("description") or "Runs a command"
                detail = f"{args.get('description', '')}\n$ {command}".strip()
                s.events.append(Event(at=at, stage=0, kind="runs", text=text, detail=detail))
            elif name == "Read":
                file = Path(args.get("file_path", ""))
                if file.suffix.lower() not in IMAGE_SUFFIXES:
                    what = (
                        f"the text layer of {file.stem}"
                        if file.parent.name == "text"
                        else file.name
                    )
                    s.events.append(
                        Event(at=at, stage=0, kind="looks", text=f"Reads {what}", detail=str(file))
                    )
                    continue
                if message.get("id") != look_message or looks is None:
                    look_message, looked = message.get("id"), []
                    looks = Event(at=at, stage=0, kind="looks", text="")
                    s.events.append(looks)
                file = file if file.is_absolute() else root / file
                looked.append(file)
                try:
                    looks.images.append(ws.rel(file))
                except ValueError:
                    pass  # outside the run folder: the files endpoint wouldn't serve it
                looks.text = _looks_text(looked)
            elif (
                name in ("Write", "Edit") and Path(args.get("file_path", "")).name == "config.json"
            ):
                s.events.append(_note(at, name, args))
    return s


def _time(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def _text(content) -> str:
    if isinstance(content, list):
        return "\n".join(c.get("text", "") for c in content if isinstance(c, dict))
    return content or ""


def _result(at: datetime, output: str, s: _Session) -> Event:
    lines = [line for line in output.splitlines() if line.strip()]
    if m := READERS.search(output):
        s.readers = int(m.group(1))
    rendered = sum(" px at " in line for line in lines)
    cut = [int(m.group(1)) for line in lines if (m := CUT.search(line))]
    keep = [
        line
        for line in lines
        if not line.startswith(" ")
        and " px at " not in line
        and not CUT.search(line)
        and not line.startswith("survey sheet:")
    ]
    if cut:
        keep.insert(0, f"{sum(cut)} items cut from {len(cut)} pages")
    if rendered:
        keep.insert(0, f"{rendered} pages rendered")
    text = "; ".join(keep[:3]) + (f" (and {len(keep) - 3} more lines)" if len(keep) > 3 else "")
    return Event(at=at, stage=0, kind="result", text=text[:400], detail=output[:6000])


def _looks_text(images: list[Path]) -> str:
    kinds = Counter(_folder(i) for i in images)
    return "Looks at " + ", ".join(f"{n} {k[n > 1]}" for k, n in kinds.items())


def _folder(path: Path) -> tuple[str, str]:
    for part in reversed(path.parts[:-1]):
        if part in FOLDERS:
            return FOLDERS[part]
    return ("image", "images")


def _note(at: datetime, tool: str, args: dict) -> Event:
    if tool == "Write":
        try:
            config = json.loads(args.get("content", ""))
        except json.JSONDecodeError:
            config = {}
        kinds = [k.get("name", k.get("id")) for k in config.get("kinds", [])]
        parts = [f"{len(config.get('sources', []))} files"]
        if kinds:
            parts.append(f"{len(kinds)} kinds of component ({', '.join(kinds)})")
        parts.append(f"{len(config.get('rules_regions', []))} blocks of rules text")
        text = "Writes down its plan: " + ", ".join(parts)
        return Event(at=at, stage=0, kind="notes", text=text, detail=args.get("content", "")[:6000])
    new = args.get("new_string", "")
    if '"description"' in new:
        text = "Rewrites how a kind of component is described to the readers"
    elif "rules_regions" in new or '"page"' in new and '"box"' in new and "boxes" not in new:
        text = "Adjusts which parts of the rulebook are read"
    elif '"join"' in new:
        text = "Joins pieces into one component"
    elif "overrides" in new or '"set"' in new:
        text = "Corrects a value by hand"
    elif any(k in new for k in ('"boxes"', '"layouts"', '"exclude"', "back_page")):
        text = "Adjusts how the pages are cut"
    else:
        text = "Changes its plan"
    detail = f"- {args.get('old_string', '')[:1500]}\n+ {new[:1500]}"
    return Event(at=at, stage=0, kind="notes", text=text, detail=detail)


def _mtime(path: Path) -> datetime:
    return datetime.fromtimestamp(path.stat().st_mtime, UTC)


def _file_events(ws: Workspace, work: Path, p: Progress) -> list[Event]:
    events: list[Event] = []
    pages = Counter()
    last_page: dict[str, Path] = {}
    for page in (work / "pages").glob("*.png"):
        stem = page.stem.rsplit("_p", 1)[0]
        pages[stem] += 1
        if stem not in last_page or page.stat().st_mtime > last_page[stem].stat().st_mtime:
            last_page[stem] = page
    for stem, n in pages.items():
        survey = work / "survey" / f"{stem}_1.png"
        events.append(
            Event(
                at=_mtime(last_page[stem]),
                stage=0,
                kind="files",
                text=f"{n} pages of {stem} are images now",
                images=[ws.rel(survey)] if survey.exists() else [],
            )
        )
    fronts = sorted((work / "items").glob("*/front.png"), key=lambda f: f.stat().st_mtime)
    if fronts:
        events.append(
            Event(
                at=_mtime(fronts[-1]),
                stage=0,
                kind="files",
                text=f"{len(fronts)} cards, tiles and boards cut out of the pages",
                images=[ws.rel(f) for f in fronts[:: max(1, len(fronts) // 8)][:8]],
            )
        )
    groups = work / "groups.json"
    if groups.exists() and p.designs:
        copies = sum(d.copies for d in p.designs)
        sheet = work / "contact" / "designs_1.png"
        events.append(
            Event(
                at=_mtime(groups),
                stage=0,
                kind="files",
                text=f"{copies} pieces turn out to be {len(p.designs)} different designs",
                images=[ws.rel(sheet)] if sheet.exists() else [],
            )
        )
    designs = {d.id: d for d in p.designs}
    for read in (work / "reads").glob("*/*.json"):
        d = designs.get(read.parent.name)
        output = (load_json(read, {}) or {}).get("output") or {}
        found = " · ".join(str(v) for v in (output.get("kind"), output.get("title")) if v)
        events.append(
            Event(
                at=_mtime(read),
                stage=0,
                kind="reads",
                text=found or "read",
                detail=(output.get("observations") or "")[:800],
                images=[d.image] if d else [],
                target=read.parent.name,
            )
        )
    hashes = {v: int(k) for k, v in load_json(work / "rules" / "regions.json", {}).items()}
    for read in (work / "rules" / "reads").glob("*.read*.json"):
        index = hashes.get(read.name.split(".")[0])
        image = work / "rules" / f"region_{index:02d}.png" if index is not None else None
        text = ((load_json(read, {}) or {}).get("text") or "").strip()
        events.append(
            Event(
                at=_mtime(read),
                stage=0,
                kind="reads",
                text=text.splitlines()[0][:160] if text else "",
                detail=text[:800],
                images=[ws.rel(image)] if image and image.exists() else [],
                target=f"region {index}",
            )
        )
    check = work / "check.json"
    if check.exists():
        flags = load_json(check, {})
        found = {k: len(v) for k, v in flags.items() if isinstance(v, list) and v}
        listed = ", ".join(f"{n} {FLAGS.get(k, k)}" for k, n in found.items())
        events.append(
            Event(
                at=_mtime(check),
                stage=0,
                kind="check",
                text=f"{sum(found.values())} things to look at: {listed}"
                if found
                else "Nothing to look at",
            )
        )
    components = ws.skill / "results" / "components.json"
    if components.exists():
        listed = (load_json(components, {}) or {}).get("components", [])
        n = sum(c.get("count", 1) for c in listed)
        events.append(
            Event(
                at=_mtime(components),
                stage=0,
                kind="delivered",
                text=f"components.json delivered: {n} components, {len(listed)} different ones",
            )
        )
    return events


def _sources(ws: Workspace, work: Path) -> list[Source]:
    pages = Counter(p.stem.rsplit("_p", 1)[0] for p in (work / "pages").glob("*.png"))
    sources = []
    for stem, n in sorted(pages.items()):
        survey = work / "survey" / f"{stem}_1.png"
        sources.append(
            Source(name=stem, pages=n, image=ws.rel(survey) if survey.exists() else None)
        )
    return sources


def _stage_starts(p: Progress, events: list[Event]) -> list[datetime | None]:
    starts = [s.since for s in p.stages]
    starts[0] = starts[0] or min((e.at for e in events), default=None)
    # A stage the session reached without running its commands took no time of its own.
    for i in reversed(range(len(starts) - 1)):
        if starts[i] is None and p.stages[i].state == "done":
            starts[i] = starts[i + 1]
    # The current stage, reached on disk before its command ran: from what marks it on disk.
    marks = {1: "files", 2: "reads", 3: "check", 4: "delivered"}
    for i, s in enumerate(p.stages):
        if starts[i] is None and s.state != "waiting":
            marked = [e.at for e in events if e.kind == marks.get(i)]
            starts[i] = min(marked) if marked and i != 1 else starts[i - 1]
    return starts


def _kinds(work: Path, p: Progress) -> list[Kind]:
    config = load_json(work / "config.json", {}) or {}
    kinds = []
    for k in config.get("kinds", []):
        mine = [d for d in p.designs if d.kind == k.get("id")]
        description = (k.get("description") or "").split(". ")[0]
        kinds.append(
            Kind(
                id=k.get("id", ""),
                name=k.get("name") or k.get("id", ""),
                description=description,
                designs=len(mine),
                copies=sum(d.copies for d in mine),
                examples=list(dict.fromkeys(d.title for d in mine if d.title))[:3],
                in_rules=k.get("count_in_rules"),
            )
        )
    return kinds


def _minutes(a: datetime, b: datetime) -> float:
    return max(0.0, (b - a).total_seconds() / 60)


def _fit(fit, spread, designs: int, regions: int) -> tuple[float, float, float]:
    mid = max(0.5, fit[0] + fit[1] * designs + fit[2] * regions)
    return (mid * spread[0], mid, mid * spread[1])


def _first_read(events: list[Event]) -> datetime | None:
    return min((e.at for e in events if e.kind == "reads"), default=None)


def _estimate(
    p: Progress,
    starts: list[datetime | None],
    start: datetime,
    now: datetime,
    first_read: datetime | None = None,
) -> Estimate:
    elapsed = _minutes(start, now)
    current = next((i for i, s in enumerate(p.stages) if s.state == "active"), len(STAGES))
    designs, regions = len(p.designs), len(p.regions)
    # The rules regions are known before the designs: the size is known once both are.
    sized = bool(designs) or current >= 2
    if sized:
        read = _fit(READ_FIT, READ_SPREAD, designs, regions)
        after = _fit(AFTER_FIT, AFTER_SPREAD, designs, regions)
    else:
        read, after = READ_UNKNOWN, AFTER_UNKNOWN
    check = tuple(a * (1 - DELIVER_SHARE) for a in after)
    deliver = tuple(a * DELIVER_SHARE for a in after)
    priors = [SURVEY, LAYOUT, read, check, deliver]
    times = []
    for i, prior in enumerate(priors):
        if i < current:
            began = starts[i] or start
            ended = next((s for s in starts[i + 1 :] if s), now)
            took = _minutes(began, ended)
            times.append(StageTime(low=took, mid=took, high=took, took=took))
        else:
            times.append(StageTime(low=prior[0], mid=prior[1], high=prior[2]))
    if current >= len(STAGES):
        return Estimate(elapsed=elapsed, low=0, high=0, basis="Finished", stages=times)
    in_stage = _minutes(starts[current] or start, now)
    later = times[current + 1 :]
    low = sum(t.low for t in later) + max(0.0, times[current].low - in_stage)
    high = sum(t.high for t in later) + max(0.5, times[current].high - in_stage)
    over = in_stage > times[current].high
    name = p.stages[current].name.lower()
    basis = f"How long the {name} round took in {EARLIER_RUNS} earlier runs"
    if current >= 2 and sized:
        basis = (
            f"{designs} card designs and {regions} rules blocks: after reading, games this size "
            f"took {after[0]:.0f} to {after[2]:.0f} min to check and deliver"
        )
    if current == 2 and sized:
        needed = SETTLED_READS * designs + regions
        done = sum(min(d.reads, SETTLED_READS) for d in p.designs) + sum(
            r.reads > 0 for r in p.regions
        )
        share = done / needed if needed else 0
        # The readers start after the session has queued everything: their pace starts with them.
        reading = _minutes(first_read, now) if first_read else in_stage
        if share >= 0.15 and reading > 0.5:
            left = reading / share * (1 - share)
            rest = sum(t.low for t in later), sum(t.high for t in later)
            low, high = left * 0.8 + rest[0], left * 1.3 + rest[1]
            over = False  # the pace already says how long the reading still takes
            basis = (
                f"The reading pace so far ({done} of {needed} reads in {reading:.0f} min), "
                f"then {rest[0]:.0f} to {rest[1]:.0f} min to check and deliver"
            )
        else:
            basis = (
                f"{designs} card designs and {regions} rules blocks: games this size took "
                f"{read[0] + after[0]:.0f} to {read[2] + after[2]:.0f} min "
                "to read, check and deliver"
            )
    if over:
        basis = f"The {name} round is taking longer than usual: the AI is redoing part of its work"
    return Estimate(elapsed=elapsed, low=low, high=high, basis=basis, stages=times, over=over)
