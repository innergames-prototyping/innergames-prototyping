"""The cut-out pieces and how identical ones were grouped: `items.json`, `groups.json`, `items/`,
and the values the session settled on in `components.json`."""

import re
from pathlib import PurePosixPath

from pydantic import BaseModel, JsonValue

from .folder import RunFolder
from .parts import MissingSourceError, Skipped
from .piece_models import Item

COMPONENT_ID = re.compile(r"^(.+)#p(\d+)_r(\d+)_c(\d+)$")


class ItemEntry(BaseModel):
    """One piece in `items.json`."""

    key: str
    file: str | None = None
    page: int | None = None
    row: int | None = None
    col: int | None = None


class GroupsFile(BaseModel):
    """`groups.json`: per design the keys of its pieces."""

    designs: dict[str, list[str]]


class Settled(BaseModel):
    """What the extraction decided a piece is, in the script's `components.json`."""

    id: str
    kind: str | None = None
    title: str | None = None
    text: str | None = None
    fields: dict[str, JsonValue] | None = None


def groups(folder: RunFolder, _: Skipped) -> dict[str, list[str]]:
    """The keys of the pieces of each design."""
    return folder.load("groups.json", GroupsFile).designs


def items(folder: RunFolder, designs: dict[str, list[str]], skipped: Skipped) -> list[Item]:
    """Every cut-out piece. When `items.json` can't be read, its folder still gives the pictures."""
    design_of = {key: design for design, keys in designs.items() for key in keys}
    listing = folder.work("items.json")
    entries: list[ItemEntry] = []
    if listing is not None:
        try:
            entries = skipped.entries("items.json", folder.json_of(listing), ItemEntry)
        except (OSError, ValueError) as error:
            skipped.add("items.json", error)
    pictured = {file.parent: file.at for file in folder.below("items", "front.png")}
    known = {entry.key for entry in entries}
    entries += [ItemEntry(key=key) for key in pictured if key not in known]
    if not entries:
        raise MissingSourceError("no items.json (yet)")
    return [
        Item(
            id=entry.key,
            document=PurePosixPath(entry.file).stem if entry.file else None,
            page=entry.page,
            row=entry.row,
            column=entry.col,
            front=folder.served(f"items/{entry.key}/front.png"),
            back=folder.served(f"items/{entry.key}/back.png"),
            design=design_of.get(entry.key),
            at=pictured.get(entry.key) or (listing.at if listing else folder.clock.started),
        )
        for entry in entries
    ]


def settled(folder: RunFolder, skipped: Skipped) -> dict[str, Settled]:
    """What each piece is in the end, by its key. Empty until the session has delivered."""
    raw = folder.json_of(folder.required("components.json"))
    entries = raw.get("items") if isinstance(raw, dict) else None
    found = skipped.entries("components.json items", entries, Settled)
    return {_key(entry.id): entry for entry in found}


def _key(component_id: str) -> str:
    """The key in `items.json` of a piece in `components.json`."""
    match = COMPONENT_ID.match(component_id)
    if match is None:
        return component_id
    return f"{match[1]}_p{match[2]}_r{int(match[3]):02d}_c{int(match[4]):02d}"
