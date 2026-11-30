"""The rules regions and their files: the key of each region, its crop and its stored reads."""

import hashlib
import json
import logging
from pathlib import Path

from PIL import Image

from . import regions
from .images import MAX_SIDE, rotate
from .models import ExtractionConfig, RulesRegion
from .work_files import load_region_read
from .workspace import Workspace

log = logging.getLogger(__name__)


def region_keys(config: ExtractionConfig) -> dict[int, str]:
    """A hash of each region's definition. Reads are stored under it, so editing or reordering
    regions never reuses a read of a different crop."""
    return {i: region_key(region) for i, region in enumerate(config.rules_regions)}


def region_key(region: RulesRegion) -> str:
    """The key of one region: a hash of its definition."""
    definition = json.dumps(region.model_dump(mode="json"), sort_keys=True)
    return hashlib.sha1(definition.encode()).hexdigest()[:12]


def rules_setup(workspace: Workspace, config: ExtractionConfig) -> dict[int, Image.Image]:
    """Cuts every region out of its page render and saves it as work/rules/region_NN.png."""
    folder = workspace.work / "rules"
    (folder / "reads").mkdir(parents=True, exist_ok=True)
    crops: dict[int, Image.Image] = {}
    for i, region in enumerate(config.rules_regions):
        page = Image.open(workspace.page_image(Path(region.file).stem, region.page))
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
    paths = sorted((folder / "reads").glob(f"{key}.read*.json"))
    return [load_region_read(path)["text"] for path in paths]
