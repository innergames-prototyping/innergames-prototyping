"""`work/review.html`: each rules region beside its transcription, for a final read by a person."""

from html import escape
from pathlib import Path

from .models import ExtractionConfig
from .workspace import Workspace, load_json


def write_review(ws: Workspace, cfg: ExtractionConfig) -> Path:
    """Each rules region beside its transcription, with fixes and flags, for a final read by a
    person."""
    flags = {c["region"]: c for c in load_json(ws.work / "rules_conflicts.json", [])}
    parts = []
    for i, region in enumerate(cfg.rules_regions):
        text = escape((ws.work / "rules" / f"region_{i:02d}.txt").read_text())
        for fix in cfg.rules_fixes:
            text = text.replace(escape(fix.find), f"<mark>{escape(fix.replace)}</mark>")
        flag = flags.get(i, {})
        notes = [
            f"no majority: {escape(u['kept'])} / {' / '.join(map(escape, u['alternatives']))}"
            for u in flag.get("unresolved", [])
        ]
        notes += [
            f"proofreaders saw {escape(f['printed'])}, transcribed {escape(f['transcribed'])}"
            for f in flag.get("spelling", [])
        ]
        parts.append(
            f"<h2>Region {i}: {escape(Path(region.file).name)} page {region.page}</h2>"
            + "".join(f"<p class=flag>{n}</p>" for n in notes)
            + f"<div class=row><img src='rules/region_{i:02d}.png'><pre>{text}</pre></div>"
        )
    path = ws.work / "review.html"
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
