"""Puts the rules text, the components and a review page together from everything settled.

Writes `results/rules.md`, `work/components.json` (every item with its paper trail),
`results/components.json` (what the later steps read) and `work/review.html`.
"""

import json
from collections import Counter
from pathlib import Path

from pydantic import ValidationError

from ..json_types import JsonObject
from . import regions
from .component_votes import apply_override, build_resolved
from .components import expand_rules_items
from .cost import total_cost
from .export import export
from .models import ExtractionConfig
from .orient import TURN
from .result_models import (
    ComponentRecord,
    Confidence,
    Item,
    ItemSource,
    KindSummary,
)
from .review import write_review
from .rules_files import region_keys
from .work_files import load_region_keys, require_items
from .work_types import Groups, ItemEntry, ResolvedDesign
from .workspace import ExtractionError, Workspace, save_json

# ---------------------------------------------------------------- rules text


def _check_regions_unchanged(workspace: Workspace, config: ExtractionConfig) -> None:
    saved = load_region_keys(workspace)
    current = {str(i): key for i, key in region_keys(config).items()}
    if saved != current:
        raise ExtractionError(
            "rules_regions changed since the last `read_rules` run; call `read_rules` again"
        )


def rules_text(workspace: Workspace, config: ExtractionConfig, force: bool) -> str:
    """The transcriptions of all regions in order, with `rules_fixes` applied."""
    _check_regions_unchanged(workspace, config)
    if regions.coverage(workspace, config) and not force:
        raise ExtractionError(
            "text outside every rules region; call `preview_regions`, then cover it or list it "
            "in `rules_excluded`"
        )
    parts: list[str] = []
    for i in range(len(config.rules_regions)):
        path = workspace.work / "rules" / f"region_{i:02d}.txt"
        if not path.exists():
            raise ExtractionError(f"rules region {i} not transcribed; call `read_rules` first")
        parts.append(path.read_text().strip())
    text = "\n\n".join(parts) + "\n"
    for fix in config.rules_fixes:
        if fix.find not in text:
            raise ExtractionError(f"rules_fixes: {fix.find!r} not found")
        text = text.replace(fix.find, fix.replace)
    return text


# ---------------------------------------------------------------- items


def _check_designs(
    config: ExtractionConfig, designs: dict[str, ResolvedDesign], force: bool
) -> None:
    declared = {kind.id: {f"fields.{field.name}" for field in kind.fields} for kind in config.kinds}
    blank = [
        design
        for design, values in designs.items()
        if (kind := values.get("kind")) is not None
        and declared.get(kind)
        and declared[kind] <= set(values["unsettled"])
    ]
    if blank:
        raise ExtractionError(
            f"designs {blank} have no value for any field of their kind, so readers didn't read "
            "them as that kind. Rewrite the kind's description for the crop as readers see it and "
            "call `read` again; `force` doesn't cover these. If the image really shows no legible "
            "value, set each field to null by override with the reason."
        )
    open_designs = [
        design
        for design, values in designs.items()
        if values["unsettled"] or values.get("orientation") in TURN
    ]
    if open_designs and not force:
        raise ExtractionError(
            f"unresolved or sideways designs {open_designs}; resolve them (see `check`), or "
            "assemble with `force` to mark them low confidence"
        )


def _item_source(item: ItemEntry) -> tuple[ItemSource, str]:
    """Where an item came from in the files, and its id."""
    if "row" not in item:
        return ItemSource(file=item["file"], page=item["page"]), item["label"]
    source = ItemSource(
        file=item["file"],
        page=item["page"],
        row=item["row"],
        col=item["col"],
        back_page=item.get("back_page"),
        back_row=item.get("back_row"),
        back_col=item.get("back_col"),
    )
    return source, f"{Path(item['file']).stem}#p{item['page']}_r{item['row']}_c{item['col']}"


def _item_values_and_notes(
    config: ExtractionConfig, key: str, design: str, values: ResolvedDesign
) -> list[str]:
    """Applies an override for this item key to `values` in place; returns the notes for the
    item."""
    notes = [
        f"design {design} ({len(values['members'])} identical copies); "
        f"{values['reads']} independent reads"
    ]
    if key in config.overrides:
        apply_override(values, config.overrides[key].set)
        notes.append(f"overridden: {config.overrides[key].reason}")
    if values.get("overridden"):
        notes.append(f"design overridden: {config.overrides[design].reason}")
    return notes


def _confidence(values: ResolvedDesign) -> Confidence:
    if values["unsettled"]:
        return "low"
    if values.get("unanimous") and not values.get("overridden"):
        return "high"
    return "medium"


def build_items(
    config: ExtractionConfig,
    items: list[ItemEntry],
    groups: Groups,
    designs: dict[str, ResolvedDesign],
) -> list[Item]:
    """Every item from the files with the values of its design, then the components only the
    rules name."""
    item_design = {key: design for design, keys in groups["designs"].items() for key in keys}
    built = [_build_item(config, item, item_design[item["key"]], designs) for item in items]
    return built + expand_rules_items(config)


