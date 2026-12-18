"""A run asks the Supervisor after every Step (ADR 0008) and records each decision in its events
and status. A stop ends the run; for the other answers the run follows its fixed rule."""

import json

import pytest
from fake_results import PROPOSAL, write_results
from fastapi.testclient import TestClient
from supervisor_fakes import (
    STEPS,
    FakeSupervisor,
    analyse,
    full_run,
    manager,
    skill,
)
from test_supervisor_retry import ScriptedSupervisor

from app.analysis.session import AnalysisResult
from app.extraction.skill import SkillResult
from app.main import create_app
from app.reader import RecordedReader
from app.run.runs import RunManager
from app.run.step_functions import StepFunctions
from app.settings import Settings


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


def test_a_link_to_a_file_outside_the_run_folder_is_listed_by_its_own_path(tmp_path):
    outside = tmp_path / "outside.txt"
    outside.write_text("scratch")

    async def skill_with_link(ws, settings, on_event):
        (ws.work / "scratch.txt").symlink_to(outside)
        result = await skill(ws, settings, on_event)
        (ws.results / "scratch.md").symlink_to(outside)
        return result

    supervisor = FakeSupervisor()
    status = full_run(manager(tmp_path, supervisor, skill=skill_with_link))

    assert (status.state, status.error) == ("done", "")
    assert "results/scratch.md" not in status.results
    assert "work/scratch.txt" in supervisor.turns[0].summary.files
    assert not any(str(tmp_path) in name for name in supervisor.turns[0].summary.files)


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

    async def fix(*args):
        repairs.append(args)
        return AnalysisResult("sid", "Repaired.", 3.0, False, "RUNLOG", 0)

    supervisor = FakeSupervisor({"output_check": "stop"})
    settings = Settings(tmp_path / "data", "a", "r")
    runs = RunManager(
        settings,
        RecordedReader(lambda *_: PROPOSAL),
        StepFunctions(skill=skill, analyse=failing_check, fix=fix, supervise=supervisor),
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

    async def fix(resumed, fix):
        return AnalysisResult("sid", "Repaired.", 3.0, False, "RUNLOG", next(exits))

    supervisor = FakeSupervisor()
    settings = Settings(tmp_path / "data", "a", "r")
    runs = RunManager(
        settings,
        RecordedReader(lambda *_: PROPOSAL),
        StepFunctions(skill=skill, analyse=check_once, fix=fix, supervise=supervisor),
    )
    status = full_run(runs)

    assert status.state == "done"
    assert supervisor.steps == [*STEPS, "analysis_round", "output_check"]
    assert supervisor.turns[3].summary.outcome == (
        "the fixed rule says retry: the output check failed"
    )


def test_a_decision_is_in_run_json_as_soon_as_its_event_is(tmp_path):
    saved = []

    async def propose(ws, reader):
        ws.game_model.write_text(json.dumps(PROPOSAL))
        status = json.loads(ws.status_file.read_text())
        events = [line for line in ws.events_file.read_text().splitlines() if "decision" in line]
        saved.append((len(status["supervisor_decisions"]), len(events)))

    settings = Settings(tmp_path / "data", "a", "r", supervisor_model="s")
    supervisor = ScriptedSupervisor({"game_model_proposal": ["retry"]})
    runs = RunManager(
        settings,
        RecordedReader(lambda *_: PROPOSAL),
        StepFunctions(skill=skill, propose=propose, analyse=analyse, supervise=supervisor),
    )
    status = full_run(runs)

    assert status.state == "done"
    # The retried proposal starts right after the retry decision, with no event in between.
    assert saved == [(1, 1), (2, 2)]
