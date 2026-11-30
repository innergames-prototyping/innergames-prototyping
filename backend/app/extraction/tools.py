"""The agent's tools: one thin wrapper per step.

`TOOLS` is the one table of name -> (description, input schema, function). `tool_server.py` serves
it as an in-process MCP server and runs one tool by name. A tool that cannot go on raises
`ExtractionError`; the agent sees the message as an error result and the run goes on.
"""

import asyncio
import json
from collections.abc import Awaitable, Callable, Sized
from dataclasses import dataclass
from typing import Literal, TypedDict

from PIL import Image, UnidentifiedImageError

from ..json_types import JsonObject
from . import assemble, check, cost, grouping, layout, orient, reading, regions, render, rules
from .images import png_base64
from .queue import ReadLimits
from .reader import Reader
from .workspace import ExtractionError, Workspace

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg"}
MAX_IMAGES_PER_CALL = 20


class TextBlock(TypedDict):
    """An MCP text block."""

    type: Literal["text"]
    text: str


class ImageBlock(TypedDict):
    """An MCP image block: a base64 PNG."""

    type: Literal["image"]
    data: str
    mimeType: str


Content = list[TextBlock | ImageBlock]
"""MCP content blocks: text blocks and image blocks."""


@dataclass(frozen=True)
class Context:
    """What every tool works with: the run's workspace, the reader and the read limits."""

    workspace: Workspace
    reader: Reader
    limits: ReadLimits


ToolArguments = JsonObject
"""The arguments of a tool call, as the agent sends them; `TOOLS` has the schema of each."""

ToolFunction = Callable[[Context, ToolArguments], Awaitable[str | Content]]


# ---------------------------------------------------------------- wrappers
# Each wrapper runs one step. CPU-heavy sync steps run in a thread, so the server stays responsive.


async def _render_pdfs(context: Context, args: ToolArguments) -> str:
    return await asyncio.to_thread(render.render_pdfs, context.workspace)


async def _lines(context: Context, args: ToolArguments) -> str:
    page = _required(args, "page")
    if not isinstance(page, str):
        raise ExtractionError("`page` must be the name of a page render, e.g. cards_p1")
    return await asyncio.to_thread(render.page_lines, context.workspace, page)


async def _update_config(context: Context, args: ToolArguments) -> str:
    changes = _required(args, "changes")
    if isinstance(changes, str):
        changes = _parse_json_object(changes)
    if not isinstance(changes, dict):
        raise ExtractionError("`changes` must be a JSON object of top-level config keys")
    config = context.workspace.update_config(changes)
    return config_summary(config.model_dump(mode="json", exclude_defaults=True))


def config_summary(config: JsonObject) -> str:
    """What is in the config now: one line per key, with the number of entries of a list.

    `config` is the config as `ExtractionConfig.model_dump` gives it: `game` is an object, every
    other key a list or an object."""
    lines = ["config saved. It has now:"]
    for key, value in config.items():
        if key == "game" and isinstance(value, dict):
            lines.append(f"  game: {value.get('title')}")
        elif isinstance(value, Sized):
            lines.append(f"  {key}: {len(value)} entries")
    return "\n".join(lines)


async def _view_images(context: Context, args: ToolArguments) -> Content:
    paths = _required(args, "paths")
    if not isinstance(paths, list) or not all(isinstance(path, str) for path in paths):
        raise ExtractionError("`paths` must be a list of run-relative paths")
    if len(paths) > MAX_IMAGES_PER_CALL:
        raise ExtractionError(
            f"at most {MAX_IMAGES_PER_CALL} images per call; you gave {len(paths)}. "
            "Split them over two calls."
        )
    content: Content = []
    for relative in paths:
        content.append({"type": "text", "text": relative})
        content.append(await asyncio.to_thread(_image_block, context.workspace, relative))
    return content


def _image_block(workspace: Workspace, relative: str) -> ImageBlock:
    path = workspace.resolve(relative)
    if path.suffix.lower() not in IMAGE_SUFFIXES:
        raise ExtractionError(f"{relative!r} is not an image (png, jpg or jpeg)")
    if not path.is_file():
        raise ExtractionError(f"{relative!r} does not exist")
    try:
        with Image.open(path) as image:
            data = png_base64(image)
    except UnidentifiedImageError as error:
        raise ExtractionError(f"{relative!r} is not a readable image") from error
    return {"type": "image", "data": data, "mimeType": "image/png"}


async def _crop(context: Context, args: ToolArguments) -> str:
    return await asyncio.to_thread(layout.crop_items, context.workspace)


async def _group(context: Context, args: ToolArguments) -> str:
    return await asyncio.to_thread(grouping.group_designs, context.workspace)


async def _orient(context: Context, args: ToolArguments) -> str:
    return await orient.orient_designs(context.workspace, context.reader, context.limits)


