"""Pydantic models of the files an extraction run writes.

- `ComponentRecord` is `work/components.json`: every item and where it came from.
- `ComponentsFile` is `results/components.json`: the same without the paper trail, identical items
  merged with a count. The steps after extraction read this file.
- `GameModel` is `results/game_model_v1.json`: rules, components, action kinds and game variables.
"""

from typing import Literal

from pydantic import Field, model_validator

from .models import Game, Id, KindField, Source, Strict

# ---------------------------------------------------------------- work/components.json


Confidence = Literal["high", "medium", "low"]


class ItemSource(Strict):
    file: str
    page: int
    row: int | None = None
    col: int | None = None
    back_page: int | None = None
    back_row: int | None = None
    back_col: int | None = None


class Item(Strict):
    id: str
    kind: str
    source: ItemSource
    title: str | None = None
    fields: dict[str, object] = {}
    text: str | None = None
    back: str | None = None
    from_rules: bool
    confidence: Confidence
    notes: str = ""


class KindSummary(Strict):
    id: Id
    name: str
    fields: list[KindField]
    count_found: int = Field(ge=0)
    count_in_rules: int | None = None
    back: str | None = None
    notes: str = ""


class ComponentRecord(Strict):
    spec_version: Literal["extraction-1.0"] = "extraction-1.0"
    game: Game
    sources: list[Source] = Field(min_length=1)
    component_kinds: list[KindSummary] = Field(min_length=1)
    items: list[Item]
    extraction_notes: list[str] = []

    @model_validator(mode="after")
    def _unique_item_ids(self) -> "ComponentRecord":
        ids = [i.id for i in self.items]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate item ids")
        return self


# ---------------------------------------------------------------- results/components.json


class ExportedKind(Strict):
    id: Id
    name: str
    fields: list[KindField] | None = None
    back: str | None = None


class Component(Strict):
    """One different piece, with how many the game has."""

    kind: str
    count: int = Field(ge=1)
    title: str | None = None
    fields: dict[str, object] | None = None
    text: str | None = None
    back: str | None = None


class ComponentsFile(Strict):
    game: Game
    component_kinds: list[ExportedKind] = Field(min_length=1)
    components: list[Component]


# ---------------------------------------------------------------- results/game_model_v1.json


class ActionKind(Strict):
    """Something a player does on a turn, for the time model of the simulation."""

    id: Id
    name: str
    description: str
    rules_quote: str = Field(
        description="The rules sentence this action kind comes from, verbatim."
    )


class GameVariable(Strict):
    """A number or switch the rules set, which the user can change before a simulation."""

    name: Id
    description: str
    type: Literal["integer", "number", "boolean", "string"]
    default: int | float | bool | str | None
    rules_quote: str | None = Field(description="The rules sentence that sets the default.")


class ModelProposal(Strict):
    """What the `propose_model` call returns."""

    action_kinds: list[ActionKind]
    variables: list[GameVariable]


class GameModel(Strict):
    version: int = 1
    source: Literal["extraction", "user"] = "extraction"
    game: Game
    rules: str
    components: ComponentsFile
    action_kinds: list[ActionKind]
    variables: list[GameVariable]
