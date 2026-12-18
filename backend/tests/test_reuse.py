"""A run on PDFs that an earlier run extracted reuses that extraction (ADR 0014)."""

import asyncio
import json

import pytest
from fake_results import write_results
from pdfs import pdf_bytes
from reuse_fakes import PDFS, Fakes, finish, manager

from app.extraction.skill import SkillResult
from app.run import runs as runs_module
from app.run.replay import frame
from app.run.reuse import REUSED_FILES
from app.run.run_models import AnalysisRequest, CheckpointASteering
from app.run.runs import RunManager
from app.run.step_functions import StepFunctions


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
    changed = {**PDFS, "cards.pdf": pdf_bytes(3)}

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

    failing = RunManager(
        runs.settings, runs.reader, StepFunctions(skill=failing_skill, analyse=fakes.analyse)
    )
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

        stuck = RunManager(
            runs.settings, runs.reader, StepFunctions(skill=stuck_skill, analyse=fakes.analyse)
        )
        cancelled = stuck.start(PDFS, AnalysisRequest()).id
        await asyncio.sleep(0)
        stuck.cancel(cancelled)
        await stuck.wait()
        return stuck.get(cancelled), await finish(runs, PDFS, AnalysisRequest())

    cancelled, second = asyncio.run(scenario())

    assert cancelled.state == "cancelled"
    assert "results/components.json" in cancelled.results
    assert second.source_run is None


def save_without(runs, run_id, *fields):
    """Rewrites `run.json` as a backend that did not record `fields` saved it."""
    path = runs.settings.runs_dir / run_id / "run.json"
    saved = json.loads(path.read_text())
    for field in fields:
        del saved[field]
    path.write_text(json.dumps(saved))


@pytest.mark.parametrize(
    "missing",
    [("skill_version",), ("agent_model",), ("extraction_key", "skill_version")],
    ids=["no skill version", "no orchestrator model", "no key and no versions"],
)
def test_a_run_saved_without_versions_is_no_source_run(tmp_path, missing):
    fakes = Fakes()
    runs = manager(tmp_path, fakes)
    first = asyncio.run(finish(runs, PDFS, AnalysisRequest(), should_extract_again=True))
    save_without(runs, first.id, *missing)

    second = asyncio.run(finish(runs, PDFS, AnalysisRequest()))

    assert second.source_run is None
    assert fakes.extractions == 2


def test_a_run_with_versions_but_no_key_matches_through_its_input_pdfs(tmp_path):
    fakes = Fakes()
    runs = manager(tmp_path, fakes)
    first = asyncio.run(finish(runs, PDFS, AnalysisRequest()))
    save_without(runs, first.id, "extraction_key")
    changed = {**PDFS, "cards.pdf": pdf_bytes(3)}

    renamed = {"b.pdf": PDFS["cards.pdf"], "a.pdf": PDFS["rules.pdf"]}

    other = asyncio.run(finish(runs, changed, AnalysisRequest()))
    same = asyncio.run(finish(runs, renamed, AnalysisRequest()))

    assert other.source_run is None
    assert same.source_run == first.id
    assert fakes.extractions == 2


def test_an_unreadable_run_or_pdf_is_no_source_run_and_does_not_stop_a_run(tmp_path):
    fakes = Fakes()
    runs = manager(tmp_path, fakes)
    cut = asyncio.run(finish(runs, PDFS, AnalysisRequest()))
    keyless = asyncio.run(finish(runs, PDFS, AnalysisRequest(), should_extract_again=True))
    run_json = runs.settings.runs_dir / cut.id / "run.json"
    # A backend killed while it wrote run.json leaves it cut off.
    run_json.write_text(run_json.read_text()[:40])
    save_without(runs, keyless.id, "extraction_key")
    pdf = runs.workspace(keyless.id).input / "cards.pdf"
    pdf.unlink()
    pdf.symlink_to(tmp_path / "gone.pdf")

    run = asyncio.run(finish(runs, PDFS, AnalysisRequest()))

    assert (run.state, run.source_run) == ("done", None)
    assert fakes.extractions == 3


def source_files(runs, run_id):
    results = runs.workspace(run_id).results
    return {name: (results / name).read_bytes() for name in REUSED_FILES}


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
