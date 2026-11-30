"""Serves the agent's tools as the in-process MCP server `extract`, and runs one tool by name.

`build_server` turns the `TOOLS` table into the MCP server; `call_tool` runs one tool by name
without MCP (the CLI and the tests use it).
"""

import logging
from typing import Required, TypedDict

from claude_agent_sdk import SdkMcpTool, create_sdk_mcp_server
from claude_agent_sdk.types import McpSdkServerConfig

from ..json_types import JsonObject
from .queue import ReadLimits
from .reader import Reader, ReaderError
from .tools import TOOLS, Content, Context, ToolArguments
from .workspace import ExtractionError, Workspace

log = logging.getLogger(__name__)

SERVER_NAME = "extract"


class ToolResult(TypedDict, total=False):
    """An MCP tool result."""

    content: Required[Content]
    is_error: bool


def allowed_tool_names() -> list[str]:
    """The names the agent session may call: `mcp__extract__<name>`."""
    return [f"mcp__{SERVER_NAME}__{name}" for name in TOOLS]


# ---------------------------------------------------------------- running a tool


async def run_tool(context: Context, name: str, args: ToolArguments) -> ToolResult:
    """Runs one tool and returns an MCP result: `content`, and `is_error` when the step failed."""
    if name not in TOOLS:
        return _error_result(f"unknown tool {name!r}; tools: {', '.join(TOOLS)}")
    function = TOOLS[name][2]
    try:
        output = await function(context, args or {})
    except (ExtractionError, ReaderError) as error:
        return _error_result(str(error))
    except Exception as error:
        # Boundary: a bug in a step must not end the agent session. The error goes to the log and
        # to the agent as an error result, and the agent reports it in its reply.
        log.exception("tool %s failed", name)
        return _error_result(f"{name} failed unexpectedly: {error!r}")
    content: Content = [{"type": "text", "text": output}] if isinstance(output, str) else output
    return {"content": content}


def _error_result(message: str) -> ToolResult:
    return {"content": [{"type": "text", "text": message}], "is_error": True}


def build_server(workspace: Workspace, reader: Reader, limits: ReadLimits) -> McpSdkServerConfig:
    """The in-process MCP server with every tool in `TOOLS`."""
    context = Context(workspace, reader, limits)

    def make_tool(name: str, description: str, schema: JsonObject) -> SdkMcpTool[JsonObject]:
        async def handler(args: JsonObject) -> JsonObject:
            # The SDK takes a plain dict.
            return dict(await run_tool(context, name, args))

        return SdkMcpTool(name=name, description=description, input_schema=schema, handler=handler)

    tools = [
        make_tool(name, description, schema) for name, (description, schema, _) in TOOLS.items()
    ]
    return create_sdk_mcp_server(SERVER_NAME, tools=tools)


async def call_tool(
    workspace: Workspace, reader: Reader, limits: ReadLimits, name: str, args: ToolArguments
) -> str:
    """Runs one step by name, without MCP. Images show as `[image]`; an error as `ERROR: ...`."""
    result = await run_tool(Context(workspace, reader, limits), name, args)
    parts = [block["text"] if block["type"] == "text" else "[image]" for block in result["content"]]
    text = "\n".join(parts)
    return f"ERROR: {text}" if result.get("is_error") else text
