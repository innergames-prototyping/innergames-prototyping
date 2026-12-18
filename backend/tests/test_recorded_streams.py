"""The recording setting of `claude.py` and the replay of stream files, one per kind.

`streams/` holds hand-built files in the recorded format. The real recordings of ADR 0015 go to
`recorded/sessions/`; a person makes them with `INNERGAMES_RECORD_SESSIONS_DIR` set."""

import asyncio
from pathlib import Path

import pytest
from claude_agent_sdk import (
    AssistantMessage,
    RateLimitEvent,
    RateLimitInfo,
    ResultMessage,
    SystemMessage,
    TaskStartedMessage,
    TextBlock,
    ThinkingBlock,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
)

from app.claude import (
    RunningCost,
    analysis_session,
    extraction_session,
    production_stream,
    recording_stream,
    replay_stream,
    sdk_stream,
    supervisor_session,
)
from app.reader import ClaudeReader
from app.settings import load_settings

STREAMS = Path(__file__).parent / "streams"


def test_recording_is_off_by_default(monkeypatch):
    monkeypatch.delenv("INNERGAMES_RECORD_SESSIONS_DIR", raising=False)

    assert load_settings().record_sessions_dir is None
    assert production_stream("analysis", None) is sdk_stream


def test_the_setting_names_the_folder_of_the_recordings(monkeypatch, tmp_path):
    monkeypatch.setenv("INNERGAMES_RECORD_SESSIONS_DIR", str(tmp_path))

    assert load_settings().record_sessions_dir == tmp_path
    assert production_stream("analysis", tmp_path) is not sdk_stream


def test_a_recording_keeps_only_what_the_module_reads(tmp_path):
    messages = [
        SystemMessage(subtype="init", data={"type": "system", "session_id": "sid"}),
        RateLimitEvent(
            rate_limit_info=RateLimitInfo(status="allowed_warning", utilization=0.9),
            uuid="u1",
            session_id="sid",
        ),
        TaskStartedMessage(
            subtype="task_started",
            data={},
            task_id="task1",
            description="Handover",
            uuid="u2",
            session_id="sid",
        ),
        AssistantMessage(
            content=[
                ThinkingBlock(thinking="List the folder.", signature="sig"),
                ToolUseBlock(id="t1", name="Bash", input={"command": "ls", "description": "List"}),
                TextBlock(text="Listed."),
            ],
            model="opus",
        ),
        UserMessage(
            content=[ToolResultBlock(tool_use_id="t1", content="a.pdf", is_error=False)],
            tool_use_result={"stdout": "a.pdf"},
        ),
        ResultMessage(
            subtype="success",
            duration_ms=1,
            duration_api_ms=1,
            is_error=False,
            num_turns=1,
            session_id="sid",
            total_cost_usd=None,
            result="Done.",
            usage={"input_tokens": 7},
        ),
    ]

    async def inner(prompt, options):
        for message in messages:
            yield message

    async def read(stream):
        return [message async for message in stream("prompt", None)]

    seen = asyncio.run(read(recording_stream(tmp_path, "reader", inner)))
    [recording] = tmp_path.glob("reader-*.jsonl")

    assert seen == messages
    assert asyncio.run(read(replay_stream(recording))) == [
        AssistantMessage(
            content=[
                ToolUseBlock(id="t1", name="Bash", input={"command": "ls", "description": "List"}),
                TextBlock(text="Listed."),
            ],
            model="opus",
        ),
        ResultMessage(
            subtype="success",
            duration_ms=1,
            duration_api_ms=1,
            is_error=False,
            num_turns=1,
            session_id="sid",
            total_cost_usd=None,
            result="Done.",
        ),
    ]


