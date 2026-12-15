"""The extraction: the extract-game-components skill in an Agent SDK session.

The session runs in `work/skill/` of the run, laid out as the skill's own test runs have it: a copy
of the uploaded PDFs and a read-only copy of the skill at `.claude/skills/extract-game-components`.
It starts from the isolated options of `claude.py` with the setup of the skill's test runs on top
(`run.sh`, started by `batch.sh` in auto mode): Opus at medium effort as the orchestrator, SKILL.md
as the whole system prompt, the prompt of the test runs. The bulk reading is done by `extract.py`,
whose reader calls go through the Agent SDK instead of `claude -p`.

The skill writes `results/rules.txt` and `results/components.json` in its folder; they are copied
to the run's `results/` as `rules.md` and `components.json`.
"""

import filecmp
import hashlib
import shutil
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultError,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
    query,
)

from ..claude import SessionExtras, isolated_options
from ..guard import guard
from ..settings import Settings
from .run_models import EventKind
from .session_log import SessionLog
from .workspace import ExtractionError, Workspace

SKILL = Path(__file__).resolve().parents[3] / ".claude" / "skills" / "extract-game-components"
# The session runs the script through this relative path, as the test runs did: with an absolute
# path the model starts aliasing it, and the aliased command no longer matches the allowed tool.
SKILL_LINK = ".claude/skills/extract-game-components"
PROMPT = (
    "please extract the pdfs in this folder, store the results and mention an estimation of the "
    "cost (orchestration + subagents) at the end. Good luck!"
)
"""The prompt of the skill's test runs, as its `batch.sh` gives it."""
RESULTS = {"rules.txt": "rules.md", "components.json": "components.json"}
MAX_BUDGET_USD = 12.0
"""Only stops a run that loops; a normal run's orchestrator costs a few dollars."""

EventSink = Callable[[EventKind, str], None]
"""`on_event(kind, text)`: the session sends `tool_call` and `text` events."""


@dataclass(frozen=True)
class SkillResult:
    """How the skill session ended: its final reply, its cost, and whether it failed."""

    reply: str
    cost_usd: float | None
    """None when the session ended without saying what it cost."""
    is_error: bool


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
        "The instructions below are all of SKILL.md, so don't read that file yourself (the "
        "subagent of the handover does).\n\n" + "\n".join(lines[body_start:]).rstrip("\n")
    )


def session_options(workdir: Path, model: str) -> ClaudeAgentOptions:
    """The isolated options of `claude.py` with the setup of the skill's `run.sh` on top."""
    options = isolated_options(
        system_prompt=system_prompt(workdir),
        model=model,
        cwd=workdir,
        extras=SessionExtras(allowed_tools=[f"Bash({SKILL_LINK}/extract.py *)"]),
    )
    return replace(
        options,
        effort="medium",
        tools=["Bash", "Read", "Write", "Edit", "Agent"],
        # Edit rules cover every file tool.
        disallowed_tools=["Edit(.claude/**)"],
        # The skill's test runs ran in auto mode: batch.sh overrides the acceptEdits of run.sh.
        permission_mode="auto",
        hooks={"PreToolUse": [guard(workdir.resolve())]},
        max_budget_usd=MAX_BUDGET_USD,
        # The subagent of the handover runs in the background and is cut off unless background
        # tasks are disabled.
        env={**options.env, "CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1"},
        extra_args={"safe-mode": None, "no-chrome": None},
        # Only for the recording: without it the subagent's tool calls come, but not its texts.
        forward_subagent_text=True,
    )


