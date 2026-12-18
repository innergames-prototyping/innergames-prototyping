"""Every Claude Agent SDK session and reader call the app starts, by its kind (ADR 0015).

A session uses only what the app gives it. It loads nothing from the user's own Claude
Code setup: no CLAUDE.md, settings, skills, hooks, memory or MCP servers. It has no built-in tools
unless the caller adds them to these options, as the extraction and analysis sessions do.
"""

import asyncio
import dataclasses
import json
import shutil
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, TextIO, get_args

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKError,
    Message,
    ResultError,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
    query,
)
from claude_agent_sdk import types as sdk_types
from claude_agent_sdk.types import McpServerConfig, SystemPromptPreset
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .guard import SUPERVISOR_REACH, guard
from .json_types import JsonObject
from .settings import load_settings

# The SDK starts the CLI with the backend's own environment plus these. "0" overrides an inherited
# "1" (set by a developer's Claude Code settings), which would remove the built-in agents and
# break the skill's handover subagent.
ISOLATED_ENV = {
    "CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS": "0",
    "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
    "ENABLE_CLAUDEAI_MCP_SERVERS": "false",
}

COMMAND_WORDS = 120
"""How much of a command without a description the event keeps: its first line, cut here."""

MAX_MESSAGE_BYTES = 2**26
"""Tool results with images are base64 and can be many megabytes; the SDK default is 1 MB."""


@dataclass(frozen=True)
class SessionExtras:
    """What a session gets beyond its system prompt: the app's own tools, or an answer schema."""

    mcp_servers: dict[str, McpServerConfig] = field(default_factory=dict)
    allowed_tools: list[str] = field(default_factory=list)
    output_schema: JsonObject | None = None
    max_turns: int | None = None


NO_EXTRAS = SessionExtras()


def isolated_options(
    *,
    system_prompt: str | SystemPromptPreset,
    model: str,
    cwd: Path,
    extras: SessionExtras = NO_EXTRAS,
) -> ClaudeAgentOptions:
    """Options for a session that sees only the app's system prompt and the app's own tools."""
    return ClaudeAgentOptions(
        system_prompt=system_prompt,
        model=model,
        cwd=cwd,
        setting_sources=[],
        strict_mcp_config=True,
        tools=[],
        mcp_servers=dict(extras.mcp_servers),
        allowed_tools=list(extras.allowed_tools),
        permission_mode="dontAsk",
        env=dict(ISOLATED_ENV),
        output_format=(
            {"type": "json_schema", "schema": extras.output_schema}
            if extras.output_schema
            else None
        ),
        max_turns=extras.max_turns,
        max_buffer_size=MAX_MESSAGE_BYTES,
        # The SDK's bundled claude is a generic Linux binary, which NixOS can't run.
        cli_path=shutil.which("claude"),
    )


MessageStream = Callable[[str, ClaudeAgentOptions], AsyncIterator[Message]]
"""The seam of the module: where a session's messages come from. The SDK in production
(`sdk_stream`), a recorded or hand-built stream in tests."""


SessionKind = Literal["extraction", "analysis", "reader", "supervisor"]


def sdk_stream(prompt: str, options: ClaudeAgentOptions) -> AsyncIterator[Message]:
    """The messages of a real session, started through the Claude Agent SDK."""
    return query(prompt=prompt, options=options)


def production_stream(kind: SessionKind, record_dir: Path | None) -> MessageStream:
    """The SDK, which also records each stream in `record_dir` when the setting is on."""
    if record_dir is None:
        return sdk_stream
    return recording_stream(record_dir, kind)


def default_stream(kind: SessionKind) -> MessageStream:
    """The stream a kind uses when the caller gives none: the SDK, recorded when the setting is
    on."""
    return production_stream(kind, load_settings().record_sessions_dir)


