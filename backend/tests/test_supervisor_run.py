"""A run asks the Supervisor after every Step (ADR 0008) and records each decision in its events
and status. A stop ends the run; for the other answers the run follows its fixed rule."""

import asyncio
import json

import pytest
from fake_results import PROPOSAL, write_results
from fastapi.testclient import TestClient

from app.analysis.session import AnalysisResult
from app.claude import RunningCost, SupervisorAnswer, SupervisorError
from app.extraction.skill import SkillResult
from app.main import create_app
from app.reader import RecordedReader
from app.run.replay import frame
from app.run.run_models import AnalysisRequest
from app.run.runs import RunManager
from app.run.supervisor import SupervisorTurn
from app.settings import Settings


class FakeSupervisor:
    """Answers `decisions[step]` (default continue) and records every turn it got. Each turn
    adds $0.10 to the session's running total."""

    def __init__(self, decisions=None):
        self.decisions = decisions or {}
        self.turns: list[SupervisorTurn] = []

    async def __call__(self, turn, settings):
        self.turns.append(turn)
        total = round(0.1 * len(self.turns), 2)
        decision = self.decisions.get(turn.summary.step, "continue")
        reason = f"{turn.summary.step} looks {len(self.turns)}"
        return SupervisorAnswer(decision, reason, None, "sup-1", RunningCost(total, total))

    @property
    def steps(self):
        return [turn.summary.step for turn in self.turns]


async def skill(ws, settings, on_event):
    write_results(ws)
    return SkillResult("Extracted.", 0.5, is_error=False)


async def analyse(results, folder, model, timings, focus, on_event, stop_at_b=False):
    (folder / "out").mkdir(parents=True, exist_ok=True)
    (folder / "out" / "REPORT.md").write_text("# Report")
    return AnalysisResult("sid", "Analysed.", 2.0, False, "RUNLOG: phases=9", 0)


def manager(tmp_path, supervisor, skill=skill, analyse=analyse):
    settings = Settings(tmp_path / "data", "a", "r", supervisor_model="s")
    return RunManager(
        settings,
        RecordedReader(lambda *_: PROPOSAL),
        skill,
        analyse=analyse,
        supervise=supervisor,
    )


def full_run(runs):
    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest()).id
        await runs.wait()
        return runs.get(run_id)

    return asyncio.run(scenario())


STEPS = ["extraction_session", "game_model_proposal", "analysis_round", "output_check"]


def test_a_full_run_asks_the_supervisor_once_after_each_step_in_one_session(tmp_path):
    supervisor = FakeSupervisor()
    status = full_run(manager(tmp_path, supervisor))

    assert status.state == "done"
    assert supervisor.steps == STEPS
    assert [turn.session_id for turn in supervisor.turns] == [None, "sup-1", "sup-1", "sup-1"]


def test_each_decision_is_an_event_and_in_the_status_the_api_returns(tmp_path):
    runs = manager(tmp_path, FakeSupervisor())
    status = full_run(runs)

    texts = [event.text for event in runs.events(status.id) if event.kind == "supervisor_decision"]
    assert texts == [
        "extraction_session: continue: extraction_session looks 1",
        "game_model_proposal: continue: game_model_proposal looks 2",
        "analysis_round: continue: analysis_round looks 3",
        "output_check: continue: output_check looks 4",
    ]
    with TestClient(create_app(runs.settings, runs)) as client:
        body = client.get(f"/api/v1/runs/{status.id}").json()
    assert [(d["step"], d["decision"]) for d in body["supervisor_decisions"]] == [
        (step, "continue") for step in STEPS
    ]
    assert body["supervisor_decisions"][0]["reason"] == "extraction_session looks 1"
    assert body["supervisor_decisions"][0]["at"]
    assert body["supervisor_session_id"] == "sup-1"
    assert body["supervisor_model"] == "s"
    assert body["supervisor_cost_usd"] == 0.4
    on_disk = json.loads(runs.workspace(status.id).status_file.read_text())
    assert on_disk["supervisor_decisions"] == body["supervisor_decisions"]


def test_the_summary_holds_the_step_its_outcome_checks_cost_and_files(tmp_path):
    supervisor = FakeSupervisor()
    full_run(manager(tmp_path, supervisor))
    extraction, proposal, analysis_round, output_check = (turn.summary for turn in supervisor.turns)

    assert extraction.outcome == "it passed the fixed checks"
    assert extraction.checks == [
        "results/rules.md: exists",
        "results/components.json: exists, parses as JSON",
    ]
    assert extraction.cost_usd == 0.5
    assert extraction.files == ["results/components.json", "results/rules.md"]
    assert proposal.checks == ["results/game_model_v1.json: exists, parses as JSON"]
    assert proposal.files == ["results/game_model_v1.json", "work/proposal.json"]
    assert proposal.cost_usd == 0.001
    assert analysis_round.cost_usd == 2.0
    assert "analysis/out/REPORT.md" in analysis_round.files
    assert output_check.files == []
    prompt = extraction.prompt()
    assert "Step: extraction_session" in prompt
    assert "- results/components.json: exists, parses as JSON" in prompt
    assert "Cost: $0.50" in prompt
    assert "- results/rules.md" in prompt


