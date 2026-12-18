"""When the Supervisor answers `retry`, the run takes the Step again, within the retry limit of
the Step (ADR 0008). A retry past the limit is a stop."""

import asyncio

import pytest
from claude_agent_sdk import ResultMessage
from fake_results import PROPOSAL, write_results

from app.analysis import session
from app.analysis.repair import RoundFix, fix_analysis
from app.analysis.session import CHECKPOINT_NOTE, AnalysisResult, ResumedRound
from app.claude import RunningCost, SessionError, SupervisorAnswer
from app.extraction.skill import SkillResult
from app.reader import RecordedReader
from app.run.run_models import AnalysisRequest
from app.run.runs import RunManager
from app.run.step_functions import StepFunctions
from app.run.supervisor import SupervisorTurn
from app.settings import Settings
from app.workspace import save_json


class ScriptedSupervisor:
    """Answers the next decision of `script[step]` for each turn about `step`, and continue when
    the script of the step is used up. A retry carries `note`."""

    def __init__(self, script, note=None):
        self.script = {step: list(decisions) for step, decisions in script.items()}
        self.note = note
        self.turns: list[SupervisorTurn] = []

    async def __call__(self, turn, settings):
        self.turns.append(turn)
        step = turn.summary.step
        planned = self.script.get(step) or ["continue"]
        decision = planned.pop(0) if self.script.get(step) else planned[0]
        reason = f"{step} needs another try" if decision == "retry" else f"{step} is fine"
        total = round(0.1 * len(self.turns), 2)
        return SupervisorAnswer(decision, reason, self.note, "sup-1", RunningCost(total, total))

    @property
    def steps(self):
        return [turn.summary.step for turn in self.turns]


class Skill:
    """A skill session that, like the real one, refuses a run folder that already has a session
    folder, and makes one reader call of $0.25."""

    def __init__(self):
        self.sessions = 0

    async def __call__(self, ws, settings, on_event):
        ws.skill.mkdir(parents=True)
        self.sessions += 1
        save_json(ws.skill / "work" / "reads" / "d001" / "00.json", {"cost_usd": 0.25})
        write_results(ws)
        return SkillResult("Extracted.", 0.5, is_error=False)


async def analyse(results, folder, model, timings, focus, on_event, stop_at_b=False):
    (folder / "out").mkdir(parents=True, exist_ok=True)
    (folder / "out" / "REPORT.md").write_text("# Report")
    return AnalysisResult("sid", "Analysed.", 2.0, False, "RUNLOG: phases=9", 0)


def full_run(supervisor, tmp_path, skill=None, reader=None, fix=None):
    settings = Settings(tmp_path / "data", "a", "r", supervisor_model="s")
    extras = {} if fix is None else {"fix": fix}
    runs = RunManager(
        settings,
        reader or RecordedReader(lambda *_: PROPOSAL),
        StepFunctions(skill=skill or Skill(), analyse=analyse, supervise=supervisor, **extras),
    )

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest()).id
        await runs.wait()
        return runs.get(run_id)

    return asyncio.run(scenario())


def test_a_retried_extraction_session_starts_again_and_the_supervisor_is_asked_again(tmp_path):
    supervisor = ScriptedSupervisor({"extraction_session": ["retry"]}, note="a note")
    skill = Skill()
    status = full_run(supervisor, tmp_path, skill=skill)

    assert status.state == "done"
    assert skill.sessions == 2
    assert supervisor.steps == [
        "extraction_session",
        "extraction_session",
        "game_model_proposal",
        "analysis_round",
        "output_check",
    ]
    # The retried session wrote the same files as the first; the first try is set aside.
    first, retried = (turn.summary for turn in supervisor.turns[:2])
    assert retried.files == first.files
    assert first.files == [
        "results/components.json",
        "results/rules.md",
        "work/skill/work/reads/d001/00.json",
    ]
    # Both sessions and the reader calls of both count in the cost of the run.
    assert status.agent_cost_usd == 1.0
    assert status.reads_cost_usd == pytest.approx(0.25 + 0.25 + 0.001)


def test_a_retried_extraction_session_is_judged_on_its_own_results(tmp_path):
    class FailsTheSecondTime(Skill):
        async def __call__(self, ws, settings, on_event):
            if self.sessions == 0:
                return await super().__call__(ws, settings, on_event)
            ws.skill.mkdir(parents=True)
            self.sessions += 1
            return SkillResult("No results.", 0.4, is_error=True)

    supervisor = ScriptedSupervisor({"extraction_session": ["retry", "continue"]})
    status = full_run(supervisor, tmp_path, skill=FailsTheSecondTime())

    assert (status.state, status.error) == ("failed", "No results.")
    retried = supervisor.turns[1].summary
    assert retried.checks == ["results/rules.md: missing", "results/components.json: missing"]
    assert status.agent_cost_usd == pytest.approx(0.9)


def test_a_retried_extraction_session_that_raises_makes_the_session_cost_unknown(tmp_path):
    class RaisesTheSecondTime(Skill):
        async def __call__(self, ws, settings, on_event):
            if self.sessions == 0:
                return await super().__call__(ws, settings, on_event)
            raise SessionError("the session ended without a result")

    supervisor = ScriptedSupervisor({"extraction_session": ["retry"]})
    status = full_run(supervisor, tmp_path, skill=RaisesTheSecondTime())

    assert status.state == "failed"
    # The second session reported no cost, so the sum of both is unknown (ADR 0015).
    assert status.agent_cost_usd is None


