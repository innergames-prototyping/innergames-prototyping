"""How far the skill session of a run has got, read from its folder (`work/skill/`).

The views in `frontend/src/progress/` show this. Everything comes from what the session and
`extract.py` have written so far:

- the round of SKILL.md the session is in, from the last `extract.py` command it ran
  (`claude.jsonl`),
- the images it opened in its last turn that opened any (its Read calls),
- each design and rules region with the reads the readers have made of it (`work/reads`,
  `work/rules/reads`), and the flags `check` left (`work/check.json`).

Paths are relative to the run folder, as `/api/extractions/<id>/files/<path>` serves them.
"""

import json
import re
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from .workspace import Workspace, load_json

STAGES = [
    ("survey", "Survey", {"render"}),
    ("layout", "Layout", {"crop", "lines", "group", "orient", "preview"}),
    ("read", "Reading", {"read", "rules"}),
    ("resolve", "Resolve", {"check"}),
    ("deliver", "Deliver", {"assemble", "cost", "export"}),
]
COMMAND = re.compile(r"extract\.py\s+([a-z]+)")
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
RECENT_READS = 12
SETTLED_READS = 2
"""`read` reads every design at least twice; a design with fewer reads is still being read."""


class Stage(BaseModel):
    id: str
    name: str
    state: Literal["done", "active", "waiting"]
    since: datetime | None = None
    """When the session ran the first command of this stage."""


class Count(BaseModel):
    id: str
    label: str
    done: int
    total: int | None = None
    """None while the total isn't known yet."""


class Look(BaseModel):
    path: str
    label: str


class Read(BaseModel):
    target: str
    """A design id (`d001`) or a rules region (`region 3`)."""
    image: str | None
    summary: str
    at: datetime


class Design(BaseModel):
    id: str
    image: str
    copies: int
    reads: int
    kind: str | None = None
    title: str | None = None
    flagged: bool = False


class Region(BaseModel):
    index: int
    image: str | None
    reads: int
    proofreads: int
    text: str = ""


class Progress(BaseModel):
    stages: list[Stage]
    activity: str = ""
    """What the session is doing: the description of its last tool call, or its last text."""
    looking_at: list[Look] = []
    counts: list[Count] = []
    recent_reads: list[Read] = []
    designs: list[Design] = []
    regions: list[Region] = []
    finished: bool = False


def progress(ws: Workspace) -> Progress:
    root = ws.skill
    session = _session(root)
    work = root / "work"
    designs = _designs(ws, work)
    regions = _regions(ws, work)
    return Progress(
        stages=_stages(session, work),
        activity=session.activity,
        looking_at=[Look(path=p, label=Path(p).name) for p in _rel(ws, session.looks)],
        counts=_counts(work, designs, regions),
        recent_reads=_recent_reads(ws, work, designs),
        designs=designs,
        regions=regions,
        finished=session.finished,
    )


class _Session:
    def __init__(self) -> None:
        self.commands: list[tuple[str, datetime | None]] = []
        self.looks: list[Path] = []
        self.activity = ""
        self.finished = False


def _session(root: Path) -> _Session:
    session = _Session()
    path = root / "claude.jsonl"
    if not path.exists():
        return session
    look_message = None
    with path.open("rb") as log:
        for line in log:
            # Tool results carry base64 images and can be megabytes long: parse only what's needed.
            # In a JSON string these quotes would be escaped, so only the event's own type matches.
            if b'"type":"result"' in line:
                session.finished = True
                continue
            if b'"type":"assistant"' not in line:
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue  # the line being written
            at = _time(event.get("timestamp"))
            message = event["message"]
            for block in message.get("content", []):
                if block.get("type") == "text" and block["text"].strip():
                    session.activity = block["text"].strip()
                if block.get("type") != "tool_use":
                    continue
                args = block.get("input", {})
                if block.get("name") == "Bash":
                    command = args.get("command", "")
                    session.commands += [(name, at) for name in COMMAND.findall(command)]
                    session.activity = args.get("description") or command
                elif Path(args.get("file_path", "")).suffix.lower() in IMAGE_SUFFIXES:
                    if message.get("id") != look_message:
                        look_message, session.looks = message.get("id"), []
                    file = Path(args["file_path"])
                    session.looks.append(file if file.is_absolute() else root / file)
                    session.activity = f"Looking at {file.name}"
    return session