def test_a_failed_step_goes_to_the_supervisor_with_its_failure(tmp_path):
    async def failing_skill(ws, settings, on_event):
        return SkillResult("The PDF is empty.", 0.2, is_error=True)

    supervisor = FakeSupervisor()
    status = full_run(manager(tmp_path, supervisor, skill=failing_skill))

    assert (status.state, status.error) == ("failed", "The PDF is empty.")
    [summary] = [turn.summary for turn in supervisor.turns]
    assert summary.outcome == "the fixed rule says stop: The PDF is empty."
    assert summary.checks == ["results/rules.md: missing", "results/components.json: missing"]


@pytest.mark.parametrize(
    "broken, error",
    [
        ("missing", "results/components.json: missing"),
        ("unparseable", "results/components.json: exists, does not parse as JSON"),
    ],
)
def test_a_step_that_fails_its_fixed_checks_stops_by_the_fixed_rule(tmp_path, broken, error):
    async def broken_skill(ws, settings, on_event):
        write_results(ws)
        if broken == "missing":
            ws.components.unlink()
        else:
            ws.components.write_text("{not json")
        return SkillResult("Extracted.", 0.5, is_error=False)

    supervisor = FakeSupervisor()
    status = full_run(manager(tmp_path, supervisor, skill=broken_skill))

    assert (status.state, status.error) == ("failed", error)
    [summary] = [turn.summary for turn in supervisor.turns]
    assert summary.outcome == f"the fixed rule says stop: {error}"


def test_the_output_check_follows_its_fixed_rule_when_the_supervisor_answers_retry(tmp_path):
    supervisor = FakeSupervisor({"output_check": "retry"})
    status = full_run(manager(tmp_path, supervisor))

    assert status.state == "done"
    assert supervisor.steps == STEPS
    assert status.supervisor_decisions[-1].decision == "retry"


@pytest.mark.parametrize("stopped_at", range(len(STEPS)))
def test_a_supervisor_stop_after_a_step_that_passed_ends_the_run_as_failed(tmp_path, stopped_at):
    step = STEPS[stopped_at]
    supervisor = FakeSupervisor({step: "stop"})
    runs = manager(tmp_path, supervisor)
    status = full_run(runs)

    assert supervisor.turns[stopped_at].summary.outcome == "it passed the fixed checks"
    assert (status.state, status.error) == ("failed", f"{step} looks {stopped_at + 1}")
    # No Step starts after the stop, so the Supervisor hears of no later Step.
    assert supervisor.steps == STEPS[: stopped_at + 1]
    kinds = [event.kind for event in runs.events(status.id)]
    assert kinds[-1] == "run_failed"
    with TestClient(create_app(runs.settings, runs)) as client:
        body = client.get(f"/api/v1/runs/{status.id}").json()
    assert (body["state"], body["error"]) == ("failed", f"{step} looks {stopped_at + 1}")


def test_a_supervisor_stop_before_the_analysis_starts_no_analysis_round(tmp_path):
    rounds = []

    async def counted(*args, **kwargs):
        rounds.append(args)
        return await analyse(*args, **kwargs)

    supervisor = FakeSupervisor({"game_model_proposal": "stop"})
    runs = manager(tmp_path, supervisor, analyse=counted)
    status = full_run(runs)

    assert status.state == "failed"
    assert rounds == []
    assert ("phase_started", "analysis") not in [
        (event.kind, event.text) for event in runs.events(status.id)
    ]


def test_a_supervisor_stop_wins_over_a_repair_round_of_the_fixed_rule(tmp_path):
    repairs = []

    async def failing_check(results, folder, model, timings, focus, on_event, stop_at_b=False):
        check = {"items": [{"id": "M7", "level": "FAIL", "message": "not snake_case"}]}
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "check.json").write_text(json.dumps(check))
        return AnalysisResult("sid", "Analysed.", 2.0, False, "RUNLOG", 1)

    async def repair(*args):
        repairs.append(args)
        return AnalysisResult("sid", "Repaired.", 3.0, False, "RUNLOG", 0)

    supervisor = FakeSupervisor({"output_check": "stop"})
    settings = Settings(tmp_path / "data", "a", "r")
    runs = RunManager(
        settings,
        RecordedReader(lambda *_: PROPOSAL),
        skill,
        analyse=failing_check,
        repair=repair,
        supervise=supervisor,
    )
    status = full_run(runs)

    assert (status.state, status.error) == ("failed", "output_check looks 4")
    assert repairs == []
    assert supervisor.steps == STEPS