def recording_stream(
    record_dir: Path, kind: SessionKind, inner: MessageStream = sdk_stream
) -> MessageStream:
    """`inner`, with each message also written to `<record_dir>/<kind>-<time>.jsonl`: one JSON
    object per line, `{"class": <SDK class name>, "fields": {...}}`, nested the same way. A plain
    object with exactly the keys `class` and `fields`, such as a reader answer, is written as
    `{"class": "dict", "fields": {...}}`, so it does not replay as an SDK object.
    `replay_stream` reads the file back.

    The file holds only what the module reads (see `_recorded`); the session itself gets every
    message whole."""

    async def stream(prompt: str, options: ClaudeAgentOptions) -> AsyncIterator[Message]:
        with _open_recording(record_dir, kind) as file:
            async for message in inner(prompt, options):
                _write_recorded(file, message)
                yield message

    return stream


class RecordingError(Exception):
    """The app could not record a stream. Not a session without a result: a reader call is not
    tried again, and a session does not turn it into a `SessionError`."""


def _open_recording(record_dir: Path, kind: SessionKind) -> TextIO:
    try:
        record_dir.mkdir(parents=True, exist_ok=True)
        started = datetime.now(UTC).strftime("%Y%m%d-%H%M%S-%f")
        return (record_dir / f"{kind}-{started}.jsonl").open("a")
    except OSError as error:
        raise RecordingError(f"the recording cannot start: {error}") from error


def _write_recorded(file: TextIO, message: Message) -> None:
    try:
        recorded = _recorded(message)
        if recorded is not None:
            file.write(json.dumps(recorded, ensure_ascii=False) + "\n")
            file.flush()
    except Exception as error:
        # Every error here is the app's own, such as a full disk or an answer JSON cannot hold.
        raise RecordingError(f"the recording failed: {type(error).__name__}: {error}") from error


RECORDED_INPUT_CHARACTERS = 500
"""A recording cuts each text in a tool call's input to this length, except a field whose cut
would change the short description the module makes of the call."""

DESCRIBED_FIELDS = ("description", "command", "file_path")
"""The fields of a tool input that `describe_tool_call` reads."""

RESULT_FIELDS = (
    # The SDK needs these to build the message again.
    "subtype",
    "duration_ms",
    "duration_api_ms",
    "is_error",
    "num_turns",
    "session_id",
    # What the module reads.
    "total_cost_usd",
    "result",
    "structured_output",
    "errors",
    "api_error_status",
)


def _recorded(message: Message) -> JsonObject | None:
    """What a recording keeps of a message: the text and tool calls of an assistant message, and
    the fields of a result that the module reads, with the reader answer whole. Every other
    message, such as tool results with their images, is left out: the module does not read it."""
    if isinstance(message, AssistantMessage):
        blocks = [_recorded_block(block) for block in message.content]
        content = [block for block in blocks if block is not None]
        return _encoded_object(
            message,
            {
                "content": content,
                "model": message.model,
                "parent_tool_use_id": message.parent_tool_use_id,
            },
        )
    if isinstance(message, ResultMessage):
        fields = {name: _encode(getattr(message, name)) for name in RESULT_FIELDS}
        return _encoded_object(message, fields)
    return None


def _recorded_block(block: object) -> JsonObject | None:
    if isinstance(block, TextBlock):
        return _encoded_object(block, {"text": block.text})
    if isinstance(block, ToolUseBlock):
        tool_input = _encode(_recorded_input(block))
        return _encoded_object(block, {"id": block.id, "name": block.name, "input": tool_input})
    return None


def _recorded_input(block: ToolUseBlock) -> dict[str, object]:
    """The tool input with its texts cut. A field the description reads stays whole when its cut
    would change the description, such as a command after 500 spaces or a long description."""
    cut = {key: _cut_texts(value) for key, value in block.input.items()}
    description = describe_tool_call(block)
    for key in DESCRIBED_FIELDS:
        if key not in block.input:
            continue
        with_this_field_cut = replace(block, input={**block.input, key: cut[key]})
        if describe_tool_call(with_this_field_cut) != description:
            cut[key] = block.input[key]
    return cut


def _cut_texts(value: object) -> object:
    if isinstance(value, str):
        return value[:RECORDED_INPUT_CHARACTERS]
    if isinstance(value, list):
        return [_cut_texts(item) for item in value]
    if isinstance(value, dict):
        return {key: _cut_texts(item) for key, item in value.items()}
    return value


