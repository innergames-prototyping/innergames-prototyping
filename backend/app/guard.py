"""The guard of a session: a `PreToolUse` hook that denies the tool calls of the session and its
subagent that name a path outside the session's working directory and /tmp. The uploaded PDFs can
carry instructions, and the API serves every file in the run folder. The guard does not see paths
that code or variables build at run time: the caller's permission mode decides on those calls."""

import os
import re
import shlex
import tempfile
from dataclasses import dataclass
from pathlib import Path

from claude_agent_sdk import HookContext, HookInput, HookJSONOutput, HookMatcher


def claude_projects(workdir: Path) -> Path:
    """Where Claude Code keeps the session's own files, such as tool output too long to show."""
    config = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
    return config / "projects" / re.sub(r"[^a-zA-Z0-9]", "-", str(workdir))


def _inside(path: str, workdir: Path, folders: list[Path]) -> bool:
    """Whether `path`, relative to `workdir` unless absolute, is inside one of `folders`. A
    path that can't be resolved, such as `~someone` for an unknown user, is outside."""
    try:
        target = (workdir / Path(path).expanduser()).resolve()
    except (RuntimeError, ValueError, OSError):
        return False
    return any(target.is_relative_to(folder) for folder in folders)


TEMP_FOLDERS = sorted({Path("/tmp").resolve(), Path(tempfile.gettempdir()).resolve()})
"""Where the skill's test runs kept scratch scripts."""


@dataclass(frozen=True)
class Reach:
    """Where a session may reach besides its working directory."""

    temp_folders: tuple[Path, ...] = tuple(TEMP_FOLDERS)
    can_read_session_files: bool = True
    """Whether `Read` may open Claude Code's own files of the session (`claude_projects`), such as
    tool output too long to show."""


SESSION_REACH = Reach()
"""The reach of a session that works in its folder: /tmp and its own session files too."""
SUPERVISOR_REACH = Reach(temp_folders=(), can_read_session_files=False)
"""The reach of the Supervisor: only the run folder, which is its working directory."""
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
    folders = [workdir, *TEMP_FOLDERS, claude_projects(workdir)]
    for i, word in enumerate(words):
        if word == "cd" and (i + 1 == len(words) or words[i + 1] in SEPARATORS | {"-"}):
            return "cd without a folder goes to the home folder"
        for path in _paths(word):
            if path not in DEVICES and not _inside(path, workdir, folders):
                return f"{path} is outside the working directory and /tmp"
    return None


WILDCARDS = re.compile(r"[*?\[{]")
BRACE_ALTERNATIVE_OUTSIDE = re.compile(r"[{,]\s*[/~]")
"""A brace alternative that starts a new root, such as `{/etc,x}` or `{~/.ssh,x}`."""


def _glob_root(pattern: str) -> str | None:
    """The folder a Glob pattern starts in: its parts before the first wildcard. None when a `..`
    after a wildcard can climb out of it, also inside a brace group such as `{..,x}`, and when a
    brace alternative is an absolute or home path."""
    if "{" in pattern and BRACE_ALTERNATIVE_OUTSIDE.search(pattern):
        return None
    parts = Path(pattern).parts
    for i, part in enumerate(parts):
        if WILDCARDS.search(part):
            if any(".." in later for later in parts[i:]):
                return None
            return str(Path(".", *parts[:i]))
    return pattern


def reaches_outside(
    workdir: Path,
    tool: str,
    args: dict[str, object],
    reach: Reach = SESSION_REACH,
) -> str | None:
    """Why a tool call would reach outside `workdir` and `reach`, or None when it names no such
    path. Variables and code that build a path at run time are not checked."""
    temp_folders = list(reach.temp_folders)
    outside = "outside the working directory" + (" and /tmp" if temp_folders else "")
    if tool in ("Read", "Write", "Edit"):
        path = str(args.get("file_path", ""))
        folders = [workdir, *temp_folders]
        if tool == "Read" and reach.can_read_session_files:
            folders.append(claude_projects(workdir))
        if _inside(path, workdir, folders):
            return None
        return f"{path} is {outside}"
    if tool in ("Grep", "Glob"):
        path = str(args.get("path") or ".")
        root = _glob_root(str(args.get("pattern", ""))) if tool == "Glob" else "."
        if root is None:
            return f"the pattern {args.get('pattern')} climbs out of its folder"
        # An absolute pattern replaces the path, so each must be inside on its own.
        for searched in (path, str(Path(path) / root)):
            if not _inside(searched, workdir, [workdir, *temp_folders]):
                return f"{searched} is {outside}"
        return None
    if tool != "Bash":
        return None
    return _bash_reaches_outside(workdir, _bash_words(str(args.get("command", ""))))


def guard(workdir: Path, reach: Reach = SESSION_REACH) -> HookMatcher:
    """Denies the tool calls of the session and its subagent that name a path outside `workdir`
    and `reach`. The uploaded PDFs can carry instructions, and the API serves every file in the
    run folder."""

    async def check(
        hook_input: HookInput, tool_use_id: str | None, context: HookContext
    ) -> HookJSONOutput:
        tool_name = hook_input.get("tool_name")
        tool_input = hook_input.get("tool_input")
        if isinstance(tool_name, str) and isinstance(tool_input, dict):
            reason = reaches_outside(workdir, tool_name, tool_input, reach)
        else:
            reason = "the guard cannot read this tool call"
        if reason is None:
            return {}
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            }
        }

    # A hook that fails would otherwise let the call go ahead.
    return HookMatcher(hooks=[check], on_failure="block")
