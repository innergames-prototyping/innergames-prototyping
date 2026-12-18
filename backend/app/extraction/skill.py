"""The extraction: the extract-game-components skill in an Agent SDK session.

The session runs in `work/skill/` of the run, laid out as the skill's own test runs have it: the
uploads as PDFs and a read-only copy of the skill at `.claude/skills/extract-game-components`. It
starts as the extraction session of `claude.py`, the setup of the skill's test runs on top
(`run.sh`, started by `batch.sh` in auto mode): Opus at medium effort as the orchestrator, SKILL.md
as the whole system prompt, the prompt of the test runs. The bulk reading is done by `extract.py`,
whose reader calls go through the Agent SDK instead of `claude -p`.

The skill writes `results/rules.txt` and `results/components.json` in its folder; they are copied
to the run's `results/` as `rules.md` and `components.json`.
"""

import filecmp
import hashlib
import shutil
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from pathlib import Path

from claude_agent_sdk import ClaudeAgentOptions, Message

from ..claude import SKILL_LINK, MessageStream, SessionOutcome, default_stream, extraction_session
from ..events import EventKind
from ..settings import Settings
from ..workspace import ExtractionError, Workspace, as_pdf, skill_file_name
from .session_log import SessionLog

SKILL = Path(__file__).resolve().parents[3] / ".claude" / "skills" / "extract-game-components"
PROMPT = (
    "please extract the pdfs in this folder, store the results and mention an estimation of the "
    "cost (orchestration + subagents) at the end. Good luck!"
)
"""The prompt of the skill's test runs, as its `batch.sh` gives it."""
RESULTS = {"rules.txt": "rules.md", "components.json": "components.json"}

EventSink = Callable[[EventKind, str], object]
"""`on_event(kind, text)`: the session sends `tool_call` and `text` events. Its return value is
not used."""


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


def skill_version(skill: Path = SKILL) -> str:
    """A hash of the skill's files. SKILL.md has no version; the hash changes with every edit."""
    manifest = hashlib.sha256()
    for path in sorted(skill.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            file_hash = hashlib.sha256(path.read_bytes()).hexdigest()
            manifest.update(f"{path.relative_to(skill).as_posix()} {file_hash}\n".encode())
    return manifest.hexdigest()[:12]


def prepare(workspace: Workspace) -> Path:
    """Makes `work/skill/`: the uploads as PDFs (`board.png` as `board.png.pdf`) and a read-only
    copy of the skill. Raises `UnreadableFileError` for an upload that is no longer readable."""
    workdir = workspace.skill
    if workdir.exists():
        raise ExtractionError(f"{workspace.rel(workdir)} already exists: use a new run folder")
    workdir.mkdir(parents=True)
    for upload in workspace.uploads():
        pdf = workdir / skill_file_name(upload.name)
        if pdf.exists():
            raise ExtractionError(f"two uploads become {pdf.name}: rename one of them")
        pdf.write_bytes(as_pdf(upload.name, upload.read_bytes()))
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


def _record_session(stream: MessageStream, log: SessionLog) -> MessageStream:
    """Records the full messages for the Logbook as they reach the session."""

    async def recorded(prompt: str, options: ClaudeAgentOptions) -> AsyncIterator[Message]:
        async for message in stream(prompt, options):
            log.add(message)
            yield message

    return recorded


async def run_skill(
    workspace: Workspace,
    settings: Settings,
    on_event: EventSink,
    stream: MessageStream | None = None,
) -> SkillResult:
    """Runs the skill session until its final reply and copies its results to the run's
    `results/`. Raises `ExtractionError` when the run folder already has a session, and
    `SessionError` when the session ends without a result."""
    workdir = prepare(workspace)
    outcome = await extraction_session(
        PROMPT,
        system_prompt=system_prompt(workdir),
        folder=workdir,
        model=settings.agent_model,
        on_event=on_event,
        stream=_record_session(
            stream or default_stream("extraction"), SessionLog(workspace.session_log)
        ),
    )
    why = _failure(workdir, outcome)
    if why is not None:
        return SkillResult(f"{why}\n\n{outcome.reply}".strip(), outcome.cost_usd, is_error=True)
    for name, target in RESULTS.items():
        shutil.copy(workdir / "results" / name, workspace.results / target)
    return SkillResult(outcome.reply, outcome.cost_usd, is_error=False)


def _failure(workdir: Path, outcome: SessionOutcome) -> str | None:
    """Why a session that ended with a result failed, or None when it succeeded."""
    if outcome.error is not None:
        return outcome.error
    if changed := skill_changes(workdir):
        return f"the session changed its copy of the skill: {', '.join(changed)}"
    missing = [name for name in RESULTS if not (workdir / "results" / name).is_file()]
    if missing:
        return f"no results/{', results/'.join(missing)}"
    return None
