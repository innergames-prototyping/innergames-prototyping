"""The typed result endpoints, on the Lethal Dungeon run folder in `recorded/lethal-dungeon/`."""

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fake_results import PROPOSAL
from fastapi.testclient import TestClient

from app.analysis.kit import KIT
from app.extraction.headline_file import Headline
from app.extraction.reader import RecordedReader
from app.extraction.run_models import RunStatus
from app.extraction.runs import RunManager
from app.main import create_app
from app.settings import Settings

RECORDED = Path(__file__).parent / "recorded" / "lethal-dungeon"
RUN_ID = "20261122-120000-1d1d"


@pytest.fixture
def run_folder(tmp_path) -> Path:
    """A copy of the recorded run in a fresh data folder, as the backend saves a finished run."""
    folder = tmp_path / "data" / "runs" / RUN_ID
    shutil.copytree(RECORDED, folder)
    started = datetime(2026, 11, 22, 12, 0, tzinfo=UTC)
    status = RunStatus(
        id=RUN_ID, state="done", files=[], started=started, finished=started, phase="analysis"
    )
    (folder / "run.json").write_text(status.model_dump_json())
    return folder


@pytest.fixture
def client(tmp_path, run_folder):
    settings = Settings(tmp_path / "data", "a", "r")
    runs = RunManager(settings, RecordedReader(lambda *_: PROPOSAL))
    with TestClient(create_app(settings, runs)) as client:
        yield client


def test_headline_is_typed_json(client):
    response = client.get(f"/api/v1/runs/{RUN_ID}/headline")

    assert response.status_code == 200
    body = response.json()
    assert body["schema_version"] == 1
    assert body["run_id"] == RUN_ID
    headline = body["headline"]
    assert headline["schema"] == "headline_v2"
    assert headline["game"] == "Lethal Dungeon"
    assert headline["targets"]["min_by_player_count"] == {"2": 30, "3": 45, "4": 60}
    assert [entry["player_count"] for entry in headline["playtime"]] == [2, 3, 4]
    assert headline["designer_questions"][0]["question"] == "Once or per exit?"


def test_a_headline_without_target_or_tolerance_reads(client, run_folder):
    path = run_folder / "analysis" / "out" / "headline.json"
    headline = json.loads(path.read_text())
    headline["targets"].update(tolerance_pct=None, min_by_player_count={})
    for entry in headline["playtime"]:
        entry["verdict"] = None
    path.write_text(json.dumps(headline))

    response = client.get(f"/api/v1/runs/{RUN_ID}/headline")

    assert response.status_code == 200
    assert [e["verdict"] for e in response.json()["headline"]["playtime"]] == [None, None, None]


def test_headline_model_has_every_key_of_the_kit_template():
    template = json.loads((KIT / "system" / "00e_template_headline.json").read_text())

    dumped = Headline.model_validate(template).model_dump(by_alias=True)

    assert same_keys(template, dumped)


def same_keys(expected, actual) -> bool:
    """Same dict keys at every level, comparing the first entry of each list."""
    if isinstance(expected, dict) and isinstance(actual, dict):
        if set(expected) != set(actual):
            return False
        return all(same_keys(expected[key], actual[key]) for key in expected)
    if isinstance(expected, list) and isinstance(actual, list) and expected and actual:
        return same_keys(expected[0], actual[0])
    return True


def test_an_unknown_run_is_404(client):
    assert client.get("/api/v1/runs/20261122-120000-ffff/headline").status_code == 404


def test_components_are_typed_json(client):
    body = client.get(f"/api/v1/runs/{RUN_ID}/components").json()

    assert body["schema_version"] == 1
    components = body["components"]
    assert components["game"]["title"] == "Lethal Dungeon"
    assert sum(piece["count"] for piece in components["components"]) == 218
    assert "room_card" in [kind["id"] for kind in components["component_kinds"]]


def test_designer_questions_are_typed_json(client):
    body = client.get(f"/api/v1/runs/{RUN_ID}/designer-questions").json()

    assert body["schema_version"] == 1
    assert body["questions"] == [
        {
            "rank": 1,
            "question": "Once or per exit?",
            "measured_difference": "+x",
            "source_arm_ids": ["R-I3a"],
        }
    ]


def test_missing_numbers_are_the_durations_the_run_did_not_get(client, run_folder):
    table_file = run_folder / "analysis" / "out" / "D03_duration_table.json"
    table = json.loads(table_file.read_text())
    table["rows"][0]["value_source"] = "provided"
    table["rows"][1]["value_source"] = "inferred"
    table_file.write_text(json.dumps(table))

    body = client.get(f"/api/v1/runs/{RUN_ID}/missing-numbers").json()

    assert body["schema_version"] == 1
    assert [(row["id"], row["value_source"]) for row in body["rows"]] == [
        ("move", "inferred"),
        ("move_step", "assumed"),
    ]
    assert body["rows"][1]["assumed"] == {"low_s": 10, "typical_s": 20, "high_s": 40}
    assert body["scale_factors"] == {"low": 1.0, "typical": 1.0, "high": 1.0}


ENDPOINT_FILES = [
    ("headline", "analysis/out/headline.json"),
    ("components", "results/components.json"),
    ("designer-questions", "analysis/out/headline.json"),
    ("missing-numbers", "analysis/out/D03_duration_table.json"),
]


@pytest.mark.parametrize("endpoint,file", ENDPOINT_FILES)
def test_each_result_is_404_until_its_file_exists(client, run_folder, endpoint, file):
    assert client.get(f"/api/v1/runs/{RUN_ID}/{endpoint}").status_code == 200
    (run_folder / file).unlink()

    response = client.get(f"/api/v1/runs/{RUN_ID}/{endpoint}")

    assert response.status_code == 404
    assert Path(file).name in response.json()["detail"]


@pytest.mark.parametrize("endpoint,file", ENDPOINT_FILES)
def test_a_result_that_breaks_its_format_is_500(client, run_folder, endpoint, file):
    (run_folder / file).write_text('{"schema": "headline_v2"}')

    response = client.get(f"/api/v1/runs/{RUN_ID}/{endpoint}")

    assert response.status_code == 500
    assert f"{Path(file).name} does not match" in response.json()["detail"]


def test_openapi_lists_the_result_models(client):
    spec = client.get("/openapi.json").json()

    for endpoint, model in [
        ("headline", "HeadlineResult"),
        ("components", "ComponentsResult"),
        ("designer-questions", "DesignerQuestionsResult"),
        ("missing-numbers", "MissingNumbersResult"),
    ]:
        response = spec["paths"][f"/api/v1/runs/{{run_id}}/{endpoint}"]["get"]["responses"]["200"]
        assert response["content"]["application/json"]["schema"]["$ref"].endswith(f"/{model}")
        assert "schema_version" in spec["components"]["schemas"][model]["required"]
    assert "schema" in spec["components"]["schemas"]["Headline"]["properties"]
