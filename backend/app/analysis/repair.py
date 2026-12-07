"""Repair rounds: when the output check fails, the same session fixes the items that failed.

The output check is the kit's validator (`session.validate`). It writes `<folder>/check.json`
with `items[]`, each with `id`, `level` (PASS, FAIL, WARN or SKIP), `message` and `fix`.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from .kit import AnalysisError
from .session import AnalysisResult, EventSink, SessionStart, run_session

MAX_REPAIR_ROUNDS = 2


@dataclass(frozen=True)
class CheckItem:
    """One item of the output check that failed."""

    id: str
    message: str
    fix: str | None = None


def failed_check_items(folder: Path) -> list[CheckItem]:
    """The FAIL items in `<folder>/check.json`.

    Raises `AnalysisError` when the file is missing or unreadable, or lists no FAIL item: the
    validator writes it with at least one FAIL item when it gives exit 1."""
    try:
        items = json.loads((folder / "check.json").read_text())["items"]
        failed = [_check_item(item) for item in items if item["level"] == "FAIL"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise AnalysisError("the output check failed without a readable check.json") from error
    if not failed:
        raise AnalysisError("the output check failed, but check.json has no FAIL item")
    return failed


def _check_item(item: dict[str, object]) -> CheckItem:
    fix = item.get("fix")
    return CheckItem(str(item["id"]), str(item["message"]), str(fix) if fix else None)


def repair_prompt(failed: list[CheckItem]) -> str:
    """The message that asks the session to fix only the failed items."""
    lines = []
    for item in failed:
        lines.append(f"- {item.id}: {item.message}")
        if item.fix:
            lines.append(f"  Fix: {item.fix}")
    return "\n\n".join(
        [
            "The output check of out/ failed on these items:",
            "\n".join(lines),
            "Change only what these items need. Leave all other output in out/ as it is. "
            # The output check (M10) compares each file with its manifest entry, so a fixed
            # file with an old entry fails the next check.
            "For every file you change, update its entry in run_manifest.json (bytes, sha256 "
            "and records) so the manifest matches the files again. "
            "Then end your turn with a new RUNLOG line.",
        ]
    )


async def repair_analysis(
    folder: Path, model: str, session_id: str, failed: list[CheckItem], on_event: EventSink
) -> AnalysisResult:
    """Resumes the session with the failed items. Checks the output again when it ends."""
    start = SessionStart(repair_prompt(failed), resume=session_id)
    return await run_session(folder, model, on_event, start)
