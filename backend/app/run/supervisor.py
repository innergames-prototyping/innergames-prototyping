"""The Supervisor at the step boundary (ADR 0008): the summary of a Step that the run gives it, the
default Supervisor that starts or resumes its session, and `ask`, which records its decision in
the run. The Supervisor only judges; `run_steps.py` decides what the run does next."""

import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from stat import S_ISLNK, S_ISREG

from ..claude import (
    SUPERVISOR_BUDGET_USD,
    SUPERVISOR_BUDGET_USED,
    RunningCost,
    SupervisorAnswer,
    SupervisorError,
    supervisor_session,
)
from ..settings import Settings
from ..workspace import Workspace
from .run_models import StepName, SupervisorDecisionRecord
from .run_store import write_supervisor_file
from .step_types import ActiveRun, Decision

log = logging.getLogger(__name__)

SYSTEM_PROMPT = Path(__file__).with_name("supervisor_prompt.md")
"""The Supervisor's brief, with a short check list per Step."""
MAX_LISTED_FILES = 40
"""A summary names at most this many written files; the Supervisor can list the rest itself."""

FileStamps = dict[str, tuple[int, int]]
"""Time and size of each file of a run folder, by its path relative to the folder."""

_CHECKED_FILES: dict[StepName, tuple[str, ...]] = {
    "extraction_session": (Workspace.RULES, Workspace.COMPONENTS),
    "game_model_proposal": (Workspace.GAME_MODEL,),
}
"""The files a Step must leave, which the fixed checks look at."""

_COST_OF: dict[StepName, str] = {
    "extraction_session": "the skill session",
    "game_model_proposal": "the reader call",
    "analysis_round": "the analysis session so far",
    "output_check": "the check itself",
}


@dataclass(frozen=True)
class StepSummary:
    """What the run tells the Supervisor about one Step."""

    step: StepName
    outcome: str
    """What the fixed rule of the run decided, and why."""
    checks: list[str]
    """The fixed checks of the files the Step must leave."""
    cost_usd: float | None
    files: list[str]
    """The files the Step wrote or changed, relative to the run folder."""
    source_run: str | None = None
    """The run whose extraction this run reuses (ADR 0014). Only in the summary that starts the
    Supervisor session: later turns resume a session that already knows it."""
    steering: list[str] = field(default_factory=list)
    """What the person changed at the checkpoint the run continued at, when this is the first
    summary the Supervisor gets after it."""

    def prompt(self) -> str:
        """The summary as the message of one Supervisor turn."""
        cost = "unknown" if self.cost_usd is None else f"${self.cost_usd:.2f}"
        shown = self.files[:MAX_LISTED_FILES]
        lines = [
            f"Step: {self.step}",
            *_source_run_lines(self.source_run),
            f"Outcome: {self.outcome}",
            "Fixed checks:",
            *([f"- {check}" for check in self.checks] or ["- none for this step"]),
            f"Cost: {cost} ({_COST_OF[self.step]})",
            "Files written:",
            *([f"- {name}" for name in shown] or ["- none"]),
        ]
        if len(self.files) > len(shown):
            lines.append(f"- and {len(self.files) - len(shown)} more")
        if self.steering:
            lines += ["Steering by the person:", *[f"- {line}" for line in self.steering]]
        return "\n".join(lines)


def _source_run_lines(source_run: str | None) -> list[str]:
    if source_run is None:
        return []
    return [
        f"Source run: {source_run}. This run did not extract: it uses the extraction results "
        f"of that run, copied to {Workspace.RESULTS}/."
    ]


@dataclass(frozen=True)
class SupervisorTurn:
    """One question to the Supervisor: the summary, and the session to resume."""

    summary: StepSummary
    folder: Path
    """The run folder, which the Supervisor can read."""
    session_id: str | None
    """None at the first boundary of the run: the turn starts the session."""
    cost: RunningCost
    """What the session cost before this turn."""


SuperviseFunction = Callable[[SupervisorTurn, Settings], Awaitable[SupervisorAnswer]]


async def supervise(turn: SupervisorTurn, settings: Settings) -> SupervisorAnswer:
    """The Supervisor: starts or resumes its session with the summary. Raises `SupervisorError`
    when no decision comes."""
    return await supervisor_session(
        turn.summary.prompt(),
        system_prompt=SYSTEM_PROMPT.read_text(),
        folder=turn.folder,
        model=settings.supervisor_model,
        resume=turn.session_id,
        cost=turn.cost,
    )


def file_stamps(workspace: Workspace) -> FileStamps:
    """The files of the run folder now, without the run's own status, events and Supervisor
    file, and without the first tries that retries set aside. A link counts as a file of its own,
    by its own path: the run never follows it out of the run folder."""
    own = {workspace.status_file, workspace.events_file, workspace.supervisor}
    stamps: FileStamps = {}
    for path in workspace.root.rglob("*"):
        if path in own or path.is_relative_to(workspace.earlier):
            continue
        try:
            stat = path.lstat()
        except FileNotFoundError:
            continue  # A file a session removed while the run lists them.
        if S_ISREG(stat.st_mode) or S_ISLNK(stat.st_mode):
            name = path.relative_to(workspace.root).as_posix()
            stamps[name] = (stat.st_mtime_ns, stat.st_size)
    return stamps


@dataclass(frozen=True)
class StepEnd:
    """How a Step ended, before the Supervisor judges it."""

    step: StepName
    fixed: Decision
    """What the fixed rule of the Step decided, after its fixed checks."""
    cost_usd: float | None


