"""Repair rounds: when the output check fails, the same session fixes the items that failed.

The output check is the kit's validator (`session.validate`). It writes `<folder>/check.json`
with `items[]`, each with `id`, `level` (PASS, FAIL, WARN or SKIP), `message` and `fix`.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from ..claude import MessageStream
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


def repair_prompt(failed: list[CheckItem], note: str | None = None) -> str:
    """The message that asks the session to fix only the failed items, with the note of the
    run's Supervisor when it gave one."""
    lines = []
    for item in failed:
        lines.append(f"- {item.id}: {item.message}")
        if item.fix:
            lines.append(f"  Fix: {item.fix}")
    supervisor = [f"The Supervisor of the run adds this note:\n{note}"] if note else []
    return "\n\n".join(
        [
            "The output check of out/ failed on these items:",
            "\n".join(lines),
            *supervisor,
            "Fix the engine, the runner or the code that writes the output, and run again what it "
            "produces. Change parameters if needed. Never edit per-game records, zips, ledger "
            "batches or computed numbers directly. Regenerate the summary files and "
            "run_manifest.json from the re-run. "
            "Then end your turn with a new RUNLOG line.",
        ]
    )


async def repair_analysis(
    folder: Path,
    model: str,
    session_id: str,
    failed: list[CheckItem],
    on_event: EventSink,
    runlog: str | None = None,
    note: str | None = None,
    stream: MessageStream | None = None,
) -> AnalysisResult:
    """Resumes the session with the failed items and the Supervisor's note. Checks the output
    again when it ends.

    `runlog` is the earlier RUNLOG. A reply without a RUNLOG line falls back to it, so the check
    still runs L1 to L3."""
    start = SessionStart(repair_prompt(failed, note), resume=session_id, earlier_runlog=runlog)
    return await run_session(folder, model, on_event, start, stream)


def retry_prompt(note: str | None) -> str:
    """The message that asks the session to take its last round again, as the run's Supervisor
    asked."""
    parts = ["The Supervisor of the run checked your last turn and asks you to take it again."]
    if note:
        parts.append(f"Its note:\n{note}")
    parts.append("Fix what is wrong, then end your turn as the brief says.")
    return "\n\n".join(parts)


async def retry_analysis(
    folder: Path,
    model: str,
    session_id: str,
    note: str | None,
    stop_at_b: bool,
    on_event: EventSink,
    runlog: str | None = None,
    stream: MessageStream | None = None,
) -> AnalysisResult:
    """Resumes the session with the Supervisor's note, to take its last round again. A round that
    may stop at checkpoint B may stop there again; otherwise the output is checked when it ends.

    `runlog` is the RUNLOG of the round, the fallback for a reply without one."""
    start = SessionStart(
        retry_prompt(note), resume=session_id, stop_at_b=stop_at_b, earlier_runlog=runlog
    )
    return await run_session(folder, model, on_event, start, stream)
