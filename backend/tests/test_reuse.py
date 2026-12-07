"""A run on PDFs that an earlier run extracted reuses that extraction (ADR 0014)."""

import asyncio
import json
import time

import pytest
from fake_results import PROPOSAL, write_results
from fastapi.testclient import TestClient

from app.analysis.session import AnalysisResult
from app.extraction import runs as runs_module
from app.extraction.reader import RecordedReader
from app.extraction.replay import frame
from app.extraction.reuse import REUSED_FILES
from app.extraction.run_models import AnalysisRequest, CheckpointASteering
from app.extraction.runs import RunManager
from app.extraction.skill import SkillResult
from app.main import create_app
from app.settings import Settings

PDFS = {"rules.pdf": b"%PDF-rules", "cards.pdf": b"%PDF-cards"}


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
        settings, RecordedReader(lambda *_: PROPOSAL), fakes.skill, analyse=fakes.analyse
    )


async def finish(runs, *args, **kwargs):
    run_id = runs.start(*args, **kwargs).id
    await runs.wait()
    return runs.get(run_id)


def test_a_second_run_on_the_same_pdfs_reuses_the_extraction(tmp_path):
    fakes = Fakes()
    runs = manager(tmp_path, fakes)

    async def scenario():
        first = await finish(runs, PDFS, AnalysisRequest())
        second = await finish(runs, PDFS, AnalysisRequest())
        return first, second

    first, second = asyncio.run(scenario())
    folder = runs.workspace(second.id)

    assert fakes.extractions == 1
    assert (second.state, second.source_run) == ("done", first.id)
    assert second.extraction_key == first.extraction_key is not None
    assert second.files == ["cards.pdf", "rules.pdf"]
    assert second.reader_model is None
    assert second.results == ["results/components.json", "results/rules.md"]
    assert list(folder.input.iterdir()) == []
    assert fakes.analysed[1] == fakes.analysed[0]
    events = runs.events(second.id)
    assert (events[0].kind, events[0].text) == ("extraction_reused", first.id)
    assert "extraction" not in [e.phase for e in events]
    assert frame(second, events, 0).phase == "extraction"


def test_other_names_and_order_match_and_one_changed_pdf_does_not(tmp_path):
    fakes = Fakes()
    runs = manager(tmp_path, fakes)
    renamed = {"b.pdf": PDFS["cards.pdf"], "a.pdf": PDFS["rules.pdf"]}
    changed = {**PDFS, "cards.pdf": b"%PDF-cards, second edition"}

    async def scenario():
        first = await finish(runs, PDFS, AnalysisRequest())
        return first, await finish(runs, renamed, AnalysisRequest())

    first, second = asyncio.run(scenario())
    assert second.source_run == first.id

    third = asyncio.run(finish(runs, changed, AnalysisRequest()))
    assert third.source_run is None
    assert fakes.extractions == 2


def test_another_orchestrator_model_or_skill_version_does_not_match(tmp_path, monkeypatch):
    fakes = Fakes()
    asyncio.run(finish(manager(tmp_path, fakes, "opus"), PDFS, AnalysisRequest()))

    other_model = asyncio.run(finish(manager(tmp_path, fakes, "sonnet"), PDFS, AnalysisRequest()))
    monkeypatch.setattr(runs_module, "skill_version", lambda: "next-version")
    other_skill = asyncio.run(finish(manager(tmp_path, fakes), PDFS, AnalysisRequest()))

    assert (other_model.source_run, other_skill.source_run) == (None, None)
    assert fakes.extractions == 3


def test_a_failed_extraction_is_no_source_run(tmp_path):
    fakes = Fakes()
    runs = manager(tmp_path, fakes)

    async def failing_skill(ws, settings, on_event):
        return SkillResult("No PDFs readable.", 0.1, is_error=True)

    failing = RunManager(runs.settings, runs.reader, failing_skill, analyse=fakes.analyse)
    failed = asyncio.run(finish(failing, PDFS, AnalysisRequest()))
    second = asyncio.run(finish(runs, PDFS, AnalysisRequest()))

    assert failed.state == "failed"
    assert second.source_run is None
    assert fakes.extractions == 1


def test_a_run_waiting_at_a_is_no_source_run(tmp_path):
    fakes = Fakes()
    runs = manager(tmp_path, fakes)

    async def scenario():
        waiting = await finish(runs, PDFS, AnalysisRequest(), ["A"])
        return waiting, await finish(runs, PDFS, AnalysisRequest())

    waiting, second = asyncio.run(scenario())

    assert waiting.state == "waiting"
    assert second.source_run is None
    assert fakes.extractions == 2


def test_new_extraction_extracts_although_a_source_run_matches(tmp_path):
    fakes = Fakes()
    runs = manager(tmp_path, fakes)

    async def scenario():
        await finish(runs, PDFS, AnalysisRequest())
        return await finish(runs, PDFS, AnalysisRequest(), should_extract_again=True)

    second = asyncio.run(scenario())

    assert second.source_run is None
    assert second.reader_model == "haiku"
    assert fakes.extractions == 2


