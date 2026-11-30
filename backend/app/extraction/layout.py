"""Cutting the items out of component pages, and pairing fronts with backs.

Four layout methods (see `models.Layout`): `segment` finds every separate object, `grid` cuts
along lines, `boxes` takes one box per item (all three in `detection.py`), and `files` takes one
image file per item (`layout_files.py`).
"""

import shutil
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from .detection import Box, Found, Mask, cut, detect
from .images import PREVIEW_SIDE, contact_sheet, level, rotate
from .layout_files import crop_files
from .models import Layout
from .work_types import ItemEntry
from .workspace import ExtractionError, Workspace, save_json


def item_key(stem: str, page: int, row: int, col: int) -> str:
    """The folder name of an item under work/items. B and C use this format."""
    return f"{stem}_p{page}_r{row:02d}_c{col:02d}"


# ---------------------------------------------------------------- items on a page


def back_position(
    box: Box,
    mask: Mask,
    row: int,
    col: int,
    row_lengths: Counter[int],
    rows: int,
    back_size: tuple[int, int],
    mirror: str,
) -> tuple[Box, Mask, int, int]:
    """Where the back of an item sits on the back page: (box, mask, row, col).

    Printed double-sided, the back is at the mirrored position, with a mirrored outline.
    `horizontal` flips left-right (the usual case), `vertical` flips top-bottom, `none` keeps it."""
    width, height = back_size
    if mirror == "horizontal":
        flipped = mask[:, ::-1] if mask is not None else None
        back_box = (width - box[2], box[1], width - box[0], box[3])
        return back_box, flipped, row, row_lengths[row] - 1 - col
    if mirror == "vertical":
        flipped = mask[::-1] if mask is not None else None
        back_box = (box[0], height - box[3], box[2], height - box[1])
        return back_box, flipped, rows - 1 - row, col
    return box, mask, row, col


def outline_overlay(front: Image.Image) -> tuple[Image.Image, float]:
    """A reduced copy of the page to draw outlines on, and its scale to the full page."""
    overlay = front.copy()
    overlay.thumbnail((PREVIEW_SIDE * 2, PREVIEW_SIDE * 2))
    return overlay, overlay.width / front.width


def size_outliers(found: list[Found]) -> dict[str, float]:
    """Items whose area is far from the median: signs of split or merged objects."""
    areas = {f"r{row}c{col}": (box[2] - box[0]) * (box[3] - box[1]) for box, _, row, col in found}
    median = np.median(list(areas.values())) if areas else 0
    return {
        key: round(area / median, 2)
        for key, area in areas.items()
        if area < median / 3 or area > median * 3
    }


def page_image(workspace: Workspace, stem: str, page: int) -> Image.Image:
    """The rendered page. Raises `ExtractionError` before `render_pdfs`."""
    path = workspace.page_image(stem, page)
    if not path.exists():
        raise ExtractionError(f"{workspace.rel(path)} does not exist; call `render_pdfs` first")
    return Image.open(path).convert("RGB")


@dataclass(frozen=True)
class _Pages:
    """The rendered pages of one layout."""

    front: Image.Image
    back: Image.Image | None
    row_lengths: Counter[int]
    """The number of items in each row of the front page, to find the backs on the back page."""


def crop_page(workspace: Workspace, layout: Layout) -> tuple[list[ItemEntry], list[str]]:
    """Cuts every item out of one layout's page (and its back page). Returns manifest entries and
    the lines for the tool output."""
    stem = Path(layout.file).stem
    front = page_image(workspace, stem, layout.page)
    back = page_image(workspace, stem, layout.back_page) if layout.back_page else None
    found = [item for item in detect(front, layout) if f"r{item[2]}c{item[3]}" not in layout.skip]
    pages = _Pages(front, back, Counter(row for _, _, row, _ in found))
    overlay, scale = outline_overlay(front)
    draw = ImageDraw.Draw(overlay)
    entries: list[ItemEntry] = []
    thumbs: list[tuple[str, Image.Image]] = []
    for item in found:
        cut_out = _cut_item(workspace, layout, pages, item)
        if cut_out is None:
            continue
        entry, upright = cut_out
        label = f"r{entry['row']}c{entry['col']}"
        entries.append(entry)
        thumbs.append((label, upright))
        scaled = [side * scale for side in item[0]]
        draw.rectangle(scaled, outline="red", width=2)
        draw.text((scaled[0] + 4, scaled[1] + 3), label, fill="red")
    overlay_path = workspace.work / "preview" / f"items_{stem}_p{layout.page}.png"
    overlay_path.parent.mkdir(parents=True, exist_ok=True)
    overlay.save(overlay_path)
    return entries, _page_lines(workspace, layout, thumbs, found)


