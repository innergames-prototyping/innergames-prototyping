"""Shared helpers for the reuse tests: a manager with a counting skill and analysis."""

from fake_results import PROPOSAL, write_results
from pdfs import pdf_bytes

from app.analysis.session import AnalysisResult
from app.extraction.skill import SkillResult
from app.reader import RecordedReader
from app.run.runs import RunManager
from app.run.step_functions import StepFunctions
from app.settings import Settings

PDFS = {"rules.pdf": pdf_bytes(1), "cards.pdf": pdf_bytes(2)}


class Fakes:
    """The skill and the analysis, counting what they do."""

    def __init__(self):
        self.extractions = 0
        self.analysed: list[str] = []

    async def skill(self, ws, settings, on_event):
        self.extractions += 1
        write_results(ws)
        return SkillResult("Extracted.", 0.5, is_error=False)

    async def analyse(self, results, folder, model, timings, focus, on_event, stop_at_b=False):
        self.analysed.append((results / "rules.md").read_text())
        return AnalysisResult("sid", "Done", 3.0, False, "RUNLOG: x", 0)


def manager(tmp_path, fakes, agent_model="opus"):
    settings = Settings(tmp_path / "data", agent_model, "haiku")
    return RunManager(
        settings,
        RecordedReader(lambda *_: PROPOSAL),
        StepFunctions(skill=fakes.skill, analyse=fakes.analyse),
    )


async def finish(runs, *args, **kwargs):
    run_id = runs.start(*args, **kwargs).id
    await runs.wait()
    return runs.get(run_id)
