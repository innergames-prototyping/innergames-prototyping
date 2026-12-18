"""The fixture runs of the frontend load through the real API, and the fixture server runs a
whole run with its fake sessions."""

import time

import pytest
from fastapi.testclient import TestClient
from pdfs import pdf_bytes

import app.claude
from app.main import create_app
from app.reader import RecordedReader
from app.run.runs import RunManager
from app.settings import Settings
from tests.fixture_runs import make, server

STATES = {
    "20261211-130100-d09e": "done",
    "20261212-091500-a0a1": "waiting",
    "20261212-101000-b0b2": "waiting",
    "20261212-111500-fa17": "failed",
    "20261212-120500-ca2c": "cancelled",
    "20261212-123000-1a7e": "interrupted",
    "20261212-133000-5e0d": "done",
}
DONE, WAITING_A, WAITING_B = "20261211-130100-d09e", "20261212-091500-a0a1", "20261212-101000-b0b2"
API = "/api/v1/runs"


@pytest.fixture
def client(tmp_path):
    make.make(tmp_path)
    settings = Settings(tmp_path, "opus", "haiku")
    runs = RunManager(settings, RecordedReader(lambda *_: {}))
    with TestClient(create_app(settings, runs)) as client:
        yield client


def test_every_fixture_run_is_listed_in_its_state(client):
    runs = client.get(API).json()

    assert {run["id"]: run["state"] for run in runs} == STATES


@pytest.mark.parametrize("run_id", STATES)
def test_each_run_has_its_events_in_order_and_in_time(client, run_id):
    run = client.get(f"{API}/{run_id}").json()
    events = client.get(f"{API}/{run_id}/events").json()

    assert [event["index"] for event in events] == list(range(1, len(events) + 1))
    times = [event["at"] for event in events]
    assert times == sorted(times)
    assert run["started"] <= times[0]
    assert run["finished"] is None or times[-1] <= run["finished"]


@pytest.mark.parametrize("run_id", [id for id, state in STATES.items() if state != "waiting"])
def test_each_ended_run_replays(client, run_id):
    middle = client.get(f"{API}/{run_id}/replay", params={"elapsed_s": 600}).json()
    end = client.get(f"{API}/{run_id}/replay", params={"elapsed_s": 99999}).json()

    assert not middle["ended"]
    assert 0 < len(middle["events"]) < len(end["events"])
    assert end["state"] == STATES[run_id]


@pytest.mark.parametrize(
    "path",
    [
        "headline",
        "components",
        "designer-questions",
        "missing-numbers",
        "files/results/rules.md",
        "files/analysis/out/D01_rules_dossier.md",
        "files/analysis/out/D09_limitations.md",
        "files/analysis/out/D10_designer_questions.md",
        "files/analysis/out/D11_data_needed.md",
    ],
)
def test_the_done_run_has_every_result(client, path):
    assert client.get(f"{API}/{DONE}/{path}").status_code == 200


def test_the_waiting_runs_have_what_their_checkpoint_shows(client):
    run_a = client.get(f"{API}/{WAITING_A}").json()
    run_b = client.get(f"{API}/{WAITING_B}").json()

    for path in run_a["checkpoint_files"] + run_b["checkpoint_files"]:
        run_id = WAITING_A if path.startswith("results") else WAITING_B
        assert client.get(f"{API}/{run_id}/files/{path}").status_code == 200
    assert client.get(f"{API}/{WAITING_A}/components").status_code == 200
    assert client.get(f"{API}/{WAITING_B}/missing-numbers").status_code == 200


def wait_for(client, run_id, state):
    for _ in range(200):
        run = client.get(f"{API}/{run_id}").json()
        if run["state"] == state:
            return run
        time.sleep(0.02)
    raise AssertionError(f"run {run_id} is {run['state']}, not {state}")


def test_the_fixture_server_runs_a_whole_run_without_a_model(tmp_path, monkeypatch):
    monkeypatch.setenv("INNERGAMES_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(server, "PAUSE_S", 0)
    sessions = []

    async def spy(*, prompt, options):
        sessions.append(prompt)
        raise RuntimeError("the fixture server called a model")
        yield

    monkeypatch.setattr(app.claude, "query", spy)
    pdf = ("Board.pdf", pdf_bytes(), "application/pdf")

    with TestClient(server.create_fixture_app()) as client:
        started = client.post(API, files={"files": pdf}, data={"verify": ["A", "B"]}).json()
        wait_for(client, started["id"], "waiting")
        client.post(f"{API}/{started['id']}/continue")
        at_b = wait_for(client, started["id"], "waiting")
        client.post(f"{API}/{started['id']}/continue", json={})
        wait_for(client, started["id"], "done")

        assert at_b["checkpoint"] == "B"
        assert client.get(f"{API}/{started['id']}/headline").status_code == 200
        events = client.get(f"{API}/{started['id']}/events").json()

    assert sessions == []
    assert [event for event in events if event["kind"] == "supervisor_failed"] == []


def test_the_fixtures_refuse_a_folder_with_real_runs(tmp_path):
    (tmp_path / "runs" / "20260101-120000-abcd").mkdir(parents=True)
    with pytest.raises(make.NotAFixtureFolder):
        make.make(tmp_path)
    assert sorted(path.name for path in (tmp_path / "runs").iterdir()) == ["20260101-120000-abcd"]


def test_the_fixtures_are_made_again_in_their_own_folder(tmp_path):
    make.make(tmp_path)
    (tmp_path / "runs" / "20260101-120000-abcd").mkdir()
    assert len(make.make(tmp_path)) == len(STATES) + 1


CANCELLED = "20261212-120500-ca2c"


@pytest.mark.parametrize("run_id", [DONE, WAITING_A, CANCELLED])
def test_the_runs_with_a_made_up_extraction_have_every_part_of_the_activity(client, run_id):
    activity = client.get(f"{API}/{run_id}/activity").json()

    expected_missing = {"settled", "results"} if run_id == CANCELLED else set()
    missing = {part["name"] for part in activity["parts"] if part["state"] != "ok"}
    assert missing == expected_missing
    assert activity["title"] == "Lethal Dungeon"
    assert activity["counts"]["designs"] == 12
    assert {entry["actor"] for entry in activity["log"]} == {"ai", "tool", "readers"}
    picture = activity["designs"][0]["image"]
    assert client.get(f"{API}/{run_id}/files/{picture}").status_code == 200


def test_the_replay_of_the_done_run_shows_the_reading_halfway(client):
    activity = client.get(f"{API}/{DONE}/activity", params={"elapsed_s": 900}).json()

    assert [round["state"] for round in activity["rounds"]][2] == "active"
    assert activity["time_left"] is not None
    states = {design["state"] for design in activity["designs"]}
    assert states == {"agree", "again", "unread"}


def test_the_done_run_settled_its_flags(client):
    flags = client.get(f"{API}/{DONE}/activity").json()["flags"]

    assert {(flag["state"], flag["resolved_by"]) for flag in flags} == {
        ("resolved", "second_model"),
        ("resolved", "word_image"),
    }
