"""After a failed output check the Supervisor chooses a repair round (`retry`) or a stop (ADR 0008).
A repair round gets the failed items and the Supervisor's note. A run gets at most two."""

import asyncio

import pytest
from fake_results import PROPOSAL
from test_repair_rounds import FakeAnalysis, repair_events, skill
from test_supervisor_retry import ScriptedSupervisor
from test_supervisor_run import FailingSupervisor

from app.reader import RecordedReader
from app.run.run_models import AnalysisRequest
from app.run.runs import RunManager
from app.run.step_functions import StepFunctions
from app.settings import Settings


class NotedAnalysis(FakeAnalysis):
    """Records the note each repair round got."""

    def __init__(self, exits, **kwargs):
        super().__init__(exits, **kwargs)
        self.notes = []

    async def fix(self, resumed, fix):
        self.notes.append(fix.note)
        return await super().fix(resumed, fix)


def full_run(tmp_path, fake, supervisor):
    runs = RunManager(
        Settings(tmp_path / "data", "a", "r", supervisor_model="s"),
        RecordedReader(lambda *_: PROPOSAL),
        StepFunctions(
            skill=skill,
            analyse=fake.analyse,
            resume=fake.resume,
            fix=fake.fix,
            supervise=supervisor,
        ),
    )

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest()).id
        await runs.wait()
        return runs.get(run_id), runs.events(run_id)

    return asyncio.run(scenario())


def test_a_retry_after_a_failed_output_check_is_a_repair_round_with_the_items_and_note(tmp_path):
    fake = NotedAnalysis([1, 0])
    supervisor = ScriptedSupervisor({"output_check": ["retry"]}, note="M7 comes from the runner")

    status, events = full_run(tmp_path, fake, supervisor)

    assert (status.state, status.analysis_repair_rounds) == ("done", 1)
    assert fake.repaired == [("sid", ["M7", "H7"])]
    assert fake.notes == ["M7 comes from the runner"]
    assert repair_events(events) == ["repair 1/2: M7, H7"]
    assert supervisor.steps[-3:] == ["output_check", "analysis_round", "output_check"]


def test_a_retry_past_two_repair_rounds_ends_the_run_as_failed(tmp_path):
    fake = NotedAnalysis([1, 1, 1])
    supervisor = ScriptedSupervisor({"output_check": ["retry", "retry", "retry"]}, note="fix M7")

    status, events = full_run(tmp_path, fake, supervisor)

    assert (status.state, status.analysis_repair_rounds) == ("failed", 2)
    assert status.error == (
        "output_check reached its retry limit of 2, and the Supervisor asked for another retry: "
        "output_check needs another try"
    )
    assert fake.notes == ["fix M7", "fix M7"]
    assert repair_events(events) == ["repair 1/2: M7, H7", "repair 2/2: M7, H7"]
    assert (events[-1].kind, events[-1].text) == ("run_failed", status.error)


def test_a_stop_after_a_failed_output_check_starts_no_repair_round(tmp_path):
    fake = NotedAnalysis([1])
    supervisor = ScriptedSupervisor({"output_check": ["stop"]})

    status, events = full_run(tmp_path, fake, supervisor)

    assert (status.state, status.error) == ("failed", "output_check is fine")
    assert (fake.repaired, repair_events(events)) == ([], [])


def test_a_passed_output_check_goes_to_the_supervisor_and_continue_ends_the_run_done(tmp_path):
    fake = NotedAnalysis([0])
    supervisor = ScriptedSupervisor({})

    status, _ = full_run(tmp_path, fake, supervisor)

    assert (status.state, status.analysis_repair_rounds) == ("done", 0)
    assert supervisor.steps[-1] == "output_check"
    assert supervisor.turns[-1].summary.outcome == "it passed the fixed checks"


@pytest.mark.parametrize(
    "exit_code,state,error", [(0, "done", ""), (2, "failed", "the kit's validator gave exit 2")]
)
def test_a_retry_after_an_output_check_without_failed_items_follows_the_fixed_rule(
    tmp_path, exit_code, state, error
):
    # A repair round fixes failed items: after exit 0 there are none, after exit 2 the check
    # itself broke. The Supervisor retries an analysis round at the boundary before it.
    fake = NotedAnalysis([exit_code])
    supervisor = ScriptedSupervisor({"output_check": ["retry"]})

    status, _ = full_run(tmp_path, fake, supervisor)

    assert (status.state, status.error, status.analysis_repair_rounds) == (state, error, 0)
    assert fake.repaired == []


def test_a_failing_supervisor_leaves_the_repair_round_to_the_fixed_rule_without_a_note(tmp_path):
    fake = NotedAnalysis([1, 0])

    status, _ = full_run(tmp_path, fake, FailingSupervisor())

    assert (status.state, status.analysis_repair_rounds) == ("done", 1)
    assert fake.notes == [None]
