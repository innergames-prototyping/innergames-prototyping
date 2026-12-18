import asyncio
import json
import stat

import pytest
from fake_results import PROPOSAL, write_results
from fastapi.testclient import TestClient
from pdfs import pdf_bytes

from app.analysis.session import (
    AnalysisError,
    AnalysisResult,
    Steering,
    apply_steering,
    is_at_checkpoint,
    prepare,
)
from app.extraction.skill import SkillResult, skill_version
from app.main import create_app
from app.reader import RecordedReader
from app.run.run_models import (
    AnalysisRequest,
    CheckpointASteering,
    RunBusyError,
    RunNotWaitingError,
)
from app.run.runs import RunManager
from app.run.step_functions import StepFunctions
from app.settings import Settings


async def skill(ws, settings, on_event):
    write_results(ws)
    return SkillResult("Extracted.", 0.5, is_error=False)


class FakeAnalysis:
    def __init__(self):
        self.started, self.resumed = [], []

    async def analyse(self, results, folder, model, timings, focus, on_event, stop_at_b=False):
        self.started.append(((results / "rules.md").read_text(), stop_at_b))
        if stop_at_b:
            return AnalysisResult("sid", "CHECKPOINT B", 1.0, False, None, None, True)
        return AnalysisResult("sid", "Done", 3.0, False, "RUNLOG: x", 0)

    async def resume(self, resumed, steering):
        self.resumed.append((resumed.session_id, steering))
        return AnalysisResult(resumed.session_id, "Done", 3.0, False, "RUNLOG: x", 0)


def manager(tmp_path, fake):
    settings = Settings(tmp_path / "data", "a", "r")
    return RunManager(
        settings,
        RecordedReader(lambda *_: PROPOSAL),
        StepFunctions(skill=skill, analyse=fake.analyse, resume=fake.resume),
    )


def test_run_without_verify_does_not_wait(tmp_path):
    fake = FakeAnalysis()
    runs = manager(tmp_path, fake)

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest()).id
        await runs.wait()
        return runs.get(run_id)

    assert asyncio.run(scenario()).state == "done"
    assert fake.started[0][1] is False


def test_run_waits_at_a_and_b_then_finishes_with_steering(tmp_path):
    fake = FakeAnalysis()
    runs = manager(tmp_path, fake)
    steering = Steering(answers=("Yes",), note="Use the short rule")

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest(), ["A", "B"]).id
        await runs.wait()
        at_a = runs.get(run_id)
        assert fake.started == []
        runs.continue_run(run_id, CheckpointASteering(rules=b"Corrected rules"))
        await runs.wait()
        at_b = runs.get(run_id)
        runs.continue_run(run_id, steering)
        await runs.wait()
        return at_a, at_b, runs.get(run_id), runs.events(run_id)

    at_a, at_b, end, events = asyncio.run(scenario())

    assert (at_a.state, at_a.checkpoint) == ("waiting", "A")
    assert at_a.finished is None
    assert (at_b.state, at_b.checkpoint) == ("waiting", "B")
    assert "analysis/out/D03_duration_table.json" in at_b.checkpoint_files
    assert fake.started == [("Corrected rules", True)]
    assert fake.resumed == [("sid", steering)]
    assert (end.state, end.checkpoint, end.analysis_cost_usd) == ("done", None, 3.0)
    assert [e.index for e in events] == list(range(1, len(events) + 1))


def test_waiting_run_frees_the_slot_and_survives_a_restart(tmp_path):
    fake = FakeAnalysis()
    runs = manager(tmp_path, fake)

    async def scenario():
        waiting = runs.start({"a.png": b"x"}, AnalysisRequest(), ["A"]).id
        await runs.wait()
        other = runs.start({"b.png": b"x"})
        with pytest.raises(RunBusyError):
            runs.continue_run(waiting)
        await runs.wait()
        restarted = manager(tmp_path, fake)
        assert restarted.get(other.id).state == "done"
        assert restarted.get(waiting).state == "waiting"
        restarted.continue_run(waiting)
        await restarted.wait()
        return restarted.get(waiting)

    assert asyncio.run(scenario()).state == "done"


def _make_unreadable(events):
    # A folder in place of the file fails the read for every user, root included.
    events.unlink()
    events.mkdir()


def _make_not_utf8(events):
    events.write_bytes(b"\xff\xfe not utf-8\n")


@pytest.mark.parametrize("break_events", [_make_unreadable, _make_not_utf8])
def test_continued_run_with_a_broken_event_log_fails_and_frees_the_slot(tmp_path, break_events):
    runs = manager(tmp_path, FakeAnalysis())

    async def scenario():
        waiting = runs.start({"a.png": b"x"}, AnalysisRequest(), ["A"]).id
        await runs.wait()
        break_events(tmp_path / "data" / "runs" / waiting / "events.jsonl")
        runs.continue_run(waiting)
        await runs.wait()
        other = runs.start({"b.png": b"x"}).id
        await runs.wait()
        return runs.get(waiting), runs.get(other)

    broken, other = asyncio.run(scenario())

    assert broken.state == "failed"
    assert broken.error.startswith("the event log cannot be read: ")
    assert broken.finished is not None
    assert other.state == "done"


