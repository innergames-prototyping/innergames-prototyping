"""`results/components.json`: the extraction for the steps after it."""

import json
from typing import TypedDict

from .result_models import Component, ComponentRecord, ComponentsFile, ExportedKind, Item


class _Entry(TypedDict, total=False):
    """One merged entry, as `Component` takes it."""

    kind: str
    count: int
    title: str
    fields: dict[str, object]
    text: str
    back: str


def _piece(item: Item) -> _Entry:
    """What makes an item different from others of its kind: its title, fields, text and back."""
    piece = _Entry()
    if item.title is not None:
        piece["title"] = item.title
    if item.fields:
        piece["fields"] = item.fields
    if item.text is not None:
        piece["text"] = item.text
    if item.back is not None:
        piece["back"] = item.back
    return piece


def _add(merged: dict[str, _Entry], item: Item, key: str | None = None) -> None:
    """Counts `item` in the entry under `key`, or in the entry of items identical to it."""
    piece = _piece(item)
    key = key or json.dumps([item.kind, piece], sort_keys=True)
    entry = merged.setdefault(key, {"kind": item.kind, "count": 0, **piece})
    entry["count"] += 1
    if item.title and "title" not in entry:
        entry["title"] = item.title
    if item.text and "text" not in entry:
        entry["text"] = item.text


def export(record: ComponentRecord) -> ComponentsFile:
    """The extraction for the steps after it: no sources, ids, notes or confidence, and items
    that are identical without them merged into one entry with a count. An item counted from the
    rules joins the one variant shown in the files whose kind and fields it matches; the rules'
    name for it doesn't keep it apart."""
    merged: dict[str, _Entry] = {}
    for item in record.items:
        if not item.from_rules:
            _add(merged, item)
    shown = dict(merged)
    for item in record.items:
        if item.from_rules:
            same = [
                key
                for key, entry in shown.items()
                if entry["kind"] == item.kind and entry.get("fields", {}) == (item.fields or {})
            ]
            _add(merged, item, same[0] if len(same) == 1 else None)

    kinds = [
        ExportedKind(id=kind.id, name=kind.name, fields=kind.fields or None, back=kind.back)
        for kind in record.component_kinds
    ]
    return ComponentsFile(
        game=record.game,
        component_kinds=kinds,
        components=[Component(**entry) for entry in merged.values()],
    )
