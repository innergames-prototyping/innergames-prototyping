"""The analysis kit in `analysis-pipeline/`, and the folder an analysis session works in.

The kit's eight instruction files are copied byte-identical, after a check against the kit's hash
list. The extraction results and the designer numbers go next to them as the `01_*` files.
"""

import hashlib
import json
import shutil
from pathlib import Path

from ..json_types import JsonObject

KIT = Path(__file__).resolve().parents[3] / "analysis-pipeline"
UPSTREAM = {"rules.md": "01_rules.txt", "components.json": "01_components.json"}
"""The extraction results the analysis reads, and their names in the folder."""
SCHEMAS = {"01_timings.json": "timings_v1", "01_focus.json": "focus_v1"}


class AnalysisError(Exception):
    """The analysis cannot start or its session failed."""


def kit_version(kit: Path = KIT) -> str:
    """The version the kit's hash list names, such as `v5.2`."""
    return json.loads((kit / "tools" / "kit_hashes.json").read_text())["kit"]


def verify_kit(kit: Path = KIT) -> list[Path]:
    """The instruction files, after checking them against the kit's hash list."""
    expected = json.loads((kit / "tools" / "kit_hashes.json").read_text())["system"]
    files = sorted((kit / "system").glob("00*"))
    if {file.name for file in files} != set(expected):
        raise AnalysisError("the kit's system folder does not match kit_hashes.json")
    for file in files:
        if hashlib.sha256(file.read_bytes()).hexdigest() != expected[file.name]["sha256"]:
            raise AnalysisError(f"{file.name} does not match its hash in kit_hashes.json")
    return files


def check_designer_numbers(timings: JsonObject | None, focus: JsonObject | None) -> None:
    """Raises `AnalysisError` when designer numbers do not name the schema the kit reads."""
    for name, data in {"01_timings.json": timings, "01_focus.json": focus}.items():
        if data is not None and data.get("schema") != SCHEMAS[name]:
            raise AnalysisError(f"{name} needs schema {SCHEMAS[name]}")


def prepare(
    folder: Path,
    rules: Path,
    components: Path,
    timings: JsonObject | None = None,
    focus: JsonObject | None = None,
) -> None:
    """Fills `folder` with the kit files, the two extraction results and the designer numbers."""
    check_designer_numbers(timings, focus)
    designer = {"01_timings.json": timings, "01_focus.json": focus}
    kit_files = verify_kit()
    folder.mkdir(parents=True, exist_ok=False)
    for file in kit_files:
        shutil.copy(file, folder)
    shutil.copy(rules, folder / "01_rules.txt")
    shutil.copy(components, folder / "01_components.json")
    for name, data in designer.items():
        if data is not None:
            (folder / name).write_text(json.dumps(data, ensure_ascii=False, indent=1))
