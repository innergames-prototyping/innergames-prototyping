"""The extraction: the extract-game-components skill in a headless Claude Code session.

The `RunManager` runs this in place of the agent session of `agent.py`. The session gets the folder
`work/skill/` of the run, laid out as the skill's test runs had it: the uploaded PDFs, and a
read-only copy of the skill at `.claude/skills/extract-game-components`. It has no user
customisations or user settings, no MCP servers, only the tools the extraction needs, and the skill
as the whole system prompt. Its `results/rules.txt` and `results/components.json` are copied to
`results/` of the run unchanged.
"""

import asyncio
import filecmp
import json
import os
import shutil
import signal
from pathlib import Path

from ..settings import Settings
from .agent import AgentResult, EventSink
from .queue import ReadLimits
from .reader import Reader
from .workspace import Workspace

REPO = Path(__file__).resolve().parents[3]
SKILL = REPO / ".claude" / "skills" / "extract-game-components"
# The job folder has its copy of the skill at this relative path, as the test runs had it: with the
# absolute path the model starts aliasing it, and the aliased command no longer matches the allowed
# tool rule.
SKILL_LINK = ".claude/skills/extract-game-components"
RESULT_FILES = ("rules.txt", "components.json")


def system_prompt(workdir: Path) -> str:
    lines = (SKILL / "SKILL.md").read_text().splitlines()
    body_start = [i for i, line in enumerate(lines) if line == "---"][1] + 1
    return (
        "You extract a tabletop game's rules and components from the PDF files in the working "
        f"directory ({workdir}), following the instructions below. Run the script as "
        f"{SKILL_LINK}/extract.py <command> from the working directory; components.schema.json is "
        f"in {SKILL_LINK}. The machine is NixOS: run other tools through nix-shell -p <package> "
        "--run \"<command>\". Don't delete files. Don't change the files in "
        f"{SKILL_LINK}: if the script fails, say where in your final reply instead of patching it. "
        "The instructions below are all of SKILL.md, so don't read that file.\n\n"
        + "\n".join(lines[body_start:])
    )


def command(workdir: Path) -> list[str]:
    return [
        "claude",
        "-p",
        "Extract the PDFs in this folder.",
        "--safe-mode",
        # User settings would add their extra working directories to the session.
        "--setting-sources",
        "project,local",
        "--strict-mcp-config",
        "--no-chrome",
        "--model",
        "haiku",
        "--tools",
        "Bash,Read,Write,Edit",
        "--permission-mode",
        "acceptEdits",
        "--allowedTools",
        f"Bash({SKILL_LINK}/extract.py *)",
        "Bash(nix-shell -p *)",
        # Edit rules cover every file tool.
        "--disallowedTools",
        "Edit(.claude/**)",
        "--system-prompt",
        system_prompt(workdir),
        "--output-format",
        "stream-json",
        "--verbose",
    ]


def prepare(ws: Workspace) -> Path:
    workdir = ws.skill
    workdir.mkdir(parents=True)
    for pdf in ws.pdfs():
        shutil.copy(pdf, workdir / pdf.name)
    skill = workdir / SKILL_LINK
    shutil.copytree(SKILL, skill, ignore=shutil.ignore_patterns("__pycache__"))
    for p in [skill, *skill.rglob("*")]:
        p.chmod(p.stat().st_mode & ~0o222)
    return workdir


def skill_changes(workdir: Path) -> list[str]:
    """Files of the job's copy of the skill that differ from the repo's: a session that made its
    copy writable again and patched it."""

    def walk(cmp: filecmp.dircmp, prefix: str = "") -> list[str]:
        names = cmp.left_only + cmp.right_only + cmp.diff_files + cmp.funny_files
        out = [prefix + n for n in names]
        for name, sub in cmp.subdirs.items():
            out += walk(sub, f"{prefix}{name}/")
        return out

    return sorted(walk(filecmp.dircmp(SKILL, workdir / SKILL_LINK, ignore=["__pycache__"])))


def describe(tool: dict) -> str | None:
    args = tool.get("input", {})
    if tool.get("name") == "Bash":
        return args.get("description") or args.get("command")
    if "file_path" in args:
        return f"{tool['name']} {Path(args['file_path']).name}"
    return None


async def run_skill(
    ws: Workspace, settings: Settings, reader: Reader, limits: ReadLimits, on_event: EventSink
) -> AgentResult:
    """An `AgentFunction`; `settings`, `reader` and `limits` are for the agent session only."""
    workdir = prepare(ws)
    returncode, result = await run_claude(workdir, on_event)
    return deliver(ws, returncode, result, on_event)


def deliver(
    ws: Workspace, returncode: int, result: dict | None, on_event: EventSink
) -> AgentResult:
    """Copies the session's results to the run's when it delivered them both."""
    workdir = ws.skill
    reply = (result or {}).get("result") or ""
    cost = (result or {}).get("total_cost_usd") or 0.0
    if changed := skill_changes(workdir):
        on_event("warning", f"the extraction changed its copy of the skill: {', '.join(changed)}")
    missing = [name for name in RESULT_FILES if not (workdir / "results" / name).is_file()]
    if returncode != 0 or missing:
        why = f"claude exited with code {returncode}" if returncode else f"no {', '.join(missing)}"
        return AgentResult(f"{why}\n\n{reply}".strip(), cost, is_error=True)
    for name in RESULT_FILES:
        shutil.copy(workdir / "results" / name, ws.results / name)
    return AgentResult(reply, cost, is_error=False)


def report(event: dict, on_event: EventSink) -> dict | None:
    """Sends the tool calls and text blocks of one session event to `on_event`; returns the event
    when it is the session's result."""
    if event.get("type") == "assistant":
        for block in event["message"]["content"]:
            if block.get("type") == "tool_use" and (text := describe(block)):
                on_event("tool", text)
            elif block.get("type") == "text" and block["text"].strip():
                on_event("text", block["text"].strip())
    elif event.get("type") == "result":
        return event
    return None


async def run_claude(workdir: Path, on_event: EventSink) -> tuple[int, dict | None]:
    result = None
    with (
        # Unbuffered, so the run's progress (progress.py) sees each line as it comes.
        (workdir / "claude.jsonl").open("wb", buffering=0) as log,
        (workdir / "claude.err").open("wb") as err,
    ):
        # Read results come back as base64 images, so a single line of output can be megabytes long.
        # The session starts extract.py, which starts the readers: a session of its own lets a
        # cancelled run stop all of them.
        proc = await asyncio.create_subprocess_exec(
            *command(workdir),
            cwd=workdir,
            limit=2**26,
            stdout=asyncio.subprocess.PIPE,
            stderr=err,
            start_new_session=True,
        )
        assert proc.stdout is not None
        try:
            async for line in proc.stdout:
                log.write(line)
                result = report(json.loads(line), on_event) or result
            return await proc.wait(), result
        except asyncio.CancelledError:
            os.killpg(proc.pid, signal.SIGTERM)
            await proc.wait()
            raise
