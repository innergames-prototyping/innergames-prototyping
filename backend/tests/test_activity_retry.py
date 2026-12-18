"""The activity of a run whose extraction the Supervisor retried: the reader calls of the first
try, set aside in `work/earlier/`, still count, and its copy of an upload is no file of the run."""

import asyncio

import pytest
from fake_results import PROPOSAL
from test_supervisor_retry import ScriptedSupervisor, Skill, analyse

from app.reader import RecordedReader
from app.run.activity.clock import read_clock
from app.run.activity.feed import activity
from app.run.run_models import AnalysisRequest
from app.run.runs import RunManager
from app.run.step_functions import StepFunctions
from app.settings import Settings


class SkillWithUploadCopy(Skill):
    """Copies the upload into its folder, as the real skill session does."""

    async def __call__(self, ws, settings, on_event):
        result = await super().__call__(ws, settings, on_event)
        (ws.skill / "a.png.pdf").write_bytes(b"%PDF-1.4")
        return result


def retried_extraction(tmp_path):
    settings = Settings(tmp_path / "data", "a", "r", supervisor_model="s")
    runs = RunManager(
        settings,
        RecordedReader(lambda *_: PROPOSAL),
        StepFunctions(
            skill=SkillWithUploadCopy(),
            analyse=analyse,
            supervise=ScriptedSupervisor({"extraction_session": ["retry"]}),
        ),
    )

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest()).id
        await runs.wait()
        return run_id

    run_id = asyncio.run(scenario())
    status, events = runs.get(run_id), runs.events(run_id)
    return status, activity(
        runs.workspace(run_id), status, events, read_clock(status, events, None)
    )


def test_the_reader_calls_of_the_first_try_count_in_the_activity(tmp_path):
    status, feed = retried_extraction(tmp_path)

    assert status.reads_cost_usd == pytest.approx(0.501)
    assert feed.cost.readers_usd == pytest.approx(0.50)
    assert feed.cost.session_usd == 1.0


def test_the_copy_of_an_upload_of_the_first_try_is_no_file_of_the_run(tmp_path):
    _, feed = retried_extraction(tmp_path)

    assert [file.path for file in feed.files if file.path.endswith(".pdf")] == []
