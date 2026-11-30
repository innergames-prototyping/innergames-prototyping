"""`work/review.html`: each rules region beside its transcription, for a final read by a person."""

from html import escape
from pathlib import Path

from .models import ExtractionConfig
from .work_files import load_rules_conflicts
from .work_types import RegionConflict
from .workspace import Workspace


def write_review(workspace: Workspace, config: ExtractionConfig) -> Path:
    """Each rules region beside its transcription, with fixes and flags, for a final read by a
    person."""
    flags = {conflict["region"]: conflict for conflict in load_rules_conflicts(workspace)}
    parts = []
    for i, region in enumerate(config.rules_regions):
        text = escape((workspace.work / "rules" / f"region_{i:02d}.txt").read_text())
        for fix in config.rules_fixes:
            text = text.replace(escape(fix.find), f"<mark>{escape(fix.replace)}</mark>")
        flag: RegionConflict | None = flags.get(i)
        notes = [
            f"no majority: {escape(span['kept'])} / {' / '.join(map(escape, span['alternatives']))}"
            for span in (flag["unresolved"] if flag else [])
        ]
        notes += [
            f"proofreaders saw {escape(spelling['printed'])}, "
            f"transcribed {escape(spelling['transcribed'])}"
            for spelling in (flag["spelling"] if flag else [])
        ]
        parts.append(
            f"<h2>Region {i}: {escape(Path(region.file).name)} page {region.page}</h2>"
            + "".join(f"<p class=flag>{note}</p>" for note in notes)
            + f"<div class=row><img src='rules/region_{i:02d}.png'><pre>{text}</pre></div>"
        )
    path = workspace.work / "review.html"
    path.write_text(
        "<!doctype html><meta charset=utf-8><title>Rules review</title><style>"
        "body{font-family:sans-serif;margin:16px}"
        ".row{display:grid;grid-template-columns:1fr 1fr;gap:16px}"
        "img{width:100%;border:1px solid #ccc}"
        "pre{white-space:pre-wrap;font-size:15px;margin:0}"
        "mark{background:#ff0}.flag{color:#b00;margin:4px 0}</style>"
        "<p>Each rules region beside its transcription. Fixes from the config are highlighted; "
        "flags from the readers are in red. Read every region against its image.</p>"
        + "".join(parts)
    )
    return path
