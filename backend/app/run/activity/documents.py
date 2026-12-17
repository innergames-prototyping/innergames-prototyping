"""The uploaded PDFs as pictures: `pages/`, `preview/` and `survey/`."""

import re

from .folder import FoundFile, RunFolder
from .models import Document, Page, Sheet
from .parts import MissingSourceError, Skipped

PAGE = re.compile(r"^(.+)_p(\d+)$")
SHEET = re.compile(r"^(.+)_(\d+)$")


def documents(folder: RunFolder, _: Skipped) -> list[Document]:
    """Every document with its pages, from the pictures `render` and `stitch` made."""
    found: dict[str, Document] = {}
    for number, name, file in _numbered(folder.inside("pages", ".png"), PAGE):
        document = found.setdefault(name, Document(name=name, pages=[], survey_sheets=[]))
        picture = f"{name}_p{number}.png"
        document.pages.append(
            Page(
                number=number,
                image=file.path,
                preview=folder.served(f"preview/{picture}"),
                outlines=folder.served(f"preview/items_{picture}"),
                rules_outlines=folder.served(f"preview/regions_{picture}"),
                at=file.at,
            )
        )
    for _number, name, file in _numbered(folder.inside("survey", ".png"), SHEET):
        if name in found:
            found[name].survey_sheets.append(Sheet(image=file.path, at=file.at))
    if not found:
        raise MissingSourceError("no pages/ (yet)")
    return list(found.values())


def _numbered(files: list[FoundFile], pattern: re.Pattern[str]) -> list[tuple[int, str, FoundFile]]:
    """The files whose name has a number, in the order of that number: (number, name, file)."""
    matches = [(pattern.match(file.stem), file) for file in files]
    numbered = [(int(match[2]), match[1], file) for match, file in matches if match]
    return sorted(numbered, key=lambda entry: (entry[1], entry[0]))
