"""The reuse through the API: `POST /api/v1/runs`, `/extractions` and `/runs/analysis`."""

import asyncio
import time

from fastapi.testclient import TestClient
from reuse_fakes import PDFS, Fakes, finish, manager

from app.extraction.run_models import AnalysisRequest
from app.main import create_app


def upload(pdfs):
    return [("files", (name, data, "application/pdf")) for name, data in pdfs.items()]


def test_the_api_reuses_unless_new_extraction_and_extractions_always_extract(tmp_path):
    fakes = Fakes()
    runs = manager(tmp_path, fakes)

    def start(client, path, **form):
        response = client.post(path, files=upload(PDFS), data=form)
        assert response.status_code == 201, response.text
        for _ in range(100):
            status = client.get(f"/api/v1/runs/{response.json()['id']}").json()
            if status["state"] != "running":
                return status
            time.sleep(0.05)
        raise AssertionError("the run did not end")

    with TestClient(create_app(runs.settings, runs)) as client:
        first = start(client, "/api/v1/runs")
        reused = start(client, "/api/v1/runs")
        forced = start(client, "/api/v1/runs", new_extraction="true")
        extraction_only = start(client, "/api/v1/extractions")

    assert reused["state"] == "done"
    assert reused["source_run"] == first["id"]
    assert (forced["source_run"], extraction_only["source_run"]) == (None, None)
    assert extraction_only["extraction_key"] == first["extraction_key"]
    assert fakes.extractions == 3


def test_an_analysis_alone_still_refuses_checkpoint_a(tmp_path):
    runs = manager(tmp_path, Fakes())
    source = asyncio.run(finish(runs, PDFS, AnalysisRequest()))

    with TestClient(create_app(runs.settings, runs)) as client:
        response = client.post(
            "/api/v1/runs/analysis", json={"source_run": source.id, "verify": ["A"]}
        )

    assert response.status_code == 422
    assert "checkpoint A" in response.json()["detail"]
    assert len(runs.list_runs()) == 1
