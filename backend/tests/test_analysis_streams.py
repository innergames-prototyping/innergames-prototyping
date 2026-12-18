"""The analysis session through the seam of `claude.py`, with hand-built message streams."""

import asyncio
import json
from functools import partial

import pytest
from claude_agent_sdk import (
    AssistantMessage,
    ClaudeSDKError,
    ResultError,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
)
from fake_results import PROPOSAL, write_results
from fastapi.testclient import TestClient

from app.analysis import session
from app.analysis.session import CHECKPOINT_NOTE, AnalysisResult, SessionStart, analyse_results
from app.claude import RecordingError, SessionError, analysis_session
from app.extraction.skill import SkillResult
from app.main import create_app
from app.reader import RecordedReader
from app.run.run_models import AnalysisRequest
from app.run.runs import RunManager
from app.settings import Settings


def result_message(**more: object) -> ResultMessage:
    fields: dict[str, object] = {
        "subtype": "success",
        "duration_ms": 1,
        "duration_api_ms": 1,
        "is_error": False,
        "num_turns": 1,
        "session_id": "sid",
        "total_cost_usd": 1.5,
        "result": "RUNLOG: phases=1",
    } | more
    return ResultMessage(**fields)


def stream_of(*messages: object):
    async def stream(prompt, options):
        for message in messages:
            yield message

    return stream


READ_BRIEF = AssistantMessage(
    content=[
        ToolUseBlock(id="t1", name="Read", input={"file_path": "/x/00a_START_HERE.md"}),
        TextBlock(text="Reading the brief."),
    ],
    model="opus",
)


async def skill(ws, settings, on_event):
    write_results(ws)
    return SkillResult("Extracted.", 0.5, is_error=False)


def run_with_analysis(tmp_path, stream):
    """A run whose analysis session gets `stream`; returns its status."""
    runs = RunManager(
        Settings(tmp_path / "data", "a", "r"),
        RecordedReader(lambda *_: PROPOSAL),
        skill,
        analyse=partial(analyse_results, stream=stream),
    )

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest()).id
        await runs.wait()
        return runs.get(run_id)

    return asyncio.run(scenario())


def test_an_error_result_keeps_its_reason_and_cost(tmp_path):
    stream = stream_of(
        result_message(is_error=True, subtype="error_max_turns", result="Stopped.", errors=["x"])
    )

    result = asyncio.run(session.run_session(tmp_path, "m", stream=stream))

    assert result.is_error
    assert result.reply == "the session failed (error_max_turns): x\n\nStopped."
    assert result.cost_usd == 1.5


def test_an_error_result_fails_the_run_with_its_reason_and_keeps_its_cost(tmp_path):
    stream = stream_of(result_message(is_error=True, api_error_status=529, result=""))

    status = run_with_analysis(tmp_path, stream)

    assert status.state == "failed"
    assert status.error == "the session failed (API status 529)"
    assert status.analysis_cost_usd == 1.5


def test_the_usage_limit_after_an_error_result_keeps_its_cost(tmp_path):
    limit = "You've hit your monthly spend limit"

    async def stopped(prompt, options):
        yield result_message(is_error=True, result=limit)
        raise ResultError(f"Claude Code returned an error result: {limit}", exit_code=1)

    result = asyncio.run(session.run_session(tmp_path, "m", stream=stopped))

    assert (result.is_error, result.cost_usd) == (True, 1.5)
    assert result.reply == f"the session failed\n\n{limit}"


def test_a_session_without_a_result_fails_the_run(tmp_path):
    status = run_with_analysis(tmp_path, stream_of(READ_BRIEF))

    assert status.state == "failed"
    assert status.error == "the session ended without a result"
    assert status.analysis_cost_usd is None


def test_a_session_that_crashed_raises_a_session_error(tmp_path):
    async def crashed(prompt, options):
        yield READ_BRIEF
        raise ResultError("Command failed with exit code 1", exit_code=1)

    with pytest.raises(SessionError, match="the session failed: Command failed"):
        asyncio.run(session.run_session(tmp_path, "m", stream=crashed))


async def timed_out(prompt, options):
    yield READ_BRIEF
    raise TimeoutError


def test_a_session_that_timed_out_raises_a_session_error(tmp_path):
    with pytest.raises(SessionError, match="the session failed: it timed out"):
        asyncio.run(session.run_session(tmp_path, "m", stream=timed_out))


