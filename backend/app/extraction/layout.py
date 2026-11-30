"""Cutting the items out of component pages, and pairing fronts with backs.

Four layout methods (see `models.Layout`): `segment` finds every separate object, `grid` cuts
along lines, `boxes` takes one box per item (all three in `detection.py`), and `files` takes one
image file per item (`layout_files.py`).
"""

import shutil
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from .detection import Box, Found, Mask, cut, detect
from .images import PREVIEW_SIDE, contact_sheet, level, rotate
from .layout_files import crop_files
from .models import Layout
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
    row_len: Counter,
    n_rows: int,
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
        return back_box, flipped, row, row_len[row] - 1 - col
    if mirror == "vertical":
        flipped = mask[::-1] if mask is not None else None
        back_box = (box[0], height - box[3], box[2], height - box[1])
        return back_box, flipped, n_rows - 1 - row, col
    return box, mask, row, col


def outline_overlay(front: Image.Image) -> tuple[Image.Image, float]:
    """A reduced copy of the page to draw outlines on, and its scale to the full page."""
    overlay = front.copy()
    overlay.thumbnail((PREVIEW_SIDE * 2, PREVIEW_SIDE * 2))
    return overlay, overlay.width / front.width


def size_outliers(found: list[Found]) -> dict[str, float]:
    """Items whose area is far from the median: signs of split or merged objects."""
    areas = {f"r{r}c{c}": (b[2] - b[0]) * (b[3] - b[1]) for b, _, r, c in found}
    median = np.median(list(areas.values())) if areas else 0
    return {
        key: round(area / median, 2)
        for key, area in areas.items()
        if area < median / 3 or area > median * 3
    }


def page_image(ws: Workspace, stem: str, page: int) -> Image.Image:
    path = ws.page_image(stem, page)
    if not path.exists():
        raise ExtractionError(f"{ws.rel(path)} does not exist; call `render_pdfs` first")
    return Image.open(path).convert("RGB")


def crop_page(ws: Workspace, layout: Layout) -> tuple[list[dict], list[str]]:
    """Cuts every item out of one layout's page (and its back page). Returns manifest entries and
    the lines for the tool output."""
    stem = Path(layout.file).stem
    front = page_image(ws, stem, layout.page)
    back = page_image(ws, stem, layout.back_page) if layout.back_page else None
    found = [item for item in detect(front, layout) if f"r{item[2]}c{item[3]}" not in layout.skip]
    row_len = Counter(row for _, _, row, _ in found)
    n_rows = max(row_len, default=-1) + 1
    overlay, scale = outline_overlay(front)
    draw = ImageDraw.Draw(overlay)
    entries, thumbs = [], []
    for box, mask, r, c in found:
        cell = cut(front, box, mask)
        if cell is None:
            continue
        rot = layout.rotate_items
        degrees = rot.get(f"r{r}c{c}", rot.get(f"r{r}", layout.rotate))
        key = item_key(stem, layout.page, r, c)
        folder = ws.item_dir(key)
        folder.mkdir(parents=True, exist_ok=True)
        upright, tilt = level(rotate(cell, degrees))
        upright.save(folder / "front.png")
        entry: dict[str, Any] = {
            "key": key,
            "file": layout.file,
            "page": layout.page,
            "row": r,
            "col": c,
            "rotate": degrees,
            "level": tilt,
            "box": box,
        }
        if back is not None:
            entry |= _save_back(back, layout, folder, (box, mask, r, c), degrees, row_len, n_rows)
        entries.append(entry)
        thumbs.append((f"r{r}c{c}", upright))
        scaled = [v * scale for v in box]
        draw.rectangle(scaled, outline="red", width=2)
        draw.text((scaled[0] + 4, scaled[1] + 3), f"r{r}c{c}", fill="red")

    overlay_path = ws.work / "preview" / f"items_{stem}_p{layout.page}.png"
    overlay_path.parent.mkdir(parents=True, exist_ok=True)
    overlay.save(overlay_path)
    sheet = contact_sheet(thumbs, ws.work / "contact" / f"{stem}_p{layout.page}.png")
    lines = [
        f"{stem} p{layout.page}: {len(thumbs)} items in {len(row_len)} rows "
        f"{dict(sorted(row_len.items()))}",
        f"    outlines on the page: {ws.rel(overlay_path)}",
        f"    contact sheet: {ws.rel(sheet)}",
    ]
    if odd := size_outliers(found):
        lines.append(
            f"    size outliers (area / median): {odd} - split or merged objects? "
            "Check the outlines; adjust merge/line_width or use a grid or boxes layout."
        )
    return entries, lines


def _save_back(
    back: Image.Image,
    layout: Layout,
    folder: Path,
    item: tuple[Box, Mask, int, int],
    degrees: int,
    row_len: Counter,
    n_rows: int,
) -> dict[str, Any]:
    """Cuts and saves the back of one item. Returns the manifest keys for it (empty if no back)."""
    box, mask, r, c = item
    back_box, back_mask, back_row, back_col = back_position(
        box, mask, r, c, row_len, n_rows, back.size, layout.back_mirror
    )
    cell = cut(back, back_box, back_mask)
    if cell is None:
        return {}
    upright, _ = level(rotate(cell, degrees))
    upright.save(folder / "back.png")
    return {"back_page": layout.back_page, "back_row": back_row, "back_col": back_col}


# ---------------------------------------------------------------- the tool


def crop_items(ws: Workspace) -> str:
    """Finds every item on the configured pages, cuts it out and writes work/items.json."""
    config = ws.load_config()
    items_folder = ws.work / "items"
    if items_folder.exists():
        shutil.rmtree(items_folder)
    manifest: list[dict] = []
    lines: list[str] = []
    for number, layout in enumerate(config.layouts, 1):
        if layout.method == "files":
            entries, layout_lines = crop_files(ws, layout, number)
        else:
            entries, layout_lines = crop_page(ws, layout)
        manifest += entries
        lines += layout_lines
    save_json(ws.work / "items.json", manifest)
    lines.append(f"{len(manifest)} items")
    return "\n".join(lines)
