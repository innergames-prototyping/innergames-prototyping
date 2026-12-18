"""The rules text next to its picture: the regions in `config.json` and the files in `rules/`."""

import hashlib
import json
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import PurePosixPath

from pydantic import BaseModel, JsonValue

from .folder import FoundFile, RunFolder
from .parts import MissingSourceError, Skipped
from .piece_models import ReadState, Region, RegionRead
from .reads import SETTLED_READS

READ_NAME = re.compile(r"^(\w+)\.read(\d+)\.json$")
PICTURE = re.compile(r"^region_(\d+)\.png$")


class TranscriptionFile(BaseModel):
    """One transcription in `rules/reads/`."""

    text: str
    model: str | None = None
    cost_usd: float | None = None


class RegionEntry(BaseModel):
    """What the feed uses of a region in `config.json`."""

    file: str | None = None
    page: int | None = None


class RegionList(BaseModel):
    rules_regions: list[dict[str, JsonValue]] = []


@dataclass(frozen=True)
class RegionSource:
    """Where one region's reads are found, and where the region is."""

    key: str | None
    entry: RegionEntry


Transcriptions = dict[str, list[RegionRead]]


def region_reads(folder: RunFolder, skipped: Skipped) -> Transcriptions:
    """The transcriptions per region key, in the order they were made."""
    files = [file for file in folder.inside("rules/reads", ".json") if READ_NAME.match(file.name)]
    if not files:
        raise MissingSourceError("no rules/reads/ (yet)")
    found: Transcriptions = defaultdict(list)
    for file, read in folder.load_each(files, TranscriptionFile, skipped):
        key, _, name = file.stem.partition(".")
        found[key].append(
            RegionRead(
                id=name, at=file.at, model=read.model, text=read.text, cost_usd=read.cost_usd
            )
        )
    for reads in found.values():
        reads.sort(key=lambda read: read.at)
    return dict(found)


def regions(folder: RunFolder, transcriptions: Transcriptions, skipped: Skipped) -> list[Region]:
    """Every rules region with its picture, its reads and its text."""
    sources = _sources(folder, transcriptions, skipped)
    if not sources:
        raise MissingSourceError("no rules regions (yet)")
    return [
        _region(folder, number, source, transcriptions.get(source.key or "", []))
        for number, source in sorted(sources.items())
    ]


def _sources(
    folder: RunFolder, transcriptions: Transcriptions, skipped: Skipped
) -> dict[int, RegionSource]:
    """The regions by number. The script names a region's reads after a hash of its entry in the
    config, and writes those names down only after the reading; so this makes the hash itself, and
    uses the script's own list when the hash finds nothing."""
    sources: dict[int, RegionSource] = {}
    try:
        listed = folder.load("config.json", RegionList).rules_regions
        sources = {
            number: RegionSource(_region_key(entry), RegionEntry.model_validate(entry))
            for number, entry in enumerate(listed)
        }
    except (MissingSourceError, OSError, ValueError) as error:
        skipped.add("config.json", error)
    if not any(source.key in transcriptions for source in sources.values()):
        for number, key in written_keys(folder, skipped).items():
            entry = sources[number].entry if number in sources else RegionEntry()
            sources[number] = RegionSource(key, entry)
    for file in folder.inside("rules", ".png"):
        if match := PICTURE.match(file.name):
            sources.setdefault(int(match[1]), RegionSource(None, RegionEntry()))
    return sources


def _region_key(entry: dict[str, JsonValue]) -> str:
    """The script's `region_key`."""
    read = {name: value for name, value in entry.items() if name != "edges_ok"}
    text = json.dumps(read, sort_keys=True)
    return hashlib.sha1(text.encode(), usedforsecurity=False).hexdigest()[:12]


def written_keys(folder: RunFolder, skipped: Skipped) -> dict[int, str]:
    """The key of each region in `rules/regions.json`, which the script writes after reading."""
    file = folder.work("rules/regions.json")
    if file is None:
        return {}
    try:
        raw = folder.json_of(file)
        if not isinstance(raw, dict):
            raise ValueError("not an object")
        return {int(number): str(key) for number, key in raw.items()}
    except (OSError, ValueError) as error:
        skipped.add("rules/regions.json", error)
        return {}


def _region(
    folder: RunFolder, number: int, source: RegionSource, reads: list[RegionRead]
) -> Region:
    picture = folder.work(f"rules/region_{number:02d}.png")
    read_at = reads[-1].at if reads else None
    merged = _merged(folder, number, reads)
    entry = source.entry
    return Region(
        number=number,
        document=PurePosixPath(entry.file).stem if entry.file else None,
        page=entry.page,
        image=picture.path if picture else None,
        text=folder.text_of(merged).strip() if merged else _most_read(reads),
        is_final=merged is not None,
        state="agree" if merged else _state(folder, source.key, reads),
        reads=reads,
        at=picture.at if picture else (reads[0].at if reads else folder.clock.started),
        read_at=read_at,
    )


def _merged(folder: RunFolder, number: int, reads: list[RegionRead]) -> FoundFile | None:
    """The merged transcription, when it was made after the last read."""
    merged = folder.work(f"rules/region_{number:02d}.txt")
    if merged is None or (reads and merged.written < reads[-1].at):
        return None
    return merged


def _words(text: str) -> str:
    return " ".join(text.split())


def _most_read(reads: list[RegionRead]) -> str | None:
    """The transcription most reads give; the newest one when none has more."""
    if not reads:
        return None
    texts = [_words(read.text) for read in reads]
    best = max(range(len(reads)), key=lambda i: (texts.count(texts[i]), i))
    return reads[best].text.strip()


def _state(folder: RunFolder, key: str | None, reads: list[RegionRead]) -> ReadState:
    """How far the reads agree before they are merged. One read is enough when Tesseract, or the
    PDF's own text, has the same words."""
    if not reads:
        return "unread"
    texts = [_words(read.text) for read in reads]
    if max(texts.count(text) for text in texts) >= SETTLED_READS:
        return "agree"
    printed = [folder.work(f"rules/reads/{key}.{source}.txt") for source in ("ocr", "layer")]
    if any(file and _words(folder.text_of(file)) == texts[0] for file in printed):
        return "agree"
    return "again"