def test_a_cancelled_extraction_is_no_source_run(tmp_path):
    fakes = Fakes()
    runs = manager(tmp_path, fakes)

    async def scenario():
        gate = asyncio.Event()

        async def stuck_skill(ws, settings, on_event):
            write_results(ws)
            await gate.wait()

        stuck = RunManager(runs.settings, runs.reader, stuck_skill, analyse=fakes.analyse)
        cancelled = stuck.start(PDFS, AnalysisRequest()).id
        await asyncio.sleep(0)
        stuck.cancel(cancelled)
        await stuck.wait()
        return stuck.get(cancelled), await finish(runs, PDFS, AnalysisRequest())

    cancelled, second = asyncio.run(scenario())

    assert cancelled.state == "cancelled"
    assert "results/components.json" in cancelled.results
    assert second.source_run is None


@pytest.mark.parametrize("missing", ["skill_version", "agent_model"])
def test_a_run_saved_without_versions_is_no_source_run(tmp_path, missing):
    fakes = Fakes()
    runs = manager(tmp_path, fakes)
    first = asyncio.run(finish(runs, PDFS, AnalysisRequest()))
    path = runs.settings.runs_dir / first.id / "run.json"
    saved = json.loads(path.read_text())
    del saved[missing]
    path.write_text(json.dumps(saved))

    second = asyncio.run(finish(runs, PDFS, AnalysisRequest()))

    assert second.source_run is None
    assert fakes.extractions == 2


def source_files(runs, run_id):
    results = runs.workspace(run_id).results
    return {name: (results / name).read_bytes() for name in REUSED_FILES}


def upload(pdfs):
    return [("files", (name, data, "application/pdf")) for name, data in pdfs.items()]


def test_the_api_reuses_unless_new_extraction_and_extractions_always_extract(tmp_path):
    fakes = Fakes()
    runs = manager(tmp_path, fakes)

    def start(client, path, **form):
        response = client.post(path, files=upload(PDFS), data=form)
        assert response.status_code == 201, response.text
        for _ in range(100):
            status = client.get(f"/api/v1/runs/{response.json()['id']}").json()
            if status["state"] != "running":
                return status
            time.sleep(0.05)
        raise AssertionError("the run did not end")

    with TestClient(create_app(runs.settings, runs)) as client:
        first = start(client, "/api/v1/runs")
        reused = start(client, "/api/v1/runs")
        forced = start(client, "/api/v1/runs", new_extraction="true")
        extraction_only = start(client, "/api/v1/extractions")

    assert reused["state"] == "done"
    assert reused["source_run"] == first["id"]
    assert (forced["source_run"], extraction_only["source_run"]) == (None, None)
    assert extraction_only["extraction_key"] == first["extraction_key"]
    assert fakes.extractions == 3


@pytest.mark.parametrize(
    "steering",
    [None, CheckpointASteering(rules=b"Corrected rules"), CheckpointASteering(components=b"{}")],
    ids=["approved", "rules replaced", "components replaced"],
)
def test_a_run_that_reuses_waits_at_a_and_steering_changes_only_its_copy(tmp_path, steering):
    fakes = Fakes()
    runs = manager(tmp_path, fakes)

    async def scenario():
        source = await finish(runs, PDFS, AnalysisRequest())
        before = source_files(runs, source.id)
        waiting = await finish(runs, PDFS, AnalysisRequest(), ["A"])
        runs.continue_run(waiting.id, steering)
        await runs.wait()
        third = await finish(runs, PDFS, AnalysisRequest())
        after = source_files(runs, source.id)
        return source, waiting, runs.get(waiting.id), third, before, after

    source, waiting, continued, third, before, after = asyncio.run(scenario())

    assert (waiting.state, waiting.checkpoint, waiting.source_run) == ("waiting", "A", source.id)
    assert "results/rules.md" in waiting.checkpoint_files
    assert continued.state == "done"
    assert after == before
    assert fakes.extractions == 1
    if steering is None:
        assert continued.corrected_at_a is None
        assert third.source_run == source.id
    else:
        assert continued.corrected_at_a is not None
        assert third.source_run == continued.id
        assert source_files(runs, third.id) == source_files(runs, continued.id) != before


def test_a_run_corrected_at_a_goes_before_a_newer_uncorrected_run(tmp_path):
    fakes = Fakes()
    runs = manager(tmp_path, fakes)

    async def scenario():
        corrected = await finish(runs, PDFS, AnalysisRequest(), ["A"])
        runs.continue_run(corrected.id, CheckpointASteering(rules=b"Corrected rules"))
        await runs.wait()
        await finish(runs, PDFS, AnalysisRequest(), should_extract_again=True)
        return corrected, await finish(runs, PDFS, AnalysisRequest())

    corrected, reused = asyncio.run(scenario())

    assert runs.get(corrected.id).corrected_at_a is not None
    assert reused.source_run == corrected.id
    assert fakes.analysed[-1] == "Corrected rules"
