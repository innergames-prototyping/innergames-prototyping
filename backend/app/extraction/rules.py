"""Reading the rulebook: every region is transcribed by several readers until their words agree,
then proofread in enlarged halves. Tesseract is a free second opinion where it is installed."""

import asyncio
import html
import io
import logging
import os
import shutil
import subprocess

import pypdfium2 as pdfium
from PIL import Image

from . import regions
from .check_help import HELP
from .cost import total_cost
from .images import enlarged, halves, rotate
from .models import ExtractionConfig, RulesRegion
from .queue import Read, ReadLimits, ReadTarget, run_reads
from .read_setup import ReadSetup
from .reader import Reader, object_output, text_output
from .render import render_page
from .rules_files import region_key, region_keys, region_reads, rules_setup
from .rules_prompts import PROOF_PROMPT, PROOF_SCHEMA, RULES_PROMPT
from .rules_report import conflict_lines, region_conflicts
from .voting import merge_reads, ocr_confirms, space_dots, tokens
from .workspace import ExtractionError, Workspace, save_json

log = logging.getLogger(__name__)

NO_TESSERACT = "Tesseract is not installed, so no region is confirmed after one read."
OCR_ERRORS = (
    OSError,
    ValueError,
    subprocess.SubprocessError,
    pdfium.PdfiumError,
    ExtractionError,
)
"""What rendering a page, cutting the region out of it and running Tesseract can raise."""


# ---------------------------------------------------------------- Tesseract


def tesseract_installed() -> bool:
    return shutil.which("tesseract") is not None


def ocr_region(workspace: Workspace, region: RulesRegion) -> str:
    """Tesseract's transcription of a rules region, from the page rendered at 400 dpi and
    thresholded (its best setting in tests). Free, and wrong in different places than the model
    readers: it keeps typos but garbles pictured forms and text between pictures.

    Returns "" when Tesseract is not installed."""
    tesseract = shutil.which("tesseract")
    if tesseract is None:
        return ""
    page = render_page(workspace.input_file(region.file), region.page, 400).convert("L")
    crop = rotate(page.crop(regions.region_box(region.box, page.size)), region.rotate)
    crop = crop.point(lambda value: 255 if value > 160 else 0)
    png = io.BytesIO()
    crop.save(png, "PNG")
    done = subprocess.run(
        [tesseract, "-", "-", "-l", "eng", "--psm", "3"],
        input=png.getvalue(),
        capture_output=True,
        env=os.environ | {"OMP_THREAD_LIMIT": "1"},
        check=True,
    )
    return done.stdout.decode()


# ---------------------------------------------------------------- reading a region