async def _preview(context: Context, args: ToolArguments) -> str:
    return await asyncio.to_thread(regions.preview_regions, context.workspace)


async def _read(context: Context, args: ToolArguments) -> str:
    designs = args.get("designs")
    if designs is not None and (
        not isinstance(designs, list) or not all(isinstance(design, str) for design in designs)
    ):
        raise ExtractionError("`designs` must be a list of design ids, e.g. d001")
    return await reading.read_all(context.workspace, context.reader, context.limits, designs)


async def _read_rules(context: Context, args: ToolArguments) -> str:
    return await rules.read_rules(context.workspace, context.reader, context.limits)


async def _check(context: Context, args: ToolArguments) -> str:
    return await asyncio.to_thread(check.run_check, context.workspace)


async def _assemble(context: Context, args: ToolArguments) -> str:
    force = bool(args.get("force", False))
    return await asyncio.to_thread(assemble.assemble, context.workspace, force)


async def _cost(context: Context, args: ToolArguments) -> str:
    return await asyncio.to_thread(cost.cost_report, context.workspace)


def _required(args: ToolArguments, name: str) -> object:
    if name not in args:
        raise ExtractionError(f"missing argument `{name}`")
    return args[name]


def _parse_json_object(text: str) -> object:
    try:
        return json.loads(text)
    except json.JSONDecodeError as error:
        raise ExtractionError(f"`changes` is not valid JSON: {error}") from error


# ---------------------------------------------------------------- the table

NO_ARGS: JsonObject = {"type": "object", "properties": {}}

TOOLS: dict[str, tuple[str, JsonObject, ToolFunction]] = {
    "render_pdfs": (
        "Render every uploaded PDF: page images, previews (work/preview/) and the text layer. "
        "Run it first, then open the previews with view_images.",
        NO_ARGS,
        _render_pdfs,
    ),
    "lines": (
        "Print the cut lines (xs, ys) found on one page render, for a grid layout. "
        "`page` is '<pdf stem>_p<page>', e.g. 'cards_p1'.",
        {
            "type": "object",
            "properties": {"page": {"type": "string", "description": "e.g. cards_p1"}},
            "required": ["page"],
        },
        _lines,
    ),
    "update_config": (
        "Replace top-level keys of the extraction config (game, sources, layouts, kinds, "
        "rules_items, back_kinds, expect, separate, overrides, rules_regions, rules_fixes, "
        "rules_excluded, extraction_notes). A key you give is replaced as a whole. Returns what "
        "the config holds now, or the validation error (then nothing is saved).",
        {
            "type": "object",
            "properties": {
                "changes": {
                    "type": "object",
                    "description": "Top-level config keys and their new values.",
                }
            },
            "required": ["changes"],
        },
        _update_config,
    ),
    "view_images": (
        f"Open images so you can see them. `paths` are run-relative paths such as "
        f"'work/preview/items_1.png'. Open all images of a round in one call (max "
        f"{MAX_IMAGES_PER_CALL}).",
        {
            "type": "object",
            "properties": {"paths": {"type": "array", "items": {"type": "string"}}},
            "required": ["paths"],
        },
        _view_images,
    ),
    "crop": (
        "Cut every item out of the component pages, following the layouts in the config.",
        NO_ARGS,
        _crop,
    ),
    "group": (
        "Group pixel-identical fronts into designs and match backs. Run after crop.",
        NO_ARGS,
        _group,
    ),
    "orient": (
        "Read cheaply which way each design's text runs and print ORIENTATION lines for items to "
        "turn. Run after group.",
        NO_ARGS,
        _orient,
    ),
    "preview": (
        "Draw the rules regions on work/preview/regions_*.png and flag printed text outside "
        "every region as UNCOVERED.",
        NO_ARGS,
        _preview,
    ),
    "read": (
        "Read every design and every rules region with reader calls, then run check. Takes "
        "minutes. Reads are cached, so after a config change only changed parts are read again.",
        {
            "type": "object",
            "properties": {
                "designs": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Only read these designs (e.g. ['d003']). Default: all.",
                }
            },
        },
        _read,
    ),
    "read_rules": (
        "Read the rules regions again (only changed regions are read), then run preview.",
        NO_ARGS,
        _read_rules,
    ),
    "check": (
        "Run the consistency checks and print every flag with what to do about it.",
        NO_ARGS,
        _check,
    ),
    "assemble": (
        "Write work/components.json, results/rules.md, results/components.json and "
        "work/review.html, and validate them. Fix the config until it prints VALID.",
        {"type": "object", "properties": {"force": {"type": "boolean"}}},
        _assemble,
    ),
    "cost": (
        "Print what the reader calls cost so far.",
        NO_ARGS,
        _cost,
    ),
}

TOOL_NAMES = list(TOOLS)