def test_a_session_that_timed_out_fails_the_run_with_an_unknown_cost(tmp_path):
    status = run_with_analysis(tmp_path, timed_out)

    assert status.state == "failed"
    assert status.error == "the session failed: it timed out"
    assert status.analysis_cost_usd is None


def test_a_crash_of_the_sdk_raises_a_session_error(tmp_path):
    async def crashed(prompt, options):
        yield READ_BRIEF
        raise ClaudeSDKError("the CLI went away")

    with pytest.raises(SessionError, match="the session failed: the CLI went away"):
        asyncio.run(session.run_session(tmp_path, "m", stream=crashed))


def test_an_error_of_the_event_sink_is_not_a_session_error(tmp_path):
    def broken_sink(kind, text):
        raise IsADirectoryError(21, "Is a directory", "events.jsonl")

    with pytest.raises(IsADirectoryError):
        asyncio.run(
            analysis_session(
                "go",
                system_prompt="env",
                folder=tmp_path,
                model="m",
                on_event=broken_sink,
                stream=stream_of(READ_BRIEF, result_message()),
            )
        )


def test_a_crash_from_outside_the_sdk_fails_the_run_with_an_unknown_cost(tmp_path):
    async def disk_full(prompt, options):
        yield READ_BRIEF
        raise OSError(28, "No space left on device")

    status = run_with_analysis(tmp_path, disk_full)

    assert status.state == "failed"
    assert status.error == "the session failed: OSError: [Errno 28] No space left on device"
    assert status.analysis_cost_usd is None


@pytest.mark.parametrize("stop_at_b", [True, False])
def test_only_a_run_that_stops_at_b_tells_the_session_about_the_checkpoint(tmp_path, stop_at_b):
    told = []

    async def answered(prompt, options):
        told.append(options.system_prompt["append"])
        yield result_message()

    asyncio.run(
        session.run_session(tmp_path, "m", start=SessionStart(stop_at_b=stop_at_b), stream=answered)
    )

    assert (CHECKPOINT_NOTE in told[0]) is stop_at_b


def test_a_tool_call_goes_to_the_event_sink_with_a_short_description(tmp_path):
    events = []
    stream = stream_of(READ_BRIEF, result_message())

    asyncio.run(
        session.run_session(tmp_path, "m", lambda *event: events.append(event), stream=stream)
    )

    assert events == [("tool_call", "Read 00a_START_HERE.md"), ("text", "Reading the brief.")]


def test_a_session_without_a_cost_gives_null_in_run_json_and_the_api(tmp_path):
    status = run_with_analysis(tmp_path, stream_of(result_message(total_cost_usd=None)))

    saved = json.loads((tmp_path / "data" / "runs" / status.id / "run.json").read_text())
    assert status.analysis_cost_usd is None
    assert saved["analysis_cost_usd"] is None

    with TestClient(create_app(Settings(tmp_path / "data", "a", "r"))) as client:
        response = client.get(f"/api/v1/runs/{status.id}")

    assert response.status_code == 200
    assert response.json()["analysis_cost_usd"] is None


def test_a_run_cancelled_during_an_analysis_round_gives_null_in_run_json(tmp_path):
    started = asyncio.Event()

    async def long_session(prompt, options):
        yield READ_BRIEF
        started.set()
        await asyncio.sleep(60)

    runs = RunManager(
        Settings(tmp_path / "data", "a", "r"),
        RecordedReader(lambda *_: PROPOSAL),
        skill,
        analyse=partial(analyse_results, stream=long_session),
    )

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest()).id
        await started.wait()
        runs.cancel(run_id)
        await runs.wait()
        return runs.get(run_id)

    status = asyncio.run(scenario())

    saved = json.loads((tmp_path / "data" / "runs" / status.id / "run.json").read_text())
    assert status.state == "cancelled"
    assert saved["analysis_cost_usd"] is None


class RoundCosts:
    """An analysis whose rounds report the session's running totals in `costs`, one per round."""

    def __init__(self, costs, exits):
        self.costs = list(costs)
        self.exits = list(exits)

    def _result(self, folder, at_checkpoint=False):
        exit_code = None if at_checkpoint else self.exits.pop(0)
        if exit_code == 1:
            (folder / "check.json").write_text(
                json.dumps({"items": [{"id": "M7", "level": "FAIL", "message": "x"}]})
            )
        cost = self.costs.pop(0)
        return AnalysisResult("sid", "Done", cost, False, "RUNLOG: x", exit_code, at_checkpoint)

    async def analyse(self, results, folder, model, timings, focus, on_event, stop_at_b=False):
        folder.mkdir(parents=True, exist_ok=True)
        return self._result(folder, at_checkpoint=stop_at_b)

    async def resume(self, folder, model, session_id, steering, on_event):
        return self._result(folder)

    async def repair(self, folder, model, session_id, failed, on_event, runlog=None, note=None):
        return self._result(folder)