def test_a_recording_cuts_long_tool_inputs_but_not_what_the_module_reads_of_them(tmp_path):
    long_text = "x" * 2000
    write = ToolUseBlock(
        id="t1",
        name="Write",
        input={"file_path": "out/D01_rules_dossier.md", "content": long_text, "lines": [long_text]},
    )
    messages = [
        AssistantMessage(content=[write], model="opus"),
        ResultMessage(
            subtype="success",
            duration_ms=1,
            duration_api_ms=1,
            is_error=False,
            num_turns=1,
            session_id="sid",
            result=long_text,
        ),
    ]

    async def inner(prompt, options):
        for message in messages:
            yield message

    def run(stream, folder):
        events = []
        outcome = asyncio.run(
            analysis_session(
                "go",
                system_prompt="env",
                folder=folder,
                model="m",
                on_event=lambda *event: events.append(event),
                stream=stream,
            )
        )
        return outcome, events

    live = run(recording_stream(tmp_path / "recordings", "analysis", inner), tmp_path)
    [recording] = (tmp_path / "recordings").glob("analysis-*.jsonl")
    [replayed_message, _] = asyncio.run(_read(replay_stream(recording)))

    assert replayed_message.content[0].input == {
        "file_path": "out/D01_rules_dossier.md",
        "content": "x" * 500,
        "lines": ["x" * 500],
    }
    assert run(replay_stream(recording), tmp_path) == live
    assert live[0].reply == long_text


@pytest.mark.parametrize(
    ("name", "tool_input"),
    [
        ("Bash", {"command": " " * 501 + "pwd"}),
        ("Bash", {"command": "ls", "description": "List " + "x" * 600}),
        ("Read", {"file_path": "/" + "d" * 600 + "/rules.md"}),
    ],
)
def test_a_recording_replays_the_same_tool_call_description_after_a_long_text(
    tmp_path, name, tool_input
):
    call = AssistantMessage(content=[ToolUseBlock("t1", name, tool_input)], model="opus")
    done = ResultMessage("success", 1, 1, False, 1, "sid", result="Done.")

    async def inner(prompt, options):
        yield call
        yield done

    def events_of(stream):
        events = []
        asyncio.run(
            analysis_session(
                "go",
                system_prompt="env",
                folder=tmp_path,
                model="m",
                on_event=lambda *event: events.append(event),
                stream=stream,
            )
        )
        return events

    live = events_of(recording_stream(tmp_path / "recordings", "analysis", inner))
    [recording] = (tmp_path / "recordings").glob("analysis-*.jsonl")

    assert events_of(replay_stream(recording)) == live


def test_a_recording_keeps_whole_only_the_long_field_the_description_reads(tmp_path):
    long_path = "/" + "d" * 600 + "/engine.py"
    write = ToolUseBlock("t1", "Write", {"file_path": long_path, "content": "x" * 100_000})
    done = ResultMessage("success", 1, 1, False, 1, "sid", result="Done.")

    async def inner(prompt, options):
        yield AssistantMessage(content=[write], model="opus")
        yield done

    asyncio.run(_read(recording_stream(tmp_path, "analysis", inner)))
    [recording] = tmp_path.glob("analysis-*.jsonl")
    [replayed, _] = asyncio.run(_read(replay_stream(recording)))

    assert replayed.content[0].input == {"file_path": long_path, "content": "x" * 500}


def test_a_recording_keeps_a_long_reader_answer_whole(tmp_path):
    answer = {"variables": [{"name": "x" * 2000}]}
    messages = [
        ResultMessage(
            subtype="success",
            duration_ms=1,
            duration_api_ms=1,
            is_error=False,
            num_turns=1,
            session_id="sid",
            structured_output=answer,
        )
    ]

    async def inner(prompt, options):
        for message in messages:
            yield message

    asyncio.run(_read(recording_stream(tmp_path, "reader", inner)))
    [recording] = tmp_path.glob("reader-*.jsonl")

    [replayed] = asyncio.run(_read(replay_stream(recording)))
    assert replayed.structured_output == answer


async def _read(stream):
    return [message async for message in stream("prompt", None)]


@pytest.mark.parametrize(
    "answer",
    [
        {"class": "x", "fields": {}},
        {"class": "TextBlock", "fields": {"text": "x"}},
        {"class": "dict", "fields": {"class": "dict", "fields": {}}},
        {"items": [{"class": "Path", "fields": {"a": {"class": "TextBlock", "fields": {}}}}]},
    ],
)
def test_a_reader_answer_that_looks_like_a_recorded_message_replays_as_itself(tmp_path, answer):
    messages = [
        ResultMessage(
            subtype="success",
            duration_ms=1,
            duration_api_ms=1,
            is_error=False,
            num_turns=1,
            session_id="sid",
            structured_output=answer,
        )
    ]

    async def inner(prompt, options):
        for message in messages:
            yield message

    async def read(stream):
        return [message async for message in stream("prompt", None)]

    asyncio.run(read(recording_stream(tmp_path, "reader", inner)))
    [recording] = tmp_path.glob("reader-*.jsonl")

    assert asyncio.run(read(replay_stream(recording))) == messages


