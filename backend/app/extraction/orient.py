"""Which way the text runs on each design: cheap reads that find sideways items before the
bulk reading, and the report that tells the agent which items to turn."""

import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from typing import cast

from PIL import Image

from ..json_types import JsonObject
from .queue import Read, ReadLimits, ReadTarget, run_reads
from .reader import Reader, object_output
from .voting import vote
from .work_files import load_items, load_orient_read, require_groups
from .work_types import ComponentRead, DesignOrientation, OrientAnswer, OrientRead
from .workspace import Workspace, save_json

DIRECTIONS = ["upright", "bottom to top", "top to bottom", "upside down", "no text"]
TURN = {"bottom to top": 90, "top to bottom": 270, "upside down": 180}
"""The clockwise turn that makes an item upright."""

ORIENTATION_NEXT = (
    "Designs read sideways were read only once. Check one crop per ORIENTATION line. If it is "
    "really not upright, fix `rotate` / `rotate_items` and call `crop`, then `group`. Positions "
    "turn with the item (a strip on the left of a sideways card runs along the top of the upright "
    "one), so then open one turned crop of each kind named and rewrite every position in that "
    "kind's description and fields for the turned crop. Then call `read`; reads of unchanged "
    "crops are kept. If a crop is upright, record "
    '`{"set": {"orientation": "upright"}, "reason": "..."}` for its design in `overrides` and '
    "call `read` again."
)

ORIENT_PROMPT = (
    "Image 1 is one printed game component. Which way does its main printed text (title, labels) "
    "run in the image as you see it: 'upright', 'bottom to top' (lines run upwards), "
    "'top to bottom' (lines run downwards), 'upside down', or 'no text'?"
)
ORIENT_SCHEMA: JsonObject = {
    "type": "object",
    "additionalProperties": False,
    "required": ["text_direction"],
    "properties": {"text_direction": {"enum": DIRECTIONS}},
}

AGREEING_READS = 2
MAX_ORIENT_READS = 3


def image_id(workspace: Workspace, key: str) -> str:
    """A short hash of the crop of an item. A read is only valid for the crop it was made from."""
    digest = hashlib.sha1()
    for name in ("front.png", "back.png"):
        path = workspace.item_dir(key) / name
        if path.exists():
            digest.update(path.read_bytes())
    return digest.hexdigest()[:12]


def orientation(reads: Sequence[ComponentRead | OrientRead]) -> str | None:
    """The direction most reads see the text running in, if that is sideways or upside down."""
    counts = Counter(read["output"].get("text_direction") for read in reads)
    sideways = [(count, direction) for direction, count in counts.items() if direction in TURN]
    count, direction = max(sideways, default=(0, None))
    return direction if count * 2 > len(reads) else None


def read_as_text(kinds: set[str]) -> str:
    """The kinds the readers took the items for, as the end of a report line."""
    return f" Read as: {', '.join(sorted(kinds))}." if kinds else ""


# ---------------------------------------------------------------- the reads


def _directions(reads: list[OrientRead]) -> list[str]:
    return [read["output"]["text_direction"] for read in reads]


class OrientTarget(ReadTarget):
    """Two reads of the front of a design, a third where they differ. Reads are kept per crop
    image, so after turning items only the changed crops are read again."""

    def __init__(
        self, workspace: Workspace, reader: Reader, design: str, members: list[str]
    ) -> None:
        super().__init__()
        self.workspace, self.reader = workspace, reader
        self.design, self.members = design, members
        self.reads: list[OrientRead] = []
        self.cost_usd = 0.0
        self._folder = workspace.work / "orient" / design
        self._next_index = len(list(self._folder.glob("*.json")))

    def next_reads(self) -> list[Read]:
        have = len(self.reads)
        if have < AGREEING_READS:
            wanted = AGREEING_READS - have
        elif have < MAX_ORIENT_READS and not vote(_directions(self.reads))[0]:
            wanted = 1
        else:
            return []
        return [self._read_task() for _ in range(wanted)]

    def _read_task(self) -> Read:
        index = self._next_index
        self._next_index += 1
        return lambda: self._read(index)

    async def _read(self, index: int) -> None:
        key = self.members[index % len(self.members)]
        front = Image.open(self.workspace.item_dir(key) / "front.png")
        answer = await self.reader.ask([front], ORIENT_PROMPT, ORIENT_SCHEMA)
        record: OrientRead = {
            "item": key,
            "image": image_id(self.workspace, key),
            "model": self.reader.model,
            # The call's schema, ORIENT_SCHEMA, sets this shape.
            "output": cast(OrientAnswer, object_output(answer)),
            "cost_usd": answer.cost_usd,
        }
        save_json(self._folder / f"{index:02d}.json", record)
        self.reads.append(record)
        self.cost_usd += answer.cost_usd