def _page_lines(
    workspace: Workspace, layout: Layout, thumbs: list[tuple[str, Image.Image]], found: list[Found]
) -> list[str]:
    """Saves the contact sheet of a page and returns the lines for the tool output."""
    stem = Path(layout.file).stem
    row_lengths = Counter(row for _, _, row, _ in found)
    overlay_path = workspace.work / "preview" / f"items_{stem}_p{layout.page}.png"
    sheet = contact_sheet(thumbs, workspace.work / "contact" / f"{stem}_p{layout.page}.png")
    lines = [
        f"{stem} p{layout.page}: {len(thumbs)} items in {len(row_lengths)} rows "
        f"{dict(sorted(row_lengths.items()))}",
        f"    outlines on the page: {workspace.rel(overlay_path)}",
        f"    contact sheet: {workspace.rel(sheet)}",
    ]
    if outliers := size_outliers(found):
        lines.append(
            f"    size outliers (area / median): {outliers} - split or merged objects? "
            "Check the outlines; adjust merge/line_width or use a grid or boxes layout."
        )
    return lines


def _cut_item(
    workspace: Workspace, layout: Layout, pages: _Pages, item: Found
) -> tuple[ItemEntry, Image.Image] | None:
    """Cuts one item and its back out of the pages and saves them. Returns its manifest entry
    and its upright front, or None when the cut is empty."""
    box, mask, row, col = item
    cell = cut(pages.front, box, mask)
    if cell is None:
        return None
    rotations = layout.rotate_items
    degrees = rotations.get(f"r{row}c{col}", rotations.get(f"r{row}", layout.rotate))
    key = item_key(Path(layout.file).stem, layout.page, row, col)
    folder = workspace.item_dir(key)
    folder.mkdir(parents=True, exist_ok=True)
    upright, tilt = level(rotate(cell, degrees))
    upright.save(folder / "front.png")
    entry: ItemEntry = {
        "key": key,
        "file": layout.file,
        "page": layout.page,
        "row": row,
        "col": col,
        "rotate": degrees,
        "level": tilt,
        "box": box,
    }
    back = _cut_back(pages, layout, item, degrees)
    if back is not None:
        back_image, entry["back_page"], entry["back_row"], entry["back_col"] = back
        back_image.save(folder / "back.png")
    return entry, upright


def _cut_back(
    pages: _Pages, layout: Layout, item: Found, degrees: int
) -> tuple[Image.Image, int | None, int, int] | None:
    """The upright back of one item, with its back page, row and column. None when the layout
    has no back page or the cut is empty."""
    if pages.back is None:
        return None
    box, mask, row, col = item
    rows = max(pages.row_lengths, default=-1) + 1
    back_box, back_mask, back_row, back_col = back_position(
        box, mask, row, col, pages.row_lengths, rows, pages.back.size, layout.back_mirror
    )
    cell = cut(pages.back, back_box, back_mask)
    if cell is None:
        return None
    upright, _ = level(rotate(cell, degrees))
    return upright, layout.back_page, back_row, back_col


# ---------------------------------------------------------------- the tool


def crop_items(workspace: Workspace) -> str:
    """Finds every item on the configured pages, cuts it out and writes work/items.json."""
    config = workspace.load_config()
    items_folder = workspace.work / "items"
    if items_folder.exists():
        shutil.rmtree(items_folder)
    manifest: list[ItemEntry] = []
    lines: list[str] = []
    for number, layout in enumerate(config.layouts, 1):
        if layout.method == "files":
            entries, layout_lines = crop_files(workspace, layout, number)
        else:
            entries, layout_lines = crop_page(workspace, layout)
        manifest += entries
        lines += layout_lines
    save_json(workspace.work / "items.json", manifest)
    lines.append(f"{len(manifest)} items")
    return "\n".join(lines)