def test_a_file_with_an_unknown_class_does_not_replay(tmp_path):
    path = tmp_path / "bad.jsonl"
    path.write_text('{"class": "Path", "fields": {}}\n')

    async def read():
        return [message async for message in replay_stream(path)("prompt", None)]

    with pytest.raises(ValueError, match="Path is not a message class of the SDK"):
        asyncio.run(read())


def test_an_extraction_stream_replays(tmp_path):
    events = []

    outcome = asyncio.run(
        extraction_session(
            "extract",
            system_prompt="sys",
            folder=tmp_path,
            model="opus",
            on_event=lambda *event: events.append(event),
            stream=replay_stream(STREAMS / "extraction.jsonl"),
        )
    )

    assert (outcome.session_id, outcome.cost_usd, outcome.is_error) == (
        "extraction-sid",
        2.5,
        False,
    )
    assert outcome.reply == "Extracted. Estimated cost: 2.50 USD."
    assert events == [("tool_call", "Bash Render PDFs to survey sheets"), ("text", "Round 1 done.")]


def test_replay_keeps_subagent_text_out_of_the_reply_and_events(tmp_path):
    async def inner(prompt, options):
        yield AssistantMessage(content=[TextBlock(text="All read.")], model="opus")
        yield AssistantMessage(
            content=[
                ToolUseBlock(id="child", name="Read", input={"file_path": "rules.pdf"}),
                TextBlock(text="Round 4 starts."),
            ],
            model="sonnet",
            parent_tool_use_id="agent-call",
        )
        yield ResultMessage(
            subtype="success",
            duration_ms=1,
            duration_api_ms=1,
            is_error=False,
            num_turns=1,
            session_id="sid",
        )

    asyncio.run(_read(recording_stream(tmp_path, "extraction", inner)))
    [recording] = tmp_path.glob("extraction-*.jsonl")
    stream = replay_stream(recording)
    _, subagent, _ = asyncio.run(_read(stream))
    assert subagent.parent_tool_use_id == "agent-call"

    events = []
    outcome = asyncio.run(
        extraction_session(
            "extract",
            system_prompt="sys",
            folder=tmp_path,
            model="opus",
            on_event=lambda *event: events.append(event),
            stream=stream,
        )
    )

    assert outcome.reply == "All read."
    assert events == [("text", "All read."), ("tool_call", "Read rules.pdf")]


def test_an_analysis_stream_replays_with_its_unknown_cost(tmp_path):
    events = []

    outcome = asyncio.run(
        analysis_session(
            "Read 00a_START_HERE.md and follow it.",
            system_prompt="env",
            folder=tmp_path,
            model="claude-opus-5-5",
            on_event=lambda *event: events.append(event),
            stream=replay_stream(STREAMS / "analysis.jsonl"),
        )
    )

    assert (outcome.session_id, outcome.cost_usd) == ("analysis-sid", None)
    assert outcome.reply == "Done.\nRUNLOG: phases=9"
    assert events == [("tool_call", "Read 00a_START_HERE.md"), ("text", "Reading the brief.")]


def test_a_reader_stream_replays(tmp_path):
    reader = ClaudeReader("haiku", tmp_path, stream=replay_stream(STREAMS / "reader.jsonl"))

    answer = asyncio.run(reader.ask("propose", {"type": "object"}))

    assert answer.output == {"action_kinds": [], "variables": []}
    assert answer.cost_usd == 0.01


def test_a_supervisor_stream_replays_with_its_answer_and_cost(tmp_path):
    answer = asyncio.run(
        supervisor_session(
            "Step: extraction_session",
            system_prompt="brief",
            folder=tmp_path,
            model="sonnet",
            resume="supervisor-sid",
            cost=RunningCost(0.03, 0.03),
            stream=replay_stream(STREAMS / "supervisor.jsonl"),
        )
    )

    assert (answer.decision, answer.reason) == ("retry", "Two cards of page 3 are missing.")
    assert answer.note == "Read page 3 again."
    assert answer.session_id == "supervisor-sid"
    assert answer.cost == RunningCost(0.04, 0.04)
