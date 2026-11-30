"""What a run does once it runs: the extraction, the analysis, and the stops at a checkpoint."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from pathlib import Path

from ..analysis.kit import AnalysisError
from ..analysis.session import (
    CHECKPOINT_FILES,
    AnalysisResult,
    Steering,
    analyse_results,
    resume_analysis,
)
from ..json_types import JsonObject
from ..settings import Settings
from .agent import AgentResult, EventSink
from .proposal import propose_model
from .queue import ReadLimits
from .reader import Reader, ReaderError
from .run_models import AnalysisRequest, Checkpoint, RunStatus
from .run_store import EventLog, RunStore, now
from .skill import run_skill
from .workspace import ExtractionError, Workspace

log = logging.getLogger(__name__)

AgentFunction = Callable[
    [Workspace, Settings, Reader, ReadLimits, EventSink], Awaitable[AgentResult]
]

AnalysisFunction = Callable[
    [Path, Path, str, JsonObject | None, JsonObject | None, EventSink, bool],
    Awaitable[AnalysisResult],
]
ResumeFunction = Callable[[Path, str, str, Steering, EventSink], Awaitable[AnalysisResult]]


class RunPhases(RunStore):
    """Runs the phases of one run and records each change in its `run.json` and events."""

    def __init__(
        self,
        settings: Settings,
        reader: Reader,
        agent: AgentFunction = run_skill,
        propose: Callable[[Workspace, Reader], Awaitable[object]] = propose_model,
        analyse: AnalysisFunction = analyse_results,
        resume: ResumeFunction = resume_analysis,
    ) -> None:
        super().__init__(settings)
        self.reader = reader
        self.agent = agent
        self.propose = propose
        self.analyse = analyse
        self.resume = resume
        self.limits = ReadLimits(parallel=settings.parallel_reads)
        self._task: asyncio.Task | None = None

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
        counter = EventLog(workspace.root / "events.jsonl")

        def on_event(kind: str, text: str) -> None:
            counter.add(kind, text)
            status.activity = f"{kind}: {text}"[:200]
            self._save(workspace, status)

        try:
            await flow(on_event)
            if status.state == "running":
                status.state = "done"
        except asyncio.CancelledError:
            status.state = "cancelled"
            counter.add("end", "cancelled")
        except (ExtractionError, ReaderError, AnalysisError) as error:
            status.state, status.error = "failed", str(error)
            counter.add("error", str(error))
        except Exception as error:
            # Boundary: a run is a background task, so a bug must end as a failed run with its
            # error in `run.json` and the events, not as an exception nobody sees.
            log.exception("run %s failed", status.id)
            status.state, status.error = "failed", f"{type(error).__name__}: {error}"
            counter.add("error", status.error)
        finally:
            if status.state != "waiting":
                status.finished = now()
            self._save(workspace, status)
            self._active_id = None

    async def _run_extraction(
        self, workspace: Workspace, status: RunStatus, on_event: EventSink
    ) -> None:
        result = await self.agent(workspace, self.settings, self.reader, self.limits, on_event)
        status.reply, status.agent_cost_usd = result.reply, result.cost_usd
        if result.is_error:
            status.state, status.error = "failed", result.reply or "the agent session failed"
            return
        if (workspace.results / "components.json").exists():
            on_event("step", "propose_model")
            await self.propose(workspace, self.reader)

    async def _run_analysis(
        self,
        workspace: Workspace,
        status: RunStatus,
        analysis: AnalysisRequest,
        on_event: EventSink,
    ) -> None:
        status.phase = "analysis"
        on_event("phase", "analysis")
        result = await self.analyse(
            workspace.results,
            workspace.root / "analysis",
            self.settings.analysis_model,
            analysis.timings,
            analysis.focus,
            on_event,
            "B" in status.verify,
        )
        self._after_session(workspace, status, result, on_event)

    async def _resume_analysis(
        self, workspace: Workspace, status: RunStatus, steering: Steering, on_event: EventSink
    ) -> None:
        if status.analysis_session_id is None:
            raise AnalysisError("the run has no analysis session to continue")
        on_event("phase", "analysis continues")
        result = await self.resume(
            workspace.root / "analysis",
            self.settings.analysis_model,
            status.analysis_session_id,
            steering,
            on_event,
        )
        self._after_session(workspace, status, result, on_event)

    def _after_session(
        self, workspace: Workspace, status: RunStatus, result: AnalysisResult, on_event: EventSink
    ) -> None:
        status.reply = result.reply
        status.analysis_session_id = result.session_id
        status.analysis_cost_usd += result.cost_usd
        status.analysis_runlog = result.runlog
        status.analysis_validator = result.validator_exit
        if result.at_checkpoint:
            self._wait(
                workspace, status, "B", [f"analysis/out/{name}" for name in CHECKPOINT_FILES]
            )
            on_event("checkpoint", "B")
            return
        if result.is_error:
            raise AnalysisError(result.reply or "the analysis session failed")
        if result.validator_exit != 0:
            raise AnalysisError(f"the kit's validator gave exit {result.validator_exit}")