def summarise(workspace: Workspace, end: StepEnd, before: FileStamps) -> StepSummary:
    """The summary of a Step that ended, from how it ended and the files of the run folder
    `before` it started."""
    after = file_stamps(workspace)
    written = sorted(name for name, stamp in after.items() if before.get(name) != stamp)
    fixed = end.fixed
    if fixed.decision == "continue":
        outcome = "it passed the fixed checks"
    else:
        outcome = f"the fixed rule says {fixed.decision}: {fixed.reason}"
    checks = [check.text for check in file_checks(workspace, end.step)]
    return StepSummary(end.step, outcome, checks, end.cost_usd, written)


@dataclass(frozen=True)
class FileCheck:
    """The fixed check of one file a Step must leave."""

    text: str
    """The file and what the check found, such as `results/rules.md: exists`."""
    has_passed: bool


def file_checks(workspace: Workspace, step: StepName) -> list[FileCheck]:
    """The fixed checks of the files `step` must leave: they exist, and JSON parses."""
    return [_file_check(workspace, name) for name in _CHECKED_FILES.get(step, ())]


def checked_rule(workspace: Workspace, step: StepName, fixed: Decision) -> Decision:
    """The fixed rule of `step` after its fixed checks: a file that is missing or does not parse
    stops the run, with that check as the reason."""
    if fixed.decision != "continue":
        return fixed
    failed = [check.text for check in file_checks(workspace, step) if not check.has_passed]
    if failed:
        return Decision("stop", "; ".join(failed))
    return fixed


def _file_check(workspace: Workspace, name: str) -> FileCheck:
    path = workspace.root / name
    if not path.is_file():
        return FileCheck(f"{name}: missing", has_passed=False)
    if path.suffix != ".json":
        return FileCheck(f"{name}: exists", has_passed=True)
    try:
        json.loads(path.read_text())
    except ValueError:
        return FileCheck(f"{name}: exists, does not parse as JSON", has_passed=False)
    return FileCheck(f"{name}: exists, parses as JSON", has_passed=True)


async def ask(
    supervise: SuperviseFunction, settings: Settings, run: ActiveRun, summary: StepSummary
) -> SupervisorAnswer | None:
    """Asks the Supervisor about the Step of `summary`, and records its decision in the run's
    events and status. None when the Supervisor gave no decision: then the run records a
    `supervisor_failed` event with the cause, follows the fixed rule of the Step, and asks again
    at the next boundary while budget is left. A failure is not a decision: it is not in
    `supervisor_decisions`. A cancel passes through."""
    status = run.status
    status.supervisor_model = settings.supervisor_model
    if _has_used_its_budget(run):
        run.on_event("supervisor_failed", SUPERVISOR_BUDGET_USED)
        return None
    summary = _with_run_context(run, summary)
    turn = SupervisorTurn(
        summary, run.workspace.root, status.supervisor_session_id, run.supervisor_cost
    )
    try:
        answer = await supervise(turn, settings)
    except Exception as error:
        _record_failure(run, error)
        return None
    except BaseException:
        # A turn that did not end, such as on a cancel, did not say what it cost (ADR 0015).
        _keep_session(run, None, run.supervisor_cost.after(None))
        raise
    _keep_session(run, answer.session_id, answer.cost)
    # The Supervisor knows the steering now; until it answers, each summary repeats it.
    run.steering = []
    text = f"{summary.step}: {answer.decision}: {answer.reason}"
    event = run.on_event("supervisor_decision", text)
    status.supervisor_decisions.append(
        SupervisorDecisionRecord(
            step=summary.step, decision=answer.decision, reason=answer.reason, at=event.at
        )
    )
    return answer


def _record_failure(run: ActiveRun, error: Exception) -> None:
    """Records that the Supervisor gave no decision, with the cause. Any error of the Supervisor
    falls back to the fixed rule; only a cancel passes through."""
    log.warning("run %s: the Supervisor gave no decision: %s", run.status.id, error)
    if isinstance(error, SupervisorError):
        cause = str(error)
        run.is_supervisor_budget_used = run.is_supervisor_budget_used or error.has_hit_budget
        _keep_session(run, error.session_id, error.cost)
    else:
        # An error outside the session, such as a recording that cannot start or a brief that
        # cannot be read: the turn did not say what it cost.
        cause = f"the Supervisor failed: {type(error).__name__}: {error}"
        _keep_session(run, None, run.supervisor_cost.after(None))
    run.on_event("supervisor_failed", cause)


def _with_run_context(run: ActiveRun, summary: StepSummary) -> StepSummary:
    """`summary` with what the Supervisor does not know yet: the source run on its first turn,
    and the steering it has not answered."""
    status = run.status
    if status.supervisor_session_id is None and status.source_run is not None:
        summary = replace(summary, source_run=status.source_run)
    if run.steering:
        summary = replace(summary, steering=run.steering)
    return summary


def _has_used_its_budget(run: ActiveRun) -> bool:
    """Whether the Supervisor used up its budget for the run: by the cost it reported, or by a
    turn that hit the budget or did not say what it cost."""
    is_spent = run.supervisor_cost.left_of(SUPERVISOR_BUDGET_USD) <= 0
    return is_spent or run.is_supervisor_budget_used


def _keep_session(run: ActiveRun, session_id: str | None, cost: RunningCost) -> None:
    """Records the session to resume at the next boundary, and what it cost so far. A turn that
    did not say what it cost counts as having spent all it was given, which is all that was left
    of the budget: the run does not ask the Supervisor again, so its cost stays unknown."""
    if session_id is not None:
        run.status.supervisor_session_id = session_id
    if cost.total_usd is None:
        run.is_supervisor_budget_used = True
    run.supervisor_cost = cost
    run.status.supervisor_cost_usd = cost.total_usd
    write_supervisor_file(run.workspace, cost, run.is_supervisor_budget_used)