def test_a_failed_output_check_asks_the_supervisor_after_the_repair_round(tmp_path):
    exits = iter([1, 0])

    async def check_once(results, folder, model, timings, focus, on_event, stop_at_b=False):
        check = {"items": [{"id": "M7", "level": "FAIL", "message": "not snake_case"}]}
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "check.json").write_text(json.dumps(check))
        return AnalysisResult("sid", "Analysed.", 2.0, False, "RUNLOG", next(exits))

    async def repair(folder, model, session_id, failed, on_event, runlog, note):
        return AnalysisResult("sid", "Repaired.", 3.0, False, "RUNLOG", next(exits))

    supervisor = FakeSupervisor()
    settings = Settings(tmp_path / "data", "a", "r")
    runs = RunManager(
        settings,
        RecordedReader(lambda *_: PROPOSAL),
        skill,
        analyse=check_once,
        repair=repair,
        supervise=supervisor,
    )
    status = full_run(runs)

    assert status.state == "done"
    assert supervisor.steps == [*STEPS, "analysis_round", "output_check"]
    assert supervisor.turns[3].summary.outcome == (
        "the fixed rule says retry: the output check failed"
    )


class FailingSupervisor:
    """Gives no decision: as a session that reported $0.30 and then crashed."""

    def __init__(self):
        self.turns: list[SupervisorTurn] = []

    async def __call__(self, turn, settings):
        self.turns.append(turn)
        raise SupervisorError("the session failed", "sup-9", turn.cost.after(0.3).after(None))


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
    runs = RunManager(settings, RecordedReader(lambda *_: PROPOSAL), skill, analyse=analyse)
    status = full_run(runs)

    assert status.state == "done"
    assert status.supervisor_model == "s"
    assert (status.supervisor_session_id, status.supervisor_decisions) == (None, [])


def failed_events(runs, run_id):
    return [event.text for event in runs.events(run_id) if event.kind == "supervisor_failed"]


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

    async def repair(folder, model, session_id, failed, on_event, runlog, note):
        return AnalysisResult("sid", "Repaired.", 3.0, False, "RUNLOG", next(exits))

    supervisor = FailingSupervisor()
    runs = RunManager(
        Settings(tmp_path / "data", "a", "r"),
        RecordedReader(lambda *_: PROPOSAL),
        skill,
        analyse=check_fails,
        repair=repair,
        supervise=supervisor,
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


def run_to_end(runs, start):
    async def scenario():
        run_id = start(runs).id
        await runs.wait()
        return runs.get(run_id)

    return asyncio.run(scenario())


def test_an_analysis_only_run_asks_after_each_round_and_names_its_source_run(tmp_path):
    source = full_run(manager(tmp_path, FakeSupervisor()))
    supervisor = FakeSupervisor()
    runs = manager(tmp_path, supervisor)

    status = run_to_end(runs, lambda runs: runs.start_analysis(source.id, AnalysisRequest()))

    assert status.state == "done"
    assert supervisor.steps == ["analysis_round", "output_check"]
    first, second = (turn.summary for turn in supervisor.turns)
    assert first.source_run == source.id
    assert f"Source run: {source.id}" in first.prompt()
    assert "Source run" not in second.prompt()


def test_an_extraction_only_run_asks_after_the_extraction_and_the_proposal(tmp_path):
    supervisor = FakeSupervisor()
    runs = manager(tmp_path, supervisor)

    status = run_to_end(runs, lambda runs: runs.start({"a.png": b"x"}))

    assert status.state == "done"
    assert supervisor.steps == ["extraction_session", "game_model_proposal"]
    assert all(turn.summary.source_run is None for turn in supervisor.turns)
    assert "Source run" not in supervisor.turns[0].summary.prompt()


def test_a_run_that_reuses_an_extraction_has_no_extraction_boundary(tmp_path):
    source = full_run(manager(tmp_path, FakeSupervisor()))
    supervisor = FakeSupervisor()
    runs = manager(tmp_path, supervisor)

    status = full_run(runs)

    assert (status.state, status.source_run) == ("done", source.id)
    assert supervisor.steps == ["analysis_round", "output_check"]
    assert [turn.summary.source_run for turn in supervisor.turns] == [source.id, None]
    assert [turn.session_id for turn in supervisor.turns] == [None, "sup-1"]


def test_the_source_run_is_named_again_when_the_first_turn_started_no_session(tmp_path):
    source = full_run(manager(tmp_path, FakeSupervisor()))

    class NoSessionAtFirst(FakeSupervisor):
        async def __call__(self, turn, settings):
            if not self.turns:
                self.turns.append(turn)
                raise SupervisorError("the session did not start", None, turn.cost.after(None))
            return await super().__call__(turn, settings)

    supervisor = NoSessionAtFirst()
    full_run(manager(tmp_path, supervisor))

    assert [turn.summary.source_run for turn in supervisor.turns] == [source.id, source.id]
