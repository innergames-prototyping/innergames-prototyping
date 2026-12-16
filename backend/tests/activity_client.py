"""The fixtures of the activity tests, loaded with `pytest_plugins`."""

import pytest
from activity_run import finished_run
from fake_results import PROPOSAL
from fastapi.testclient import TestClient

from app.extraction.reader import RecordedReader
from app.extraction.runs import RunManager
from app.main import create_app
from app.settings import Settings


@pytest.fixture
def data_dir(tmp_path):
    return tmp_path / "data"


@pytest.fixture
def client(data_dir):
    settings = Settings(data_dir, "a", "r")
    with TestClient(
        create_app(settings, RunManager(settings, RecordedReader(lambda *_: PROPOSAL)))
    ) as client:
        yield client


@pytest.fixture
def run(data_dir):
    run = finished_run(data_dir)
    run.status()
    return run
