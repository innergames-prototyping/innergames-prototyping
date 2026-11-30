"""The read files of the components: which stored reads still count, and what they say."""

import hashlib
import json
from collections import defaultdict

from .models import ExtractionConfig
from .orient import image_id
from .work_files import load_component_read, load_groups
from .work_types import ComponentRead, Groups
from .workspace import Workspace

ReadIndex = dict[str, list[ComponentRead]]
"""The reads that still count, per item key."""


def _hash(data: object) -> str:
    return hashlib.sha1(json.dumps(data, sort_keys=True).encode()).hexdigest()[:12]


def kind_hashes(config: ExtractionConfig) -> dict[str, str]:
    """What readers are told about each kind. `other` depends on every kind's description."""
    hashes: dict[str, str] = {}
    for kind in config.kinds:
        told = kind.model_dump(mode="json", include={"name", "description", "fields"})
        hashes[kind.id] = _hash(told)
    hashes["other"] = _hash(hashes)
    return hashes


def own_backs(groups: Groups) -> set[str]:
    """Designs whose backs no other design shares. A back shared across designs is the deck's back
    (its kind or a logo); a back of one design alone carries the component's own information."""
    item_design = {key: design for design, members in groups["designs"].items() for key in members}
    with_back: set[str] = set()
    shared: set[str] = set()
    for members in groups.get("backs", {}).values():
        designs = {item_design[key] for key in members if key in item_design}
        with_back |= designs
        if len(designs) > 1:
            shared |= designs
    return with_back - shared


def _items_with_own_back(workspace: Workspace, groups: Groups) -> set[str]:
    """The items that are read with their back's text. A copy without a back image is not."""
    return {
        key
        for design in own_backs(groups)
        for key in groups["designs"][design]
        if (workspace.item_dir(key) / "back.png").exists()
    }


def read_index(workspace: Workspace, config: ExtractionConfig) -> ReadIndex:
    """Reads per item, keeping only reads of the item's current crop, made while the kind the
    reader chose was described as it is now and with the item's back counted the same way:
    re-cropping, rotating, regrouping or rewriting a kind never reuses a read made under other
    conditions."""
    crops: dict[str, str | None] = {}
    index: ReadIndex = defaultdict(list)
    hashes = kind_hashes(config)
    groups: Groups = load_groups(workspace) or {"designs": {}}
    with_own_back = _items_with_own_back(workspace, groups)
    for path in sorted((workspace.work / "reads").glob("*/*.json")):
        record = load_component_read(path)
        key = record["item"]
        if key not in crops:
            crops[key] = image_id(workspace, key) if workspace.item_dir(key).exists() else None
        current_hash = hashes.get(record["output"]["kind"])
        same_crop = record.get("image") == crops[key]
        same_kind_def = record.get("kind_def", current_hash) == current_hash
        same_back_role = ("back_text" in record["output"]) == (key in with_own_back)
        if same_crop and same_kind_def and same_back_role:
            index[key].append(record)
    return index


def design_reads(index: ReadIndex, members: list[str]) -> list[ComponentRead]:
    """The reads of all copies of a design, copy by copy."""
    return [read for key in members for read in index.get(key, [])]


def noted(mismatch: str | None) -> bool:
    """Whether a reader said the description does not match."""
    return (mismatch or "").strip(" \"'.").lower() not in ("", "none")


def mismatched_kinds(reads: dict[str, list[ComponentRead]]) -> set[str]:
    """Kinds that most of their reads say are described wrongly, once at least four reads chose
    them. `reads` is the reads per design."""
    counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for reads_of_design in reads.values():
        for read in reads_of_design:
            kind = read["output"]["kind"]
            counts[kind][0] += noted(read["output"].get("mismatch"))
            counts[kind][1] += 1
    return {
        kind
        for kind, (mismatches, total) in counts.items()
        if kind != "other" and total >= 4 and mismatches * 2 > total
    }