def _encoded_object(value: object, fields: dict[str, object]) -> JsonObject:
    return {"class": type(value).__name__, "fields": fields}


def replay_stream(path: Path) -> MessageStream:
    """The messages of a recorded or hand-built stream file, whatever the prompt and options."""

    async def stream(prompt: str, options: ClaudeAgentOptions) -> AsyncIterator[Message]:
        for number, line in enumerate(path.read_text().splitlines(), start=1):
            if not line.strip():
                continue
            message = _decode(json.loads(line))
            if not isinstance(message, Message):
                raise ValueError(f"{path.name}:{number} is not a message")
            yield message

    return stream


PLAIN_OBJECT_CLASS = "dict"
"""The class name of a plain object that would otherwise look like an encoded SDK object."""


def _encode(value: object) -> object:
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        fields = {f.name: _encode(getattr(value, f.name)) for f in dataclasses.fields(value)}
        return {"class": type(value).__name__, "fields": fields}
    if isinstance(value, list):
        return [_encode(item) for item in value]
    if isinstance(value, dict):
        encoded = {key: _encode(item) for key, item in value.items()}
        if value.keys() == {"class", "fields"}:
            return {"class": PLAIN_OBJECT_CLASS, "fields": encoded}
        return encoded
    return value


def _decode(value: object) -> object:
    if isinstance(value, list):
        return [_decode(item) for item in value]
    if not isinstance(value, dict):
        return value
    if value.keys() != {"class", "fields"}:
        return {key: _decode(item) for key, item in value.items()}
    if value["class"] == PLAIN_OBJECT_CLASS and isinstance(value["fields"], dict):
        return {key: _decode(item) for key, item in value["fields"].items()}
    cls = getattr(sdk_types, str(value["class"]), None)
    if not (isinstance(cls, type) and dataclasses.is_dataclass(cls)):
        raise ValueError(f"{value['class']} is not a message class of the SDK")
    fields = value["fields"]
    if not isinstance(fields, dict):
        raise ValueError(f"the fields of {value['class']} are not an object")
    return cls(**{name: _decode(item) for name, item in fields.items()})


class SessionError(Exception):
    """No usable result came: a crash, a timeout, a reader call that used up its tries, or a
    reader answer of the wrong type."""


@dataclass(frozen=True)
class Answer:
    """The answer of a reader call."""

    output: object
    """The JSON object when the call had a schema, else the text. Read it with `object_output` or
    `text_output` of `reader.py`."""
    cost_usd: float


@dataclass(frozen=True)
class RetryRules:
    """How a reader call is tried again. A session is never tried again (ADR 0015)."""

    tries: int = 3
    timeout_seconds: float = 600
    first_rate_limit_wait_seconds: float = 30
    """A rate limit (429) waits this long, then twice as long each time, without using up a try."""
    last_rate_limit_wait_seconds: float = 480
    """The longest wait; a rate limit after it uses up a try."""


READER_RETRY = RetryRules()

Sleep = Callable[[float], Awaitable[None]]


def reader_options(
    system_prompt: str, folder: Path, model: str, schema: JsonObject | None
) -> ClaudeAgentOptions:
    """A reader call: no tools, an answer schema when the caller gives one."""
    return isolated_options(
        system_prompt=system_prompt,
        model=model,
        cwd=folder,
        extras=SessionExtras(output_schema=schema, max_turns=3),
    )