def run_rounds(tmp_path, fake, verify):
    runs = RunManager(
        Settings(tmp_path / "data", "a", "r"),
        RecordedReader(lambda *_: PROPOSAL),
        skill,
        analyse=fake.analyse,
        resume=fake.resume,
        repair=fake.repair,
    )

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest(), verify).id
        await runs.wait()
        while runs.get(run_id).state == "waiting":
            runs.continue_run(run_id)
            await runs.wait()
        return runs.get(run_id)

    return asyncio.run(scenario())


def test_an_unknown_cost_before_checkpoint_b_gives_the_total_the_resume_reports(tmp_path):
    status = run_rounds(tmp_path, RoundCosts([None, 3.0], exits=[0]), ["B"])

    assert status.state == "done"
    assert status.analysis_cost_usd == 3.0


def test_a_repair_round_with_an_unknown_cost_makes_the_total_unknown(tmp_path):
    status = run_rounds(tmp_path, RoundCosts([3.0, None], exits=[1, 0]), None)

    assert (status.state, status.analysis_repair_rounds) == ("done", 1)
    assert status.analysis_cost_usd is None


def test_the_cost_is_the_latest_running_total_not_a_sum_of_rounds(tmp_path):
    status = run_rounds(tmp_path, RoundCosts([3.0, 3.5], exits=[1, 0]), None)

    assert status.analysis_cost_usd == 3.5


def test_a_round_that_reports_less_keeps_the_largest_total(tmp_path):
    status = run_rounds(tmp_path, RoundCosts([3.0, 0.5], exits=[1, 0]), None)

    assert status.analysis_cost_usd == 3.0


def test_a_round_that_reports_less_after_an_unknown_cost_keeps_the_largest_total(tmp_path):
    status = run_rounds(tmp_path, RoundCosts([7.0, None, 4.0], exits=[1, 1, 0]), None)

    assert (status.state, status.analysis_repair_rounds) == ("done", 2)
    assert status.analysis_cost_usd == 7.0


def test_the_largest_total_before_checkpoint_b_outlasts_an_unknown_cost_after_it(tmp_path):
    status = run_rounds(tmp_path, RoundCosts([7.0, None, 4.0], exits=[1, 0]), ["B"])

    assert (status.state, status.analysis_repair_rounds) == ("done", 1)
    assert status.analysis_cost_usd == 7.0


def test_a_recording_that_fails_fails_the_run_with_an_unknown_cost(tmp_path):
    async def recording_failed(prompt, options):
        yield READ_BRIEF
        raise RecordingError("the recording failed: OSError: disk full")

    status = run_with_analysis(tmp_path, recording_failed)

    assert status.state == "failed"
    assert status.analysis_cost_usd is None


def test_an_error_of_the_event_sink_fails_the_run_with_an_unknown_cost(tmp_path):
    def broken_sink(kind, text):
        raise IsADirectoryError(21, "Is a directory", "events.jsonl")

    async def analyse(results, folder, model, timings, focus, on_event, stop_at_b=False):
        stream = stream_of(READ_BRIEF, result_message())
        return await analyse_results(
            results, folder, model, timings, focus, broken_sink, stop_at_b, stream
        )

    runs = RunManager(
        Settings(tmp_path / "data", "a", "r"),
        RecordedReader(lambda *_: PROPOSAL),
        skill,
        analyse=analyse,
    )

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest()).id
        await runs.wait()
        return runs.get(run_id)

    status = asyncio.run(scenario())

    assert status.state == "failed"
    assert status.analysis_cost_usd is None


class FailedRepair(RoundCosts):
    """A first round that reports `cost` and a repair round that raises `error`."""

    def __init__(self, cost, error):
        super().__init__([cost], exits=[1])
        self.error = error

    async def repair(self, folder, model, session_id, failed, on_event, runlog=None, note=None):
        raise self.error


def test_a_repair_round_that_raises_makes_a_known_total_unknown(tmp_path):
    fake = FailedRepair(3.0, RecordingError("the recording failed: OSError: disk full"))

    status = run_rounds(tmp_path, fake, None)

    assert (status.state, status.analysis_repair_rounds) == ("failed", 1)
    assert status.analysis_cost_usd is None
