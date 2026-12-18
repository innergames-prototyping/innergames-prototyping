"""Retries at the step boundary (ADR 0008): the retry limit of each Step, which the run code
enforces whatever the Supervisor answers, and how a retry sets the first try aside."""

import shutil
from collections.abc import Awaitable, Callable
from pathlib import Path

from ..analysis.kit import AnalysisError
from ..analysis.repair import MAX_REPAIR_ROUNDS
from ..analysis.session import AnalysisResult
from ..claude import SupervisorAnswer
from ..extraction.models import GameModel
from ..extraction.skill import SkillResult
from ..workspace import Workspace
from .run_models import StepName
from .step_types import ActiveRun, Decision, RetryRoundFunction, StepFailed

RETRY_LIMITS: dict[StepName, int] = {
    "extraction_session": 1,
    "game_model_proposal": 1,
    "analysis_round": 1,
    "output_check": MAX_REPAIR_ROUNDS,
}
"""How many times the run takes a Step again when the Supervisor answers retry. A Step that is
not here follows its fixed rule. The retry of the output check is a repair round."""


def decide(
    answer: SupervisorAnswer | None, step: StepName, fixed: Decision, retries: int | None
) -> Decision:
    """What the run does after `step`, which it already retried `retries` times: a retry the
    Supervisor asks for within the retry limit of the Step, a stop past the limit, else the
    fixed rule. `retries` is None when a retry does not fit the result of the Step."""
    limit = RETRY_LIMITS.get(step)
    if answer is None or answer.decision != "retry" or limit is None or retries is None:
        return fixed
    if retries >= limit:
        return Decision(
            "stop",
            f"{step} reached its retry limit of {limit}, and the Supervisor asked for another "
            f"retry: {answer.reason}",
        )
    return Decision("retry", answer.reason, answer.note)


def set_aside(workspace: Workspace, path: Path) -> None:
    """Moves `path`, a file or folder in `work/`, to `work/earlier/`, so that the retried Step
    starts without it. Its cost still counts (`cost.py`)."""
    if not path.exists():
        return
    target = workspace.earlier_try(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(path, target)


def extraction_retry(
    run: ActiveRun, take: Callable[[], Awaitable[SkillResult]]
) -> Callable[[SkillResult | StepFailed, str | None], Awaitable[SkillResult]]:
    """The retry of the extraction session: starts it again with the same prompt, without the
    Supervisor's note, as the extraction skill's own test runs do. The first session is set
    aside: its folder, and the results it copied out of it. Both sessions count in the cost."""

    async def retry(first: SkillResult | StepFailed, _: str | None) -> SkillResult:
        workspace = run.workspace
        set_aside(workspace, workspace.skill)
        for result in (workspace.rules, workspace.components):
            result.unlink(missing_ok=True)
        # A second session that raises reports no cost, so the sum is unknown (ADR 0015).
        run.status.agent_cost_usd = None
        second = await take()
        first_cost = None if isinstance(first, StepFailed) else first.cost_usd
        if first_cost is None or second.cost_usd is None:
            run.status.agent_cost_usd = None
        else:
            run.status.agent_cost_usd = first_cost + second.cost_usd
        return second

    return retry


def proposal_retry(
    workspace: Workspace, take: Callable[[], Awaitable[GameModel]]
) -> Callable[[GameModel | StepFailed, str | None], Awaitable[GameModel]]:
    """The retry of the game model proposal: runs it again, with the first proposal's cost file
    set aside."""

    async def retry(_: GameModel | StepFailed, __: str | None) -> GameModel:
        set_aside(workspace, workspace.proposal)
        return await take()

    return retry


def round_retry(
    run: ActiveRun, again: RetryRoundFunction, model: str, stop_at_b: bool
) -> Callable[[str | None], Awaitable[AnalysisResult]]:
    """The retry of an analysis round: resumes the session of the run with the Supervisor's note.
    A round that may stop at checkpoint B may stop there again."""

    def retry(note: str | None) -> Awaitable[AnalysisResult]:
        status = run.status
        session_id = status.analysis_session_id
        if session_id is None:
            raise AnalysisError("the run has no analysis session to continue")
        folder, runlog = run.workspace.analysis, status.analysis_runlog
        return again(folder, model, session_id, note, stop_at_b, run.on_event, runlog)

    return retry
