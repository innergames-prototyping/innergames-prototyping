"""Rounds that fix: when the output check fails, the same session fixes the items that failed (a
repair round); when the run's Supervisor asks, it takes its last round again.

The output check is the kit's validator (`session.validate`). It writes `<folder>/check.json`
with `items[]`, each with `id`, `level` (PASS, FAIL, WARN or SKIP), `message` and `fix`.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

from ..claude import MessageStream
from .kit import AnalysisError
from .session import AnalysisResult, ResumedRound, SessionStart, run_session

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


@dataclass(frozen=True)
class RoundFix:
    """What a resumed analysis session fixes in a new round: the items that failed the output
    check (a repair round), or, without items, its last round as the run's Supervisor asked."""

    note: str | None = None
    """The Supervisor's note, when it gave one."""
    failed: list[CheckItem] = field(default_factory=list)
    stop_at_b: bool = False
    """Whether the round may stop at checkpoint B again: only the first round of a run that
    verifies at B."""


REPAIR_RULES = (
    "Fix the engine, the runner or the code that writes the output, and run again what it "
    "produces. Change parameters if needed. Never edit per-game records, zips, ledger "
    "batches or computed numbers directly. Regenerate the summary files and "
    "run_manifest.json from the re-run. "
    "Then end your turn with a new RUNLOG line."
)


def fix_prompt(fix: RoundFix) -> str:
    """The message that asks the session to fix only the failed items, or to take its last round
    again, with the note of the run's Supervisor when it gave one."""
    note = [f"The Supervisor of the run adds this note:\n{fix.note}"] if fix.note else []
    if not fix.failed:
        return "\n\n".join(
            [
                "The Supervisor of the run checked your last turn and asks you to take it again.",
                *note,
                "Fix what is wrong, then end your turn as the brief says.",
            ]
        )
    lines = []
    for item in fix.failed:
        lines.append(f"- {item.id}: {item.message}")
        if item.fix:
            lines.append(f"  Fix: {item.fix}")
    heading = "The output check of out/ failed on these items:"
    return "\n\n".join([heading, "\n".join(lines), *note, REPAIR_RULES])


async def fix_analysis(
    resumed: ResumedRound, fix: RoundFix, stream: MessageStream | None = None
) -> AnalysisResult:
    """Resumes the session with `fix`. A round that may stop at checkpoint B may stop there
    again; otherwise the output is checked when it ends. A reply without a RUNLOG line falls back
    to `resumed.runlog`."""
    start = SessionStart(
        fix_prompt(fix),
        resume=resumed.session_id,
        stop_at_b=fix.stop_at_b,
        earlier_runlog=resumed.runlog,
    )
    return await run_session(resumed.folder, resumed.model, resumed.on_event, start, stream)
