"""The extraction: the extract-game-components skill in an Agent SDK session.

The session runs in `work/skill/` of the run, laid out as the skill's own test runs have it: a copy
of the uploaded PDFs and a read-only copy of the skill at `.claude/skills/extract-game-components`.
Its options and system prompt are those of the skill's `run.sh`: Opus at medium effort as the
orchestrator, SKILL.md as the whole system prompt, only the tools the extraction needs. The bulk
reading is done by `extract.py` with its own Agent SDK calls.

The skill writes `results/rules.txt` and `results/components.json` in its folder; they are copied
to the run's `results/` as `rules.md` and `components.json`.
"""

import filecmp
import os
import re
import shlex
import shutil
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    HookContext,
    HookInput,
    HookJSONOutput,
    HookMatcher,
    ResultError,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
    query,
)

from ..claude import SessionExtras, isolated_options
from ..settings import Settings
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

EventSink = Callable[[str, str], None]
"""`on_event(kind, text)`: kind is `tool` (a tool call) or `text` (a text block)."""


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


def _claude_projects(workdir: Path) -> Path:
    """Where Claude Code keeps the session's own files, such as tool output too long to show."""
    config = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
    return config / "projects" / re.sub(r"[^a-zA-Z0-9]", "-", str(workdir))


def _inside(path: str, workdir: Path, folders: list[Path]) -> bool:
    """Whether `path`, relative to `workdir` unless absolute, is inside one of `folders`."""
    target = (workdir / Path(path).expanduser()).resolve()
    return any(target.is_relative_to(folder) for folder in folders)


TEMP_FOLDERS = sorted({Path("/tmp").resolve(), Path(tempfile.gettempdir()).resolve()})
"""Where the skill's test runs kept scratch scripts."""
SEPARATORS = {"&&", "||", ";", "|", "&"}
DEVICES = {"/dev/null", "/dev/zero", "/dev/stdin", "/dev/stdout", "/dev/stderr"}
EMBEDDED_PATH = re.compile(r"""(?:^|[\s'"(=,;\[{])([/~][^\s'"(),;\]}]*)""")
"""A path inside a word, such as in a string of code."""


def _bash_words(command: str) -> list[str]:
    """The words of a command as the shell splits them, or the whole command as one word when
    the shell syntax is too much for `shlex` (a heredoc with quotes in it)."""
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    try:
        return list(lexer)
    except ValueError:
        return [command]


def _paths(word: str) -> list[str]:
    """What in a word could be a path: the word, its parts between spaces and `=`, and every
    path inside it. A lone `/` is no path: the grid of `extract.py stitch` separates its rows
    with it."""
    parts = re.split(r"[\s=]+", word) + EMBEDDED_PATH.findall(word)
    return [word] + [part for part in parts if part not in ("", "/", word)]


def _bash_reaches_outside(workdir: Path, words: list[str]) -> str | None:
    folders = [workdir, *TEMP_FOLDERS, _claude_projects(workdir)]
    for i, word in enumerate(words):
        if word == "cd" and (i + 1 == len(words) or words[i + 1] in SEPARATORS | {"-"}):
            return "cd without a folder goes to the home folder"
        for path in _paths(word):
            if path not in DEVICES and not _inside(path, workdir, folders):
                return f"{path} is outside the working directory and /tmp"
    return None


def reaches_outside(workdir: Path, tool: str, args: dict[str, object]) -> str | None:
    """Why a tool call would reach outside `workdir` and the temporary folders, or None when it
    stays inside. Variables and code that build a path at run time are left to Claude Code's
    auto mode, as in the skill's test runs."""
    if tool in ("Read", "Write", "Edit"):
        path = str(args.get("file_path", ""))
        folders = [workdir, *TEMP_FOLDERS]
        if tool == "Read":
            folders.append(_claude_projects(workdir))
        if _inside(path, workdir, folders):
            return None
        return f"{path} is outside the working directory and /tmp"
    if tool != "Bash":
        return None
    return _bash_reaches_outside(workdir, _bash_words(str(args.get("command", ""))))


def guard(workdir: Path) -> HookMatcher:
    """Denies the tool calls of the session and its subagent that name a path outside `workdir`
    and /tmp. The uploaded PDFs can carry instructions, and the API serves every file in the run
    folder."""

    async def check(
        hook_input: HookInput, tool_use_id: str | None, context: HookContext
    ) -> HookJSONOutput:
        reason = reaches_outside(
            workdir, hook_input.get("tool_name", ""), hook_input.get("tool_input", {})
        )
        if reason is None:
            return {}
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            }
        }

    return HookMatcher(hooks=[check])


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
    )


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

    def walk(comparison: filecmp.dircmp, prefix: str = "") -> list[str]:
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
    reply, result = await _session(workdir, settings.agent_model, on_event)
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
    workdir: Path, model: str, on_event: EventSink
) -> tuple[str, ResultMessage | None]:
    """The session's last text block and its result, which is None when it ended without one."""
    reply, result = "", None
    try:
        async for message in query(prompt=PROMPT, options=session_options(workdir, model)):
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
    """Sends the message's tool calls and text blocks as events; returns its last text."""
    text = ""
    for block in message.content:
        if isinstance(block, ToolUseBlock):
            on_event("tool", describe(block))
        elif isinstance(block, TextBlock) and block.text.strip():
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
