"""The report of the rules reads: the merged text of each region and what still needs a look."""

from pathlib import Path

from .models import ExtractionConfig
from .rules_files import region_keys, region_reads
from .voting import bare, merge_reads, ocr_confirms, ocr_words, spelling_flags, tokens
from .work_files import load_region_proof
from .work_types import RegionConflict, SpellingFlag, UnresolvedSpan
from .workspace import Workspace


def region_conflicts(
    workspace: Workspace, config: ExtractionConfig
) -> tuple[list[RegionConflict], int, int]:
    """Writes work/rules/region_NN.txt, the merged text of each region. Returns the regions that
    need a look, how many were confirmed by Tesseract after one read, and how many were not but
    had identical reads."""
    folder = workspace.work / "rules"
    keys = region_keys(config)
    conflicts: list[RegionConflict] = []
    confirmed, identical = 0, 0
    for i, key in keys.items():
        reads = region_reads(folder, key)
        ocr_file = folder / "reads" / f"{key}.ocr.txt"
        ocr = ocr_file.read_text() if ocr_file.exists() else None
        if len(reads) == 1 and ocr_confirms(reads[0], ocr):
            confirmed += 1
        elif len({tuple(tokens(read)) for read in reads}) == 1:
            identical += 1
        unresolved: list[UnresolvedSpan]
        text, unresolved = merge_reads(reads) if reads else ("", [])
        (folder / f"region_{i:02d}.txt").write_text(text)
        spelling = _spelling_of_region(folder, key, text, ocr)
        if not reads:
            unresolved = [
                {"kept": "", "alternatives": ["(no read succeeded; call `read_rules` again)"]}
            ]
        if unresolved or spelling:
            image = workspace.rel(folder / f"region_{i:02d}.png")
            conflicts.append(
                {
                    "region": i,
                    "image": image,
                    "reads": len(reads),
                    "unresolved": unresolved,
                    "spelling": spelling,
                }
            )
    return conflicts, confirmed, identical


def _spelling_of_region(folder: Path, key: str, text: str, ocr: str | None) -> list[SpellingFlag]:
    proof_files = sorted((folder / "reads").glob(f"{key}.proof*.json"))
    proofs = [proof for path in proof_files for proof in load_region_proof(path)["misspelled"]]
    flags = spelling_flags(text, proofs)
    seen_by_ocr = {bare(word) for word in ocr_words(ocr or "")}
    for flag in flags:
        flag["tesseract_agrees"] = bare(flag["printed"]) in seen_by_ocr
    return flags


def conflict_lines(conflicts: list[RegionConflict]) -> list[str]:
    """The report lines of the regions that need a look."""
    lines = []
    for conflict in conflicts:
        lines.append(f"REGION {conflict['region']} ({conflict['image']}):")
        for span in conflict["unresolved"][:10]:
            lines.append(
                f"    NO MAJORITY after {conflict['reads']} reads. kept: {span['kept']!r}\n"
                f"        alternatives: {span['alternatives']!r}"
            )
        for flag in conflict["spelling"]:
            agrees = "; Tesseract also reads it as printed" if flag["tesseract_agrees"] else ""
            lines.append(
                f"    SPELLING: proofreaders saw {flag['printed']!r} ({flag['context']!r}); "
                f"transcription has {flag['transcribed']!r}{agrees}"
            )
    return lines
