"""Reading the components: the target that reads a design until every value has a majority,
and the components the rules name that no file shows.

What readers are asked is in `component_prompt.py`, which stored reads count is in
`component_reads.py`, and how reads are voted into one value per design is in `component_votes.py`.
"""

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from PIL import Image

from .component_prompt import reader_prompt, reader_schema
from .component_reads import (
    ReadIndex,
    design_reads,
    kind_hashes,
    mismatched_kinds,
    own_backs,
    read_index,
)
from .component_votes import override_kind, override_values, resolve
from .images import tiles
from .models import ExtractionConfig
from .orient import image_id, orientation
from .queue import Read, ReadLimits, ReadTarget
from .read_setup import ReadSetup
from .reader import Reader, object_output
from .result_models import Item, ItemSource
from .work_files import require_groups
from .work_types import ComponentAnswer, ComponentRead
from .workspace import Workspace, save_json

# ---------------------------------------------------------------- reading a design


@dataclass(frozen=True)
class DesignItems:
    """A design, the keys of its items, and whether their back is printed for them alone."""

    design: str
    members: list[str]
    has_own_back: bool = False


class DesignTarget(ReadTarget):
    """Reads a design until every value has a majority. A design gets one read first; if it is
    read sideways it is not read further, so the bulk of its reading waits until it is turned."""

    def __init__(self, setup: ReadSetup, items: DesignItems, all_reads: ReadIndex) -> None:
        super().__init__()
        self.workspace, self.config = setup.workspace, setup.config
        self.reader, self.limits = setup.reader, setup.limits
        self.design, self.members = items.design, items.members
        # The reads of every design being read: a kind is judged wrong across all of them.
        self.all_reads = all_reads
        self.has_own_back = items.has_own_back
        self.cost_usd = 0.0
        self._kind_hashes = kind_hashes(setup.config)
        self._folder = setup.workspace.work / "reads" / items.design
        self._next_index = len(list(self._folder.glob("*.json")))

    @property
    def reads(self) -> list[ComponentRead]:
        return self.all_reads[self.design]

    def next_reads(self) -> list[Read]:
        return [self._read_task() for _ in range(self._reads_needed())]

    def _reads_needed(self) -> int:
        reads = self.reads
        override = override_values(self.config, self.design)
        read_upright = override.get("orientation") == "upright"
        if len(reads) >= self.limits.max_reads or (orientation(reads) and not read_upright):
            return 0
        kind = override_kind(override)
        if reads and not kind and self._kind_is_mismatched():
            return 0
        if not reads:
            return 1
        if len(reads) < self.limits.min_reads:
            return self.limits.min_reads - len(reads)
        _, unsettled, text_settled = resolve(self.config, reads, kind)
        return 1 if unsettled or not text_settled else 0

    def _kind_is_mismatched(self) -> bool:
        most_chosen = Counter(read["output"]["kind"] for read in self.reads).most_common(1)[0][0]
        return most_chosen in mismatched_kinds(self.all_reads)

    def _read_task(self) -> Read:
        number = self._next_index
        self._next_index += 1
        return lambda: self._read(number)

    async def _read(self, number: int) -> None:
        key = self.members[number % len(self.members)]
        folder = self.workspace.item_dir(key)
        front = Image.open(folder / "front.png")
        images = [front]
        if (folder / "back.png").exists():
            images.append(Image.open(folder / "back.png"))
        has_back = len(images) == 2
        own_back = has_back and self.has_own_back
        rows, cols, front_tiles = tiles(front)
        prompt = reader_prompt(self.config, has_back, own_back, (rows, cols))
        schema = reader_schema(self.config, own_back)
        answer = await self.reader.ask(images + front_tiles, prompt, schema)
        # The call's schema, `reader_schema`, sets this shape.
        output = cast(ComponentAnswer, object_output(answer))
        record: ComponentRead = {
            "item": key,
            "image": image_id(self.workspace, key),
            "kind_def": self._kind_hashes.get(output["kind"]),
            "model": self.reader.model,
            "output": output,
            "cost_usd": answer.cost_usd,
        }
        save_json(self._folder / f"{number:02d}.json", record)
        self.reads.append(record)
        self.cost_usd += answer.cost_usd


def design_targets(
    workspace: Workspace,
    config: ExtractionConfig,
    reader: Reader,
    limits: ReadLimits,
    designs: list[str] | None = None,
) -> list[DesignTarget]:
    """One target per design (only those in `designs`, when given).

    Raises `ExtractionError` when there are no designs yet."""
    groups = require_groups(workspace)
    index = read_index(workspace, config)
    wanted = {
        design: members
        for design, members in groups["designs"].items()
        if not designs or design in designs
    }
    all_reads = {design: design_reads(index, members) for design, members in wanted.items()}
    own = own_backs(groups)
    setup = ReadSetup(workspace, config, reader, limits)
    return [
        DesignTarget(setup, DesignItems(design, members, design in own), all_reads)
        for design, members in wanted.items()
    ]


# ---------------------------------------------------------------- components named in the rules


def expand_rules_items(config: ExtractionConfig) -> list[Item]:
    """Components the rules name that no file shows: one item per physical piece.

    The config validation has already refused unknown kinds and undeclared fields."""
    kinds = {kind.id: kind for kind in config.kinds}
    seen: Counter[tuple[str, int, str]] = Counter()
    items = []
    for entry in config.rules_items:
        stem, page = Path(entry.source.file).stem, entry.source.page
        declared = [field.name for field in kinds[entry.kind].fields]
        for _ in range(entry.count):
            seen[(stem, page, entry.kind)] += 1
            number = seen[(stem, page, entry.kind)]
            items.append(
                Item(
                    id=f"{stem}#p{page}_{entry.kind}_{number:02d}",
                    kind=entry.kind,
                    source=ItemSource(file=entry.source.file, page=page),
                    title=entry.title,
                    fields={name: entry.fields.get(name) for name in declared},
                    text=entry.text,
                    from_rules=True,
                    confidence="high",
                )
            )
    return items