def skill_version(skill: Path = SKILL) -> str:
    """A hash of the skill's files. SKILL.md has no version; the hash changes with every edit."""
    manifest = hashlib.sha256()
    for path in sorted(skill.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            file_hash = hashlib.sha256(path.read_bytes()).hexdigest()
            manifest.update(f"{path.relative_to(skill).as_posix()} {file_hash}\n".encode())
    return manifest.hexdigest()[:12]


def prepare(workspace: Workspace) -> Path:
    """Makes `work/skill/`: the uploaded PDFs and a read-only copy of the skill."""
    workdir = workspace.skill
    if workdir.exists():
        raise ExtractionError(f"{workspace.rel(workdir)} already exists: use a new run folder")
    workdir.mkdir(parents=True)
    for pdf in workspace.pdfs():
        shutil.copy(pdf, workdir / pdf.name)
    skill = workdir / SKILL_LINK
    shutil.copytree(SKILL, skill, ignore=shutil.ignore_patterns("__pycache__"))
    for path in skill.rglob("*"):
        if path.is_file():
            path.chmod(path.stat().st_mode & ~0o222)
    return workdir


def skill_changes(workdir: Path) -> list[str]:
    """Files of the run's copy of the skill that differ from the repo's: a session that made its
    copy writable again and patched it."""

    def walk(comparison: filecmp.dircmp[str], prefix: str = "") -> list[str]:
        names = (
            comparison.left_only
            + comparison.right_only
            + comparison.diff_files
            + comparison.funny_files
        )
        changed = [prefix + name for name in names]
        for name, subfolder in comparison.subdirs.items():
            changed += walk(subfolder, f"{prefix}{name}/")
        return changed

    return sorted(walk(filecmp.dircmp(SKILL, workdir / SKILL_LINK, ignore=["__pycache__"])))


def describe(block: ToolUseBlock) -> str:
    args = block.input
    if block.name == "Bash":
        return f"Bash {args.get('description') or args.get('command', '')}".strip()
    if "file_path" in args:
        return f"{block.name} {Path(args['file_path']).name}"
    if "description" in args:
        return f"{block.name} {args['description']}"
    return block.name


async def run_skill(workspace: Workspace, settings: Settings, on_event: EventSink) -> SkillResult:
    """Runs the skill session until its final reply and copies its results to the run's
    `results/`. Raises `ExtractionError` when the run folder already has a session."""
    workdir = prepare(workspace)
    reply, result = await _session(workspace, settings.agent_model, on_event)
    if result is None:
        return SkillResult(reply or "the session ended without a result", None, is_error=True)
    reply = result.result or reply
    cost = result.total_cost_usd
    why = _failure(workdir, result)
    if why is not None:
        return SkillResult(f"{why}\n\n{reply}".strip(), cost, is_error=True)
    for name, target in RESULTS.items():
        shutil.copy(workdir / "results" / name, workspace.results / target)
    return SkillResult(reply, cost, is_error=False)


async def _session(
    workspace: Workspace, model: str, on_event: EventSink
) -> tuple[str, ResultMessage | None]:
    """The session's last text block and its result, which is None when it ended without one.
    Records the session in `work/session.jsonl`."""
    reply, result = "", None
    log = SessionLog(workspace.session_log)
    options = session_options(workspace.skill, model)
    try:
        async for message in query(prompt=PROMPT, options=options):
            log.add(message)
            if isinstance(message, AssistantMessage):
                reply = _show(message, on_event) or reply
            elif isinstance(message, ResultMessage):
                result = message
    except ResultError:
        # The SDK raises this after the error result it has already yielded, such as at the usage
        # limit; that result has what the session cost.
        if result is None:
            raise
    return reply, result


def _show(message: AssistantMessage, on_event: EventSink) -> str:
    """Sends the message's tool calls and text blocks as events; returns its last text. What the
    subagent says is not an event: it is only in the recording."""
    text = ""
    is_subagent = message.parent_tool_use_id is not None
    for block in message.content:
        if isinstance(block, ToolUseBlock):
            on_event("tool_call", describe(block))
        elif isinstance(block, TextBlock) and block.text.strip() and not is_subagent:
            text = block.text.strip()
            on_event("text", text)
    return text


def _failure(workdir: Path, result: ResultMessage) -> str | None:
    """Why a session that ended with a result failed, or None when it succeeded."""
    if result.is_error:
        return _error_reason(result)
    if changed := skill_changes(workdir):
        return f"the session changed its copy of the skill: {', '.join(changed)}"
    missing = [name for name in RESULTS if not (workdir / "results" / name).is_file()]
    if missing:
        return f"no results/{', results/'.join(missing)}"
    return None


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