def _current_orient_reads(workspace: Workspace) -> dict[str, list[OrientRead]]:
    """The orientation reads per item whose crop has not changed since."""
    reads: dict[str, list[OrientRead]] = defaultdict(list)
    for path in sorted((workspace.work / "orient").glob("*/*.json")):
        record = load_orient_read(path)
        key = record["item"]
        if workspace.item_dir(key).exists() and record["image"] == image_id(workspace, key):
            reads[key].append(record)
    return reads


async def orient_designs(workspace: Workspace, reader: Reader, limits: ReadLimits) -> str:
    """Two cheap reads per design, front only, asking only which way the text runs; a third where
    they differ. Raises `ExtractionError` when there are no designs yet."""
    groups = require_groups(workspace)
    by_item = _current_orient_reads(workspace)
    targets = []
    for design, members in groups["designs"].items():
        target = OrientTarget(workspace, reader, design, members)
        target.reads = [read for key in members for read in by_item[key]]
        targets.append(target)
    await run_reads(list(targets), limits.parallel)

    designs: dict[str, DesignOrientation] = {}
    unsure: list[str] = []
    for target in targets:
        ok, winner, _ = vote(_directions(target.reads))
        if not ok:
            unsure.append(f"{target.design} ({', '.join(_directions(target.reads))})")
        designs[target.design] = {
            "members": target.members,
            "orientation": json.loads(winner) if ok else None,
        }
    spent = sum(target.cost_usd for target in targets)
    return "\n".join(_orient_summary(spent, orientation_report(workspace, designs), unsure))


def _orient_summary(spent: float, sideways: list[str], unsure: list[str]) -> list[str]:
    lines = [f"spent ${spent:.4f} on orientation reads this run", *sideways]
    if unsure:
        lines.append(
            "UNSURE: readers disagree on which way the text runs on "
            + "; ".join(unsure)
            + ". Open one crop of each and turn it with `rotate_items` if it isn't upright."
        )
    if sideways or unsure:
        lines.append(
            "Turn the items, then call `crop`, `group` and `orient` again until no ORIENTATION "
            "lines are left; only changed crops are read again. Write `kinds` only after that, "
            "from the upright contact sheets and crops: every position in a description is a "
            "position on the upright item."
        )
    else:
        lines.append(
            "All designs read upright. Write `kinds` from the upright contact sheets and crops."
        )
    return lines


# ---------------------------------------------------------------- the report


PagePlace = tuple[str, int, str]
"""(file, page, direction): the sideways items of one direction on one page."""


def orientation_report(workspace: Workspace, designs: Mapping[str, DesignOrientation]) -> list[str]:
    """Sideways items per page and direction, as r<row>c<col>, or r<row> when the whole row is.
    Items from image files are listed by name."""
    items = {item["key"]: item for item in load_items(workspace) or []}
    cells: dict[PagePlace, set[tuple[int, int]]] = defaultdict(set)
    names: dict[str, list[str]] = defaultdict(list)
    kinds: dict[PagePlace | str, set[str]] = defaultdict(set)
    for design in designs.values():
        direction = design.get("orientation")
        if direction is None or direction not in TURN:
            continue
        kind = design.get("kind")
        read_as = [kind] if kind else design.get("votes", {}).get("kind", [])
        for key in design["members"]:
            item = items[key]
            where: PagePlace | str
            if "row" in item:
                where = (item["file"], item["page"], direction)
                cells[where].add((item["row"], item["col"]))
            else:
                where = direction
                names[where].append(item["label"])
            kinds[where].update(
                read_kind for read_kind in read_as if isinstance(read_kind, str) and read_kind
            )

    lines = [
        _file_line(direction, labels, kinds[direction])
        for direction, labels in sorted(names.items())
    ]
    for place, found in sorted(cells.items()):
        file, page, _ = place
        row_lengths = Counter(
            item["row"]
            for item in items.values()
            if "row" in item and item["file"] == file and item["page"] == page
        )
        lines.append(_page_line(place, found, row_lengths, kinds[place]))
    return lines


def _file_line(direction: str, labels: list[str], kinds: set[str]) -> str:
    return (
        f"ORIENTATION item files: readers see the text running {direction} on {len(labels)} "
        f"items: {' '.join(sorted(labels))}. Turn them a further {TURN[direction]} degrees "
        f"clockwise (`rotate_items`)." + read_as_text(kinds)
    )


def _page_line(
    place: PagePlace, found: set[tuple[int, int]], row_lengths: Counter[int], kinds: set[str]
) -> str:
    file, page, direction = place
    labels: list[str] = []
    for row in sorted({row for row, _ in found}):
        cols = sorted(col for found_row, col in found if found_row == row)
        whole_row = len(cols) == row_lengths[row]
        labels += [f"r{row}"] if whole_row else [f"r{row}c{col}" for col in cols]
    return (
        f"ORIENTATION {file} page {page}: readers see the text running {direction} on "
        f"{len(found)} items: {' '.join(labels)}. Turn them a further {TURN[direction]} degrees "
        f"clockwise (`rotate` / `rotate_items`)." + read_as_text(kinds)
    )
