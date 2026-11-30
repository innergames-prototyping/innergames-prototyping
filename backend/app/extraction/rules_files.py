"""The rules regions and their files: the key of each region, its crop and its stored reads."""

import hashlib
import json
import logging
from pathlib import Path

from PIL import Image

from . import regions
from .images import MAX_SIDE, rotate
from .models import ExtractionConfig
from .workspace import Workspace, load_json

log = logging.getLogger(__name__)


def region_keys(cfg: ExtractionConfig) -> dict[int, str]:
    """A hash of each region's definition. Reads are stored under it, so editing or reordering
    regions never reuses a read of a different crop."""
    return {
        i: hashlib.sha1(json.dumps(r.model_dump(mode="json"), sort_keys=True).encode()).hexdigest()[
            :12
        ]
        for i, r in enumerate(cfg.rules_regions)
    }


def rules_setup(ws: Workspace, cfg: ExtractionConfig) -> dict[int, Image.Image]:
    """Cuts every region out of its page render and saves it as work/rules/region_NN.png."""
    folder = ws.work / "rules"
    (folder / "reads").mkdir(parents=True, exist_ok=True)
    crops = {}
    for i, region in enumerate(cfg.rules_regions):
        page = Image.open(ws.page_image(Path(region.file).stem, region.page))
        crop = rotate(page.crop(regions.region_box(region.box, page.size)), region.rotate)
        crop.save(folder / f"region_{i:02d}.png")
        crops[i] = crop
        if max(crop.size) > MAX_SIDE * 1.5:
            log.warning(
                "region %d is %dx%d px and will be shrunk to %d px; split it if text gets small",
                i,
                *crop.size,
                MAX_SIDE,
            )
    return crops


def region_reads(folder: Path, key: str) -> list[str]:
    """The transcriptions of one region, in order. `folder` is work/rules."""
    return [load_json(p)["text"] for p in sorted((folder / "reads").glob(f"{key}.read*.json"))]
