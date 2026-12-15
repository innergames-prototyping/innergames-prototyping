"""What the readers saw on each design, and how far they agree: `reads/<design>/<n>.json`.

The script settles a value with rules of its own (the text layer, spelling, a second model). This
module does not repeat them: it counts which reads give the same value, and takes the verdict from
what the script wrote down (`check.json`, `components.json`).
"""

import hashlib
from collections import defaultdict
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, JsonValue

from .folder import FoundFile, RunFolder, compact
from .parts import MissingSourceError, Skipped
from .piece_models import Read, Version, Vote

SETTLED_READS = 2
"""A value needs two reads that agree."""


class ReadOutput(BaseModel):
    kind: str | None = None
    title: str | None = None
    text: str | None = None
    back_text: str | None = None
    fields: dict[str, JsonValue] = {}
    """Per kind its fields; null for the kinds the reader did not choose."""
    mismatch: str = ""
    misspelled: list[str] = []
    unreadable: str = ""
    observations: str = ""


class ReadFile(BaseModel):
    """One reader call in `reads/`."""

    item: str
    image: str | None = None
    """A hash of the pictures of the piece that was read."""
    kind_def: str | None = None
    """A hash of the description of the kind the reader chose."""
    model: str | None = None
    output: ReadOutput
    cost_usd: float | None = None


Reads = list[tuple[FoundFile, ReadFile]]


def reads(folder: RunFolder, skipped: Skipped) -> dict[str, list[Read]]:
    """The reads of each design, oldest first."""
    files = folder.below("reads", ".json")
    if not files:
        raise MissingSourceError("no reads/ (yet)")
    loaded = folder.load_each(files, ReadFile, skipped)
    if not loaded:
        raise ValueError(f"none of the {len(files)} reads can be read")
    definitions: dict[str | None, str | None] = {}
    by_design: dict[str, Reads] = defaultdict(list)
    for file, read in sorted(loaded, key=lambda entry: (entry[0].at, entry[0].path)):
        definitions[read.output.kind] = read.kind_def
        by_design[file.parent].append((file, read))
    return {
        design: _with_votes(folder, entries, definitions)
        for design, entries in sorted(by_design.items())
    }


def _with_votes(
    folder: RunFolder, entries: Reads, definitions: dict[str | None, str | None]
) -> list[Read]:
    """The reads of one design; those of an earlier cut or an earlier description have no vote."""
    described = [read.kind_def == definitions.get(read.output.kind) for _, read in entries]
    cut = [_is_of_this_cut(folder, read) for _, read in entries]
    # In a replay, the pictures on disk can be of a later cut than the reads of that moment.
    if not any(cut) and not folder.clock.is_complete:
        cut = [True] * len(entries)
    return [
        _read(folder, file, read, is_current=of_kind and of_cut)
        for (file, read), of_kind, of_cut in zip(entries, described, cut, strict=True)
    ]


def _read(folder: RunFolder, file: FoundFile, read: ReadFile, is_current: bool) -> Read:
    output = read.output
    fields = output.fields.get(output.kind or "")
    return Read(
        id=file.stem,
        at=file.at,
        model=read.model,
        image=folder.served(f"items/{read.item}/front.png"),
        is_current=is_current,
        kind=output.kind,
        title=output.title,
        text=output.text,
        back_text=output.back_text,
        fields=fields if isinstance(fields, dict) else {},
        mismatch=output.mismatch,
        misspelled=output.misspelled,
        unreadable=output.unreadable,
        observations=output.observations,
        cost_usd=read.cost_usd,
    )


def _is_of_this_cut(folder: RunFolder, read: ReadFile) -> bool:
    """Whether the piece still looks as it did when it was read, as the script checks it. True when
    the pictures are gone: there is nothing to compare with."""
    sides = [folder.work(f"items/{read.item}/{side}.png") for side in ("front", "back")]
    pictures = [side for side in sides if side is not None]
    if not pictures or read.image is None:
        return True
    digest = _picture_hash(
        tuple((folder.root / side.path, side.written, side.size) for side in pictures)
    )
    return digest is None or digest == read.image


@lru_cache(maxsize=4096)
def _picture_hash(pictures: tuple[tuple[Path, datetime, int], ...]) -> str | None:
    """The script's hash of the pictures of a piece. Kept for as long as the files don't change:
    hashing them all again at every poll is most of the work."""
    digest = hashlib.sha1(usedforsecurity=False)
    try:
        for path, _, _ in pictures:
            digest.update(path.read_bytes())
    except OSError:
        return None  # the script is cutting the pieces again
    return digest.hexdigest()[:12]


def tally(current: list[Read]) -> tuple[list[str], list[Vote]]:
    """The attributes all reads give the same value for, and the versions of the others."""
    agreed, split = [], []
    values = [_values(read) for read in current]
    for attribute in dict.fromkeys(name for value in values for name in value):
        versions = _versions(attribute, current, values)
        if len(versions) == 1:
            agreed.append(attribute)
            continue
        most, second = len(versions[0].reads), len(versions[1].reads)
        has_majority = most >= SETTLED_READS and most > second
        split.append(Vote(attribute=attribute, versions=versions, has_majority=has_majority))
    return agreed, split


def _versions(
    attribute: str, current: list[Read], values: list[dict[str, JsonValue]]
) -> list[Version]:
    """The values the reads give for one attribute, most votes first. Spaces and line breaks make
    no difference."""
    versions: dict[str, Version] = {}
    for read, value in zip(current, values, strict=True):
        seen = value.get(attribute)
        key = " ".join(compact(seen).split())
        versions.setdefault(key, Version(value=seen, reads=[])).reads.append(read.id)
    return sorted(versions.values(), key=lambda version: -len(version.reads))


def _values(read: Read) -> dict[str, JsonValue]:
    values: dict[str, JsonValue] = {"kind": read.kind, "title": read.title, "text": read.text}
    if read.back_text is not None:
        values["back_text"] = read.back_text
    return values | {f"fields.{name}": value for name, value in read.fields.items()}
