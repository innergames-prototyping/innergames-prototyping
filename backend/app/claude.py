"""Options for every Claude Agent SDK session the app starts.

A session uses only what the app gives it. It loads nothing from the user's own Claude
Code setup: no CLAUDE.md, settings, skills, hooks, memory or MCP servers. It has no built-in tools
unless the caller adds them to these options, as the extraction and analysis sessions do.
"""

import shutil
from dataclasses import dataclass, field
from pathlib import Path

from claude_agent_sdk import ClaudeAgentOptions, ToolUseBlock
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


def describe_tool_call(block: ToolUseBlock) -> str:
    """A tool call in a few words, as `<tool> <what it does>`, for the run's events.

    A command without a description reads `Bash $ <its first line>`, so a reader can tell the
    shell text from the words."""
    args = block.input
    if block.name == "Bash":
        if description := args.get("description"):
            return f"Bash {description}"
        command = str(args.get("command", "")).strip().split("\n")[0][:COMMAND_WORDS]
        return f"Bash $ {command}" if command else "Bash"
    if "file_path" in args:
        return f"{block.name} {Path(args['file_path']).name}"
    if "description" in args:
        return f"{block.name} {args['description']}"
    return block.name
