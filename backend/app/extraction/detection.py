"""Finding the items on a component page: every separate object, a grid of cells, or given boxes,
numbered by row and column."""

import numpy as np
from PIL import Image
from scipy import ndimage

from .images import ink_mask, page_background, trim
from .models import Layout
from .regions import region_box

Box = tuple[int, int, int, int]
Mask = np.ndarray | None
Found = tuple[Box, Mask, int, int]
"""One item on a page: (box, mask, row, col). The mask is None when the box is the item."""


def detect_segment(page: Image.Image, layout: Layout) -> list[tuple[Box, np.ndarray]]:
    """Every separate object on the page, whatever its shape. Works on a reduced copy. Thin lines
    (cut lines, crop marks, dashes) are dropped: an opening finds the solid cores, and only ink
    close to a core is kept, so an object keeps its own thin outlines. Nearby parts of one object
    are joined by a closing and holes are filled. Returns [(bbox, mask)] at full resolution."""
    f = layout.scale
    small = np.asarray(page.reduce(f))
    ink = ink_mask(small, page_background(small))
    k = max(1, round(layout.line_width / f))
    cores = ndimage.binary_opening(ink, structure=np.ones((k + 1, k + 1)))
    ink &= ndimage.binary_dilation(cores, iterations=k + 1)
    m = max(1, round(layout.merge / f))
    ink = ndimage.binary_closing(ink, structure=np.ones((m, m)), iterations=1)
    ink = ndimage.binary_fill_holes(ink)
    labels, _ = ndimage.label(ink)
    sizes = np.bincount(labels.ravel())
    found = []
    pad = k + 2
    for n, (ys, xs) in enumerate(ndimage.find_objects(labels), 1):
        if sizes[n] < layout.min_area * ink.size:
            continue
        y0, x0 = max(0, ys.start - pad), max(0, xs.start - pad)
        y1, x1 = min(ink.shape[0], ys.stop + pad), min(ink.shape[1], xs.stop + pad)
        # Grown by more than the opening removed, so thin outer outlines are not clipped.
        mask = ndimage.binary_dilation(labels[y0:y1, x0:x1] == n, iterations=pad)
        mask = np.kron(mask, np.ones((f, f), bool))
        found.append(((x0 * f, y0 * f, x1 * f, y1 * f), mask))
    return found


def detect_grid(page: Image.Image, layout: Layout) -> list[Found]:
    """Cells between the lines `xs` / `ys`, or an equal grid of `rows` x `cols` inside `box`."""
    if layout.xs is not None and layout.ys is not None:
        xs, ys = layout.xs, layout.ys
    else:
        x0, y0, x1, y1 = region_box(layout.box, page.size)
        xs = [x0 + (x1 - x0) * c / layout.cols for c in range(layout.cols + 1)]
        ys = [y0 + (y1 - y0) * r / layout.rows for r in range(layout.rows + 1)]
    inset = layout.inset
    return [
        (
            (
                round(xs[c]) + inset,
                round(ys[r]) + inset,
                round(xs[c + 1]) - inset,
                round(ys[r + 1]) - inset,
            ),
            None,
            r,
            c,
        )
        for r in range(len(ys) - 1)
        for c in range(len(xs) - 1)
    ]


def assign_rows(found: list[tuple[Box, Mask]]) -> list[Found]:
    """Row = band of similar centre height (offset hex rows included), col = order in the row."""
    if not found:
        return []

    def centre(item: tuple[Box, Mask]) -> float:
        return (item[0][1] + item[0][3]) / 2

    found = sorted(found, key=centre)
    height = np.median([box[3] - box[1] for box, _ in found])
    rows, current = [], [found[0]]
    for item in found[1:]:
        if centre(item) - np.mean([centre(i) for i in current]) > height / 2:
            rows.append(current)
            current = []
        current.append(item)
    rows.append(current)
    return [
        (box, mask, r, c)
        for r, row in enumerate(rows)
        for c, (box, mask) in enumerate(sorted(row, key=lambda item: item[0][0]))
    ]


def detect(page: Image.Image, layout: Layout) -> list[Found]:
    if layout.method == "grid":
        return detect_grid(page, layout)
    if layout.method == "boxes":
        return assign_rows([(region_box(b, page.size), None) for b in layout.boxes])
    return assign_rows(detect_segment(page, layout))


def cut(page: Image.Image, box: Box, mask: Mask) -> Image.Image | None:
    """The item inside `box`, with everything outside its outline made white. None if empty."""
    img = page.crop(box)
    if mask is None:
        return trim(img)
    arr = np.asarray(img).copy()
    arr[~mask[: arr.shape[0], : arr.shape[1]]] = 255
    return trim(Image.fromarray(arr))
