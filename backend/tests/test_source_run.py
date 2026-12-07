from datetime import UTC, datetime

import pytest

from app.extraction.reuse import extraction_key, find_source_run
from app.extraction.run_models import RunStatus

KEY = extraction_key([b"%PDF-rules", b"%PDF-cards"], "skill1", "opus")
RESULTS = ["results/components.json", "results/game_model_v1.json", "results/rules.md"]


def run(number: int, **fields) -> RunStatus:
    """A run that finished its extraction and analysis on the PDFs of `KEY`."""
    values = {
        "id": f"20261207-1200{number:02d}-0000",
        "state": "done",
        "files": ["rules.pdf"],
        "started": datetime(2026, 12, 7, 12, 0, number, tzinfo=UTC),
        "phase": "analysis",
        "results": RESULTS,
        "skill_version": "skill1",
        "agent_model": "opus",
        "extraction_key": KEY,
    }
    return RunStatus.model_validate({**values, **fields})


def test_the_key_ignores_file_names_and_order():
    assert extraction_key([b"%PDF-cards", b"%PDF-rules"], "skill1", "opus") == KEY


@pytest.mark.parametrize(
    "pdfs, skill, model",
    [
        ([b"%PDF-rules", b"%PDF-cards changed"], "skill1", "opus"),
        ([b"%PDF-rules"], "skill1", "opus"),
        ([b"%PDF-rules", b"%PDF-cards"], "skill2", "opus"),
        ([b"%PDF-rules", b"%PDF-cards"], "skill1", "sonnet"),
    ],
    ids=["changed pdf", "one pdf less", "other skill version", "other orchestrator model"],
)
def test_the_key_changes_with_the_pdfs_the_skill_version_and_the_model(pdfs, skill, model):
    assert extraction_key(pdfs, skill, model) != KEY


@pytest.mark.parametrize(
    "fields",
    [
        {"phase": "extraction", "state": "done"},
        {"state": "failed"},
        {"state": "cancelled"},
        {"state": "interrupted"},
        {"source_run": "20261207-110000-0000", "corrected_at_a": datetime(2026, 12, 7, tzinfo=UTC)},
    ],
    ids=[
        "extraction only",
        "analysis failed",
        "analysis cancelled",
        "analysis interrupted",
        "reused and corrected at a",
    ],
)
def test_a_finished_extraction_is_a_source_run(fields):
    source = run(1, **fields)

    assert find_source_run([source], KEY) == source


@pytest.mark.parametrize(
    "fields",
    [
        {"phase": "extraction", "state": "failed"},
        {"phase": "extraction", "state": "cancelled"},
        {"phase": "extraction", "state": "interrupted"},
        {"phase": "extraction", "state": "running"},
        {"phase": "extraction", "state": "waiting", "checkpoint": "A"},
        {"results": ["results/rules.md"]},
        {"results": ["results/components.json"]},
        {"skill_version": None},
        {"agent_model": None},
        {"extraction_key": None},
        {"extraction_key": "other"},
        {"source_run": "20261207-110000-0000"},
    ],
    ids=[
        "extraction failed",
        "extraction cancelled",
        "extraction interrupted",
        "extraction running",
        "waiting at a",
        "no components.json",
        "no rules.md",
        "no skill version",
        "no orchestrator model",
        "no key",
        "other key",
        "reused and not corrected",
    ],
)
def test_a_run_without_a_finished_extraction_of_the_same_key_is_no_source_run(fields):
    assert find_source_run([run(1, **fields)], KEY) is None


def test_a_run_corrected_at_a_goes_before_a_newer_run():
    corrected = run(1, corrected_at_a=datetime(2026, 12, 7, 13, tzinfo=UTC))
    newer = run(2)
    newest = run(3, state="failed", phase="extraction")

    assert find_source_run([newest, newer, corrected], KEY) == corrected


def test_the_newest_run_goes_first_when_none_is_corrected():
    older, newer = run(1), run(2)

    assert find_source_run([older, newer], KEY) == newer
