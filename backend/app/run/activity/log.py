"""The Logbook: what the session said and ran, what came out, and what the readers read."""

from datetime import datetime
from pathlib import PurePosixPath

from .folder import WORK, RunFolder, compact
from .models import Document, LogEntry
from .piece_models import Design, Region
from .rounds import round_at
from .session import Step
from .words import commands, doing, outcome

MAX_DETAIL = 4_000
"""Characters of a command or its output in the log; the recording has the rest."""
PICTURES = (".png", ".jpg", ".jpeg", ".webp")
STATE_WORDS = {
    "agree": "readers agree",
    "again": "read again",
    "disagree": "readers disagree",
    "unread": "not read yet",
}


class Logbook:
    """Makes the entries of one response."""

    def __init__(self, folder: RunFolder, starts: list[datetime | None]) -> None:
        self.folder = folder
        self.starts = starts

    def entry(self, at: datetime, **fields: object) -> LogEntry:
        return LogEntry.model_validate({"at": at, "round": round_at(self.starts, at)} | fields)

    def steps(self, steps: list[Step], documents: list[Document]) -> list[LogEntry]:
        return [self._step(step, documents) for step in steps]

    def _step(self, step: Step, documents: list[Document]) -> LogEntry:
        if step.tool is None:
            return self.entry(
                step.at, actor="ai", kind="message", text=step.text, is_subagent=step.is_subagent
            )
        command = str(step.input.get("command", "")) if step.tool == "Bash" else ""
        found = commands(command or step.text)
        detail = command or _input_text(step)
        output = step.output or ""
        return self.entry(
            step.at,
            until=step.until,
            actor="tool" if found else "ai",
            is_subagent=step.is_subagent,
            kind="tool_call",
            text=doing(found) if found else self._said(step),
            result=outcome(output) if found else "",
            tool=step.tool,
            commands=found,
            input=detail[:MAX_DETAIL],
            output=output[:MAX_DETAIL],
            is_cut=len(detail) > MAX_DETAIL or len(output) > MAX_DETAIL,
            is_error=step.is_error,
            images=self._pictures(step, found, documents),
        )

    def _said(self, step: Step) -> str:
        """A tool call that is not the script's, in a few words."""
        args, tool = step.input, step.tool or ""
        file = PurePosixPath(str(args.get("file_path", "")))
        if tool == "Read" and file.name:
            return (
                f"Looks at {file.name}" if file.suffix.lower() in PICTURES else f"Reads {file.name}"
            )
        if tool in ("Write", "Edit") and file.name == "config.json":
            return "Writes down its plan" if tool == "Write" else "Changes its plan"
        if tool in ("Write", "Edit") and file.name:
            return f"Writes {file.name}"
        if tool == "Agent":
            return f"Hands the rest to a helper: {args.get('description') or step.text}".rstrip(
                ": "
            )
        if tool == "Bash":
            return str(args.get("description") or step.text or "Runs a command")
        return f"{tool} {step.text}".strip()

    def _pictures(self, step: Step, found: list[str], documents: list[Document]) -> list[str]:
        if step.tool == "Read":
            return [path for path in [self._opened(step)] if path]
        if "render" in found:
            return [sheet.image for document in documents for sheet in document.survey_sheets[:1]]
        if "crop" in found:
            pages = [page.outlines for document in documents for page in document.pages]
            return [page for page in pages if page][:8]
        return []

    def _opened(self, step: Step) -> str | None:
        """The picture a `Read` opened, when it is a file of the script."""
        path = str(step.input.get("file_path", ""))
        inside = path.rpartition("/work/skill/work/")[2] if "/work/skill/work/" in path else path
        inside = inside.removeprefix("./").removeprefix("work/")
        file = self.folder.files.get(WORK + inside)
        return file.path if file and file.name.endswith(PICTURES) else None

    def designs_read(self, designs: list[Design]) -> list[LogEntry]:
        """One entry per design, at its last read."""
        return [
            self.entry(
                design.read_at,
                actor="readers",
                kind="read",
                text=f"{design.title or design.id}: {STATE_WORDS[design.state]}",
                target=design.id,
                images=[design.image] if design.image else [],
            )
            for design in designs
            if design.read_at is not None
        ]

    def regions_read(self, regions: list[Region]) -> list[LogEntry]:
        return [
            self.entry(
                region.read_at,
                actor="readers",
                kind="read",
                text=f"Rules block {region.number}: {STATE_WORDS[region.state]}",
                result=(region.text or "")[:300],
                target=f"region {region.number}",
                images=[region.image] if region.image else [],
            )
            for region in regions
            if region.read_at is not None
        ]

    def files_made(self, documents: list[Document], designs: list[Design]) -> list[LogEntry]:
        """What the files show was done, for a run without a recording of its session."""
        entries = []
        pages = [page for document in documents for page in document.pages]
        if pages:
            text = f"{len(pages)} pages are images now"
            sheets = [sheet.image for document in documents for sheet in document.survey_sheets[:1]]
            entries.append(
                self.entry(
                    max(page.at for page in pages),
                    actor="tool",
                    kind="files",
                    text=text,
                    images=sheets,
                )
            )
        grouped = [design for design in designs if design.copies]
        if grouped:
            copies = sum(design.copies or 0 for design in grouped)
            entries.append(
                self.entry(
                    min(design.at for design in grouped),
                    actor="tool",
                    kind="files",
                    text=f"{copies} pieces are {len(grouped)} different designs",
                    images=[design.image for design in grouped[:12] if design.image],
                )
            )
        return entries


def _input_text(step: Step) -> str:
    if "file_path" in step.input:
        return str(step.input["file_path"])
    return compact(step.input) if step.input else step.text
