"""The files the extraction wrote: every one, and the two it delivers."""

from pydantic import BaseModel

from ...workspace import Workspace, skill_file_name
from .folder import EARLIER_SKILL, SKILL, RunFolder
from .models import FileEntry, ResultFile
from .parts import MissingSourceError, Skipped

DELIVERED = (Workspace.COMPONENTS, Workspace.RULES)


class Piece(BaseModel):
    count: int = 1


class ComponentList(BaseModel):
    components: list[Piece]


def files(folder: RunFolder, uploads: list[str]) -> list[FileEntry]:
    """Every file, without the PDFs of the uploads the session works on, also those of a first
    try the Supervisor retried."""
    copies = {
        folder + skill_file_name(name) for folder in (SKILL, EARLIER_SKILL) for name in uploads
    }
    return [
        FileEntry(path=file.path, size=file.size, at=file.written)
        for path, file in sorted(folder.files.items())
        if path not in copies
    ]


def results(folder: RunFolder, skipped: Skipped) -> list[ResultFile]:
    """`components.json` with its number of pieces, `rules.md` with its number of characters."""
    found = []
    for path in DELIVERED:
        file = folder.files.get(path)
        if file is None:
            continue
        entries: int | None = None
        try:
            if path.endswith(".json"):
                listed = ComponentList.model_validate(folder.json_of(file)).components
                entries = sum(piece.count for piece in listed)
            else:
                entries = len(folder.text_of(file))
        except (OSError, ValueError) as error:
            skipped.add(path, error)
        found.append(ResultFile(path=path, at=file.at, size=file.size, entries=entries))
    if not found:
        raise MissingSourceError("no results/ (yet)")
    return found
