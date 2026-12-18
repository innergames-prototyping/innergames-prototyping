"""The Supervisor at checkpoints A and B (ADR 0008): it decides before a checkpoint as at any
other step boundary, the waiting run shows its last reason, and it learns what the person changed
when the run continues."""

import asyncio

import pytest
from fake_results import PROPOSAL, write_results
from fastapi.testclient import TestClient
from supervisor_fakes import FakeSupervisor
from test_supervisor_retry import ScriptedSupervisor

from app.analysis.session import AnalysisResult, Steering
from app.extraction.skill import SkillResult
from app.main import create_app
from app.reader import RecordedReader
from app.run.run_models import AnalysisRequest, CheckpointASteering
from app.run.runs import RunManager
from app.run.step_functions import StepFunctions
from app.settings import Settings


async def skill(ws, settings, on_event):
    write_results(ws)
    return SkillResult("Extracted.", 0.5, is_error=False)


class FakeAnalysis:
    """Stops at B when the run asks it to, and records whether it was asked."""

    def __init__(self):
        self.stop_at_b: list[bool] = []

    async def analyse(self, results, folder, model, timings, focus, on_event, stop_at_b=False):
        self.stop_at_b.append(stop_at_b)
        if stop_at_b:
            return AnalysisResult("sid", "CHECKPOINT B", 1.0, False, None, None, True)
        return AnalysisResult("sid", "Done", 3.0, False, "RUNLOG: x", 0)

    async def resume(self, resumed, steering):
        return AnalysisResult(resumed.session_id, "Done", 3.0, False, "RUNLOG: x", 0)


def manager(tmp_path, supervisor, analysis=None):
    analysis = analysis or FakeAnalysis()
    settings = Settings(tmp_path / "data", "a", "r", supervisor_model="s")
    return RunManager(
        settings,
        RecordedReader(lambda *_: PROPOSAL),
        StepFunctions(
            skill=skill, analyse=analysis.analyse, resume=analysis.resume, supervise=supervisor
        ),
    )


def wait_at(runs, verify):
    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest(), verify).id
        await runs.wait()
        return run_id

    return asyncio.run(scenario())


def continue_at(runs, run_id, steering=None):
    async def scenario():
        runs.continue_run(run_id, steering)
        await runs.wait()
        return runs.get(run_id)

    return asyncio.run(scenario())


def api_status(runs, run_id):
    with TestClient(create_app(runs.settings, runs)) as client:
        return client.get(f"/api/v1/runs/{run_id}").json()


@pytest.mark.parametrize(
    ("verify", "checkpoint", "last_step", "reason"),
    [
        (["A"], "A", "game_model_proposal", "game_model_proposal looks 2"),
        (["B"], "B", "analysis_round", "analysis_round looks 3"),
    ],
)
def test_a_waiting_run_shows_the_supervisors_last_reason(
    tmp_path, verify, checkpoint, last_step, reason
):
    runs = manager(tmp_path, FakeSupervisor())
    run_id = wait_at(runs, verify)

    body = api_status(runs, run_id)

    assert (body["state"], body["checkpoint"]) == ("waiting", checkpoint)
    last = body["supervisor_decisions"][-1]
    assert (last["step"], last["decision"], last["reason"]) == (last_step, "continue", reason)


def test_after_checkpoint_a_the_next_summary_names_the_replaced_files(tmp_path):
    supervisor = FakeSupervisor()
    runs = manager(tmp_path, supervisor)
    run_id = wait_at(runs, ["A"])

    status = continue_at(runs, run_id, CheckpointASteering(rules=b"Corrected rules"))

    assert status.state == "done"
    first, check = (turn.summary for turn in supervisor.turns[2:])
    assert first.step == "analysis_round"
    assert first.steering == ["checkpoint A: the person replaced results/rules.md"]
    assert "- checkpoint A: the person replaced results/rules.md" in first.prompt()
    assert check.steering == []
    assert "Steering" not in check.prompt()


def test_after_checkpoint_a_without_changes_the_summary_says_so(tmp_path):
    supervisor = FakeSupervisor()
    runs = manager(tmp_path, supervisor)
    run_id = wait_at(runs, ["A"])

    continue_at(runs, run_id)

    assert supervisor.turns[2].summary.steering == [
        "checkpoint A: the person approved the files as they were"
    ]


