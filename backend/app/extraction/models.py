"""Pydantic models of the files the steps after the extraction read.

- `ComponentsFile` is `results/components.json`, in the format of the skill's
  `export.schema.json`: every kind of component, and each different piece once with its count.
  It is generated from that schema into `components_file.py`; `tests/test_components_file.py`
  has the command and fails when the file is out of date.
- `GameModel` is `results/game_model_v1.json`: rules, components, action kinds and game variables.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from .components_file import ComponentsFile as ComponentsFile
from .components_file import Game

Id = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9_.-]*$")]


class Strict(BaseModel):
    """Refuses unknown keys, so a file that doesn't follow its format is an error."""

    model_config = ConfigDict(extra="forbid")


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
