import asyncio
import json

import pytest
from fake_results import PROPOSAL, write_results

from app.extraction.skill import SkillResult, skill_version
from app.reader import RecordedReader
from app.run.run_models import RunBusyError, RunNotFoundError, RunStatus
from app.run.runs import RunManager
from app.run.step_functions import StepFunctions
from app.settings import Settings


@pytest.fixture
def settings(tmp_path):
    return Settings(data_dir=tmp_path / "data", agent_model="a", reader_model="r")


def reader():
    return RecordedReader(lambda *_: PROPOSAL)


async def good_skill(ws, settings, on_event):
    on_event("tool_call", "Bash Render PDFs to survey sheets")
    on_event("text", "Done.")
    write_results(ws)
    return SkillResult("All done.", 0.25, is_error=False)


def test_run_goes_through_agent_and_proposal(settings):
    async def scenario():
        manager = RunManager(settings, reader(), StepFunctions(skill=good_skill))
        status = manager.start({"rules.pdf": b"%PDF-1.4"})
        assert status.state == "running"
        await manager.wait()
        return manager, status.id

    manager, run_id = asyncio.run(scenario())

    status = manager.get(run_id)
    assert status.state == "done"
    assert status.reply == "All done."
    assert status.agent_cost_usd == 0.25
    assert status.files == ["rules.pdf"]
    assert status.finished is not None
    assert "results/game_model_v1.json" in status.results
    assert "results/rules.md" in status.results
    assert (settings.runs_dir / run_id / "input" / "rules.pdf").exists()
    assert [e.kind for e in manager.events(run_id)] == [
        "phase_started",
        "tool_call",
        "text",
        "supervisor_failed",
        "step_started",
        "supervisor_failed",
        "run_finished",
    ]
    assert [e.index for e in manager.events(run_id, after=1)] == [2, 3, 4, 5, 6, 7]
    assert manager.list_runs()[0].id == run_id


def test_no_proposal_without_components(settings):
    async def skill(ws, settings, on_event):
        return SkillResult("Nothing to extract.", 0.1, is_error=False)

    proposals = reader()

    async def scenario():
        manager = RunManager(settings, proposals, StepFunctions(skill=skill))
        run_id = manager.start({"a.png": b"x"}).id
        await manager.wait()
        return manager.get(run_id)

    status = asyncio.run(scenario())

    # The fixed checks find no results, so the fixed rule stops the run.
    assert status.state == "failed"
    assert status.error == "results/rules.md: missing; results/components.json: missing"
    assert status.results == []
    assert proposals.calls == []


def test_second_start_while_running_is_refused(settings):
    async def scenario():
        gate = asyncio.Event()

        async def slow_skill(ws, settings, on_event):
            await gate.wait()
            return SkillResult("ok", 0, is_error=False)

        manager = RunManager(settings, reader(), StepFunctions(skill=slow_skill))
        manager.start({"a.png": b"x"})
        with pytest.raises(RunBusyError):
            manager.start({"b.png": b"x"})
        gate.set()
        await manager.wait()
        # After the run ended a new one may start.
        manager.start({"c.png": b"x"})
        await manager.wait()

    asyncio.run(scenario())


def test_run_whose_status_cannot_be_saved_still_frees_the_slot(settings):
    is_disk_full = False
    should_fill_the_disk = True

    async def skill_that_fills_the_disk_once(ws, settings, on_event):
        nonlocal is_disk_full
        is_disk_full = should_fill_the_disk
        write_results(ws)
        return SkillResult("ok", 0, is_error=False)

    manager = RunManager(settings, reader(), StepFunctions(skill=skill_that_fills_the_disk_once))
    save = manager._save

    def save_or_fail(workspace, status):
        if is_disk_full:
            raise OSError("No space left on device")
        save(workspace, status)

    async def scenario():
        nonlocal is_disk_full, should_fill_the_disk
        manager._save = save_or_fail
        manager.start({"a.png": b"x"})
        await manager.wait()
        assert isinstance(manager._task.exception(), OSError)
        is_disk_full = should_fill_the_disk = False
        run_id = manager.start({"b.png": b"x"}).id
        await manager.wait()
        return manager.get(run_id)

    assert asyncio.run(scenario()).state == "done"


