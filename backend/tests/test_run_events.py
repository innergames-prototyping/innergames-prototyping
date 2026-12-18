import asyncio
import json

import pytest
from fake_results import PROPOSAL, write_results
from fastapi.testclient import TestClient

from app.analysis.session import AnalysisResult
from app.extraction.skill import SkillResult
from app.main import create_app
from app.reader import RecordedReader
from app.run.replay import frame
from app.run.run_models import AnalysisRequest
from app.run.runs import RunManager
from app.run.step_functions import StepFunctions
from app.settings import Settings

RUN_ID = "20261122-120000-abcd"
RUN_JSON = {
    "id": RUN_ID,
    "state": "done",
    "files": [],
    "started": "2026-11-22T12:00:00Z",
    "finished": "2026-11-22T12:01:00Z",
}


@pytest.fixture
def runs(tmp_path):
    settings = Settings(tmp_path / "data", "a", "r")
    return RunManager(settings, RecordedReader(lambda *_: {}))


def save_run(runs, events):
    """Writes a run folder the way the backend wrote it before the kinds were fixed."""
    folder = runs.settings.runs_dir / RUN_ID
    folder.mkdir(parents=True)
    (folder / "run.json").write_text(json.dumps(RUN_JSON))
    lines = [
        {"index": i, "at": f"2026-11-22T12:00:{i:02}Z", "kind": kind, "text": text}
        for i, (kind, text) in enumerate(events, start=1)
    ]
    (folder / "events.jsonl").write_text("".join(json.dumps(line) + "\n" for line in lines))


def test_old_free_string_kinds_read_as_the_fixed_kinds(runs):
    save_run(
        runs,
        [
            ("tool", "Bash Render PDFs"),
            ("text", "Done."),
            ("warning", "the extraction changed its copy of the skill: SKILL.md"),
            ("step", "propose_model"),
            ("checkpoint", "A"),
            ("phase", "analysis"),
            ("checkpoint", "B"),
            ("phase", "analysis continues"),
            ("error", "the kit's validator gave exit 1"),
            ("end", "cancelled"),
        ],
    )

    events = [event.model_dump(exclude={"index", "at"}) for event in runs.events(RUN_ID)]

    assert events == [
        {"kind": "tool_call", "text": "Bash Render PDFs", "phase": None, "checkpoint": None},
        {"kind": "text", "text": "Done.", "phase": None, "checkpoint": None},
        {
            "kind": "text",
            "text": "warning: the extraction changed its copy of the skill: SKILL.md",
            "phase": None,
            "checkpoint": None,
        },
        {"kind": "step_started", "text": "propose_model", "phase": None, "checkpoint": None},
        {"kind": "checkpoint_reached", "text": "A", "phase": None, "checkpoint": "A"},
        {"kind": "phase_started", "text": "analysis", "phase": "analysis", "checkpoint": None},
        {"kind": "checkpoint_reached", "text": "B", "phase": None, "checkpoint": "B"},
        {"kind": "checkpoint_continued", "text": "B", "phase": None, "checkpoint": "B"},
        {
            "kind": "run_failed",
            "text": "the kit's validator gave exit 1",
            "phase": None,
            "checkpoint": None,
        },
        {"kind": "run_cancelled", "text": "cancelled", "phase": None, "checkpoint": None},
    ]


async def skill(ws, settings, on_event):
    on_event("tool_call", "Bash Render PDFs")
    on_event("text", "Extracted.")
    write_results(ws)
    return SkillResult("Extracted.", 0.5, is_error=False)


async def failing_skill(ws, settings, on_event):
    return SkillResult("The PDF has no pages.", 0.1, is_error=True)


async def analyse(results, folder, model, timings, focus, on_event, stop_at_b=False):
    on_event("tool_call", "Bash python sim.py")
    return AnalysisResult("sid", "CHECKPOINT B", 1.0, False, None, None, True)


async def resume(resumed, steering):
    return AnalysisResult(resumed.session_id, "Done", 2.0, False, "RUNLOG: x", 0)


