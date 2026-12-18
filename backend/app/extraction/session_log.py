"""The recording of the skill session: `work/session.jsonl`, one line per thing it said or did.

`events.jsonl` has a line for people per tool call. This file has what the Logbook shows behind it:
the command, its output and whose call it was, the session's or its subagent's. It is outside
`work/skill/`, so the session cannot change it.
"""

import logging
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from claude_agent_sdk import AssistantMessage, TextBlock, ToolResultBlock, ToolUseBlock, UserMessage
from pydantic import BaseModel

from ..json_types import JsonObject

logger = logging.getLogger(__name__)

RECORD_ERRORS = (OSError, ValueError, TypeError, AttributeError)
"""What a full disk or a block shape this version does not know raises: it costs the recording,
never the run."""

MAX_TEXT = 20_000
"""Characters kept of one text: a command that prints a whole file would otherwise fill the log."""


class SessionLine(BaseModel):
    at: datetime
    type: Literal["text", "tool_call", "tool_result"]
    parent: str | None = None
    """The id of the `Agent` call whose subagent this is from; None for the session itself."""
    id: str = ""
    """Of the tool call; a call and its result have the same id."""
    tool: str = ""
    input: JsonObject = {}
    text: str = ""
    """The text block, or the output of the tool without its pictures."""
    is_error: bool = False


class SessionLog:
    """Appends what a session says and does to `path`."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.has_failed = False

    @property
    def failure_note(self) -> Path:
        """Says why the recording is incomplete: `work/session.failed` next to `session.jsonl`.
        The activity reads it, so the Logbook says its log is partial."""
        return self.path.with_suffix(".failed")

    def add(self, message: object) -> None:
        """Records the text, tool calls and tool results of an SDK message; ignores the rest.
        A message it cannot record is left out; the first one is noted in `failure_note`."""
        if not isinstance(message, AssistantMessage | UserMessage):
            return
        try:
            lines = "".join(line.model_dump_json() + "\n" for line in _lines(message))
            if lines:
                with self.path.open("a", encoding="utf-8") as file:
                    file.write(lines)
        except RECORD_ERRORS as error:
            if not self.has_failed:
                self._note_failure(error)
            self.has_failed = True

    def _note_failure(self, error: Exception) -> None:
        logger.warning("Could not record the session in %s: %s", self.path, error)
        try:
            self.failure_note.write_text(
                f"{datetime.now(UTC).isoformat()} {error}\n", encoding="utf-8"
            )
        except OSError as note_error:
            # A full disk takes the note too; the warning above is then all that is left.
            logger.warning("Could not write %s: %s", self.failure_note, note_error)


def _lines(message: AssistantMessage | UserMessage) -> Iterator[SessionLine]:
    at, parent = datetime.now(UTC), message.parent_tool_use_id
    for block in message.content if isinstance(message.content, list) else []:
        if isinstance(block, TextBlock) and block.text.strip():
            yield SessionLine(at=at, type="text", parent=parent, text=_short(block.text.strip()))
        elif isinstance(block, ToolUseBlock):
            args = {key: _short_value(value) for key, value in block.input.items()}
            yield SessionLine(
                at=at, type="tool_call", parent=parent, id=block.id, tool=block.name, input=args
            )
        elif isinstance(block, ToolResultBlock):
            yield SessionLine(
                at=at,
                type="tool_result",
                parent=parent,
                id=block.tool_use_id,
                text=_short(_output(block)),
                is_error=bool(block.is_error),
            )


def _output(block: ToolResultBlock) -> str:
    if isinstance(block.content, str):
        return block.content
    texts = [part.get("text") for part in block.content or [] if isinstance(part, dict)]
    return "\n".join(text for text in texts if isinstance(text, str))


def _short_value(value: object) -> object:
    if isinstance(value, str):
        return _short(value)
    if isinstance(value, list):
        return [_short_value(entry) for entry in value]
    if isinstance(value, dict):
        return {_short(str(key)): _short_value(entry) for key, entry in value.items()}
    return value


def _short(text: str) -> str:
    """At most `MAX_TEXT` characters, all of them valid in UTF-8."""
    left_out = len(text) - MAX_TEXT
    if left_out > 0:
        text = f"{text[:MAX_TEXT]}\n[{left_out} characters left out]"
    return text.encode("utf-8", "replace").decode()
