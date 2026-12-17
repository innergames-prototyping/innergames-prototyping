"""What a run does once it runs: the extraction, the analysis, and the stops at a checkpoint."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from pathlib import Path

from ..analysis.kit import AnalysisError
from ..analysis.repair import MAX_REPAIR_ROUNDS, CheckItem, failed_check_items, repair_analysis
from ..analysis.session import (
    CHECKPOINT_FILES,
    AnalysisResult,
    Steering,
    analyse_results,
    resume_analysis,
    validator_error,
)
from ..claude import SessionError
from ..events import EventKind
from ..extraction.proposal import propose_model
from ..extraction.skill import EventSink, SkillResult, run_skill
from ..json_types import JsonObject
from ..reader import Reader
from ..settings import Settings
from ..workspace import ExtractionError, Workspace
from .run_models import AnalysisRequest, Checkpoint, RunStatus
from .run_store import EventLog, RunStore, now

log = logging.getLogger(__name__)

SkillFunction = Callable[[Workspace, Settings, EventSink], Awaitable[SkillResult]]

AnalysisFunction = Callable[
    [Path, Path, str, JsonObject | None, JsonObject | None, EventSink, bool],
    Awaitable[AnalysisResult],
]
ResumeFunction = Callable[[Path, str, str, Steering, EventSink], Awaitable[AnalysisResult]]
RepairFunction = Callable[
    [Path, str, str, list[CheckItem], EventSink, str | None], Awaitable[AnalysisResult]
]


class RunPhases(RunStore):
    """Runs the phases of one run and records each change in its `run.json` and events."""

    def __init__(
        self,
        settings: Settings,
        reader: Reader,
        skill: SkillFunction = run_skill,
        propose: Callable[[Workspace, Reader], Awaitable[object]] = propose_model,
        analyse: AnalysisFunction = analyse_results,
        resume: ResumeFunction = resume_analysis,
        repair: RepairFunction = repair_analysis,
    ) -> None:
        super().__init__(settings)
        self.reader = reader
        self.skill = skill
        self.propose = propose
        self.analyse = analyse
        self.resume = resume
        self.repair = repair
        self._task: asyncio.Task[None] | None = None

    def _wait(
        self, workspace: Workspace, status: RunStatus, checkpoint: Checkpoint, files: list[str]
    ) -> None:
        status.state, status.checkpoint, status.checkpoint_files = "waiting", checkpoint, files
        self._save(workspace, status)

    async def _run(
        self,
        workspace: Workspace,
        status: RunStatus,
        flow: Callable[[EventSink], Awaitable[None]],
    ) -> None:
        try:
            counter = EventLog(workspace.root / "events.jsonl")
        except (OSError, UnicodeDecodeError) as error:
            self._fail_without_events(workspace, status, error)
            return

        def on_event(kind: EventKind, text: str) -> None:
            counter.add(kind, text)
            status.activity = f"{kind}: {text}"[:200]
            self._save(workspace, status)

        try:
            await flow(on_event)
            if status.state == "running":
                status.state = "done"
                counter.add("run_finished", "done")
            elif status.state == "failed":
                counter.add("run_failed", status.error)
        except asyncio.CancelledError:
            status.state = "cancelled"
            counter.add("run_cancelled", "cancelled")
        except (ExtractionError, SessionError, AnalysisError) as error:
            status.state, status.error = "failed", str(error)
            counter.add("run_failed", str(error))
        except Exception as error:
            # Boundary: a run is a background task, so a bug must end as a failed run with its
            # error in `run.json` and the events, not as an exception nobody sees.
            log.exception("run %s failed", status.id)
            status.state, status.error = "failed", f"{type(error).__name__}: {error}"
            counter.add("run_failed", status.error)
        finally:
            if status.state != "waiting":
                status.finished = now()
            try:
                self._save(workspace, status)
            finally:
                self._active_id = None

    def _fail_without_events(
        self, workspace: Workspace, status: RunStatus, error: OSError | UnicodeDecodeError
    ) -> None:
        """Ends a run whose event log cannot be read: failed in `run.json`, and the slot is free."""
        log.exception("run %s cannot read its event log", status.id)
        status.state = "failed"
        status.error = f"the event log cannot be read: {type(error).__name__}: {error}"
        status.finished = now()
        try:
            self._save(workspace, status)
        finally:
            self._active_id = None

    async def _run_extraction(
        self, workspace: Workspace, status: RunStatus, on_event: EventSink
    ) -> None:
        on_event("phase_started", "extraction")
        result = await self.skill(workspace, self.settings, on_event)
        status.reply, status.agent_cost_usd = result.reply, result.cost_usd
        if result.is_error:
            status.state, status.error = "failed", result.reply or "the skill session failed"
            return
        if (workspace.results / "components.json").exists():
            on_event("step_started", "propose_model")
            await self.propose(workspace, self.reader)

    async def _run_analysis(
        self,
        workspace: Workspace,
        status: RunStatus,
        analysis: AnalysisRequest,
        on_event: EventSink,
    ) -> None:
        status.phase = "analysis"
        on_event("phase_started", "analysis")
        session = self.analyse(
            workspace.results,
            workspace.root / "analysis",
            self.settings.analysis_model,
            analysis.timings,
            analysis.focus,
            on_event,
            "B" in status.verify,
        )
        result = await _analysis_round(status, session)
        await self._after_session(workspace, status, result, on_event)

    async def _resume_analysis(
        self, workspace: Workspace, status: RunStatus, steering: Steering, on_event: EventSink
    ) -> None:
        if status.analysis_session_id is None:
            raise AnalysisError("the run has no analysis session to continue")
        session = self.resume(
            workspace.root / "analysis",
            self.settings.analysis_model,
            status.analysis_session_id,
            steering,
            on_event,
        )
        result = await _analysis_round(status, session)
        await self._after_session(workspace, status, result, on_event)

    async def _after_session(
        self, workspace: Workspace, status: RunStatus, result: AnalysisResult, on_event: EventSink
    ) -> None:
        """Records the session, repairs a failed output check, and waits at B or ends the run."""
        # Before this task the session had at most one round (it stops at B only in its first),
        # so the stored cost is the largest total it reported, if any.
        largest = _record_session(status, result, status.analysis_cost_usd)
        while _needs_repair(status, result):
            result = await self._repair_round(workspace, status, result.session_id, on_event)
            largest = _record_session(status, result, largest)
        if result.at_checkpoint:
            self._wait(
                workspace, status, "B", [f"analysis/out/{name}" for name in CHECKPOINT_FILES]
            )
            on_event("checkpoint_reached", "B")
            return
        if result.is_error:
            raise AnalysisError(result.reply or "the analysis session failed")
        if result.validator_exit == 1:
            failed = failed_check_items(workspace.root / "analysis")
            ids = ", ".join(item.id for item in failed)
            raise AnalysisError(
                f"the output check still fails after {MAX_REPAIR_ROUNDS} repair rounds: {ids}"
            )
        if result.validator_exit != 0:
            raise AnalysisError(validator_error(workspace.root / "analysis", result.validator_exit))

    async def _repair_round(
        self, workspace: Workspace, status: RunStatus, session_id: str, on_event: EventSink
    ) -> AnalysisResult:
        """Resumes the session with the items that failed the output check."""
        folder = workspace.root / "analysis"
        failed = failed_check_items(folder)
        status.analysis_repair_rounds += 1
        ids = ", ".join(item.id for item in failed)
        on_event(
            "repair_started", f"repair {status.analysis_repair_rounds}/{MAX_REPAIR_ROUNDS}: {ids}"
        )
        session = self.repair(
            folder,
            self.settings.analysis_model,
            session_id,
            failed,
            on_event,
            status.analysis_runlog,
        )
        return await _analysis_round(status, session)


async def _analysis_round(status: RunStatus, session: Awaitable[AnalysisResult]) -> AnalysisResult:
    """The result of one analysis round. A round that raises, for any reason (no result, a
    recording or event sink error, a cancel), did not say what it cost, so the session's cost
    becomes unknown before the run ends (ADR 0015: the latest round reported no cost)."""
    try:
        return await session
    except BaseException:
        status.analysis_cost_usd = None
        raise


def _record_session(
    status: RunStatus, result: AnalysisResult, largest: float | None
) -> float | None:
    """Records a round. `largest` is the largest running total an earlier round reported; returns
    the largest one including this round."""
    status.reply = result.reply
    status.analysis_session_id = result.session_id
    largest = _largest_total(largest, result.cost_usd)
    # The cost is unknown when this round reports none (ADR 0015), but the largest total stays
    # known for a later round that reports less.
    status.analysis_cost_usd = None if result.cost_usd is None else largest
    status.analysis_runlog = result.runlog
    status.analysis_validator = result.validator_exit
    return largest


def _largest_total(largest: float | None, cost: float | None) -> float | None:
    """cost_usd is the session's running total, so keep the largest value any round reported."""
    if cost is None:
        return largest
    if largest is None:
        return cost
    return max(largest, cost)


def _needs_repair(status: RunStatus, result: AnalysisResult) -> bool:
    """Only a failed output check starts a repair round; exit 2 or a session error do not."""
    return (
        result.validator_exit == 1
        and not result.is_error
        and status.analysis_repair_rounds < MAX_REPAIR_ROUNDS
    )
