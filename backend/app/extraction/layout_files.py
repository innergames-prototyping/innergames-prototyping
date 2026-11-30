"""Items that come as one image file each: the `files` layout method."""

import re

from PIL import Image

from .images import contact_sheet, level, rotate
from .models import Layout
from .work_types import ItemEntry
from .workspace import ExtractionError, Workspace

CONTACT_SHEET_ITEMS = 100


def crop_files(
    workspace: Workspace, layout: Layout, number: int
) -> tuple[list[ItemEntry], list[str]]:
    """Items that come as one image file each. The part of the file name matched by the `*` in
    `fronts` names the item, and finds its back through the `*` in `backs`. Patterns are relative
    to the input folder."""
    prefix, _, suffix = layout.fronts.partition("*")
    entries: list[ItemEntry] = []
    thumbs: list[tuple[str, Image.Image]] = []
    no_back: list[str] = []
    for path in sorted(workspace.input.glob(layout.fronts)):
        relative = path.relative_to(workspace.input).as_posix()
        name = relative[len(prefix) : len(relative) - len(suffix)]
        if name in layout.skip:
            continue
        entry, front, back_missing = _file_item(workspace, layout, relative, name)
        if back_missing:
            no_back.append(name)
        entries.append(entry)
        thumbs.append((name, front))
    sheets = [
        contact_sheet(
            thumbs[i : i + CONTACT_SHEET_ITEMS],
            workspace.work / "contact" / f"files{number}_{i // CONTACT_SHEET_ITEMS + 1}.png",
        )
        for i in range(0, len(thumbs), CONTACT_SHEET_ITEMS)
    ]
    lines = [
        f"{layout.fronts}: {len(entries)} items",
        f"    contact sheets: {' '.join(workspace.rel(sheet) for sheet in sheets)}",
    ]
    if no_back:
        lines.append(f"    no back found for: {' '.join(no_back)}")
    return entries, lines


def _file_item(
    workspace: Workspace, layout: Layout, relative: str, name: str
) -> tuple[ItemEntry, Image.Image, bool]:
    """Saves the upright front of the item `name` from the file `relative`, and its back when the
    layout has backs. Returns its manifest entry, its front, and whether its back is missing."""
    degrees = layout.rotate_items.get(name, layout.rotate)
    key = re.sub(r"[^\w.-]", "_", name)
    folder = workspace.item_dir(key)
    if folder.exists():
        raise ExtractionError(
            f"two items get the key {key!r}; rename the files or use another `fronts` pattern"
        )
    folder.mkdir(parents=True)
    front, tilt = level(rotate(Image.open(workspace.input / relative).convert("RGB"), degrees))
    front.save(folder / "front.png")
    back_missing = False
    if layout.backs:
        back_prefix, _, back_suffix = layout.backs.partition("*")
        back_path = workspace.input / (back_prefix + name + back_suffix)
        if back_path.exists():
            back, _ = level(rotate(Image.open(back_path).convert("RGB"), degrees))
            back.save(folder / "back.png")
        else:
            back_missing = True
    entry: ItemEntry = {
        "key": key,
        "label": name,
        "file": relative,
        "page": 1,
        "rotate": degrees,
        "level": tilt,
    }
    return entry, front, back_missing
