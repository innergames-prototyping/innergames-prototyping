"""One analysis session: prepares its folder, runs the kit brief and validates the output.

<folder>/00*            the kit's eight instruction files, byte-identical
<folder>/01_*           extraction results and optional designer numbers
<folder>/out/           what the session writes
<folder>/events.jsonl   one line per tool call or text block
<folder>/check.json     the result of the kit's validator
<folder>/check.log      the validator's stderr
"""

import asyncio
import json
import os
import sys
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
    query,
)

from ..claude import SessionExtras, isolated_options
from ..guard import guard
from ..json_types import JsonObject
from .kit import (
    KIT,
    UPSTREAM,
    AnalysisError,
    changed_inputs,
    check_designer_numbers,
    input_hashes,
    prepare,
    write_input,
)

PROMPT = "Read 00a_START_HERE.md and follow it."
ENVIRONMENT = (
    "You run in Claude Code, not in a chat. The files the brief calls attached are the files in "
    "the working directory: the eight 00 files, any 01 files (01_rules.txt, 01_components.json, "
    "01_timings.json, 01_focus.json) and any game material. Read them from there. Write out/ in "
    "the working directory. There is no delivery tool: a file is delivered once it is in out/. "
    "Do the final check of the output contract's §3.1, skip §3.2 and §3.3, and in the RUNLOG "
    "report files_failed=none unless a file is missing and files_written as §3.4 says. python3 "
    "is on the PATH, with the standard library only. The 00 and 01 files are read-only: don't "
    "change their permissions, move or delete them, or the run fails. Tool calls that name a path "
    "outside the working directory and /tmp are refused."
)
CHECKPOINT_LINE = "CHECKPOINT B"
CHECKPOINT_NOTE = (
    " This run has one review point, the only exception to the brief's 'one turn' rule. When D1, "
    "D2 and D3 are written to out/ (D01_rules_dossier.md, D01_board_layout.json, the D02 engine "
    "and runner, D03_playtime_model.md, D03_duration_table.json), and before you run any D4 "
    "batch, end your turn. Make the last line of that message exactly: CHECKPOINT B. Do not write "
    "a RUNLOG line then. A later message tells you to continue."
)
CHECKPOINT_FILES = ["D01_rules_dossier.md", "D03_duration_table.json"]
TOOLS = ["Bash", "Read", "Write", "Edit"]

SessionEventKind = Literal["tool_call", "text"]
EventSink = Callable[[SessionEventKind, str], None]


@dataclass(frozen=True)
class AnalysisResult:
    session_id: str
    reply: str
    cost_usd: float
    is_error: bool
    runlog: str | None
    validator_exit: int | None
    at_checkpoint: bool = False


@dataclass(frozen=True)
class Steering:
    """What a person gives at checkpoint B."""

    timings: JsonObject | None = None
    focus: JsonObject | None = None
    answers: tuple[str, ...] = ()
    note: str = ""


async def analyse_results(
    results: Path,
    folder: Path,
    model: str,
    timings: JsonObject | None,
    focus: JsonObject | None,
    on_event: EventSink,
    stop_at_b: bool = False,
) -> AnalysisResult:
    """Runs the analysis on an extraction's `results/` folder."""
    missing = [name for name in UPSTREAM if not (results / name).is_file()]
    if missing:
        raise AnalysisError(f"the extraction has no {', '.join(missing)}")
    prepare(folder, results / "rules.md", results / "components.json", timings, focus)
    return await run_session(folder, model, on_event, SessionStart(stop_at_b=stop_at_b))


def session_options(
    folder: Path, model: str, resume: str | None = None, stop_at_b: bool = False
) -> ClaudeAgentOptions:
    """The isolated options of `claude.py` with the file and shell tools the kit needs."""
    options = isolated_options(
        system_prompt={
            "type": "preset",
            "preset": "claude_code",
            "append": ENVIRONMENT + (CHECKPOINT_NOTE if stop_at_b else ""),
        },
        model=model,
        cwd=folder,
        extras=SessionExtras(allowed_tools=TOOLS),
    )
    # No max_budget_usd, unlike the extraction: the kit's runs go to completion.
    return replace(
        options,
        effort="high",
        tools=list(TOOLS),
        permission_mode="acceptEdits",
        hooks={"PreToolUse": [guard(folder.resolve())]},
        env={**options.env, "PYTHONDONTWRITEBYTECODE": "1"},
        extra_args={"safe-mode": None, "no-chrome": None, "disable-slash-commands": None},
        resume=resume,
    )