def test_failed_agent_gives_failed_run(settings):
    async def skill(ws, settings, on_event):
        return SkillResult("credit balance too low", 0, is_error=True)

    async def scenario():
        manager = RunManager(settings, reader(), StepFunctions(skill=skill))
        run_id = manager.start({"a.png": b"x"}).id
        await manager.wait()
        return manager.get(run_id)

    status = asyncio.run(scenario())

    assert status.state == "failed"
    assert status.error == "credit balance too low"


def test_exception_in_agent_gives_failed_run(settings):
    async def skill(ws, settings, on_event):
        raise RuntimeError("boom")

    async def scenario():
        manager = RunManager(settings, reader(), StepFunctions(skill=skill))
        run_id = manager.start({"a.png": b"x"}).id
        await manager.wait()
        return manager.get(run_id)

    status = asyncio.run(scenario())

    assert status.state == "failed"
    assert "boom" in status.error


def test_cancel(settings):
    async def scenario():
        started = asyncio.Event()

        async def hanging_skill(ws, settings, on_event):
            started.set()
            await asyncio.sleep(60)

        manager = RunManager(settings, reader(), StepFunctions(skill=hanging_skill))
        run_id = manager.start({"a.png": b"x"}).id
        await started.wait()
        manager.cancel(run_id)
        await manager.wait()
        return manager.get(run_id)

    assert asyncio.run(scenario()).state == "cancelled"


def test_run_left_running_by_an_earlier_process_is_interrupted(settings):
    async def scenario():
        gate = asyncio.Event()

        async def skill(ws, settings, on_event):
            await gate.wait()
            return SkillResult("ok", 0, is_error=False)

        old = RunManager(settings, reader(), StepFunctions(skill=skill))
        run_id = old.start({"a.png": b"x"}).id
        assert json.loads((settings.runs_dir / run_id / "run.json").read_text())["state"] == (
            "running"
        )
        # A new backend process reads the same folder while nothing runs the old run.
        status = RunManager(settings, reader()).get(run_id)
        gate.set()
        await old.wait()
        return status

    status = asyncio.run(scenario())

    assert status.state == "interrupted"
    assert status.finished is not None


def test_unknown_run(settings):
    manager = RunManager(settings, reader())

    with pytest.raises(RunNotFoundError):
        manager.get("20260101-000000-abcd")
    with pytest.raises(RunNotFoundError):
        manager.get("../etc")


def test_status_roundtrip():
    assert RunStatus.model_validate_json(
        RunStatus(id="x", state="done", files=[], started="2026-01-01T00:00:00Z").model_dump_json()
    )


def test_extraction_run_records_its_skill_version_and_models(settings):
    async def scenario():
        manager = RunManager(settings, reader(), StepFunctions(skill=good_skill))
        run_id = manager.start({"rules.pdf": b"%PDF-1.4"}).id
        await manager.wait()
        return run_id

    run_id = asyncio.run(scenario())

    saved = json.loads((settings.runs_dir / run_id / "run.json").read_text())
    assert saved["skill_version"] == skill_version()
    assert saved["agent_model"] == "a"
    assert saved["reader_model"] == "r"
    assert saved["kit_version"] is None
    assert saved["analysis_model"] is None


OLD_RUN_JSON = """{
 "id": "20261101-120000-abcd",
 "state": "running",
 "files": ["rules.pdf"],
 "started": "2026-11-01T12:00:00Z",
 "activity": "tool: Bash",
 "agent_cost_usd": 1.5,
 "reads_cost_usd": 0.2,
 "results": ["results/rules.md"]
}"""
"""A `run.json` saved before the versions and models were recorded."""


def test_run_saved_before_versions_were_recorded_still_loads(settings):
    folder = settings.runs_dir / "20261101-120000-abcd"
    folder.mkdir(parents=True)
    (folder / "run.json").write_text(OLD_RUN_JSON)
    manager = RunManager(settings, reader())

    status = manager.get("20261101-120000-abcd")
    reloaded = manager.get("20261101-120000-abcd")

    assert status.state == "interrupted"
    assert status.agent_cost_usd == 1.5
    for loaded in (status, reloaded):
        assert loaded.skill_version is None
        assert loaded.kit_version is None
        assert loaded.agent_model is None
        assert loaded.reader_model is None
        assert loaded.analysis_model is None
