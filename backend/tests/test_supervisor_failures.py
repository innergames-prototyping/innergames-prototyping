"""A Supervisor that gives no decision does not break the run: the run records the cause, follows
the fixed rule of the Step and asks again at the next boundary, until the budget is used up."""

import asyncio
import json

from fake_results import PROPOSAL
from supervisor_fakes import (
    STEPS,
    FailingSupervisor,
    FakeSupervisor,
    analyse,
    failed_events,
    full_run,
    manager,
    skill,
)

from app.analysis.session import AnalysisResult
from app.claude import RecordingError, RunningCost, SupervisorAnswer, SupervisorError
from app.extraction.skill import SkillResult
from app.reader import RecordedReader
from app.run.replay import frame
from app.run.run_models import AnalysisRequest
from app.run.runs import RunManager
from app.run import supervisor as supervisor_module
from app.run.step_functions import StepFunctions
from app.settings import Settings


def test_a_failing_supervisor_does_not_break_the_run(tmp_path):
    supervisor = FailingSupervisor()
    status = full_run(manager(tmp_path, supervisor))

    assert status.state == "done"
    assert len(supervisor.turns) == 4
    assert status.supervisor_decisions == []
    assert status.supervisor_session_id == "sup-9"
    assert supervisor.turns[1].session_id == "sup-9"
    # The latest turn reported no cost, so the cost is unknown (ADR 0015).
    assert status.supervisor_cost_usd is None


def test_the_supervisor_cost_survives_a_restart_at_a_checkpoint(tmp_path):
    supervisor = FailingSupervisor()
    runs = manager(tmp_path, supervisor)

    async def wait_at_a():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest(), verify=["A"]).id
        await runs.wait()
        return run_id

    run_id = asyncio.run(wait_at_a())
    assert runs.get(run_id).state == "waiting"

    after_restart = FakeSupervisor()
    restarted = manager(tmp_path, after_restart)

    async def continue_run():
        restarted.continue_run(run_id)
        await restarted.wait()

    asyncio.run(continue_run())

    first = after_restart.turns[0]
    assert first.session_id == "sup-9"
    assert first.cost == RunningCost(None, 0.3)


def test_replay_gives_the_same_supervisor_decisions_as_the_status(tmp_path):
    runs = manager(tmp_path, FakeSupervisor({"game_model_proposal": "retry"}))
    status = full_run(runs)

    replayed = frame(status, runs.events(status.id), 1e9)

    assert len(status.supervisor_decisions) == 3
    assert replayed.supervisor_decisions == status.supervisor_decisions
    assert frame(status, runs.events(status.id), 0).supervisor_decisions == []


def test_the_default_supervisor_that_cannot_start_leaves_the_run_as_it_is(tmp_path):
    settings = Settings(tmp_path / "data", "a", "r", supervisor_model="s")
    runs = RunManager(
        settings, RecordedReader(lambda *_: PROPOSAL), StepFunctions(skill=skill, analyse=analyse)
    )
    status = full_run(runs)

    assert status.state == "done"
    assert status.supervisor_model == "s"
    assert (status.supervisor_session_id, status.supervisor_decisions) == (None, [])


def test_a_supervisor_failure_is_an_event_with_its_cause_and_no_decision(tmp_path):
    runs = manager(tmp_path, FailingSupervisor())
    status = full_run(runs)

    assert failed_events(runs, status.id) == ["the session failed"] * 4
    assert status.supervisor_decisions == []
    assert frame(status, runs.events(status.id), 1e9).supervisor_decisions == []


class FailingOnce(FakeSupervisor):
    """Answers outside its schema at the first boundary, then answers as `FakeSupervisor`."""

    async def __call__(self, turn, settings):
        if not self.turns:
            self.turns.append(turn)
            raise SupervisorError(
                "the Supervisor answered outside its schema: 'go on'",
                "sup-1",
                RunningCost(0.1, 0.1),
            )
        return await super().__call__(turn, settings)


def test_the_next_boundary_asks_the_supervisor_again_after_a_failure(tmp_path):
    supervisor = FailingOnce()
    runs = manager(tmp_path, supervisor)
    status = full_run(runs)

    assert status.state == "done"
    assert supervisor.steps == STEPS
    assert failed_events(runs, status.id) == ["the Supervisor answered outside its schema: 'go on'"]
    assert [record.step for record in status.supervisor_decisions] == STEPS[1:]


