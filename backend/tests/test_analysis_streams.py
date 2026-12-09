"""The analysis session through the seam of `claude.py`, with hand-built message streams."""

import asyncio
import json
from functools import partial

import pytest
from claude_agent_sdk import AssistantMessage, ResultError, ResultMessage, TextBlock, ToolUseBlock
from fake_results import PROPOSAL, write_results

from app.analysis import session
from app.analysis.session import analyse_results
from app.claude import SessionError
from app.extraction.run_models import AnalysisRequest
from app.extraction.runs import RunManager
from app.extraction.skill import SkillResult
from app.reader import RecordedReader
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


def test_a_session_that_crashed_raises_a_session_error(tmp_path):
    async def crashed(prompt, options):
        yield READ_BRIEF
        raise ResultError("Command failed with exit code 1", exit_code=1)

    with pytest.raises(SessionError, match="the session failed: Command failed"):
        asyncio.run(session.run_session(tmp_path, "m", stream=crashed))


def test_a_tool_call_is_logged_with_a_short_description(tmp_path):
    events = []
    stream = stream_of(READ_BRIEF, result_message())

    asyncio.run(
        session.run_session(tmp_path, "m", lambda *event: events.append(event), stream=stream)
    )

    logged = [json.loads(line) for line in (tmp_path / "events.jsonl").read_text().splitlines()]
    assert events == [("tool_call", "Read 00a_START_HERE.md"), ("text", "Reading the brief.")]
    assert [(line["kind"], line["text"]) for line in logged] == events
