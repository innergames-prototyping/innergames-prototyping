"""A Step that fails by raising goes to the step boundary with its error in the summary, as a Step
whose fixed checks fail does (spec #245): the fixed rule stops the run with the error, and the
Supervisor can ask for a retry within the limit of the Step."""

import asyncio

import pytest
from fake_results import PROPOSAL
from test_supervisor_retry import ScriptedSupervisor, Skill, analyse

from app.analysis.kit import AnalysisError
from app.analysis.session import AnalysisResult
from app.claude import SessionError
from app.reader import RecordedReader
from app.run.run_models import AnalysisRequest
from app.run.runs import RunManager
from app.run.step_functions import StepFunctions
from app.settings import Settings


def run(tmp_path, supervisor, skill=None, reader=None, analysis=analyse, fix=None):
    settings = Settings(tmp_path / "data", "a", "r", supervisor_model="s")
    extras = {} if fix is None else {"fix": fix}
    runs = RunManager(
        settings,
        reader or RecordedReader(lambda *_: PROPOSAL),
        StepFunctions(skill=skill or Skill(), analyse=analysis, supervise=supervisor, **extras),
    )

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest()).id
        await runs.wait()
        return runs.get(run_id)

    return asyncio.run(scenario())


class RaisesOnce(Skill):
    """A skill session that ends without a result the first time."""

    async def __call__(self, ws, settings, on_event):
        if self.sessions == 0:
            ws.skill.mkdir(parents=True)
            self.sessions += 1
            raise SessionError("the session ended without a result")
        return await super().__call__(ws, settings, on_event)


def test_a_step_that_raises_goes_to_the_supervisor_with_its_error(tmp_path):
    supervisor = ScriptedSupervisor({})
    status = run(tmp_path, supervisor, skill=RaisesOnce())

    assert (status.state, status.error) == ("failed", "the session ended without a result")
    [summary] = [turn.summary for turn in supervisor.turns]
    assert summary.step == "extraction_session"
    assert summary.outcome == "the fixed rule says stop: the session ended without a result"
    assert summary.cost_usd is None


def test_the_supervisor_can_retry_a_step_that_raised(tmp_path):
    supervisor = ScriptedSupervisor({"extraction_session": ["retry"]})
    skill = RaisesOnce()
    status = run(tmp_path, supervisor, skill=skill)

    assert status.state == "done"
    assert skill.sessions == 2
    assert supervisor.steps[:3] == [
        "extraction_session",
        "extraction_session",
        "game_model_proposal",
    ]
    # The first session reported no cost, so the cost of the extraction is unknown (ADR 0015).
    assert status.agent_cost_usd is None


def test_a_game_model_proposal_that_is_not_valid_is_tried_once_more(tmp_path):
    answers = iter([{"no": "model"}, {"no": "model"}, PROPOSAL])
    reader = RecordedReader(lambda *_: next(answers))
    supervisor = ScriptedSupervisor({"game_model_proposal": ["retry"]})
    status = run(tmp_path, supervisor, reader=reader)

    assert status.state == "done"
    assert len(reader.calls) == 3
    first = supervisor.turns[1].summary
    assert first.step == "game_model_proposal"
    assert first.outcome.startswith(
        "the fixed rule says stop: the model proposal is not valid after two tries"
    )


def test_a_first_analysis_round_that_raises_has_no_session_to_retry(tmp_path):
    retried = []

    async def raises(*args, **kwargs):
        raise SessionError("the session ended without a result")

    async def fix(*args):
        retried.append(args)
        return AnalysisResult("sid", "Analysed.", 2.0, False, "RUNLOG", 0)

    supervisor = ScriptedSupervisor({"analysis_round": ["retry"]})
    status = run(tmp_path, supervisor, analysis=raises, fix=fix)

    assert (status.state, status.error) == ("failed", "the session ended without a result")
    assert retried == []
    assert status.analysis_cost_usd is None


def test_a_cancel_while_a_step_runs_still_cancels_the_run(tmp_path):
    started = asyncio.Event()

    class Hangs(Skill):
        async def __call__(self, ws, settings, on_event):
            started.set()
            await asyncio.Event().wait()

    supervisor = ScriptedSupervisor({})
    settings = Settings(tmp_path / "data", "a", "r", supervisor_model="s")
    runs = RunManager(
        settings,
        RecordedReader(lambda *_: PROPOSAL),
        StepFunctions(skill=Hangs(), supervise=supervisor),
    )

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest()).id
        await started.wait()
        runs.cancel(run_id)
        await runs.wait()
        return runs.get(run_id)

    status = asyncio.run(scenario())

    assert status.state == "cancelled"
    assert supervisor.turns == []


def test_an_analysis_error_of_a_round_goes_to_the_supervisor(tmp_path):
    async def no_kit(*args, **kwargs):
        raise AnalysisError("the analysis kit is missing")

    supervisor = ScriptedSupervisor({})
    status = run(tmp_path, supervisor, analysis=no_kit)

    assert (status.state, status.error) == ("failed", "the analysis kit is missing")
    last = supervisor.turns[-1].summary
    assert last.step == "analysis_round"
    assert last.outcome == "the fixed rule says stop: the analysis kit is missing"


def failed_check(check_json):
    async def analysis(results, analysis_folder, *args):
        (analysis_folder / "out").mkdir(parents=True, exist_ok=True)
        if check_json is not None:
            (analysis_folder / "check.json").write_text(check_json)
        return AnalysisResult("sid", "Analysed.", 2.0, False, "RUNLOG", 1)

    return analysis


def test_a_failed_output_check_without_a_readable_check_json_goes_to_the_supervisor(tmp_path):
    async def fix(*args):
        raise AssertionError("no repair round without FAIL items")

    supervisor = ScriptedSupervisor({})
    status = run(tmp_path, supervisor, analysis=failed_check(None), fix=fix)

    error = "the output check failed without a readable check.json"
    assert (status.state, status.error) == ("failed", error)
    last = supervisor.turns[-1].summary
    assert last.step == "output_check"
    assert last.outcome == f"the fixed rule says stop: {error}"


def test_the_reader_calls_of_a_proposal_that_was_not_valid_still_count(tmp_path):
    answers = iter([{"no": "model"}, {"no": "model"}, PROPOSAL])
    reader = RecordedReader(lambda *_: next(answers))
    supervisor = ScriptedSupervisor({"game_model_proposal": ["retry"]})
    status = run(tmp_path, supervisor, reader=reader)

    assert status.state == "done"
    # The skill's reader call, and three proposal calls of $0.001.
    assert status.reads_cost_usd == pytest.approx(0.25 + 3 * 0.001)


def test_a_retried_proposal_that_fails_leaves_no_game_model_of_the_first_try(tmp_path):
    answers = iter([PROPOSAL, {"no": "model"}, {"no": "model"}])
    reader = RecordedReader(lambda *_: next(answers))
    supervisor = ScriptedSupervisor({"game_model_proposal": ["retry"]})
    status = run(tmp_path, supervisor, reader=reader)

    assert status.state == "failed"
    retried = supervisor.turns[2].summary
    assert retried.step == "game_model_proposal"
    assert retried.checks == ["results/game_model_v1.json: missing"]
    assert "results/game_model_v1.json" not in status.results
