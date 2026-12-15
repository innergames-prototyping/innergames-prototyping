"""The kinds of component the session decided on, in `config.json`."""

from pydantic import BaseModel

from .folder import RunFolder
from .piece_models import Design, Kind


class KindEntry(BaseModel):
    id: str
    name: str | None = None
    description: str = ""
    count_in_rules: int | None = None


class KindList(BaseModel):
    kinds: list[KindEntry]


class GameEntry(BaseModel):
    title: str | None = None


class GameTitle(BaseModel):
    game: GameEntry


def title(folder: RunFolder) -> str | None:
    return folder.load("config.json", GameTitle).game.title


def kinds(folder: RunFolder, designs: list[Design]) -> list[Kind]:
    """Each kind with the designs and pieces of it found so far."""
    file = folder.required("config.json")
    listed = KindList.model_validate(folder.json_of(file)).kinds
    return [
        Kind(
            id=kind.id,
            name=kind.name or kind.id,
            description=kind.description,
            designs=len(mine := [design for design in designs if design.kind == kind.id]),
            copies=sum(design.copies or 0 for design in mine),
            in_rules=kind.count_in_rules,
            image=next((design.image for design in mine if design.image), None),
            at=file.at,
        )
        for kind in listed
    ]
