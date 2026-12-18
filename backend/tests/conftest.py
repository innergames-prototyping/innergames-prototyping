from collections.abc import AsyncIterator
from pathlib import Path

import pytest

import app.claude
from app.workspace import Workspace


@pytest.fixture
def ws(tmp_path: Path) -> Workspace:
    """An empty run folder."""
    return Workspace(tmp_path / "run").create()


@pytest.fixture(autouse=True)
def no_real_sessions(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test starts a real Claude session: a test that gives no stream of its own, such as a
    run without a fake Supervisor, gets a session that fails at once."""

    async def refuse(**_: object) -> AsyncIterator[object]:
        raise RuntimeError("tests start no real Claude session")
        yield

    monkeypatch.setattr(app.claude, "query", refuse)
