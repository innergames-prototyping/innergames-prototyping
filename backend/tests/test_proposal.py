import asyncio
import json

import pytest
from fake_results import PROPOSAL, write_results

from app.extraction.models import GameModel
from app.extraction.proposal import propose_model
from app.reader import RecordedReader
from app.workspace import ExtractionError, load_json


def test_proposal_is_validated_and_saved(ws):
    write_results(ws)
    reader = RecordedReader(lambda prompt, schema: PROPOSAL, cost_usd=0.01, model="m")

    model = asyncio.run(propose_model(ws, reader))

    saved = GameModel.model_validate(load_json(ws.results / "game_model_v1.json"))
    assert saved == model
    assert saved.game.title == "Test Game"
    assert saved.rules.startswith("On your turn")
    assert saved.action_kinds[0].id == "play_card"
    assert saved.variables[0].default == 5
    assert load_json(ws.work / "proposal.json") == {"cost_usd": 0.01, "model": "m"}


def test_reader_gets_the_schema(ws):
    write_results(ws)
    schemas = []

    def respond(prompt, schema):
        schemas.append(schema)
        return PROPOSAL

    asyncio.run(propose_model(ws, RecordedReader(respond)))

    assert "action_kinds" in schemas[0]["properties"]


def test_invalid_answer_is_asked_again_once(ws):
    write_results(ws)
    answers = [{"action_kinds": "nope", "variables": []}, PROPOSAL]
    reader = RecordedReader(lambda prompt, schema: answers.pop(0), cost_usd=0.01)

    asyncio.run(propose_model(ws, reader))

    assert len(reader.calls) == 2
    assert "Your previous answer was not valid" in reader.calls[1]
    assert load_json(ws.work / "proposal.json")["cost_usd"] == pytest.approx(0.02)


def test_two_invalid_answers_raise(ws):
    write_results(ws)
    reader = RecordedReader(lambda prompt, schema: json.loads('{"variables": []}'))

    with pytest.raises(ExtractionError, match="not valid after two tries"):
        asyncio.run(propose_model(ws, reader))

    assert len(reader.calls) == 2
    assert not (ws.results / "game_model_v1.json").exists()
    # The calls of a proposal that is not valid cost money too.
    assert load_json(ws.work / "proposal.json")["cost_usd"] == pytest.approx(0.002)


def test_a_reader_call_that_raises_leaves_the_proposal_cost_unknown(ws):
    write_results(ws)

    def fails(prompt, schema):
        raise ExtractionError("the reader call failed")

    with pytest.raises(ExtractionError, match="the reader call failed"):
        asyncio.run(propose_model(ws, RecordedReader(fails, model="m")))

    assert load_json(ws.work / "proposal.json") == {"model": "m"}


def test_results_are_needed(ws):
    with pytest.raises(ExtractionError, match="needed first"):
        asyncio.run(propose_model(ws, RecordedReader(lambda *_: PROPOSAL)))