def test_waiting_run_can_be_cancelled_and_not_continued(tmp_path):
    runs = manager(tmp_path, FakeAnalysis())

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest(), ["A"]).id
        await runs.wait()
        runs.cancel(run_id)
        with pytest.raises(RunNotWaitingError):
            runs.continue_run(run_id)
        return runs.get(run_id)

    status = asyncio.run(scenario())
    assert (status.state, status.checkpoint) == ("cancelled", None)


@pytest.mark.parametrize("steering", [Steering(note="x"), CheckpointASteering(components=b"[]")])
def test_wrong_steering_at_a_leaves_the_run_waiting(tmp_path, steering):
    runs = manager(tmp_path, FakeAnalysis())

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest(), ["A"]).id
        await runs.wait()
        with pytest.raises(AnalysisError):
            runs.continue_run(run_id, steering)
        return runs.get(run_id)

    assert asyncio.run(scenario()).state == "waiting"


def test_analysis_alone_has_no_checkpoint_a(tmp_path):
    runs = manager(tmp_path, FakeAnalysis())

    async def scenario():
        first = runs.start({"a.png": b"x"}).id
        await runs.wait()
        with pytest.raises(AnalysisError, match="checkpoint A"):
            runs.start_analysis(first, AnalysisRequest(), ["A"])

    asyncio.run(scenario())


def test_steering_merges_timings_and_builds_the_message(tmp_path):
    (tmp_path / "01_timings.json").write_text(
        json.dumps(
            {"schema": "timings_v1", "categories": {"move": {"min_s": 5}}, "sessions": [{"a": 1}]}
        )
    )
    steering = Steering(
        timings={
            "schema": "timings_v1",
            "categories": {"setup": {"min_s": 60}},
            "sessions": [{"b": 2}],
        },
        answers=("Doors stay open",),
        note="Check the boss",
    )
    message = apply_steering(tmp_path, steering)
    merged = json.loads((tmp_path / "01_timings.json").read_text())
    assert set(merged["categories"]) == {"move", "setup"}
    assert len(merged["sessions"]) == 2
    assert "Doors stay open" in message and "Check the boss" in message


def test_steering_replaces_read_only_designer_numbers(tmp_path):
    rules, components = tmp_path / "rules.md", tmp_path / "components.json"
    rules.write_text("# Rules")
    components.write_text("{}")
    folder = tmp_path / "analysis"
    prepare(folder, rules, components, focus={"schema": "focus_v1", "items": []})

    apply_steering(folder, Steering(focus={"schema": "focus_v1", "items": ["boss"]}))

    focus = folder / "01_focus.json"
    assert json.loads(focus.read_text())["items"] == ["boss"]
    assert not focus.stat().st_mode & stat.S_IWUSR


