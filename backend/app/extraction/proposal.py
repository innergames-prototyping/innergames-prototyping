"""The first game model: action kinds and game variables, proposed from the extracted rules.

After the skill session, one tool-less reader call reads `results/rules.md` and lists
what a later step needs:

- action kinds: the things a player does on a turn (each gets a time later), and
- game variables: the numbers or switches the rules set, with the default the rules print.

The answer is validated with Pydantic. An answer that is not a JSON object fails at once. When it
is invalid, the reader gets the error and one more try. The result is saved as
`results/game_model_v1.json`.
"""

from pydantic import ValidationError

from ..json_types import JsonObject
from ..reader import Reader, object_output
from ..workspace import ExtractionError, Workspace, save_json
from .models import ComponentsFile, GameModel, ModelProposal

PROMPT = """\
Below are the rules of a board game, as extracted from its rulebook. List two things.

1. Action kinds: the things a player does on a turn (for example "play a card", "move a pawn",
   "draw cards"). They are used later to give each kind a time. Group the same sort of action
   under one kind.
2. Game variables: the numbers or switches the rules set (for example the starting hand size or
   the number of rounds). Give each the default value the rules print.

Rules for your answer:
- Use only what the rules say. Do not guess, and do not use what you know about the game.
- Give every action kind and every variable the rules sentence it comes from, copied word for
  word.
- A variable the rules do not print a value for gets the default null.
- Ids and names are lowercase with letters, digits and underscores, e.g. "starting_hand_size".

RULES:
{rules}
"""

RETRY_PROMPT = """\
{prompt}
Your previous answer was not valid:
{error}
Answer again and fix this.
"""


async def propose_model(workspace: Workspace, reader: Reader) -> GameModel:
    """Reads the rules, saves `results/game_model_v1.json` and `work/proposal.json`. A proposal
    that fails still saves `work/proposal.json`: with what its calls cost, or without a cost when
    a call raised and did not say what it cost."""
    rules_path, components_path = workspace.rules, workspace.components
    if not rules_path.exists() or not components_path.exists():
        raise ExtractionError(f"{Workspace.RULES} and {Workspace.COMPONENTS} are needed first")
    rules = rules_path.read_text()
    components = ComponentsFile.model_validate_json(components_path.read_text())

    costs: list[float | None] = []
    try:
        proposal = await _ask_for_proposal(reader, rules, costs)
    finally:
        save_json(workspace.proposal, _cost_record(costs, reader.model))
    model = GameModel(
        game=components.game,
        rules=rules,
        components=components,
        action_kinds=proposal.action_kinds,
        variables=proposal.variables,
    )
    save_json(workspace.game_model, model.model_dump(mode="json"))
    return model


def _cost_record(costs: list[float | None], model: str) -> JsonObject:
    """`work/proposal.json`: what the calls cost, without a cost when a call did not say."""
    known = [cost for cost in costs if cost is not None]
    if len(known) < len(costs):
        return {"model": model}
    return {"cost_usd": sum(known), "model": model}


async def _ask_for_proposal(
    reader: Reader, rules: str, costs: list[float | None]
) -> ModelProposal:
    """The validated proposal; asks twice at most. Adds the cost of each call to `costs`, None
    while the call runs."""
    schema = ModelProposal.model_json_schema()
    prompt = PROMPT.format(rules=rules)
    error = ""
    for _ in range(2):
        asked = prompt if not error else RETRY_PROMPT.format(prompt=prompt, error=error)
        costs.append(None)
        answer = await reader.ask(asked, schema)
        costs[-1] = answer.cost_usd
        try:
            return ModelProposal.model_validate(object_output(answer))
        except ValidationError as invalid:
            error = str(invalid)
    raise ExtractionError(f"the model proposal is not valid after two tries:\n{error}")
