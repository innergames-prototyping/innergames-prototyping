"""Pydantic models of the files the steps after the extraction read.

- `ComponentsFile` is `results/components.json`, in the format of the skill's
  `export.schema.json`: every kind of component, and each different piece once with its count.
- `GameModel` is `results/game_model_v1.json`: rules, components, action kinds and game variables.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Id = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9_.-]*$")]


class Strict(BaseModel):
    """Refuses unknown keys, so a file that doesn't follow its format is an error."""

    model_config = ConfigDict(extra="forbid")


class Game(Strict):
    title: str
    credits: list[str] = []


class KindField(Strict):
    name: Id
    type: Literal["integer", "string", "enum", "list"]
    enum_values: list[str] | None = None
    description: str

    @model_validator(mode="after")
    def _enum_has_values(self) -> "KindField":
        if self.type == "enum" and not self.enum_values:
            raise ValueError(f"field {self.name}: type enum needs `enum_values`")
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