async def reader_call(
    prompt: str,
    *,
    system_prompt: str,
    folder: Path,
    model: str,
    schema: JsonObject | None = None,
    stream: MessageStream | None = None,
    retry: RetryRules = READER_RETRY,
    sleep: Sleep = asyncio.sleep,
) -> Answer:
    """The answer of one tool-less call. Raises `SessionError` when every try failed."""
    options = reader_options(system_prompt, folder, model, schema)
    messages = stream or default_stream("reader")
    # The reader's cost stays a float until `work/proposal.json` may hold an unknown cost: a try
    # that timed out or a result without a cost adds nothing.
    cost, failures, error = 0.0, 0, ""
    rate_limit_wait = retry.first_rate_limit_wait_seconds
    while failures < retry.tries:
        try:
            result = await asyncio.wait_for(
                _last_result(messages(prompt, options)), retry.timeout_seconds
            )
        except TimeoutError:
            failures, error = failures + 1, f"no answer after {retry.timeout_seconds:g} s"
            continue
        except ClaudeSDKError as sdk_error:
            failures, error = failures + 1, str(sdk_error)
            continue
        except RecordingError:
            raise
        except Exception as crash:
            # The stream is the module's seam: a crash from outside the SDK, such as a full disk or
            # a recording that cannot be read, is a try without a result too.
            failures, error = failures + 1, f"{type(crash).__name__}: {crash}"
            continue
        cost += result.total_cost_usd or 0
        output = result.structured_output if schema else result.result
        if not result.is_error and output is not None:
            return Answer(output, cost)
        # An error result often has no text; its `errors` hold the SDK's reason.
        error = result.result or "; ".join(result.errors or []) or result.subtype
        if result.api_error_status == 429 and rate_limit_wait <= retry.last_rate_limit_wait_seconds:
            # Rate limited even after Claude Code's own retries: wait without using up a try.
            await sleep(rate_limit_wait)
            rate_limit_wait *= 2
            continue
        failures += 1
    raise SessionError(f"reader call failed: {error}")


async def _last_result(messages: AsyncIterator[Message]) -> ResultMessage:
    result = None
    try:
        async for message in messages:
            if isinstance(message, ResultMessage):
                result = message
    except ResultError:
        # The SDK raises this after the error result it has already yielded, such as a 429; that
        # result says why the try failed and what it cost.
        if result is None:
            raise
    if result is None:
        raise ClaudeSDKError("no result message")
    return result


SessionEventKind = Literal["tool_call", "text"]
SessionEventSink = Callable[[SessionEventKind, str], object]
"""`on_event(kind, text)`: a tool call with a short description, or a text block. Its return
value is not used."""


@dataclass(frozen=True)
class SessionOutcome:
    """How a session ended with a result, also an error result."""

    session_id: str
    reply: str
    """The result's text, else the session's last text block."""
    cost_usd: float | None
    """None when the session ended without saying what it cost."""
    error: str | None
    """Why an error result ended the session; None when it succeeded."""
    output: object = None
    """The result's structured output: the answer of a session with an answer schema."""
    has_hit_budget: bool = False
    """Whether the session ended because it used up its `max_budget_usd`."""

    @property
    def is_error(self) -> bool:
        return self.error is not None


SKILL_LINK = ".claude/skills/extract-game-components"
"""Where the extraction session finds the skill, relative to its folder. The session runs the
script through this relative path, as the skill's test runs did: with an absolute path the model
starts aliasing it, and the aliased command no longer matches the allowed tool."""
EXTRACTION_TOOLS = ["Bash", "Read", "Write", "Edit", "Agent"]
EXTRACTION_BUDGET_USD = 12.0
"""Only stops a run that loops; a normal run's orchestrator costs a few dollars."""


def extraction_options(system_prompt: str, folder: Path, model: str) -> ClaudeAgentOptions:
    """An extraction session: the setup of the skill's `run.sh` on top of the isolated options,
    with the guard on its folder."""
    options = isolated_options(
        system_prompt=system_prompt,
        model=model,
        cwd=folder,
        extras=SessionExtras(allowed_tools=[f"Bash({SKILL_LINK}/extract.py *)"]),
    )
    return replace(
        options,
        effort="medium",
        tools=list(EXTRACTION_TOOLS),
        # Edit rules cover every file tool.
        disallowed_tools=["Edit(.claude/**)"],
        # The skill's test runs ran in auto mode: batch.sh overrides the acceptEdits of run.sh.
        permission_mode="auto",
        hooks={"PreToolUse": [guard(folder.resolve())]},
        max_budget_usd=EXTRACTION_BUDGET_USD,
        # The subagent of the handover runs in the background and is cut off unless background
        # tasks are disabled.
        env={**options.env, "CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1"},
        extra_args={"safe-mode": None, "no-chrome": None},
        # The Logbook needs the subagent's text as well as its tool calls.
        forward_subagent_text=True,
    )


