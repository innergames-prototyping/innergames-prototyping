"""`results/components.json`: the extraction for the steps after it."""

import json
from typing import Any

from .result_models import Component, ComponentRecord, ComponentsFile, ExportedKind, Item


def export(record: ComponentRecord) -> ComponentsFile:
    """The extraction for the steps after it: no sources, ids, notes or confidence, and items
    that are identical without them merged into one entry with a count. An item counted from the
    rules joins the one variant shown in the files whose kind and fields it matches; the rules'
    name for it doesn't keep it apart."""
    merged: dict[str, dict[str, Any]] = {}

    def add(item: Item, key: str | None = None) -> None:
        piece = {
            name: value
            for name in ("title", "fields", "text", "back")
            if (value := getattr(item, name)) not in (None, {})
        }
        key = key or json.dumps([item.kind, piece], sort_keys=True)
        entry = merged.setdefault(key, {"kind": item.kind, "count": 0} | piece)
        entry["count"] += 1
        for name in ("title", "text"):
            if getattr(item, name) and name not in entry:
                entry[name] = getattr(item, name)

    for item in record.items:
        if not item.from_rules:
            add(item)
    shown = dict(merged)
    for item in record.items:
        if item.from_rules:
            same = [
                key
                for key, entry in shown.items()
                if entry["kind"] == item.kind and entry.get("fields", {}) == (item.fields or {})
            ]
            add(item, same[0] if len(same) == 1 else None)

    kinds = [
        ExportedKind(id=k.id, name=k.name, fields=k.fields or None, back=k.back)
        for k in record.component_kinds
    ]
    return ComponentsFile(
        game=record.game,
        component_kinds=kinds,
        components=[Component(**entry) for entry in merged.values()],
    )