def _time(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def _stages(session: _Session, work: Path) -> list[Stage]:
    index = {command: i for i, (_, _, commands) in enumerate(STAGES) for command in commands}
    ran = [(index[name], at) for name, at in session.commands if name in index]
    current = max(ran[-1][0] if ran else 0, _stage_on_disk(work))
    if session.finished:
        current = len(STAGES)
    since: dict[int, datetime | None] = {}
    for i, at in ran:
        since.setdefault(i, at)
    return [
        Stage(
            id=id,
            name=name,
            state="done" if i < current else "active" if i == current else "waiting",
            since=since.get(i),
        )
        for i, (id, name, _) in enumerate(STAGES)
    ]


def _stage_on_disk(work: Path) -> int:
    """The stage what extract.py has written shows the session has reached: a session that ran the
    script some other way than as `extract.py <command>` still moves on."""
    if (work.parent / "results" / "components.json").exists():
        return 4
    if (work / "check.json").exists():
        return 3
    if any((work / "reads").glob("*/*.json")) or any((work / "rules" / "reads").glob("*.json")):
        return 2
    if (work / "items").exists():
        return 1
    return 0


def _rel(ws: Workspace, paths: list[Path]) -> list[str]:
    out = []
    for path in paths:
        try:
            out.append(ws.rel(path))
        except ValueError:
            pass  # outside the run folder: the files endpoint wouldn't serve it
    return out


def _designs(ws: Workspace, work: Path) -> list[Design]:
    groups = load_json(work / "groups.json", {}).get("designs", {})
    flagged = _flagged(work)
    designs = []
    for id, members in groups.items():
        reads = [load_json(p) for p in sorted((work / "reads" / id).glob("*.json"))]
        outputs = [r.get("output") or {} for r in reads]
        designs.append(
            Design(
                id=id,
                image=ws.rel(work / "items" / members[0] / "front.png"),
                copies=len(members),
                reads=len(reads),
                kind=_majority(o.get("kind") for o in outputs),
                title=_majority(o.get("title") for o in outputs),
                flagged=id in flagged,
            )
        )
    return designs


def _flagged(work: Path) -> set[str]:
    check = load_json(work / "check.json", {})
    lists = [v for v in check.values() if isinstance(v, list)]
    flags = [flag for flags in lists for flag in flags if isinstance(flag, dict)]
    return {flag["design"] for flag in flags if "design" in flag}


def _majority(values) -> str | None:
    counts = Counter(v for v in values if v)
    return counts.most_common(1)[0][0] if counts else None


def _regions(ws: Workspace, work: Path) -> list[Region]:
    rules = work / "rules"
    hashes = load_json(rules / "regions.json", {})
    total = len(load_json(work / "config.json", {}).get("rules_regions", []))
    regions = []
    for i in range(max(total, len(hashes))):
        key = hashes.get(str(i))
        reads = sorted((rules / "reads").glob(f"{key}.read*.json")) if key else []
        image = rules / f"region_{i:02d}.png"
        first = load_json(reads[0], {}) if reads else {}
        regions.append(
            Region(
                index=i,
                image=ws.rel(image) if image.exists() else None,
                reads=len(reads),
                proofreads=len(list((rules / "reads").glob(f"{key}.proof*.json"))) if key else 0,
                text=(first.get("text") or "")[:200],
            )
        )
    return regions


def _counts(work: Path, designs: list[Design], regions: list[Region]) -> list[Count]:
    items = [p for p in (work / "items").glob("*") if p.is_dir()]
    flags = load_json(work / "check.json", {})
    counts = [
        Count(id="pages", label="pages rendered", done=len(list((work / "pages").glob("*.png")))),
        Count(id="items", label="items cut out", done=len(items)),
    ]
    if designs:
        read = sum(d.reads >= SETTLED_READS for d in designs)
        counts.append(Count(id="designs", label="designs read", done=read, total=len(designs)))
    if regions:
        read = sum(r.reads > 0 for r in regions)
        counts.append(
            Count(id="regions", label="rules regions read", done=read, total=len(regions))
        )
    if flags:
        left = sum(len(v) for v in flags.values() if isinstance(v, list))
        counts.append(Count(id="flags", label="flags to resolve", done=left))
    return counts


def _recent_reads(ws: Workspace, work: Path, designs: list[Design]) -> list[Read]:
    images = {d.id: d.image for d in designs}
    hashes = {v: int(k) for k, v in load_json(work / "rules" / "regions.json", {}).items()}
    files = [*(work / "reads").glob("*/*.json"), *(work / "orient").glob("*/*.json")]
    files += (work / "rules" / "reads").glob("*.read*.json")
    newest = sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)[:RECENT_READS]
    reads = []
    for path in newest:
        at = datetime.fromtimestamp(path.stat().st_mtime, UTC)
        data = load_json(path, {})
        if path.parent.name == "reads" and path.parent.parent.name == "rules":
            index = hashes.get(path.name.split(".")[0])
            region = work / "rules" / f"region_{index:02d}.png" if index is not None else None
            text = (data.get("text") or "").strip().splitlines()
            reads.append(
                Read(
                    target=f"region {index}",
                    image=ws.rel(region) if region and region.exists() else None,
                    summary=text[0][:120] if text else "",
                    at=at,
                )
            )
            continue
        design = path.parent.name
        output = data.get("output") or {}
        if path.parent.parent.name == "orient":
            summary = f"text runs {output.get('text_direction', '?')}"
        else:
            summary = " · ".join(str(v) for v in (output.get("kind"), output.get("title")) if v)
        reads.append(Read(target=design, image=images.get(design), summary=summary, at=at))
    return reads