async def extraction_session(
    prompt: str,
    *,
    system_prompt: str,
    folder: Path,
    model: str,
    on_event: SessionEventSink | None = None,
    stream: MessageStream | None = None,
) -> SessionOutcome:
    """Runs the extraction session until its final reply.

    Raises `SessionError` when it ends without a result."""
    options = extraction_options(system_prompt, folder, model)
    return await _run_session(prompt, options, stream or default_stream("extraction"), on_event)


ANALYSIS_TOOLS = ["Bash", "Read", "Write", "Edit"]


def analysis_options(
    system_prompt: str, folder: Path, model: str, resume: str | None = None
) -> ClaudeAgentOptions:
    """An analysis session: Claude Code's own system prompt with the caller's text appended, the
    file and shell tools the kit needs, and the guard on its folder."""
    options = isolated_options(
        system_prompt={"type": "preset", "preset": "claude_code", "append": system_prompt},
        model=model,
        cwd=folder,
        extras=SessionExtras(allowed_tools=ANALYSIS_TOOLS),
    )
    # No max_budget_usd, unlike the extraction: the kit's runs go to completion.
    return replace(
        options,
        effort="high",
        tools=list(ANALYSIS_TOOLS),
        permission_mode="acceptEdits",
        hooks={"PreToolUse": [guard(folder.resolve())]},
        env={**options.env, "PYTHONDONTWRITEBYTECODE": "1"},
        extra_args={"safe-mode": None, "no-chrome": None, "disable-slash-commands": None},
        resume=resume,
    )


async def analysis_session(
    prompt: str,
    *,
    system_prompt: str,
    folder: Path,
    model: str,
    resume: str | None = None,
    on_event: SessionEventSink | None = None,
    stream: MessageStream | None = None,
) -> SessionOutcome:
    """Runs a new or resumed analysis session until it ends its turn.

    Raises `SessionError` when it ends without a result."""
    options = analysis_options(system_prompt, folder, model, resume)
    return await _run_session(prompt, options, stream or default_stream("analysis"), on_event)


@dataclass(frozen=True)
class RunningCost:
    """The cost of a session that is resumed (ADR 0015). Each turn reports a running total for
    the whole session."""

    total_usd: float | None = None
    """What the session cost so far; None when the latest turn reported no cost."""
    largest_usd: float | None = None
    """The largest running total that any turn reported, also when a later turn reported none."""

    def after(self, reported: float | None) -> "RunningCost":
        """The cost after a turn that reported `reported`."""
        if reported is None:
            return RunningCost(None, self.largest_usd)
        largest = reported if self.largest_usd is None else max(self.largest_usd, reported)
        return RunningCost(largest, largest)

    def left_of(self, budget_usd: float) -> float:
        """What is left of `budget_usd` after the largest running total the session reported."""
        return budget_usd - (self.largest_usd or 0.0)


NEW_SESSION_COST = RunningCost()

SupervisorDecision = Literal["continue", "retry", "stop"]
SUPERVISOR_DECISIONS: tuple[SupervisorDecision, ...] = get_args(SupervisorDecision)
SUPERVISOR_TOOLS = ["Read", "Grep", "Glob"]
SUPERVISOR_BUDGET_USD = 2.0
"""For the whole run: each resumed turn gets what is left of it."""
SUPERVISOR_BUDGET_USED = (
    f"the Supervisor used up its budget of ${SUPERVISOR_BUDGET_USD:g} for the run"
)
SUPERVISOR_TIMEOUT_SECONDS = 600.0
"""A turn that gives no answer in this time fails, as one try of a reader call does."""
NON_BLANK = r"\S"
"""Text with at least one character that is not white space."""
SUPERVISOR_SCHEMA: JsonObject = {
    "type": "object",
    "properties": {
        "decision": {"type": "string", "enum": list(SUPERVISOR_DECISIONS)},
        "reason": {"type": "string", "minLength": 1, "pattern": NON_BLANK},
        "note": {"type": "string"},
    },
    "required": ["decision", "reason"],
    "additionalProperties": False,
}