def test_a_retried_game_model_proposal_runs_again(tmp_path):
    supervisor = ScriptedSupervisor({"game_model_proposal": ["retry"]})
    reader = RecordedReader(lambda *_: PROPOSAL)
    status = full_run(supervisor, tmp_path, reader=reader)

    assert status.state == "done"
    assert len(reader.calls) == 2
    assert supervisor.steps == [
        "extraction_session",
        "game_model_proposal",
        "game_model_proposal",
        "analysis_round",
        "output_check",
    ]
    # The reader calls of both proposals count in the cost of the run.
    assert status.reads_cost_usd == pytest.approx(0.25 + 0.001 + 0.001)


class RetryRound:
    """Resumes the analysis session: records what it got, and writes a new report."""

    def __init__(self):
        self.calls = []

    async def __call__(self, resumed, fix):
        self.calls.append((resumed.session_id, fix.note, fix.stop_at_b, resumed.runlog))
        (resumed.folder / "out" / "REPORT.md").write_text("# Report, again")
        return AnalysisResult(resumed.session_id, "Analysed again.", 2.5, False, resumed.runlog, 0)


def test_a_retried_analysis_round_resumes_the_same_session_with_the_note(tmp_path):
    supervisor = ScriptedSupervisor({"analysis_round": ["retry"]}, note="D3 misses a phase")
    retry_round = RetryRound()
    status = full_run(supervisor, tmp_path, fix=retry_round)

    assert status.state == "done"
    assert retry_round.calls == [("sid", "D3 misses a phase", False, "RUNLOG: phases=9")]
    assert supervisor.steps == [
        "extraction_session",
        "game_model_proposal",
        "analysis_round",
        "analysis_round",
        "output_check",
    ]
    assert supervisor.turns[3].summary.files == ["analysis/out/REPORT.md"]
    assert status.analysis_cost_usd == 2.5


@pytest.mark.parametrize("step", ["extraction_session", "game_model_proposal", "analysis_round"])
def test_a_second_retry_of_a_step_ends_the_run_with_the_limit_as_reason(tmp_path, step):
    supervisor = ScriptedSupervisor({step: ["retry", "retry"]})
    status = full_run(supervisor, tmp_path, fix=RetryRound())

    assert status.state == "failed"
    assert status.error == (
        f"{step} reached its retry limit of 1, and the Supervisor asked for another retry: "
        f"{step} needs another try"
    )
    # No later Step starts.
    assert supervisor.steps[-2:] == [step, step]
    assert supervisor.steps.count(step) == 2


@pytest.mark.parametrize("stop_at_b", [False, True])
def test_the_analysis_retry_resumes_the_session_with_the_note(tmp_path, monkeypatch, stop_at_b):
    (tmp_path / "out").mkdir()
    calls = []

    async def fake_query(prompt, options):
        calls.append((prompt, options.resume, CHECKPOINT_NOTE in str(options.system_prompt)))
        yield ResultMessage(
            subtype="success",
            duration_ms=1,
            duration_api_ms=1,
            is_error=False,
            num_turns=1,
            session_id="sid",
            total_cost_usd=0.7,
            result="Fixed D3.\nRUNLOG: phases=9",
        )

    async def fake_validate(folder, runlog):
        return 0

    monkeypatch.setattr(session, "validate", fake_validate)
    result = asyncio.run(
        fix_analysis(
            ResumedRound(tmp_path, "m", "sid", lambda *_: None),
            RoundFix("D3 misses a phase", stop_at_b=stop_at_b),
            fake_query,
        )
    )

    [(prompt, resumed, checkpoint_note)] = calls
    assert (resumed, checkpoint_note) == ("sid", stop_at_b)
    assert "D3 misses a phase" in prompt
    assert (result.validator_exit, result.cost_usd) == (0, 0.7)


def test_a_retried_first_round_of_a_run_that_verifies_b_may_stop_at_b_again(tmp_path):
    async def stops_at_b(results, folder, model, timings, focus, on_event, stop_at_b=False):
        (folder / "out").mkdir(parents=True, exist_ok=True)
        return AnalysisResult("sid", "CHECKPOINT B", 1.0, False, None, None, at_checkpoint=True)

    class StopsAtBAgain(RetryRound):
        async def __call__(self, resumed, fix):
            self.calls.append((resumed.session_id, fix.note, fix.stop_at_b, resumed.runlog))
            return AnalysisResult(resumed.session_id, "CHECKPOINT B", 1.5, False, None, None, True)

    settings = Settings(tmp_path / "data", "a", "r", supervisor_model="s")
    retry_round = StopsAtBAgain()
    runs = RunManager(
        settings,
        RecordedReader(lambda *_: PROPOSAL),
        StepFunctions(
            skill=Skill(),
            analyse=stops_at_b,
            fix=retry_round,
            supervise=ScriptedSupervisor({"analysis_round": ["retry"]}, note="redo D1"),
        ),
    )

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest(), verify=["B"]).id
        await runs.wait()
        return runs.get(run_id)

    status = asyncio.run(scenario())

    assert (status.state, status.checkpoint) == ("waiting", "B")
    assert retry_round.calls == [("sid", "redo D1", True, None)]
