"""The recording of the skill session in `work/session.jsonl`."""

import json
from pathlib import Path

from claude_agent_sdk import (
    AssistantMessage,
    TextBlock,
    ThinkingBlock,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
)

from app.extraction.session_log import MAX_TEXT, SessionLog


def lines(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def said(*blocks: object, parent: str | None = None) -> AssistantMessage:
    return AssistantMessage(content=list(blocks), model="opus", parent_tool_use_id=parent)


def test_a_tool_call_is_recorded_with_its_output(tmp_path):
    log = SessionLog(tmp_path / "session.jsonl")

    log.add(said(ToolUseBlock(id="t1", name="Bash", input={"command": "extract.py crop"})))
    log.add(UserMessage(content=[ToolResultBlock(tool_use_id="t1", content="p1: 4 items")]))

    call, result = lines(log.path)
    assert call["type"] == "tool_call"
    assert call["tool"] == "Bash"
    assert call["input"] == {"command": "extract.py crop"}
    assert result["type"] == "tool_result"
    assert result["id"] == call["id"] == "t1"
    assert result["text"] == "p1: 4 items"
    assert call["at"] <= result["at"]


def test_a_message_of_the_subagent_names_the_call_that_started_it(tmp_path):
    log = SessionLog(tmp_path / "session.jsonl")

    log.add(said(TextBlock(text="Round 4 starts."), parent="t9"))

    [line] = lines(log.path)
    assert (line["type"], line["text"], line["parent"]) == ("text", "Round 4 starts.", "t9")


def test_pictures_and_thinking_are_left_out_and_long_text_is_cut(tmp_path):
    log = SessionLog(tmp_path / "session.jsonl")
    picture = {"type": "image", "source": {"type": "base64", "data": "A" * 50_000}}

    log.add(said(ThinkingBlock(thinking="hmm", signature="s")))
    log.add(
        UserMessage(
            content=[
                ToolResultBlock(
                    tool_use_id="t1", content=[picture, {"type": "text", "text": "x" * 90_000}]
                )
            ]
        )
    )

    [line] = lines(log.path)
    assert "AAAA" not in json.dumps(line)
    assert len(line["text"]) < MAX_TEXT + 100
    assert line["text"].endswith("characters left out]")


def test_a_long_command_is_cut_too(tmp_path):
    log = SessionLog(tmp_path / "session.jsonl")

    log.add(said(ToolUseBlock(id="t1", name="Write", input={"content": "y" * 90_000, "n": 3})))

    [line] = lines(log.path)
    assert len(line["input"]["content"]) < MAX_TEXT + 100
    assert line["input"]["n"] == 3


def test_text_that_is_not_valid_unicode_does_not_stop_the_session(tmp_path):
    log = SessionLog(tmp_path / "session.jsonl")

    log.add(said(TextBlock(text="a \ud800 b")))

    assert len(lines(log.path)) == 1


def test_a_message_it_cannot_record_does_not_stop_the_session(tmp_path, caplog):
    log = SessionLog(tmp_path / "session.jsonl")

    log.add(said(ToolUseBlock(id="t1", name="Odd", input={"value": object()})))
    log.add(UserMessage(content=[ToolResultBlock(tool_use_id="t1", content=[42, {"text": "ok"}])]))
    SessionLog(tmp_path / "gone" / "session.jsonl").add(said(TextBlock(text="Hello.")))

    [line] = lines(log.path)
    assert line["text"] == "ok"
    assert "Could not record the session" in caplog.text


def test_a_recording_that_fails_leaves_a_note_for_the_activity(tmp_path):
    log = SessionLog(tmp_path / "session.jsonl")

    log.add(said(ToolUseBlock(id="t1", name="Odd", input={"value": object()})))
    log.add(said(ToolUseBlock(id="t2", name="Odd", input={"value": object()})))

    assert log.has_failed
    note = (tmp_path / "session.failed").read_text()
    assert "Unable to serialize unknown type" in note
    assert note.count("\n") == 1