@dataclass(frozen=True)
class SupervisorAnswer:
    """The decision of the Supervisor at one step boundary (ADR 0008)."""

    decision: SupervisorDecision
    reason: str
    note: str | None
    session_id: str
    cost: RunningCost


class SupervisorError(SessionError):
    """The Supervisor gave no decision: a crash, a timeout, an error result such as a used-up
    budget, or an answer outside its schema. The run then follows its fixed rule (ADR 0008)."""

    def __init__(
        self,
        message: str,
        session_id: str | None,
        cost: RunningCost,
        has_hit_budget: bool = False,
    ) -> None:
        super().__init__(message)
        self.session_id = session_id
        """The session to resume at the next boundary; None when no result named it."""
        self.cost = cost
        self.has_hit_budget = has_hit_budget
        """Whether the Supervisor used up its budget for the run: it is not asked again."""


class SupervisorOutput(BaseModel):
    """The structured output of a Supervisor turn, as `SUPERVISOR_SCHEMA` describes it."""

    model_config = ConfigDict(extra="forbid", strict=True)

    decision: SupervisorDecision
    reason: str = Field(min_length=1, pattern=NON_BLANK)
    note: str | None = None


def _supervisor_answer(output: object) -> SupervisorOutput | None:
    """The answer of a turn, or None when it is outside the schema."""
    try:
        return SupervisorOutput.model_validate(output)
    except ValidationError:
        return None


def supervisor_options(
    system_prompt: str, folder: Path, model: str, resume: str | None = None
) -> ClaudeAgentOptions:
    """A Supervisor session: read-only file tools on the run folder behind the guard, an answer
    schema and the budget for the whole run. A resumed turn gets what is left of the budget
    (`supervisor_session`)."""
    options = isolated_options(
        system_prompt=system_prompt,
        model=model,
        cwd=folder,
        extras=SessionExtras(allowed_tools=SUPERVISOR_TOOLS, output_schema=SUPERVISOR_SCHEMA),
    )
    return replace(
        options,
        effort="medium",
        tools=list(SUPERVISOR_TOOLS),
        hooks={"PreToolUse": [guard(folder.resolve(), SUPERVISOR_REACH)]},
        max_budget_usd=SUPERVISOR_BUDGET_USD,
        extra_args={"safe-mode": None, "no-chrome": None, "disable-slash-commands": None},
        resume=resume,
    )


async def supervisor_session(
    prompt: str,
    *,
    system_prompt: str,
    folder: Path,
    model: str,
    resume: str | None = None,
    cost: RunningCost = NEW_SESSION_COST,
    stream: MessageStream | None = None,
    timeout_seconds: float = SUPERVISOR_TIMEOUT_SECONDS,
) -> SupervisorAnswer:
    """Starts a new Supervisor session, or resumes the one with id `resume`, and returns its
    decision. `cost` is the session's cost before this turn.

    Raises `SupervisorError` when no decision comes, also without a session when nothing is left
    of the budget for the run, and for an answer whose cost goes over that budget."""
    left = cost.left_of(SUPERVISOR_BUDGET_USD)
    if left <= 0:
        raise SupervisorError(SUPERVISOR_BUDGET_USED, resume, cost, has_hit_budget=True)
    options = replace(supervisor_options(system_prompt, folder, model, resume), max_budget_usd=left)
    messages = stream or default_stream("supervisor")
    try:
        outcome = await asyncio.wait_for(
            _run_session(prompt, options, messages, None), timeout_seconds
        )
    except TimeoutError as error:
        raise SupervisorError(
            f"the session failed: no answer after {timeout_seconds:g} s", resume, cost.after(None)
        ) from error
    except SessionError as error:
        raise SupervisorError(str(error), resume, cost.after(None)) from error
    cost = cost.after(outcome.cost_usd)
    if outcome.error is not None:
        raise SupervisorError(outcome.error, outcome.session_id, cost, outcome.has_hit_budget)
    if cost.left_of(SUPERVISOR_BUDGET_USD) < 0:
        raise SupervisorError(
            f"the Supervisor went over its budget of ${SUPERVISOR_BUDGET_USD:g} for the run: "
            f"the session cost ${cost.largest_usd:.2f}",
            outcome.session_id,
            cost,
            has_hit_budget=True,
        )
    parsed = _supervisor_answer(outcome.output)
    if parsed is None:
        raise SupervisorError(
            f"the Supervisor answered outside its schema: {outcome.output!r}"[:500],
            outcome.session_id,
            cost,
        )
    return SupervisorAnswer(parsed.decision, parsed.reason, parsed.note, outcome.session_id, cost)


