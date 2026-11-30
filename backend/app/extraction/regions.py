"""Rules regions: where they are on a page, which text lies outside them, and a preview."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

from .images import PREVIEW_SIDE, page_background, shrunk
from .models import ExtractionConfig, RulesExcluded, RulesRegion
from .workspace import Workspace

TextBlock = tuple[list[float], int]
"""A block of print: its box as fractions of the page, and its number of letters."""

Coverage = dict[tuple[str, int], list[TextBlock]]
"""Per (file stem, page): the text blocks outside every region."""


def region_box(box: Sequence[float], size: tuple[int, int]) -> tuple[int, int, int, int]:
    """[x0, y0, x1, y1] in page-render pixels, or as fractions of the page if all are <= 1."""
    x0, y0, x1, y1 = box
    if max(box) <= 1:
        x0, x1, y0, y1 = x0 * size[0], x1 * size[0], y0 * size[1], y1 * size[1]
    return int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))


# ---------------------------------------------------------------- text outside the regions


@dataclass(frozen=True)
class _Marks:
    """The separate marks of ink on a page: their labels, and the size and centre of each."""

    labels: np.ndarray
    heights: np.ndarray
    widths: np.ndarray
    centre_y: np.ndarray
    centre_x: np.ndarray


def uncovered_text(
    image: Image.Image, boxes: Sequence[Sequence[float]], min_glyphs: int = 15
) -> list[TextBlock]:
    """Blocks of print outside every box: glyph-sized marks grouped into lines and paragraphs, on a
    plain background (texture in pictures has little of it)."""
    pixels = np.asarray(image.convert("RGB")).astype(np.int16)
    ink = np.abs(pixels - page_background(pixels)).max(-1) > 80
    height, _ = ink.shape
    labels, _ = ndimage.label(ink)
    objects = ndimage.find_objects(labels)
    if not objects:
        return []
    marks = _Marks(
        labels,
        heights=np.array([found[0].stop - found[0].start for found in objects]),
        widths=np.array([found[1].stop - found[1].start for found in objects]),
        centre_y=np.array([(found[0].start + found[0].stop) // 2 for found in objects]),
        centre_x=np.array([(found[1].start + found[1].stop) // 2 for found in objects]),
    )
    covered = np.zeros(ink.shape, bool)
    for box in boxes:
        x0, y0, x1, y1 = region_box(box, image.size)
        covered[y0:y1, x0:x1] = True
    is_glyph = (
        (marks.heights >= 0.003 * height)
        & (marks.heights <= 0.03 * height)
        & (marks.widths <= 4 * marks.heights)
        & ~covered[marks.centre_y, marks.centre_x]
    )
    if not is_glyph.any():
        return []
    return _text_blocks(ink, marks, is_glyph, min_glyphs)


def _text_blocks(
    ink: np.ndarray, marks: _Marks, is_glyph: np.ndarray, min_glyphs: int
) -> list[TextBlock]:
    """The glyphs grouped into blocks of at least `min_glyphs` letters on a plain background."""
    height, width = ink.shape
    glyphs = np.isin(marks.labels, np.flatnonzero(is_glyph) + 1)
    glyph_height = int(np.median(marks.heights[is_glyph]))
    blocks, _ = ndimage.label(ndimage.maximum_filter(glyphs, size=(glyph_height, 2 * glyph_height)))
    counts = np.bincount(
        blocks[marks.centre_y[is_glyph], marks.centre_x[is_glyph]], minlength=blocks.max() + 1
    )
    plain = ~ndimage.maximum_filter(ink, size=7)
    return [
        (
            [
                round(block[1].start / width, 3),
                round(block[0].start / height, 3),
                round(block[1].stop / width, 3),
                round(block[0].stop / height, 3),
            ],
            int(counts[i]),
        )
        for i, block in enumerate(ndimage.find_objects(blocks), 1)
        if counts[i] >= min_glyphs and plain[block].mean() >= 0.3
    ]


def rules_pages(workspace: Workspace, config: ExtractionConfig) -> list[tuple[str, int]]:
    """Every page of the files that have rules regions, except component pages."""
    stems = {Path(region.file).stem for region in config.rules_regions}
    components: set[tuple[str, int | None]] = set()
    for layout in config.layouts:
        if layout.file is not None and layout.page is not None:
            stem = Path(layout.file).stem
            components |= {(stem, layout.page), (stem, layout.back_page)}
    pages: list[tuple[str, int]] = []
    for path in workspace.work.glob("pages/*.png"):
        stem, _, number = path.stem.rpartition("_p")
        if stem in stems and number.isdigit() and (stem, int(number)) not in components:
            pages.append((stem, int(number)))
    return sorted(pages)


def _on_page(entry: RulesRegion | RulesExcluded, stem: str, page: int) -> bool:
    return Path(entry.file).stem == stem and entry.page == page


def coverage(workspace: Workspace, config: ExtractionConfig) -> Coverage:
    """Text blocks outside every rules region and every `rules_excluded` box, per page."""
    found: Coverage = {}
    for stem, page in rules_pages(workspace, config):
        excluded = [entry for entry in config.rules_excluded if _on_page(entry, stem, page)]
        boxes = [region.box for region in config.rules_regions if _on_page(region, stem, page)]
        excluded_boxes = [entry.box for entry in excluded if entry.box is not None]
        if len(excluded_boxes) < len(excluded):
            continue  # the whole page is excluded
        boxes += excluded_boxes
        blocks = uncovered_text(Image.open(workspace.page_image(stem, page)), boxes)
        if blocks:
            found[(stem, page)] = blocks
    return found


# ---------------------------------------------------------------- preview


UNCOVERED_NEXT = (
    "Cover each UNCOVERED block with a rules region, or list it in `rules_excluded` with "
    "the reason (leave out `box` to exclude a whole page, such as a cover). `assemble` "
    "refuses while any are left."
)
CHECK_MISSES = (
    "This check misses page numbers, very short lines, and light text on dark or coloured "
    "bands: check the previews for headings yourself. No line of text may be cut by a region "
    "edge."
)


@dataclass(frozen=True)
class _Preview:
    """A shrunk page to draw boxes on."""

    draw: ImageDraw.ImageDraw
    page_size: tuple[int, int]
    """The size of the full page render, which the boxes are relative to."""
    scale: float


def _draw_box(preview: _Preview, box: Sequence[float], colour: str, label: str = "") -> None:
    x0, y0, x1, y1 = (side * preview.scale for side in region_box(box, preview.page_size))
    preview.draw.rectangle([x0, y0, x1, y1], outline=colour, width=3)
    if label:
        preview.draw.text((x0 + 5, y0 + 5), label, fill=colour)


def preview_regions(workspace: Workspace) -> str:
    """Rules regions drawn on their pages, with text left outside them."""
    config = workspace.load_config()
    uncovered = coverage(workspace, config)
    lines: list[str] = []
    for stem, page in rules_pages(workspace, config):
        full = Image.open(workspace.page_image(stem, page))
        image = shrunk(full.convert("RGB"), PREVIEW_SIDE)
        scale = image.width / full.width
        preview = _Preview(ImageDraw.Draw(image), full.size, scale)
        for i, region in enumerate(config.rules_regions):
            if _on_page(region, stem, page):
                _draw_box(preview, region.box, "blue", f"#{i}")
        for excluded in config.rules_excluded:
            if _on_page(excluded, stem, page) and excluded.box is not None:
                _draw_box(preview, excluded.box, "gray")
        for number, (box, _) in enumerate(uncovered.get((stem, page), [])):
            _draw_box(preview, box, "red", f"u{number}")
        path = workspace.work / "preview" / f"regions_{stem}_p{page}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        image.save(path)
        lines.append(workspace.rel(path))
    for (stem, page), blocks in uncovered.items():
        found = "; ".join(
            f"u{number} {box} ({count} letters)" for number, (box, count) in enumerate(blocks)
        )
        lines.append(
            f"UNCOVERED {stem} page {page}: text outside every region, in red on "
            f"regions_{stem}_p{page}.png: {found}"
        )
    if uncovered:
        lines.append(UNCOVERED_NEXT)
    lines.append(CHECK_MISSES)
    return "\n".join(lines)