def _build_item(
    config: ExtractionConfig, item: ItemEntry, design: str, designs: dict[str, ResolvedDesign]
) -> Item:
    values = designs[design].copy()
    values["fields"] = dict(values.get("fields") or {})
    notes = _item_values_and_notes(config, item["key"], design, values)
    if values.get("orientation") in TURN:
        values["unsettled"] = values["unsettled"] + ["orientation"]
    if values["unsettled"]:
        votes = json.dumps(values.get("votes", {}), ensure_ascii=False)
        notes.append(f"unresolved: {values['unsettled']} votes {votes}")
    if not values.get("text_settled", True):
        notes.append("text: reads differed; closest-to-consensus read kept")
    kinds = {kind.id: kind for kind in config.kinds}
    voted_kind = values.get("kind")
    kind = voted_kind if voted_kind is not None and voted_kind in kinds else "other"
    declared = kinds[kind].fields if kind in kinds else []
    source, item_id = _item_source(item)
    return Item(
        id=item_id,
        kind=kind,
        source=source,
        title=values.get("title"),
        fields={field.name: values["fields"].get(field.name) for field in declared},
        text=values.get("text"),
        back=values.get("back"),
        from_rules=False,
        confidence=_confidence(values),
        notes="; ".join(notes),
    )


# ---------------------------------------------------------------- kinds and notes


def kind_summaries(config: ExtractionConfig, items: list[Item]) -> list[KindSummary]:
    """Each kind with how many items were found of it."""
    count = Counter(item.kind for item in items)
    summaries = [
        KindSummary(
            id=kind.id,
            name=kind.name,
            fields=kind.fields,
            count_found=count[kind.id],
            count_in_rules=kind.count_in_rules,
            back=kind.back,
            notes=kind.notes,
        )
        for kind in config.kinds
    ]
    if count["other"]:
        summaries.append(
            KindSummary(
                id="other",
                name="Unclassified",
                fields=[],
                count_found=count["other"],
                notes="Readers could not agree on a kind.",
            )
        )
    return summaries


def extraction_notes(
    workspace: Workspace, config: ExtractionConfig, designs: dict[str, ResolvedDesign]
) -> list[str]:
    """The config's notes, then how the designs were read and what the reads cost."""
    unanimous = sum(1 for values in designs.values() if values.get("unanimous"))
    by_hand = sum(1 for values in designs.values() if values.get("overridden"))
    return config.extraction_notes + [
        f"Each of {len(designs)} unique designs (pixel-identical fronts grouped) was read by "
        "independent single-component model calls until every value had a majority; "
        f"{unanimous} designs were unanimous, {by_hand} were resolved by hand.",
        f"Model cost of all reads: ${total_cost(workspace):.4f}.",
    ]


# ---------------------------------------------------------------- the step


def assemble(workspace: Workspace, force: bool = False) -> str:
    """Writes the results. Raises `ExtractionError` while something is open, unless `force`."""
    config = workspace.load_config()
    if config.game is None:
        raise ExtractionError("`game` is not set; set it with `update_config` (title, credits)")
    workspace.results.mkdir(parents=True, exist_ok=True)

    rules_path = workspace.results / "rules.md"
    rules_path.write_text(rules_text(workspace, config, force))
    write_review(workspace, config)

    groups, designs = build_resolved(workspace, config)
    _check_designs(config, designs, force)
    items = build_items(config, require_items(workspace), groups, designs)

    record_path = workspace.work / "components.json"
    data: JsonObject = {
        "spec_version": "extraction-1.0",
        "game": config.game.model_dump(mode="json"),
        "sources": [source.model_dump(mode="json") for source in config.sources],
        "component_kinds": [kind.model_dump(mode="json") for kind in kind_summaries(config, items)],
        "items": [item.model_dump(mode="json") for item in items],
        "extraction_notes": extraction_notes(workspace, config, designs),
    }
    # Written before validation, as Luc did, so the agent can open what is wrong.
    save_json(record_path, data)
    try:
        record = ComponentRecord.model_validate(data)
    except ValidationError as error:
        written = workspace.rel(record_path)
        return f"wrote {written}: INVALID; results/components.json not written\n{error}"

    exported = export(record)
    save_json(
        workspace.results / "components.json", exported.model_dump(mode="json", exclude_none=True)
    )
    return _written(workspace, rules_path, record)


def _written(workspace: Workspace, rules_path: Path, record: ComponentRecord) -> str:
    count = Counter(item.kind for item in record.items)
    record_path = workspace.rel(workspace.work / "components.json")
    return (
        f"wrote {record_path}, {workspace.rel(rules_path)} and "
        f"{workspace.rel(workspace.results / 'components.json')}: VALID\n"
        f"review page: {workspace.rel(workspace.work / 'review.html')}\n"
        f"items per kind: {dict(count)}"
    )