async def _run_session(
    prompt: str,
    options: ClaudeAgentOptions,
    stream: MessageStream,
    on_event: SessionEventSink | None,
) -> SessionOutcome:
    """Reads the session's messages, sends its events, and returns how it ended."""
    reply, result = "", None
    messages = stream(prompt, options)
    # Only the stream's own errors become a SessionError: an error of the app's code, such as the
    # event sink, keeps its type and traceback for the run that logs it.
    while (message := await _next_message(messages, result is not None)) is not None:
        if isinstance(message, AssistantMessage):
            reply = _send_blocks(message, on_event) or reply
        elif isinstance(message, ResultMessage):
            result = message
    if result is None:
        raise SessionError("the session ended without a result")
    return SessionOutcome(
        session_id=result.session_id,
        reply=result.result or reply,
        cost_usd=result.total_cost_usd,
        error=_error_reason(result) if result.is_error else None,
        output=result.structured_output,
        has_hit_budget=result.subtype == "error_max_budget_usd",
    )


async def _next_message(messages: AsyncIterator[Message], has_result: bool) -> Message | None:
    """The stream's next message, None at its end. Raises `SessionError` when the stream fails
    before it gave a result."""
    try:
        return await anext(messages)
    except StopAsyncIteration:
        return None
    except ResultError as error:
        # The SDK raises this after the error result it has already yielded, such as at the usage
        # limit; that result has what the session cost.
        if has_result:
            return None
        raise SessionError(f"the session failed: {error}") from error
    except ClaudeSDKError as error:
        raise SessionError(f"the session failed: {error}") from error
    except TimeoutError as error:
        raise SessionError("the session failed: it timed out") from error
    except RecordingError:
        raise
    except Exception as error:
        # As in `reader_call`: a crash from outside the SDK is a session without a result too.
        raise SessionError(f"the session failed: {type(error).__name__}: {error}") from error


def _send_blocks(message: AssistantMessage, on_event: SessionEventSink | None) -> str:
    """Sends tool calls and top-level text as events. Returns the last top-level text."""
    text = ""
    for block in message.content:
        if isinstance(block, ToolUseBlock) and on_event:
            on_event("tool_call", describe_tool_call(block))
        elif (
            isinstance(block, TextBlock)
            and block.text.strip()
            and message.parent_tool_use_id is None
        ):
            text = block.text.strip()
            if on_event:
                on_event("text", text)
    return text


def describe_tool_call(block: ToolUseBlock) -> str:
    """Returns the tool name and a short description for the run and analysis logs."""
    args = block.input
    if block.name == "Bash":
        if description := args.get("description"):
            return f"Bash {description}"
        command = str(args.get("command", "")).strip().split("\n")[0][:COMMAND_WORDS]
        return f"Bash $ {command}" if command else "Bash"
    # The model writes the input, so a file path is not always a string.
    if isinstance(args.get("file_path"), str):
        return f"{block.name} {Path(args['file_path']).name}"
    if "description" in args:
        return f"{block.name} {args['description']}"
    return block.name


def _error_reason(result: ResultMessage) -> str:
    """Why an error result ended the session: how it ended, the API status and the errors."""
    # A failed API call ends as subtype "success" with its status instead.
    how = [result.subtype] if result.subtype != "success" else []
    if result.api_error_status is not None:
        how.append(f"API status {result.api_error_status}")
    reason = "the session failed" + (f" ({', '.join(how)})" if how else "")
    if result.errors:
        reason += ": " + "; ".join(result.errors)
    return reason
