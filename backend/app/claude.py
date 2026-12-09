"""Every Claude Agent SDK session and reader call the app starts, by its kind (ADR 0015).

A session uses only what the app gives it. It loads nothing from the user's own Claude
Code setup: no CLAUDE.md, settings, skills, hooks, memory or MCP servers. It has no built-in tools
unless the caller adds them to these options, as the extraction and analysis sessions do.
"""

import asyncio
import shutil
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path

from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKError, Message, ResultMessage, query
from claude_agent_sdk.types import McpServerConfig, SystemPromptPreset

from .json_types import JsonObject

# The SDK starts the CLI with the backend's own environment plus these. "0" overrides an inherited
# "1" (set by a developer's Claude Code settings), which would remove the built-in agents and
# break the skill's handover subagent.
ISOLATED_ENV = {
    "CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS": "0",
    "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
    "ENABLE_CLAUDEAI_MCP_SERVERS": "false",
}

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


def sdk_stream(prompt: str, options: ClaudeAgentOptions) -> AsyncIterator[Message]:
    """The messages of a real session, started through the Claude Agent SDK."""
    return query(prompt=prompt, options=options)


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
    messages = stream or sdk_stream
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
        cost += result.total_cost_usd or 0
        output = result.structured_output if schema else result.result
        if not result.is_error and output is not None:
            return Answer(output, cost)
        error = result.result or result.subtype
        if result.api_error_status == 429 and rate_limit_wait <= retry.last_rate_limit_wait_seconds:
            # Rate limited even after Claude Code's own retries: wait without using up a try.
            await sleep(rate_limit_wait)
            rate_limit_wait *= 2
            continue
        failures += 1
    raise SessionError(f"reader call failed: {error}")


async def _last_result(messages: AsyncIterator[Message]) -> ResultMessage:
    result = None
    async for message in messages:
        if isinstance(message, ResultMessage):
            result = message
    if result is None:
        raise ClaudeSDKError("no result message")
    return result
