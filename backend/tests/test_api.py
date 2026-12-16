import time

import pytest
from fake_results import PROPOSAL, write_results
from fastapi.testclient import TestClient
from pdfs import PASSWORD_PROTECTED, pdf_bytes, png

from app.extraction.reader import RecordedReader
from app.extraction.runs import RunManager
from app.extraction.skill import SkillResult
from app.main import create_app
from app.settings import Settings


async def fake_skill(ws, settings, on_event):
    on_event("tool_call", "Bash Render PDFs to survey sheets")
    write_results(ws)
    return SkillResult("All done.", 0.5, is_error=False)


@pytest.fixture
def client(tmp_path):
    settings = Settings(tmp_path / "data", "a", "r")
    runs = RunManager(settings, RecordedReader(lambda *_: PROPOSAL), fake_skill)
    with TestClient(create_app(settings, runs)) as client:
        yield client


def wait_until_ended(client, run_id) -> dict:
    for _ in range(100):
        status = client.get(f"/api/v1/extractions/{run_id}").json()
        if status["state"] != "running":
            return status
        time.sleep(0.05)
    raise AssertionError("the run did not end")


def test_unreadable_file_is_refused_with_its_name_and_reason_and_nothing_starts(client):
    response = client.post(
        "/api/v1/extractions",
        files=[("files", ("data.bin", b"\x00\x01\x02")), ("files", ("rules.pdf", pdf_bytes()))],
    )

    assert response.status_code == 400
    assert "data.bin: not a PDF, an image or a UTF-8 text file" in response.json()["detail"]
    assert "rules.pdf" not in response.json()["detail"]
    assert client.get("/api/v1/extractions").json() == []


def test_two_uploads_with_the_same_name_are_refused_and_nothing_starts(client):
    response = client.post(
        "/api/v1/runs",
        files=[("files", ("rules.pdf", pdf_bytes(1))), ("files", ("rules.pdf", pdf_bytes(2)))],
    )

    assert response.status_code == 400
    assert "rules.pdf: another upload has the same name" in response.json()["detail"]
    assert client.get("/api/v1/runs").json() == []


def test_password_protected_pdf_is_refused(client):
    response = client.post(
        "/api/v1/extractions", files=[("files", ("rules.pdf", PASSWORD_PROTECTED))]
    )

    assert response.status_code == 400
    assert "rules.pdf: the PDF is password-protected" in response.json()["detail"]


def test_image_and_text_uploads_start_a_run(client):
    response = client.post(
        "/api/v1/extractions",
        files=[("files", ("rules.txt", b"Shuffle the deck.")), ("files", ("board.png", png()))],
    )

    assert response.status_code == 201
    assert response.json()["files"] == ["board.png", "rules.txt"]


def test_fake_pdf_is_refused(client):
    response = client.post("/api/v1/extractions", files=[("files", ("rules.pdf", b"not a pdf"))])

    assert response.status_code == 400
    assert "rules.pdf" in response.json()["detail"]


def test_upload_runs_and_results_are_served(client):
    response = client.post("/api/v1/extractions", files=[("files", ("rules.pdf", pdf_bytes()))])

    assert response.status_code == 201
    run_id = response.json()["id"]
    status = wait_until_ended(client, run_id)
    assert status["state"] == "done"
    assert status["files"] == ["rules.pdf"]
    assert "results/game_model_v1.json" in status["results"]
    assert client.get("/api/v1/extractions").json()[0]["id"] == run_id

    events = client.get(f"/api/v1/extractions/{run_id}/events").json()
    assert events[0]["kind"] == "phase_started"
    assert client.get(f"/api/v1/extractions/{run_id}/events?after=1").json() == events[1:]

    rules = client.get(f"/api/v1/extractions/{run_id}/files/results/rules.md")
    assert rules.status_code == 200
    assert rules.text.startswith("On your turn")


def test_files_endpoint_stays_inside_the_run(client):
    run_id = client.post(
        "/api/v1/extractions", files=[("files", ("rules.pdf", pdf_bytes()))]
    ).json()["id"]
    wait_until_ended(client, run_id)

    for path in ("%2e%2e/%2e%2e/runs", "..%2f..%2fx", "%2e%2e/%2e%2e/%2e%2e/etc/passwd", "work"):
        assert client.get(f"/api/v1/extractions/{run_id}/files/{path}").status_code == 404


def test_unknown_run_is_404(client):
    for url in ("", "/events", "/files/a.txt"):
        assert client.get(f"/api/v1/extractions/20260101-000000-abcd{url}").status_code == 404
    assert client.post("/api/v1/extractions/20260101-000000-abcd/cancel").status_code == 404


def test_second_run_while_running_is_409(tmp_path):
    import asyncio

    settings = Settings(tmp_path / "data", "a", "r")
    gates = []

    async def slow_skill(ws, settings, on_event):
        gate = asyncio.Event()
        gates.append(gate)
        await gate.wait()
        return SkillResult("ok", 0, is_error=False)

    runs = RunManager(settings, RecordedReader(lambda *_: PROPOSAL), slow_skill)
    with TestClient(create_app(settings, runs)) as client:
        first = client.post("/api/v1/extractions", files=[("files", ("a.pdf", pdf_bytes()))])
        second = client.post("/api/v1/extractions", files=[("files", ("b.pdf", pdf_bytes()))])
        client.post(f"/api/v1/extractions/{first.json()['id']}/cancel")
        status = wait_until_ended(client, first.json()["id"])

    assert first.status_code == 201
    assert second.status_code == 409
    assert status["state"] == "cancelled"


def test_run_saved_before_versions_were_recorded_is_served(client, tmp_path):
    folder = tmp_path / "data" / "runs" / "20261101-120000-abcd"
    folder.mkdir(parents=True)
    (folder / "run.json").write_text(
        '{"id": "20261101-120000-abcd", "state": "done", "files": [],'
        ' "started": "2026-11-01T12:00:00Z", "finished": "2026-11-01T12:30:00Z"}'
    )

    response = client.get("/api/v1/runs/20261101-120000-abcd")

    assert response.status_code == 200
    assert response.json()["state"] == "done"
    assert response.json()["skill_version"] is None
    assert response.json()["analysis_model"] is None
