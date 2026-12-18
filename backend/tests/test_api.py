import asyncio
import time

import pytest
from fake_results import PROPOSAL, write_results
from fastapi.testclient import TestClient
from pdfs import PASSWORD_PROTECTED, pdf_bytes, png
from reuse_fakes import Fakes, manager

from app.extraction.skill import SkillResult
from app.main import create_app
from app.reader import RecordedReader
from app.run import api
from app.run.runs import RunManager
from app.run.step_functions import StepFunctions
from app.settings import Settings


async def fake_skill(ws, settings, on_event):
    on_event("tool_call", "Bash Render PDFs to survey sheets")
    write_results(ws)
    return SkillResult("All done.", 0.5, is_error=False)


@pytest.fixture
def client(tmp_path):
    settings = Settings(tmp_path / "data", "a", "r")
    runs = RunManager(
        settings, RecordedReader(lambda *_: PROPOSAL), StepFunctions(skill=fake_skill)
    )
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


@pytest.mark.parametrize("name", ["..", ".", "/", "x" * 252 + ".txt"])
def test_an_upload_without_a_usable_name_is_refused_and_nothing_starts(client, name):
    response = client.post("/api/v1/runs", files=[("files", (name, b"Roll the dice."))])

    assert response.status_code == 400
    assert "Refused: " in response.json()["detail"]
    assert "name" in response.json()["detail"].split("Refused: ")[1]
    assert client.get("/api/v1/runs").json() == []


def test_an_upload_with_a_null_character_in_its_name_is_refused_and_nothing_starts(client):
    body = (
        b'--XyZ\r\nContent-Disposition: form-data; name="files"; filename="a\x00b.txt"\r\n'
        b"Content-Type: text/plain\r\n\r\nRoll the dice.\r\n--XyZ--\r\n"
    )

    response = client.post(
        "/api/v1/runs",
        content=body,
        headers={"content-type": "multipart/form-data; boundary=XyZ"},
    )

    assert response.status_code == 400
    assert "its name has a null character" in response.json()["detail"]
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


@pytest.mark.parametrize("path", ["/api/v1/extractions", "/api/v1/runs"])
def test_the_upload_check_runs_outside_the_event_loop(client, monkeypatch, path):
    def refused_where_it_runs(uploads):
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return {"board.png": "checked off the loop"}
        return {"board.png": "checked in the event loop"}

    monkeypatch.setattr(api, "refused_files", refused_where_it_runs)

    response = client.post(path, files=[("files", ("board.png", png()))])

    assert "board.png: checked off the loop" in response.json()["detail"]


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

    runs = RunManager(
        settings, RecordedReader(lambda *_: PROPOSAL), StepFunctions(skill=slow_skill)
    )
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


def test_readonly_running_run_json_is_returned_interrupted_and_allows_new_runs(tmp_path, caplog):
    runs = manager(tmp_path, Fakes())
    run_id = "20261101-120000-abcd"
    run_file = runs.settings.runs_dir / run_id / "run.json"
    run_file.parent.mkdir(parents=True)
    run_file.write_text(
        f'{{"id": "{run_id}", "state": "running", "files": ["rules.pdf"],'
        ' "started": "2026-11-01T12:00:00Z"}'
    )
    run_file.chmod(0o444)
    try:
        with TestClient(create_app(runs.settings, runs)) as client:
            single = client.get(f"/api/v1/extractions/{run_id}")
            listed = client.get("/api/v1/extractions")
            extraction = client.post(
                "/api/v1/extractions", files=[("files", ("rules.pdf", pdf_bytes()))]
            )
            if extraction.status_code == 201:
                wait_until_ended(client, extraction.json()["id"])
            full_run = client.post("/api/v1/runs", files=[("files", ("rules.pdf", pdf_bytes()))])
            if full_run.status_code == 201:
                wait_until_ended(client, full_run.json()["id"])
    finally:
        run_file.chmod(0o644)

    assert single.status_code == 200
    assert single.json()["state"] == "interrupted"
    assert listed.status_code == 200
    assert any(item["id"] == run_id and item["state"] == "interrupted" for item in listed.json())
    assert extraction.status_code == 201
    assert full_run.status_code == 201
    assert any(run_id in record.message for record in caplog.records)
