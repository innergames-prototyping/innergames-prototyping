"""An analysis-only run, an extraction-only run and a run that reuses an extraction ask the
Supervisor only at the boundaries of their own Steps."""

from supervisor_fakes import (
    FakeSupervisor,
    full_run,
    manager,
    run_to_end,
)

from app.claude import SupervisorError
from app.run.run_models import AnalysisRequest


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
