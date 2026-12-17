"""The Steps of a run, in order, and the step boundary between two Steps.

A Step is a part of a phase that ends in a result the run can check (see `GLOSSARY.md`): the
extraction session, the game model proposal, each analysis round (the first, the one after
checkpoint B, each repair round) and the output check. A checkpoint is not a Step.

`RunSteps.walk` takes the Steps of one run in order. After every Step the run passes the step
boundary (`RunSteps._boundary`), which decides to continue, retry or stop. The walk does not
assign the run state: it returns the checkpoint the run waits at, and a stop raises
`RunStopped`. `RunManager` turns that into the state of the run.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from ..analysis.kit import AnalysisError
from ..analysis.repair import MAX_REPAIR_ROUNDS, CheckItem, failed_check_items
from ..analysis.session import (
    CHECKPOINT_FILES,
    AnalysisResult,
    Steering,
    validator_error,
)
from ..claude import SupervisorDecision
from ..extraction.skill import EventSink, SkillResult
from ..json_types import JsonObject
from ..reader import Reader
from ..settings import Settings
from ..workspace import Workspace
from .run_models import AnalysisRequest, Checkpoint, RunStatus

SkillFunction = Callable[[Workspace, Settings, EventSink], Awaitable[SkillResult]]
ProposeFunction = Callable[[Workspace, Reader], Awaitable[object]]
AnalysisFunction = Callable[
    [Path, Path, str, JsonObject | None, JsonObject | None, EventSink, bool],
    Awaitable[AnalysisResult],
]
ResumeFunction = Callable[[Path, str, str, Steering, EventSink], Awaitable[AnalysisResult]]
RepairFunction = Callable[
    [Path, str, str, list[CheckItem], EventSink, str | None], Awaitable[AnalysisResult]
]

StepName = Literal["extraction_session", "game_model_proposal", "analysis_round", "output_check"]


class RunStopped(Exception):
    """The step boundary stopped the run. The message is the reason, the error of the run."""


@dataclass(frozen=True)
class Decision:
    """What the step boundary decided after a Step."""

    decision: SupervisorDecision
    reason: str = ""


CONTINUE = Decision("continue")


@dataclass(frozen=True)
class Step[T]:
    """One Step: how to take it, the fixed rule that judges its result, and how to retry it."""

    name: StepName
    take: Callable[[], Awaitable[T]]
    rule: Callable[[T], Decision]
    """The fixed rule of the run: the decision when nothing else decides."""
    retry: Callable[[T], Awaitable[T]] | None = None
    """None when the Step has no retry: a retry stops the run."""


@dataclass(frozen=True)
class Entry:
    """Where a walk starts: the start of the run, or the checkpoint a person continued."""

    continued_at: Checkpoint | None = None
    analysis: AnalysisRequest | None = None
    """The designer numbers of a run that has an analysis, for its first analysis round."""
    steering: Steering | None = None
    """What the person gave at checkpoint B."""


@dataclass(frozen=True)
class Waiting:
    """The checkpoint a run waits at, and the files the person checks there."""

    checkpoint: Checkpoint
    files: list[str]


@dataclass
class ActiveRun:
    """The run a walk takes the Steps of."""

    workspace: Workspace
    status: RunStatus
    on_event: EventSink
    largest_analysis_cost: float | None = field(init=False)
    """The largest running total an analysis round reported (ADR 0015)."""

    def __post_init__(self) -> None:
        # Before this walk the session had at most one round (it stops at B only in its first),
        # so the stored cost is the largest total it reported, if any.
        self.largest_analysis_cost = self.status.analysis_cost_usd


@dataclass(frozen=True)
class RunSteps:
    """The Steps of a run. Each Step is behind one function, which tests replace with a fake."""

    settings: Settings
    reader: Reader
    skill: SkillFunction
    propose: ProposeFunction
    analyse: AnalysisFunction
    resume: ResumeFunction
    repair: RepairFunction

    async def walk(self, run: ActiveRun, entry: Entry) -> Waiting | None:
        """Takes the Steps of `run` in order, from the start or from the checkpoint it continued
        at. Returns the checkpoint the run waits at, or None when the run is done."""
        status = run.status
        if entry.continued_at is not None:
            run.on_event("checkpoint_continued", entry.continued_at)
        if entry.continued_at is None and status.phase == "extraction":
            await self._extraction(run)
            if entry.analysis is not None and "A" in status.verify:
                return Waiting("A", [Workspace.RULES, Workspace.COMPONENTS])
        if entry.continued_at == "B":
            first = self._resumed_round(run, entry.steering or Steering())
        elif entry.analysis is None:
            return None
        else:
            status.phase = "analysis"
            run.on_event("phase_started", "analysis")
            first = self._first_round(run, entry.analysis)
        result = await self._step(run, first)
        if result.at_checkpoint:
            return Waiting("B", [f"{Workspace.ANALYSIS_OUT}/{name}" for name in CHECKPOINT_FILES])
        await self._step(run, self._output_check(run, result))
        return None

    async def _step[T](self, run: ActiveRun, step: Step[T]) -> T:
        """Takes one Step and passes the step boundary after it, until the boundary continues."""
        result = await step.take()
        while True:
            decision = await self._boundary(run, step.name, step.rule(result))
            if decision.decision == "continue":
                return result
            if decision.decision == "stop" or step.retry is None:
                raise RunStopped(decision.reason)
            result = await step.retry(result)

    async def _boundary(self, run: ActiveRun, step: StepName, fixed: Decision) -> Decision:
        """The step boundary: the one place between two Steps, where the run decides to
        continue, retry or stop. The Supervisor (ADR 0008) is to decide here; until it is built,
        the fixed rule of the Step decides."""
        return fixed

    # ------------------------------------------------------------ extraction

    async def _extraction(self, run: ActiveRun) -> None:
        workspace, status = run.workspace, run.status
        if status.source_run is not None:
            run.on_event("extraction_reused", status.source_run)
            return
        run.on_event("phase_started", "extraction")
        await self._step(run, Step("extraction_session", lambda: self._skill(run), _skill_rule))
        if not workspace.components.exists():
            return
        run.on_event("step_started", "propose_model")
        await self._step(
            run,
            Step("game_model_proposal", lambda: self.propose(workspace, self.reader), _continue),
        )

    async def _skill(self, run: ActiveRun) -> SkillResult:
        result = await self.skill(run.workspace, self.settings, run.on_event)
        run.status.reply, run.status.agent_cost_usd = result.reply, result.cost_usd
        return result

    # ------------------------------------------------------------ analysis

    def _first_round(self, run: ActiveRun, analysis: AnalysisRequest) -> Step[AnalysisResult]:
        def take() -> Awaitable[AnalysisResult]:
            session = self.analyse(
                run.workspace.results,
                run.workspace.analysis,
                self.settings.analysis_model,
                analysis.timings,
                analysis.focus,
                run.on_event,
                "B" in run.status.verify,
            )
            return _analysis_round(run, session)

        return Step("analysis_round", take, _round_rule)

    def _resumed_round(self, run: ActiveRun, steering: Steering) -> Step[AnalysisResult]:
        def take() -> Awaitable[AnalysisResult]:
            session_id = run.status.analysis_session_id
            if session_id is None:
                raise AnalysisError("the run has no analysis session to continue")
            session = self.resume(
                run.workspace.analysis,
                self.settings.analysis_model,
                session_id,
                steering,
                run.on_event,
            )
            return _analysis_round(run, session)

        return Step("analysis_round", take, _round_rule)

    def _repair_round(self, run: ActiveRun, session_id: str) -> Step[AnalysisResult]:
        """Resumes the session with the items that failed the output check."""

        def take() -> Awaitable[AnalysisResult]:
            status, folder = run.status, run.workspace.analysis
            failed = failed_check_items(folder)
            status.analysis_repair_rounds += 1
            ids = ", ".join(item.id for item in failed)
            run.on_event(
                "repair_started",
                f"repair {status.analysis_repair_rounds}/{MAX_REPAIR_ROUNDS}: {ids}",
            )
            session = self.repair(
                folder,
                self.settings.analysis_model,
                session_id,
                failed,
                run.on_event,
                status.analysis_runlog,
            )
            return _analysis_round(run, session)

        return Step("analysis_round", take, _round_rule)

    def _output_check(self, run: ActiveRun, result: AnalysisResult) -> Step[AnalysisResult]:
        """The kit's validator ran at the end of the analysis round; this Step judges its exit.
        Its retry is a repair round, which ends in a new output check."""

        async def take() -> AnalysisResult:
            return result

        def rule(checked: AnalysisResult) -> Decision:
            folder = run.workspace.analysis
            if checked.validator_exit == 0:
                return CONTINUE
            if checked.validator_exit != 1:
                return Decision("stop", validator_error(folder, checked.validator_exit))
            if run.status.analysis_repair_rounds < MAX_REPAIR_ROUNDS:
                return Decision("retry", "the output check failed")
            ids = ", ".join(item.id for item in failed_check_items(folder))
            return Decision(
                "stop",
                f"the output check still fails after {MAX_REPAIR_ROUNDS} repair rounds: {ids}",
            )

        async def retry(checked: AnalysisResult) -> AnalysisResult:
            return await self._step(run, self._repair_round(run, checked.session_id))

        return Step("output_check", take, rule, retry)


def _continue(_: object) -> Decision:
    return CONTINUE


def _skill_rule(result: SkillResult) -> Decision:
    if result.is_error:
        return Decision("stop", result.reply or "the skill session failed")
    return CONTINUE


def _round_rule(result: AnalysisResult) -> Decision:
    if result.is_error:
        return Decision("stop", result.reply or "the analysis session failed")
    return CONTINUE


async def _analysis_round(run: ActiveRun, session: Awaitable[AnalysisResult]) -> AnalysisResult:
    """Takes one analysis round and records it in the run. A round that raises, for any reason
    (no result, a recording or event sink error, a cancel), did not say what it cost, so the
    session's cost becomes unknown before the run ends (ADR 0015: the latest round reported no
    cost)."""
    status = run.status
    try:
        result = await session
    except BaseException:
        status.analysis_cost_usd = None
        raise
    status.reply = result.reply
    status.analysis_session_id = result.session_id
    # cost_usd is the session's running total, so keep the largest value any round reported.
    if result.cost_usd is not None:
        largest = run.largest_analysis_cost
        run.largest_analysis_cost = (
            result.cost_usd if largest is None else max(largest, result.cost_usd)
        )
    # The cost is unknown when this round reports none (ADR 0015), but the largest total stays
    # known for a later round that reports less.
    status.analysis_cost_usd = None if result.cost_usd is None else run.largest_analysis_cost
    status.analysis_runlog = result.runlog
    status.analysis_validator = result.validator_exit
    return result
