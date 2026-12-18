"""The Steps of a run, in order, and the step boundary between two Steps.

A Step is a part of a phase that ends in a result the run can check (see `GLOSSARY.md`): the
extraction session, the game model proposal, each analysis round (the first, the one after
checkpoint B, each repair round) and the output check. A checkpoint is not a Step.

`RunSteps.walk` takes the Steps of one run in order. After every Step the run passes the step
boundary (`RunSteps._boundary`), which decides to continue, retry or stop. The walk does not
assign the run state: it returns the checkpoint the run waits at, and a stop raises
`RunStopped`. `RunManager` turns that into the state of the run.
"""

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from functools import partial

from ..analysis.kit import AnalysisError
from ..analysis.repair import MAX_REPAIR_ROUNDS, failed_check_items
from ..analysis.session import (
    CHECKPOINT_FILES,
    AnalysisResult,
    Steering,
    validator_error,
)
from ..claude import SessionError
from ..extraction.skill import SkillResult
from ..reader import Reader
from ..settings import Settings
from ..workspace import ExtractionError, Workspace
from .retries import decide, extraction_retry, proposal_retry, round_retry
from .run_models import AnalysisRequest
from .step_types import (
    CONTINUE,
    ActiveRun,
    AnalysisFunction,
    Decision,
    Entry,
    ProposeFunction,
    RepairFunction,
    ResumeFunction,
    RetryRoundFunction,
    RunStopped,
    SkillFunction,
    Step,
    StepFailed,
    Waiting,
)
from .supervisor import (
    StepSummary,
    SuperviseFunction,
    ask,
    checked_rule,
    file_stamps,
    steering_lines,
    summarise,
)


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
    retry_round: RetryRoundFunction
    supervise: SuperviseFunction

    async def walk(self, run: ActiveRun, entry: Entry) -> Waiting | None:
        """Takes the Steps of `run` in order, from the start or from the checkpoint it continued
        at. Returns the checkpoint the run waits at, or None when the run is done."""
        status = run.status
        if entry.continued_at is not None:
            run.on_event("checkpoint_continued", entry.continued_at)
            run.steering = steering_lines(entry)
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
        """Takes one Step and passes the step boundary after it, until the boundary continues. A
        Step that raises a step error passes the boundary too, with the error as its failure."""
        before = file_stamps(run.workspace)
        result = await _attempt(step.take())
        retries = 0
        while True:
            if isinstance(result, StepFailed):
                fixed, cost = Decision("stop", str(result.error)), None
            else:
                fixed = checked_rule(run.workspace, step.name, step.rule(result))
                cost = step.cost(result)
            summary = summarise(run.workspace, step.name, fixed, cost, before)
            tries = retries if step.retries(result) else None
            decision = await self._boundary(run, summary, fixed, tries)
            if decision.decision == "continue" and not isinstance(result, StepFailed):
                return result
            # After a failure the fixed rule stops, so only a retry takes the Step on.
            if decision.decision != "retry" or step.retry is None:
                raise RunStopped(decision.reason)
            before = file_stamps(run.workspace)
            retries += 1
            result = await _attempt(step.retry(result, decision.note))

    async def _boundary(
        self, run: ActiveRun, summary: StepSummary, fixed: Decision, retries: int | None
    ) -> Decision:
        """The step boundary: the one place between two Steps, where the run decides to
        continue, retry or stop. It asks the Supervisor (ADR 0008) and records its decision. A
        stop ends the run with the Supervisor's reason, a retry is taken within the retry limit
        of the Step (`retries.py`); otherwise the fixed rule of the Step decides."""
        answer = await ask(self.supervise, self.settings, run, summary)
        if answer is not None and answer.decision == "stop":
            return Decision("stop", answer.reason)
        return decide(answer, summary.step, fixed, retries)

    # ------------------------------------------------------------ extraction

    async def _extraction(self, run: ActiveRun) -> None:
        workspace, status = run.workspace, run.status
        if status.source_run is not None:
            run.on_event("extraction_reused", status.source_run)
            return
        run.on_event("phase_started", "extraction")
        skill = partial(self._skill, run)
        retry = extraction_retry(run, skill)
        await self._step(run, Step("extraction_session", skill, _skill_rule, _skill_cost, retry))
        run.on_event("step_started", "propose_model")
        propose = partial(self.propose, workspace, self.reader)
        await self._step(
            run,
            Step(
                "game_model_proposal",
                propose,
                _continue,
                lambda _: _proposal_cost(workspace),
                proposal_retry(workspace, propose),
            ),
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

        return self._round(run, take, stop_at_b="B" in run.status.verify)

    def _resumed_round(self, run: ActiveRun, steering: Steering) -> Step[AnalysisResult]:
        def take() -> Awaitable[AnalysisResult]:
            session_id = _session_to_resume(run)
            session = self.resume(
                run.workspace.analysis,
                self.settings.analysis_model,
                session_id,
                steering,
                run.on_event,
            )
            return _analysis_round(run, session)

        return self._round(run, take, stop_at_b=False)

    def _repair_round(self, run: ActiveRun, note: str | None) -> Step[AnalysisResult]:
        """Resumes the session with the items that failed the output check, and the note."""

        def take() -> Awaitable[AnalysisResult]:
            status, folder = run.status, run.workspace.analysis
            session_id = _session_to_resume(run)
            failed = failed_check_items(folder)
            status.analysis_repair_rounds += 1
            ids = ", ".join(item.id for item in failed)
            run.on_event(
                "repair_started",
                f"repair {status.analysis_repair_rounds}/{MAX_REPAIR_ROUNDS}: {ids}",
            )
            model, runlog = self.settings.analysis_model, status.analysis_runlog
            session = self.repair(folder, model, session_id, failed, run.on_event, runlog, note)
            return _analysis_round(run, session)

        return self._round(run, take, stop_at_b=False)

    def _round(
        self, run: ActiveRun, take: Callable[[], Awaitable[AnalysisResult]], stop_at_b: bool
    ) -> Step[AnalysisResult]:
        """An analysis round. Its retry resumes the same session with the Supervisor's note."""
        again = round_retry(run, self.retry_round, self.settings.analysis_model, stop_at_b)

        def retry(_: object, note: str | None) -> Awaitable[AnalysisResult]:
            return _analysis_round(run, again(note))

        def has_session(_: object) -> bool:
            # A first round that raised started no session the retry can resume.
            return run.status.analysis_session_id is not None

        return Step("analysis_round", take, _round_rule, _round_cost, retry, has_session)

    def _output_check(self, run: ActiveRun, result: AnalysisResult) -> Step[AnalysisResult]:
        """The kit's validator ran at the end of the analysis round; this Step judges its exit.
        Its retry is a repair round, which ends in a new output check. Only a failed check (exit
        1) has items to repair."""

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

        async def retry(_: object, note: str | None) -> AnalysisResult:
            return await self._step(run, self._repair_round(run, note))

        def has_failed_items(checked: AnalysisResult | StepFailed) -> bool:
            return isinstance(checked, AnalysisResult) and checked.validator_exit == 1

        return Step("output_check", take, rule, lambda _: 0.0, retry, has_failed_items)


async def _attempt[T](taken: Awaitable[T]) -> T | StepFailed:
    """The result of a Step, or its failure when it raised a step error. A cancel and the errors
    of the run's own code pass through."""
    try:
        return await taken
    except (ExtractionError, SessionError) as error:
        return StepFailed(error)


def _session_to_resume(run: ActiveRun) -> str:
    session_id = run.status.analysis_session_id
    if session_id is None:
        raise AnalysisError("the run has no analysis session to continue")
    return session_id


def _continue(_: object) -> Decision:
    return CONTINUE


def _skill_rule(result: SkillResult) -> Decision:
    if result.is_error:
        return Decision("stop", result.reply or "the skill session failed")
    return CONTINUE


def _skill_cost(result: SkillResult) -> float | None:
    return result.cost_usd


def _proposal_cost(workspace: Workspace) -> float | None:
    """What the game model proposal cost, from the `work/proposal.json` it wrote."""
    if not workspace.proposal.is_file():
        return None
    cost = json.loads(workspace.proposal.read_text()).get("cost_usd")
    return cost if isinstance(cost, float | int) else None


def _round_cost(result: AnalysisResult) -> float | None:
    return result.cost_usd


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
