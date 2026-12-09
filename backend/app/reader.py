"""Reader calls: one tool-less model call with one prompt.

`propose_model` uses one to propose the game model from the extracted rules. `ClaudeReader` makes
the call through the reader-call kind of `app/claude.py`. Tests use
`RecordedReader` instead, so they never call a model.
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from .claude import Answer, MessageStream, RetryRules, SessionError, reader_call
from .json_types import JsonObject

SYSTEM_PROMPT = (
    "You transcribe printed tabletop-game material exactly as printed. You report only what you "
    "can see in the images. You never use knowledge of the game, never guess, never correct "
    "spelling and never fill in what would make sense."
)


def object_output(answer: Answer) -> JsonObject:
    """The JSON object of an answer to a call with a schema.

    Raises `SessionError` when the answer is not a JSON object."""
    if not isinstance(answer.output, dict):
        raise SessionError(f"the reader answered {type(answer.output).__name__}, not a JSON object")
    return answer.output


def text_output(answer: Answer) -> str:
    """The text of an answer to a call without a schema.

    Raises `SessionError` when the answer is not text."""
    if not isinstance(answer.output, str):
        raise SessionError(f"the reader answered {type(answer.output).__name__}, not text")
    return answer.output


class Reader(Protocol):
    """Something that answers one prompt."""

    model: str

    async def ask(self, prompt: str, schema: JsonObject | None = None) -> Answer:
        """The answer to `prompt`: a JSON object that fits `schema`, else text."""
        ...


class ClaudeReader:
    """Reader calls through the reader-call kind of `claude.py`."""

    def __init__(
        self, model: str, cwd: Path, tries: int = 3, stream: MessageStream | None = None
    ) -> None:
        self.model = model
        self.cwd = cwd
        self.tries = tries
        self.stream = stream

    async def ask(self, prompt: str, schema: JsonObject | None = None) -> Answer:
        """The answer of the model. Raises `SessionError` when every try failed."""
        return await reader_call(
            prompt,
            system_prompt=SYSTEM_PROMPT,
            folder=self.cwd,
            model=self.model,
            schema=schema,
            stream=self.stream,
            retry=RetryRules(tries=self.tries),
        )


class RecordedReader:
    """Answers from a function instead of a model, for tests.

    `respond(prompt, schema)` returns the output; raise SessionError to fail a call.
    `calls` keeps every prompt, so a test can check what was asked.
    """

    def __init__(
        self,
        respond: Callable[[str, JsonObject | None], object],
        cost_usd: float = 0.001,
        model: str = "recorded",
    ) -> None:
        self.respond = respond
        self.cost_usd = cost_usd
        self.model = model
        self.calls: list[str] = []

    async def ask(self, prompt: str, schema: JsonObject | None = None) -> Answer:
        """The output of `respond`, as a model call would give it (a copy through JSON)."""
        self.calls.append(prompt)
        output = self.respond(prompt, schema)
        return Answer(json.loads(json.dumps(output)), self.cost_usd)