class RegionTarget(ReadTarget):
    """Transcribes one region until every word has a majority, then proofreads it in enlarged
    halves. A region whose first read has exactly Tesseract's words is done after that read: two
    independent methods agree."""

    def __init__(
        self, setup: ReadSetup, index: int, region: RulesRegion, crop: Image.Image
    ) -> None:
        super().__init__()
        self.workspace, self.reader, self.limits = setup.workspace, setup.reader, setup.limits
        self.index, self.region, self.crop = index, region, crop
        self.key = key = region_key(region)
        self.cost_usd = 0.0
        self._folder = setup.workspace.work / "rules" / "reads"
        self.reads = region_reads(setup.workspace.work / "rules", key)
        self._next_index = len(list(self._folder.glob(f"{key}.read*.json")))
        self._ocr_path = self._folder / f"{key}.ocr.txt"
        self.ocr: str | None = self._first_ocr()
        self._proofed = False

    def _first_ocr(self) -> str | None:
        """Tesseract's text if we have it; "" when it is not installed; None when still to do."""
        if self._ocr_path.exists():
            return self._ocr_path.read_text()
        return None if tesseract_installed() else ""

    def next_reads(self) -> list[Read]:
        first: list[Read] = []
        if self.ocr is None:
            first.append(self._ocr)
        if not self.reads:
            first.append(self._read_task())
        if first or self.ocr is None:
            return first
        return self._reads_after_the_first()

    def _reads_after_the_first(self) -> list[Read]:
        reads = self.reads
        if len(reads) == 1 and ocr_confirms(reads[0], self.ocr):
            return []
        if len(reads) < self.limits.min_reads:
            return [self._read_task() for _ in range(self.limits.min_reads - len(reads))]
        if len(reads) < self.limits.max_reads and self._reads_disagree():
            return [self._read_task()]
        return self._proofreading()

    def _reads_disagree(self) -> bool:
        """The reads differ in words and, from the third read on, the merge has no clear winner."""
        reads = self.reads
        if len({tuple(tokens(text)) for text in reads}) == 1:
            return False
        return len(reads) < 3 or bool(merge_reads(reads)[1])

    def _proofreading(self) -> list[Read]:
        if self._proofed:
            return []
        self._proofed = True
        return [
            self._proof_task(half, number)
            for half in range(2)
            for number in range(self.limits.min_reads)
            if not (self._folder / f"{self.key}.proof{half}_{number}.json").exists()
        ]

    # -- the calls

    def _read_task(self) -> Read:
        number = self._next_index
        self._next_index += 1
        return lambda: self._read(number)

    def _proof_task(self, half: int, number: int) -> Read:
        return lambda: self._proof(half, number)

    async def _ocr(self) -> None:
        try:
            text = await asyncio.to_thread(ocr_region, self.workspace, self.region)
        except OCR_ERRORS:
            # OCR only saves reads; without it the region is read until the readers agree.
            log.exception("OCR of region %d failed", self.index)
            text = ""
        self._ocr_path.write_text(text)
        self.ocr = text

    async def _read(self, number: int) -> None:
        prompt = RULES_PROMPT
        if self.region.note:
            prompt += f"\n\nNote for this region: {self.region.note}"
        answer = await self.reader.ask([enlarged(self.crop)], prompt, None)
        text = space_dots(html.unescape(text_output(answer)))
        record = {"text": text, "cost_usd": answer.cost_usd, "model": self.reader.model}
        save_json(self._folder / f"{self.key}.read{number}.json", record)
        self.reads.append(text)
        self.cost_usd += answer.cost_usd

    async def _proof(self, half: int, number: int) -> None:
        image = enlarged(halves(self.crop)[half])
        answer = await self.reader.ask([image], PROOF_PROMPT, PROOF_SCHEMA)
        record = {**object_output(answer), "cost_usd": answer.cost_usd, "model": self.reader.model}
        save_json(self._folder / f"{self.key}.proof{half}_{number}.json", record)
        self.cost_usd += answer.cost_usd


def region_targets(
    workspace: Workspace, config: ExtractionConfig, reader: Reader, limits: ReadLimits
) -> list[RegionTarget]:
    """One target per rules region. Saves the crop of each region first."""
    crops = rules_setup(workspace, config)
    setup = ReadSetup(workspace, config, reader, limits)
    return [RegionTarget(setup, i, config.rules_regions[i], crop) for i, crop in crops.items()]


# ---------------------------------------------------------------- the report


def rules_report(workspace: Workspace, config: ExtractionConfig) -> str:
    conflicts, confirmed, identical = region_conflicts(workspace, config)
    keys = region_keys(config)
    save_json(workspace.work / "rules_conflicts.json", conflicts)
    save_json(workspace.work / "rules" / "regions.json", keys)

    lines = [
        f"{len(keys)} regions transcribed; {confirmed} confirmed by Tesseract after one read, "
        f"{identical} with all reads identical"
    ]
    if not tesseract_installed():
        lines.append(NO_TESSERACT)
    lines += conflict_lines(conflicts)
    if any(conflict["unresolved"] for conflict in conflicts):
        lines.append(HELP["no_majority"])
    if any(conflict["spelling"] for conflict in conflicts):
        lines.append(HELP["rules_spelling"])
    lines.append(
        f"details in {workspace.rel(workspace.work / 'rules_conflicts.json')}; "
        f"total cost so far: ${total_cost(workspace):.4f}"
    )
    lines.append(regions.preview_regions(workspace))
    return "\n".join(lines)


async def read_rules(workspace: Workspace, reader: Reader, limits: ReadLimits) -> str:
    config = workspace.load_config()
    targets = region_targets(workspace, config, reader, limits)
    await run_reads(list(targets), limits.parallel)
    spent = sum(target.cost_usd for target in targets)
    return f"spent ${spent:.4f} on rules reads this run\n" + rules_report(workspace, config)