def test_after_checkpoint_b_the_next_summary_holds_numbers_answers_and_note(tmp_path):
    supervisor = FakeSupervisor()
    runs = manager(tmp_path, supervisor)
    run_id = wait_at(runs, ["B"])
    steering = Steering(
        timings={"schema": "timings_v1", "categories": {"move": {"min_s": 5}}},
        focus={"schema": "focus_v1", "items": ["end game"]},
        answers=("Yes, two players", "No"),
        note="Use the short rule",
    )

    status = continue_at(runs, run_id, steering)

    assert status.state == "done"
    resumed = supervisor.turns[3].summary
    assert resumed.step == "analysis_round"
    assert resumed.steering == [
        'checkpoint B: new timings: {"schema": "timings_v1", "categories": {"move": {"min_s": 5}}}',
        'checkpoint B: new focus: {"schema": "focus_v1", "items": ["end game"]}',
        "checkpoint B: answer to a designer question: Yes, two players",
        "checkpoint B: answer to a designer question: No",
        "checkpoint B: note: Use the short rule",
    ]
    assert "Steering by the person:" in resumed.prompt()
    assert supervisor.turns[4].summary.steering == []


def test_after_checkpoint_b_without_changes_the_summary_says_so(tmp_path):
    supervisor = FakeSupervisor()
    runs = manager(tmp_path, supervisor)
    run_id = wait_at(runs, ["B"])

    continue_at(runs, run_id)

    assert supervisor.turns[3].summary.steering == [
        "checkpoint B: the person approved the files as they were"
    ]


def test_a_run_waiting_at_b_resumes_the_stored_supervisor_session_after_a_restart(tmp_path):
    runs = manager(tmp_path, FakeSupervisor())
    run_id = wait_at(runs, ["B"])
    assert runs.get(run_id).supervisor_session_id == "sup-1"

    after_restart = FakeSupervisor()
    status = continue_at(manager(tmp_path, after_restart), run_id)

    assert status.state == "done"
    assert [turn.session_id for turn in after_restart.turns] == ["sup-1", "sup-1"]
    assert after_restart.turns[0].summary.steering == [
        "checkpoint B: the person approved the files as they were"
    ]


class StuckSupervisor:
    """Never answers: as a Supervisor session that is still deciding."""

    def __init__(self):
        self.asked = asyncio.Event()

    async def __call__(self, turn, settings):
        self.asked.set()
        await asyncio.Event().wait()


def test_cancel_ends_a_run_while_the_supervisor_decides(tmp_path):
    supervisor = StuckSupervisor()
    analysis = FakeAnalysis()
    runs = manager(tmp_path, supervisor, analysis)

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest()).id
        await asyncio.wait_for(supervisor.asked.wait(), 5)
        runs.cancel(run_id)
        await asyncio.wait_for(runs.wait(), 5)
        return runs.get(run_id), runs.events(run_id)

    status, events = asyncio.run(scenario())

    assert status.state == "cancelled"
    assert events[-1].kind == "run_cancelled"
    assert analysis.stop_at_b == []
    # The turn that did not end did not say what it cost (ADR 0015).
    assert status.supervisor_cost_usd is None


@pytest.mark.parametrize("answer", ["continue", "retry", "stop"])
def test_a_run_without_verify_never_waits_whatever_the_supervisor_answers(tmp_path, answer):
    analysis = FakeAnalysis()
    supervisor = FakeSupervisor(
        dict.fromkeys(
            ["extraction_session", "game_model_proposal", "analysis_round", "output_check"],
            answer,
        )
    )
    runs = manager(tmp_path, supervisor, analysis)

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest()).id
        await runs.wait()
        return runs.get(run_id), runs.events(run_id)

    status, events = asyncio.run(scenario())

    assert status.state in ("done", "failed")
    assert status.checkpoint is None
    assert "checkpoint_reached" not in [event.kind for event in events]
    assert True not in analysis.stop_at_b


def test_the_largest_analysis_cost_survives_checkpoint_b_after_a_retry_without_a_cost(tmp_path):
    class RetriedBeforeB(FakeAnalysis):
        async def analyse(self, results, folder, model, timings, focus, on_event, stop_at_b=False):
            return AnalysisResult("sid", "CHECKPOINT B", 1.5, False, None, None, True)

        async def fix(self, resumed, fix):
            return AnalysisResult("sid", "CHECKPOINT B", None, False, None, None, True)

        async def resume(self, resumed, steering):
            return AnalysisResult("sid", "Done", 0.8, False, "RUNLOG: x", 0)

    analysis = RetriedBeforeB()
    settings = Settings(tmp_path / "data", "a", "r", supervisor_model="s")
    functions = StepFunctions(
        skill=skill,
        analyse=analysis.analyse,
        fix=analysis.fix,
        resume=analysis.resume,
        supervise=ScriptedSupervisor({"analysis_round": ["retry"]}),
    )
    runs = RunManager(settings, RecordedReader(lambda *_: PROPOSAL), functions)
    run_id = wait_at(runs, ["B"])
    assert runs.get(run_id).analysis_cost_usd is None

    # A restart at B must not lose the largest total either.
    restarted = RunManager(settings, RecordedReader(lambda *_: PROPOSAL), functions)
    status = continue_at(restarted, run_id)

    assert status.state == "done"
    assert status.analysis_cost_usd == 1.5
