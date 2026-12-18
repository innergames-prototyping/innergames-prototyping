"""Fakes for the tests of a run with a Supervisor: a Supervisor that answers, one that fails,
and a run manager whose Steps need no model."""

import asyncio

from fake_results import PROPOSAL, write_results

from app.analysis.session import AnalysisResult
from app.claude import RunningCost, SupervisorAnswer, SupervisorError
from app.extraction.skill import SkillResult
from app.reader import RecordedReader
from app.run.run_models import AnalysisRequest
from app.run.runs import RunManager
from app.run.step_functions import StepFunctions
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
        StepFunctions(skill=skill, analyse=analyse, supervise=supervisor),
    )


def full_run(runs):
    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest()).id
        await runs.wait()
        return runs.get(run_id)

    return asyncio.run(scenario())


STEPS = ["extraction_session", "game_model_proposal", "analysis_round", "output_check"]


class FailingSupervisor:
    """Gives no decision: as a session that answered outside its schema, with a running total of
    $0.30. The cost is known, so the run asks it again at the next boundary."""

    def __init__(self):
        self.turns: list[SupervisorTurn] = []

    async def __call__(self, turn, settings):
        self.turns.append(turn)
        raise SupervisorError("the session failed", "sup-9", turn.cost.after(0.3))


def failed_events(runs, run_id):
    return [event.text for event in runs.events(run_id) if event.kind == "supervisor_failed"]


def run_to_end(runs, start):
    async def scenario():
        run_id = start(runs).id
        await runs.wait()
        return runs.get(run_id)

    return asyncio.run(scenario())