def manager(tmp_path, run_skill=skill):
    settings = Settings(tmp_path / "data", "a", "r")
    return RunManager(
        settings,
        RecordedReader(lambda *_: PROPOSAL),
        StepFunctions(skill=run_skill, analyse=analyse, resume=resume),
    )


def test_a_run_through_both_checkpoints_writes_the_fixed_kinds(tmp_path):
    runs = manager(tmp_path)

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest(), ["A", "B"]).id
        await runs.wait()
        runs.continue_run(run_id)
        await runs.wait()
        runs.continue_run(run_id)
        await runs.wait()
        return runs.events(run_id)

    events = asyncio.run(scenario())

    assert [(e.kind, e.phase or e.checkpoint) for e in events] == [
        ("phase_started", "extraction"),
        ("tool_call", None),
        ("text", None),
        ("supervisor_failed", None),
        ("step_started", None),
        ("supervisor_failed", None),
        ("checkpoint_reached", "A"),
        ("checkpoint_continued", "A"),
        ("phase_started", "analysis"),
        ("tool_call", None),
        ("supervisor_failed", None),
        ("checkpoint_reached", "B"),
        ("checkpoint_continued", "B"),
        ("supervisor_failed", None),
        ("supervisor_failed", None),
        ("run_finished", None),
    ]


def test_a_failed_session_ends_with_run_failed(tmp_path):
    runs = manager(tmp_path, failing_skill)

    async def scenario():
        run_id = runs.start({"a.png": b"x"}).id
        await runs.wait()
        return runs.events(run_id)

    events = asyncio.run(scenario())

    assert (events[-1].kind, events[-1].text) == ("run_failed", "The PDF has no pages.")


def test_a_cancelled_run_ends_with_run_cancelled(tmp_path):
    runs = manager(tmp_path)

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest(), ["A"]).id
        await runs.wait()
        runs.cancel(run_id)
        return runs.events(run_id)

    assert asyncio.run(scenario())[-1].kind == "run_cancelled"


@pytest.mark.parametrize(
    "elapsed,state,phase,checkpoint",
    [
        (1.5, "running", "extraction", None),
        (2.5, "waiting", "extraction", "A"),
        (3.5, "running", "extraction", None),
        (4.5, "running", "analysis", None),
    ],
)
def test_replay_follows_the_fixed_kinds(runs, elapsed, state, phase, checkpoint):
    save_run(
        runs,
        [
            ("phase_started", "extraction"),
            ("checkpoint_reached", "A"),
            ("checkpoint_continued", "A"),
            ("phase_started", "analysis"),
            ("run_finished", "done"),
        ],
    )

    result = frame(runs.get(RUN_ID), runs.events(RUN_ID), elapsed)

    assert (result.state, result.phase, result.checkpoint) == (state, phase, checkpoint)


@pytest.mark.parametrize(
    "elapsed,state,phase,checkpoint",
    [(1.5, "waiting", "extraction", "A"), (2.5, "running", "analysis", None)],
)
def test_replay_of_an_old_recording_continues_after_checkpoint_a(
    runs, elapsed, state, phase, checkpoint
):
    save_run(runs, [("checkpoint", "A"), ("phase", "analysis"), ("text", "Done")])

    result = frame(runs.get(RUN_ID), runs.events(RUN_ID), elapsed)

    assert (result.state, result.phase, result.checkpoint) == (state, phase, checkpoint)


def test_openapi_lists_the_event_kinds(runs):
    with TestClient(create_app(runs.settings, runs)) as client:
        schema = client.get("/openapi.json").json()["components"]["schemas"]["RunEvent"]

    assert schema["properties"]["kind"]["enum"] == [
        "phase_started",
        "step_started",
        "checkpoint_reached",
        "checkpoint_continued",
        "extraction_reused",
        "tool_call",
        "text",
        "repair_started",
        "supervisor_decision",
        "supervisor_failed",
        "run_finished",
        "run_failed",
        "run_cancelled",
    ]
    assert schema["properties"]["checkpoint"]["anyOf"][0]["enum"] == ["A", "B"]
