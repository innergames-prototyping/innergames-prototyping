"""Grouping of identical items into designs, and of near-identical backs."""

import os
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from .images import contact_sheet
from .work_files import load_items
from .workspace import Workspace, save_json

SHIFT_POOL = ThreadPoolExecutor(os.cpu_count())
"""Shared by `similar`, which compares the shifted copies of two items at the same time."""

DESIGN_SHEET_ITEMS = 60
COLOUR_DIFFERENCE = 80
"""A pixel counts as different when one colour channel differs by more than this."""

Pixels = np.ndarray


def _overlap(first: Pixels, second: Pixels, shift: int) -> tuple[int, int]:
    """The height and width the two images share, less `shift` on each side."""
    height = min(first.shape[0], second.shape[0]) - 2 * shift
    width = min(first.shape[1], second.shape[1]) - 2 * shift
    return height, width


def _different_pixels(first: Pixels, second: Pixels, offset: tuple[int, int], shift: int) -> Pixels:
    """Where the images differ when `second` is moved by `offset` (dy, dx); `first` is cut by
    `shift` per side."""
    height, width = _overlap(first, second, shift)
    dy, dx = offset
    reference = first[shift : shift + height, shift : shift + width]
    return np.abs(reference - second[dy : dy + height, dx : dx + width]).max(-1) > COLOUR_DIFFERENCE


def similar(
    first: Pixels,
    second: Pixels,
    shift: int = 3,
    tolerance: float = 0.001,
    block: int = 12,
    block_tolerance: float = 0.05,
) -> tuple[bool, float]:
    """Pixel comparison of two RGB arrays, allowing a small misalignment. Identical only if few
    pixels differ overall AND no small block differs much: a single changed symbol (a pip, a
    sign) is a tiny fraction of the whole item but fills a block.
    Colour, not grey: printed reds and greens can have the same brightness."""
    if _sizes_differ(first, second, shift):
        return False, 1.0
    height, width = _overlap(first, second, shift)
    offsets = [(dy, dx) for dy in range(2 * shift + 1) for dx in range(2 * shift + 1)]
    differences = SHIFT_POOL.map(
        lambda offset: _different_pixels(first, second, offset, shift), offsets
    )
    best = min(differences, key=lambda difference: difference.mean())
    block_height, block_width = height // block * block, width // block * block
    worst_block = (
        best[:block_height, :block_width]
        .reshape(block_height // block, block, block_width // block, block)
        .mean((1, 3))
        .max()
    )
    same = best.mean() <= tolerance and worst_block <= block_tolerance
    return bool(same), float(best.mean())


def _sizes_differ(first: Pixels, second: Pixels, shift: int) -> bool:
    return (
        abs(first.shape[0] - second.shape[0]) > 2 * shift
        or abs(first.shape[1] - second.shape[1]) > 2 * shift
    )


def differs_small(first: Pixels, second: Pixels, shift: int = 1, fraction: float = 0.01) -> bool:
    """Cheap first test on 1/8-size images: True only when the items clearly differ. Identical
    prints differ in no pixel at this size; items that differ only in a small symbol look
    identical here and are left to `similar`."""
    if _sizes_differ(first, second, shift):
        return True
    height, width = _overlap(first, second, shift)
    if height < 1 or width < 1:
        return False
    smallest = min(
        _different_pixels(first, second, (dy, dx), shift).mean()
        for dy in range(2 * shift + 1)
        for dx in range(2 * shift + 1)
    )
    return smallest > fraction


def _versions(path: Path) -> tuple[Pixels, Pixels, Pixels]:
    """An image at half size (for `similar`), 16x16 (a colour signature) and 1/8 size."""
    image = Image.open(path).convert("RGB")

    def at(size: tuple[int, int]) -> Pixels:
        return np.asarray(image.resize(size)).astype(np.int16)

    return (
        at((image.width // 2, image.height // 2)),
        at((16, 16)),
        at((max(1, image.width // 8), max(1, image.height // 8))),
    )


def cluster(
    paths: dict[str, Path], tolerance: float = 0.001, block_tolerance: float = 0.05
) -> list[list[str]]:
    """Groups of keys whose images are the same. The first group that matches wins."""
    versions = {key: _versions(path) for key, path in paths.items()}
    groups: list[list[str]] = []
    # numpy releases the GIL, so threads compare against several groups at once; the first matching
    # group in order still wins, as in a sequential search.
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        for key, (half, signature, small) in versions.items():
            candidates = [
                group
                for group in groups
                if np.abs(signature - versions[group[0]][1]).mean() < 25
                and not differs_small(versions[group[0]][2], small)
            ]

            def is_same(group: list[str], half: Pixels = half) -> bool:
                first = versions[group[0]][0]
                return similar(first, half, tolerance=tolerance, block_tolerance=block_tolerance)[0]

            hits = pool.map(is_same, candidates)
            match = next((group for group, hit in zip(candidates, hits, strict=True) if hit), None)
            if match:
                match.append(key)
            else:
                groups.append([key])
    return groups


def group_designs(workspace: Workspace) -> str:
    """Groups pixel-identical fronts (designs) and near-identical backs; writes work/groups.json."""
    config = workspace.load_config()
    items = load_items(workspace) or []
    separate = set(config.separate)
    fronts = {
        i["key"]: workspace.item_dir(i["key"]) / "front.png"
        for i in items
        if i["key"] not in separate
    }
    designs = cluster(fronts) + [[key] for key in sorted(separate)]
    # Backs only drive a consistency check, so near-identical is close enough.
    back_paths = {
        i["key"]: workspace.item_dir(i["key"]) / "back.png"
        for i in items
        if (workspace.item_dir(i["key"]) / "back.png").exists()
    }
    backs = cluster(back_paths, tolerance=0.02, block_tolerance=0.4)
    groups = {
        "designs": {f"d{number:03d}": group for number, group in enumerate(designs, 1)},
        "backs": {f"b{number:02d}": group for number, group in enumerate(backs, 1)},
    }
    save_json(workspace.work / "groups.json", groups)

    design_sheets = _design_sheets(workspace, groups["designs"])
    back_sheet = _back_sheet(workspace, groups["backs"])
    lines = [f"{len(items)} items -> {len(designs)} designs, {len(backs)} back groups"]
    if any(re.fullmatch(r"d\d{3}", key) for key in config.overrides):
        lines.append(
            "Designs are numbered afresh on every `group`: check that each override keyed by a "
            "design id (dNNN) still points at the design it was written for."
        )
    lines.append(
        "design contact sheets: " + " ".join(workspace.rel(sheet) for sheet in design_sheets)
    )
    lines.append("back contact sheet: " + (workspace.rel(back_sheet) if back_sheet else "None"))
    return "\n".join(lines)


def _design_sheets(workspace: Workspace, designs: dict[str, list[str]]) -> list[Path]:
    entries = [
        (f"{design} x{len(members)}", Image.open(workspace.item_dir(members[0]) / "front.png"))
        for design, members in designs.items()
    ]
    return [
        contact_sheet(
            entries[i : i + DESIGN_SHEET_ITEMS],
            workspace.work / "contact" / f"designs_{i // DESIGN_SHEET_ITEMS + 1}.png",
        )
        for i in range(0, len(entries), DESIGN_SHEET_ITEMS)
    ]


def _back_sheet(workspace: Workspace, backs: dict[str, list[str]]) -> Path | None:
    if not backs:
        return None
    entries = [
        (f"{back} x{len(members)}", Image.open(workspace.item_dir(members[0]) / "back.png"))
        for back, members in backs.items()
    ]
    return contact_sheet(entries, workspace.work / "contact" / "backs.png")