@dataclass(frozen=True)
class SessionStart:
    """How a session starts: a new session with `prompt`, or `resume` an earlier session id."""

    prompt: str = PROMPT
    resume: str | None = None
    stop_at_b: bool = False
    """Ask the session to stop at checkpoint B."""
    earlier_runlog: str | None = None
    """The RUNLOG of the earlier session. Used when the reply has none, so the check keeps L1-L3."""


NEW_SESSION = SessionStart()


class _SessionLog:
    """`<folder>/events.jsonl`, and the event sink of the caller."""

    def __init__(self, folder: Path, on_event: EventSink | None) -> None:
        self.path = folder / "events.jsonl"
        self.on_event = on_event

    def add(self, kind: SessionEventKind, text: str) -> None:
        line = {"at": datetime.now(UTC).isoformat(), "kind": kind, "text": text}
        with self.path.open("a") as file:
            file.write(json.dumps(line, ensure_ascii=False) + "\n")
        if self.on_event:
            self.on_event(kind, text)


async def run_session(
    folder: Path,
    model: str,
    on_event: EventSink | None = None,
    start: SessionStart = NEW_SESSION,
) -> AnalysisResult:
    """Runs the session until it ends its turn. Validates `out/` unless it stopped at B.

    Raises `AnalysisError` when the session ends without a result."""
    session_log = _SessionLog(folder, on_event)
    inputs = input_hashes(folder)
    reply, result = "", None
    options = session_options(folder, model, start.resume, start.stop_at_b)
    async for message in query(prompt=start.prompt, options=options):
        if isinstance(message, AssistantMessage):
            reply = _log_blocks(message, session_log) or reply
        elif isinstance(message, ResultMessage):
            result = message
    if result is None:
        raise AnalysisError("the session ended without a result")
    final = result.result or reply
    reply_runlog = find_runlog(final)
    runlog = reply_runlog or start.earlier_runlog
    if changed := changed_inputs(folder, inputs):
        return AnalysisResult(
            session_id=result.session_id,
            reply=f"the session changed its input files: {', '.join(changed)}\n\n{final}".strip(),
            cost_usd=result.total_cost_usd or 0.0,
            is_error=True,
            runlog=runlog,
            validator_exit=None,
        )
    at_checkpoint = (
        start.stop_at_b and not result.is_error and is_at_checkpoint(folder, final, reply_runlog)
    )
    exit_code = None
    if not at_checkpoint and (folder / "out").is_dir():
        exit_code = await validate(folder, runlog)
    return AnalysisResult(
        session_id=result.session_id,
        reply=final,
        cost_usd=result.total_cost_usd or 0.0,
        is_error=result.is_error,
        runlog=runlog,
        validator_exit=exit_code,
        at_checkpoint=at_checkpoint,
    )


def _log_blocks(message: AssistantMessage, session_log: _SessionLog) -> str:
    """Logs each tool call and text block. Returns the last text, or "" when there is none."""
    reply = ""
    for block in message.content:
        if isinstance(block, ToolUseBlock):
            session_log.add("tool_call", f"{block.name} {json.dumps(block.input)[:300]}")
        elif isinstance(block, TextBlock) and block.text.strip():
            reply = block.text.strip()
            session_log.add("text", reply)
    return reply


def is_at_checkpoint(folder: Path, reply: str, runlog: str | None) -> bool:
    """The session asked to stop at B and wrote the files B shows."""
    lines = reply.strip().splitlines()
    return (
        runlog is None
        and bool(lines)
        and lines[-1].strip() == CHECKPOINT_LINE
        and all((folder / "out" / name).is_file() for name in CHECKPOINT_FILES)
    )


