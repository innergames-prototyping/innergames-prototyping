"""What the last check was not sure of: `check.json`, `rules_conflicts.json`, `second.json` and
`audit.json`. Each of them holds only what is still open."""

from datetime import datetime
from typing import NamedTuple

from pydantic import BaseModel, JsonValue

from .folder import FoundFile, RunFolder, compact
from .parts import Skipped
from .piece_models import Flag

WORDS = {
    "conflicts": "Readers disagree",
    "text_uncertain": "Readers disagree on a piece of text",
    "spelling": "Possible spelling difference",
    "description": "The description of this kind does not fit its pieces",
    "layer": "Words in the PDF that the readers did not read",
    "layer_common": "Words in the PDF that most readings of this kind lack",
}
NOT_FLAGS = ("inventory_waived",)
"""Lists in `check.json` that repeat a decision of the session (`resolved_flags.py` has those)."""


class Conflict(BaseModel):
    """A design whose reads have no majority for some attributes."""

    design: str
    image: str | None = None
    unsettled: list[str]
    votes: dict[str, JsonValue] = {}


class Passage(BaseModel):
    kept: str
    alternatives: list[str] = []


class UncertainText(BaseModel):
    design: str
    image: str | None = None
    spans: list[Passage]


class Spelling(BaseModel):
    design: str | None = None
    image: str | None = None
    printed: str
    transcribed: str
    context: str = ""


class RegionConflict(BaseModel):
    """A region in `rules_conflicts.json`."""

    region: int
    image: str | None = None
    unresolved: list[Passage] = []
    spelling: list[Spelling] = []
    layer: list[str] = []


class Difference(BaseModel):
    """A design the second model reads differently."""

    design: str
    image: str | None = None
    diffs: list[str]


class Spot(NamedTuple):
    """What a flag is about, and the picture of it as the script names it."""

    target: str
    image: str | None


class FlagFactory:
    """Makes the open flags of one file."""

    def __init__(self, folder: RunFolder, at: datetime) -> None:
        self.folder = folder
        self.at = at

    def flag(self, type_: str, text: str, target: str | None, **more: object) -> Flag:
        values: dict[str, object] = {
            "attribute": None,
            "versions": [],
            "resolved_by": None,
            "resolution": None,
            "reason": "",
            "image": None,
        }
        known = {"id": "", "type": type_, "text": text, "target": target}
        return Flag.model_validate(known | {"state": "open", "at": self.at} | values | more)

    def picture(self, path: str | None) -> str | None:
        """A path as the script writes it (`work/items/...`), when that file is there."""
        return self.folder.served(path.removeprefix("work/")) if path else None


def open_flags(folder: RunFolder, skipped: Skipped) -> list[Flag]:
    """Everything that was still open at the last check. Empty when nothing was checked yet."""
    found: list[Flag] = []
    for name, reader in (
        ("check.json", _checked),
        ("rules_conflicts.json", _rules),
        ("second.json", _second),
        ("audit.json", _audit),
    ):
        file = folder.work(name)
        if file is None:
            continue
        try:
            found += reader(folder, file, skipped)
        except (OSError, ValueError) as error:
            skipped.add(name, error)
    return found


def _object(folder: RunFolder, file: FoundFile) -> dict[str, object]:
    raw = folder.json_of(file)
    if not isinstance(raw, dict):
        raise ValueError("not an object")
    return raw


def _checked(folder: RunFolder, file: FoundFile, skipped: Skipped) -> list[Flag]:
    """The lists of `check.json`. A list this version doesn't know still gives its lines."""
    make = FlagFactory(folder, file.written)
    found: list[Flag] = []
    for name, raw in _object(folder, file).items():
        if name in NOT_FLAGS or not raw:
            continue
        if name == "conflicts":
            for conflict in skipped.entries(name, raw, Conflict):
                found += _conflict_flags(make, conflict)
        elif name == "text_uncertain":
            for doubt in skipped.entries(name, raw, UncertainText):
                found += [
                    _passage_flag(make, name, Spot(doubt.design, doubt.image), span)
                    for span in doubt.spans
                ]
        elif name == "spelling":
            for spelling in skipped.entries(name, raw, Spelling):
                found.append(_spelling_flag(make, spelling, spelling.design))
        else:
            found += _other_flags(make, name, raw)
    return found