def test_checkpoint_needs_the_marker_and_the_files(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    assert not is_at_checkpoint(tmp_path, "CHECKPOINT B", None)
    (out / "D01_rules_dossier.md").write_text("x")
    (out / "D03_duration_table.json").write_text("{}")
    assert is_at_checkpoint(tmp_path, "Ready.\nCHECKPOINT B", None)
    assert not is_at_checkpoint(tmp_path, "CHECKPOINT B", "RUNLOG: x")
    assert not is_at_checkpoint(tmp_path, "Ready.", None)


def test_api_continue_at_each_checkpoint(tmp_path):
    fake = FakeAnalysis()
    runs = manager(tmp_path, fake)

    def wait_for(client, run_id, state):
        for _ in range(200):
            status = client.get(f"/api/v1/runs/{run_id}").json()
            if status["state"] == state:
                return status
            asyncio.run(asyncio.sleep(0.01))
        raise AssertionError(status)

    with TestClient(create_app(runs.settings, runs)) as client:
        response = client.post(
            "/api/v1/runs",
            files=[("files", ("a.pdf", pdf_bytes()))],
            data={"verify": ["A", "B"]},
        )
        run_id = response.json()["id"]
        assert wait_for(client, run_id, "waiting")["checkpoint"] == "A"
        assert client.post(f"/api/v1/runs/{run_id}/continue", json={"note": "x"}).status_code == 422
        response = client.post(
            f"/api/v1/runs/{run_id}/continue", files={"rules": ("rules.md", b"New rules")}
        )
        assert response.status_code == 200
        for _ in range(200):
            status = client.get(f"/api/v1/runs/{run_id}").json()
            if status["checkpoint"] == "B":
                break
            asyncio.run(asyncio.sleep(0.01))
        response = client.post(f"/api/v1/runs/{run_id}/continue", json={"note": "Go"})
        assert response.status_code == 200
        wait_for(client, run_id, "done")
        assert client.post(f"/api/v1/runs/{run_id}/continue").status_code == 409
    assert fake.started == [("New rules", True)]
    assert fake.resumed[0][1].note == "Go"


def test_analysis_alone_keeps_the_versions_of_its_extraction(tmp_path):
    runs = manager(tmp_path, FakeAnalysis())

    async def scenario():
        first = runs.start({"a.png": b"x"}).id
        await runs.wait()
        old = runs.settings.runs_dir / first / "run.json"
        saved = json.loads(old.read_text())
        saved["skill_version"], saved["agent_model"] = "abc123abc123", "older-model"
        old.write_text(json.dumps(saved))
        second = runs.start_analysis(first, AnalysisRequest()).id
        await runs.wait()
        return runs.get(second)

    status = asyncio.run(scenario())

    assert status.skill_version == "abc123abc123"
    assert status.agent_model == "older-model"
    assert status.reader_model == "r"
    assert status.kit_version == "v5.4-draft"
    assert status.analysis_model == "claude-opus-5-5"


def test_analysis_alone_on_a_run_saved_before_versions_has_no_extraction_versions(tmp_path):
    runs = manager(tmp_path, FakeAnalysis())

    async def scenario():
        first = runs.start({"a.png": b"x"}).id
        await runs.wait()
        old = runs.settings.runs_dir / first / "run.json"
        saved = json.loads(old.read_text())
        for key in (
            "skill_version",
            "agent_model",
            "reader_model",
            "kit_version",
            "analysis_model",
        ):
            del saved[key]
        old.write_text(json.dumps(saved))
        second = runs.start_analysis(first, AnalysisRequest()).id
        await runs.wait()
        return runs.get(second)

    status = asyncio.run(scenario())

    assert status.skill_version is None
    assert status.agent_model is None
    assert status.reader_model is None
    assert status.kit_version == "v5.4-draft"
    assert status.analysis_model == "claude-opus-5-5"


def test_run_with_analysis_shows_its_versions_and_models(tmp_path):
    runs = manager(tmp_path, FakeAnalysis())

    with TestClient(create_app(runs.settings, runs)) as client:
        run_id = client.post("/api/v1/runs", files=[("files", ("a.pdf", pdf_bytes()))]).json()["id"]
        for _ in range(200):
            status = client.get(f"/api/v1/runs/{run_id}").json()
            if status["state"] != "running":
                break
            asyncio.run(asyncio.sleep(0.01))

    assert status["state"] == "done"
    assert status["skill_version"] == skill_version()
    assert status["agent_model"] == "a"
    assert status["reader_model"] == "r"
    assert status["kit_version"] == "v5.4-draft"
    assert status["analysis_model"] == "claude-opus-5-5"


@pytest.mark.parametrize("checkpoint", ["A", "B"])
def test_continued_run_records_the_analysis_model_it_continues_with(tmp_path, checkpoint):
    fake = FakeAnalysis()
    runs = manager(tmp_path, fake)

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest(), [checkpoint]).id
        await runs.wait()
        settings = Settings(tmp_path / "data", "a", "r", analysis_model="newer-model")
        reader = RecordedReader(lambda *_: PROPOSAL)
        restarted = RunManager(
            settings, reader, StepFunctions(skill=skill, analyse=fake.analyse, resume=fake.resume)
        )
        restarted.continue_run(run_id)
        await restarted.wait()
        return restarted.get(run_id)

    status = asyncio.run(scenario())

    assert status.state == "done"
    assert status.analysis_model == "newer-model"
    assert status.kit_version == "v5.4-draft"


class TimingsAnalysis(FakeAnalysis):
    async def analyse(self, results, folder, model, timings, focus, on_event, stop_at_b=False):
        folder.mkdir()
        (folder / "01_timings.json").write_text(json.dumps(timings))
        return await super().analyse(results, folder, model, timings, focus, on_event, stop_at_b)


def test_api_refuses_timings_that_do_not_merge_and_the_run_stays_at_b(tmp_path):
    fake = TimingsAnalysis()
    runs = manager(tmp_path, fake)
    timings = {"schema": "timings_v1", "categories": {"move": {"min_s": 5}}}

    with TestClient(create_app(runs.settings, runs)) as client:
        response = client.post(
            "/api/v1/runs",
            files=[("files", ("a.pdf", pdf_bytes()))],
            data={"verify": ["B"], "timings": json.dumps(timings)},
        )
        run_id = response.json()["id"]
        for _ in range(200):
            status = client.get(f"/api/v1/runs/{run_id}").json()
            if status["checkpoint"] == "B":
                break
            asyncio.run(asyncio.sleep(0.01))
        response = client.post(
            f"/api/v1/runs/{run_id}/continue",
            json={"timings": {"schema": "timings_v1", "categories": []}},
        )
        status = client.get(f"/api/v1/runs/{run_id}").json()

    assert response.status_code == 422
    assert "categories" in response.json()["detail"]
    assert (status["state"], status["checkpoint"]) == ("waiting", "B")
    assert fake.resumed == []
