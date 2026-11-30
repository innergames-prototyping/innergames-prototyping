"""The report of the rules reads: the merged text of each region and what still needs a look."""

from pathlib import Path
from typing import Any

from .models import ExtractionConfig
from .rules_files import region_keys, region_reads
from .voting import bare, merge_reads, ocr_confirms, ocr_words, spelling_flags, tokens
from .workspace import Workspace, load_json


def region_conflicts(ws: Workspace, cfg: ExtractionConfig) -> tuple[list[dict], int, int]:
    """Writes work/rules/region_NN.txt, the merged text of each region. Returns the regions that
    need a look, how many were confirmed by Tesseract after one read, and how many were not but
    had identical reads."""
    folder = ws.work / "rules"
    keys = region_keys(cfg)
    conflicts, confirmed, identical = [], 0, 0
    for i, key in keys.items():
        reads = region_reads(folder, key)
        ocr_file = folder / "reads" / f"{key}.ocr.txt"
        ocr = ocr_file.read_text() if ocr_file.exists() else None
        if len(reads) == 1 and ocr_confirms(reads[0], ocr):
            confirmed += 1
        elif len({tuple(tokens(t)) for t in reads}) == 1:
            identical += 1
        text, unresolved = merge_reads(reads) if reads else ("", [])
        (folder / f"region_{i:02d}.txt").write_text(text)
        spelling = _spelling_of_region(folder, key, text, ocr)
        if not reads:
            unresolved = [
                {"kept": "", "alternatives": ["(no read succeeded; call `read_rules` again)"]}
            ]
        if unresolved or spelling:
            image = ws.rel(folder / f"region_{i:02d}.png")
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


def _spelling_of_region(folder: Path, key: str, text: str, ocr: str | None) -> list[dict]:
    proof_files = sorted((folder / "reads").glob(f"{key}.proof*.json"))
    proofs = [m for p in proof_files for m in load_json(p)["misspelled"]]
    flags = spelling_flags(text, proofs)
    seen_by_ocr = {bare(w) for w in ocr_words(ocr or "")}
    for flag in flags:
        flag["tesseract_agrees"] = bare(flag["printed"]) in seen_by_ocr
    return flags


def conflict_lines(conflicts: list[dict[str, Any]]) -> list[str]:
    lines = []
    for c in conflicts:
        lines.append(f"REGION {c['region']} ({c['image']}):")
        for u in c["unresolved"][:10]:
            lines.append(
                f"    NO MAJORITY after {c['reads']} reads. kept: {u['kept']!r}\n"
                f"        alternatives: {u['alternatives']!r}"
            )
        for f in c["spelling"]:
            agrees = "; Tesseract also reads it as printed" if f["tesseract_agrees"] else ""
            lines.append(
                f"    SPELLING: proofreaders saw {f['printed']!r} ({f['context']!r}); "
                f"transcription has {f['transcribed']!r}{agrees}"
            )
    return lines