def _merged_timings(path: Path, timings: JsonObject) -> JsonObject:
    """The saved timings with the new categories and sessions added, or the new timings when none
    are saved. Raises `AnalysisError` when `categories` is not an object or `sessions` not a
    list."""
    if not path.exists():
        return timings
    merged = json.loads(path.read_text())
    if not isinstance(merged, dict):
        raise AnalysisError("01_timings.json must be a JSON object")
    categories = merged.setdefault("categories", {})
    new_categories = timings.get("categories", {})
    sessions = merged.get("sessions", [])
    new_sessions = timings.get("sessions", [])
    if not isinstance(categories, dict) or not isinstance(new_categories, dict):
        raise AnalysisError("`categories` in the timings must be a JSON object")
    if not isinstance(sessions, list) or not isinstance(new_sessions, list):
        raise AnalysisError("`sessions` in the timings must be a list")
    categories.update(new_categories)
    merged["sessions"] = sessions + new_sessions
    return merged


def check_steering(folder: Path, steering: Steering) -> None:
    """Raises `AnalysisError` when `apply_steering` would refuse `steering` in `folder`."""
    check_designer_numbers(steering.timings, steering.focus)
    if steering.timings is not None:
        _merged_timings(folder / "01_timings.json", steering.timings)


def apply_steering(folder: Path, steering: Steering) -> str:
    """Writes the extra designer numbers and returns the message that continues the session."""
    check_steering(folder, steering)
    parts = ["Checkpoint B is passed. Continue the brief from D4 to the end, with the RUNLOG line."]
    if steering.timings is not None:
        path = folder / "01_timings.json"
        merged = _merged_timings(path, steering.timings)
        write_input(path, json.dumps(merged, ensure_ascii=False, indent=1))
        parts.append("01_timings.json changed. Read it again and update D3 before you simulate.")
    if steering.focus is not None:
        write_input(
            folder / "01_focus.json", json.dumps(steering.focus, ensure_ascii=False, indent=1)
        )
        parts.append("01_focus.json changed. Read it again and use its focus items.")
    if steering.answers:
        answers = "\n".join(f"- {answer}" for answer in steering.answers)
        parts.append(f"The game designer's answers:\n{answers}")
    if steering.note:
        parts.append(f"A note from the person who reviewed the run:\n{steering.note}")
    return "\n\n".join(parts)


async def resume_analysis(
    folder: Path, model: str, session_id: str, steering: Steering, on_event: EventSink
) -> AnalysisResult:
    """Continues a session that stopped at B."""
    prompt = apply_steering(folder, steering)
    return await run_session(folder, model, on_event, SessionStart(prompt, resume=session_id))


def find_runlog(reply: str) -> str | None:
    lines = [line.strip() for line in reply.splitlines() if line.strip().startswith("RUNLOG:")]
    return lines[-1] if lines else None


async def validate(folder: Path, runlog: str | None) -> int:
    """Exit code of the kit's validator: 0 passed, 1 failed, 2 could not finish.

    Its stderr goes to `check.log`. A cancelled run kills the validator, so it cannot write
    `check.json` after the run ended.
    """
    command = [
        str(KIT / "tools" / "check_outputs.py"),
        str(folder / "out"),
        "--json",
        str(folder / "check.json"),
    ]
    if runlog:
        command += ["--runlog", runlog]
    env = os.environ | {"PYTHONDONTWRITEBYTECODE": "1"}
    with (folder / "check.log").open("w") as log:
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            *command,
            env=env,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=log,
        )
    try:
        return await process.wait()
    except asyncio.CancelledError:
        process.kill()
        await process.wait()
        raise


def validator_error(folder: Path, exit_code: int | None) -> str:
    """The run error for a validator that gave neither 0 nor 1, with the last line of
    `check.log`. Exit None means the validator did not run, so its `check.log` is not used."""
    error = f"the kit's validator gave exit {exit_code}"
    log = folder / "check.log"
    if exit_code is None or not log.is_file():
        return error
    lines = [line.strip() for line in log.read_text().splitlines() if line.strip()]
    return f"{error}: {lines[-1]}" if lines else error