def _conflict_flags(make: FlagFactory, conflict: Conflict) -> list[Flag]:
    image = make.picture(conflict.image)
    flags = []
    for attribute in conflict.unsettled:
        votes = conflict.votes.get(attribute)
        flags.append(
            make.flag(
                "conflicts",
                f"{WORDS['conflicts']}: {attribute.removeprefix('fields.')}",
                conflict.design,
                attribute=attribute,
                versions=votes if isinstance(votes, list) else [],
                image=image,
            )
        )
    return flags


def _passage_flag(make: FlagFactory, type_: str, spot: Spot, span: Passage) -> Flag:
    return make.flag(
        type_,
        WORDS["text_uncertain"],
        spot.target,
        attribute="text",
        versions=[span.kept, *span.alternatives],
        image=make.picture(spot.image),
    )


def _spelling_flag(make: FlagFactory, spelling: Spelling, target: str | None) -> Flag:
    return make.flag(
        "spelling",
        f"{WORDS['spelling']}: printed as {spelling.printed!r}, read as {spelling.transcribed!r}",
        target,
        attribute="text",
        versions=[spelling.transcribed, spelling.printed],
        image=make.picture(spelling.image),
    )


def _other_flags(make: FlagFactory, name: str, raw: object) -> list[Flag]:
    """Lines of text as they are, and objects with what they say about which piece."""
    if isinstance(raw, dict):
        return [
            make.flag(name, f"{_words_for(name)}: {_said(entry)}", str(target))
            for target, entry in raw.items()
            if entry
        ]
    flags = []
    for entry in raw if isinstance(raw, list) else [raw]:
        if not isinstance(entry, dict):
            flags.append(make.flag(name, _said(entry), None))
            continue
        target = entry.get("design") or entry.get("kind")
        image = entry.get("image")
        about = {"design", "kind", "image"}
        rest = {key: value for key, value in entry.items() if key not in about}
        detail = rest.get("missing", rest)
        flags.append(
            make.flag(
                name,
                f"{_words_for(name)}: {_said(detail)}",
                str(target) if target else None,
                image=make.picture(image) if isinstance(image, str) else None,
            )
        )
    return flags


def _words_for(name: str) -> str:
    return WORDS.get(name, name.replace("_", " ").capitalize())


def _said(value: object) -> str:
    if isinstance(value, dict):
        return ", ".join(f"{key} {_said(entry)}" for key, entry in value.items())
    if isinstance(value, list):
        return ", ".join(_said(entry) for entry in value)
    return compact(value)


def _rules(folder: RunFolder, file: FoundFile, skipped: Skipped) -> list[Flag]:
    make = FlagFactory(folder, file.written)
    found: list[Flag] = []
    for conflict in skipped.entries(file.name, folder.json_of(file), RegionConflict):
        target, image = f"region {conflict.region}", conflict.image
        found += [
            _passage_flag(make, "rules_text", Spot(target, image), span)
            for span in conflict.unresolved
        ]
        found += [
            _spelling_flag(make, spelling.model_copy(update={"image": image}), target)
            for spelling in conflict.spelling
        ]
        if conflict.layer:
            text = f"{WORDS['layer']}: {' '.join(conflict.layer)}"
            found.append(make.flag("layer", text, target, image=make.picture(image)))
    return found


def _second(folder: RunFolder, file: FoundFile, skipped: Skipped) -> list[Flag]:
    make = FlagFactory(folder, file.written)
    differ = _object(folder, file).get("differ")
    return [
        make.flag(
            "second_opinion",
            f"The second model reads this differently: {difference}",
            entry.design,
            attribute=difference.partition(":")[0],
            image=make.picture(entry.image),
        )
        for entry in skipped.entries("second.json differ", differ, Difference)
        for difference in entry.diffs
    ]


def _audit(folder: RunFolder, file: FoundFile, _: Skipped) -> list[Flag]:
    make = FlagFactory(folder, file.written)
    return _other_flags(make, "audit", _object(folder, file).get("flags", []))