def test_after_a_failure_a_step_that_failed_ends_the_run_with_its_error(tmp_path):
    async def failing_skill(ws, settings, on_event):
        return SkillResult("The PDF is empty.", 0.2, is_error=True)

    runs = manager(tmp_path, FailingSupervisor(), skill=failing_skill)
    status = full_run(runs)

    assert (status.state, status.error) == ("failed", "The PDF is empty.")
    assert failed_events(runs, status.id) == ["the session failed"]


def test_after_a_failure_a_failed_output_check_gets_its_repair_rounds(tmp_path):
    exits = iter([1, 1, 0])

    async def check_fails(results, folder, model, timings, focus, on_event, stop_at_b=False):
        check = {"items": [{"id": "M7", "level": "FAIL", "message": "not snake_case"}]}
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "check.json").write_text(json.dumps(check))
        return AnalysisResult("sid", "Analysed.", 2.0, False, "RUNLOG", next(exits))

    async def fix(resumed, fix):
        return AnalysisResult("sid", "Repaired.", 3.0, False, "RUNLOG", next(exits))

    supervisor = FailingSupervisor()
    runs = RunManager(
        Settings(tmp_path / "data", "a", "r"),
        RecordedReader(lambda *_: PROPOSAL),
        StepFunctions(skill=skill, analyse=check_fails, fix=fix, supervise=supervisor),
    )
    status = full_run(runs)

    assert status.state == "done"
    repairs = [event.text for event in runs.events(status.id) if event.kind == "repair_started"]
    assert repairs == ["repair 1/2: M7", "repair 2/2: M7"]
    assert len(failed_events(runs, status.id)) == len(supervisor.turns) == 8


class CostlySupervisor(FakeSupervisor):
    """Reports a running total of $2.10 at its first turn: the budget of the run is used up."""

    async def __call__(self, turn, settings):
        answer = await super().__call__(turn, settings)
        return SupervisorAnswer(
            answer.decision, answer.reason, None, "sup-1", RunningCost(2.1, 2.1)
        )


BUDGET_USED = "the Supervisor used up its budget of $2 for the run"


def test_a_supervisor_that_used_up_the_budget_is_not_asked_again(tmp_path):
    supervisor = CostlySupervisor()
    runs = manager(tmp_path, supervisor)
    status = full_run(runs)

    assert status.state == "done"
    assert supervisor.steps == ["extraction_session"]
    assert failed_events(runs, status.id) == [BUDGET_USED] * 3
    assert status.supervisor_cost_usd == 2.1


class OverBudget(FakeSupervisor):
    """Hits the budget at its first turn without saying what it cost."""

    async def __call__(self, turn, settings):
        self.turns.append(turn)
        error = SupervisorError(
            "the session failed (error_max_budget_usd)", "sup-1", turn.cost.after(None), True
        )
        raise error


def test_a_turn_that_hit_the_budget_with_an_unknown_cost_ends_the_supervisor(tmp_path):
    supervisor = OverBudget()
    runs = manager(tmp_path, supervisor)

    async def wait_at_a():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest(), verify=["A"]).id
        await runs.wait()
        return run_id

    run_id = asyncio.run(wait_at_a())
    after_restart = FakeSupervisor()
    restarted = manager(tmp_path, after_restart)

    async def continue_run():
        restarted.continue_run(run_id)
        await restarted.wait()

    asyncio.run(continue_run())

    status = restarted.get(run_id)
    assert status.state == "done"
    assert len(supervisor.turns) == 1
    assert after_restart.turns == []
    assert failed_events(restarted, run_id) == [
        "the session failed (error_max_budget_usd)",
        *[BUDGET_USED] * 3,
    ]


def test_a_supervisor_that_cannot_read_its_brief_falls_back_to_the_fixed_rule(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(supervisor_module, "SYSTEM_PROMPT", tmp_path / "missing.md")
    runs = manager(tmp_path, supervisor_module.supervise)
    status = full_run(runs)

    assert status.state == "done"
    assert failed_events(runs, status.id)[0].startswith(
        "the Supervisor failed: FileNotFoundError: "
    )


def test_a_recording_error_of_the_supervisor_falls_back_to_the_fixed_rule(tmp_path):
    async def cannot_record(turn, settings):
        raise RecordingError("the recording cannot start: disk full")

    runs = manager(tmp_path, cannot_record)
    status = full_run(runs)

    assert status.state == "done"
    assert failed_events(runs, status.id)[0] == (
        "the Supervisor failed: RecordingError: the recording cannot start: disk full"
    )
    assert status.supervisor_cost_usd is None
