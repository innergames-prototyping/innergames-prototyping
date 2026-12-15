"""Writes the fixture runs into a data folder. From `backend/`:

    uv run python -m tests.fixture_runs.make <data folder>

Then start the backend with `INNERGAMES_DATA_DIR=<data folder>`. The content comes from
`tests/recorded/lethal-dungeon/` and from the made-up texts in `texts/`; the uploaded PDFs are
stubs the script writes. Each run stands for a state of a run the screens must show.
"""

import json
import shutil
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.extraction.run_models import RunEvent, RunStatus
from app.extraction.workspace import Workspace

from . import timeline as t
from .extraction import write_extraction

HERE = Path(__file__).parent
RECORDED = HERE.parent / "recorded" / "lethal-dungeon"
TEXTS = HERE / "texts"

PDFS = ["Lethal Dungeon - Cards.pdf", "Lethal Dungeon - Rulebook.pdf", "Lethal Dungeon - Tiles.pdf"]
OUT = "analysis/out"
READING = {
    "results/rules.md": TEXTS / "rules.md",
    "results/components.json": RECORDED / "results/components.json",
}
TO_B = {
    f"{OUT}/D01_rules_dossier.md": TEXTS / "D01_rules_dossier.md",
    f"{OUT}/D03_duration_table.json": RECORDED / f"{OUT}/D03_duration_table.json",
}
ANALYSIS = {
    **TO_B,
    f"{OUT}/D09_limitations.md": TEXTS / "D09_limitations.md",
    f"{OUT}/D10_designer_questions.md": TEXTS / "D10_designer_questions.md",
    f"{OUT}/D11_data_needed.md": TEXTS / "D11_data_needed.md",
}
CHECKPOINT_A_FILES = list(READING)
CHECKPOINT_B_FILES = list(TO_B)
NO_DESIGNER_NUMBERS = {"timings": None, "focus": None}

DONE = "20261211-130100-d09e"


def headline() -> str:
    """The recorded headline, with a designer question in words."""
    data = json.loads((RECORDED / f"{OUT}/headline.json").read_text())
    question = "Does the exit bonus count once, or every time a player leaves?"
    data["designer_questions"] = [
        {
            "rank": 1,
            "question": question,
            "measured_difference": "+1.0 points per player when it counts every time",
            "source_arm_ids": ["R-I3a"],
        }
    ]
    data["interpretations"] = [
        {
            "id": "I3",
            "topic": question,
            "reading": "Once per game",
            "tag": "L",
            "tested_arm_ids": ["R-I3a"],
        }
    ]
    return json.dumps(data, indent=1, ensure_ascii=False)


def status(run_id: str, started: datetime, **fields: object) -> RunStatus:
    """A run status with the fields every fixture run shares."""
    base: dict[str, object] = {
        "id": run_id,
        "state": "done",
        "files": PDFS,
        "started": started,
        "phase": "analysis",
        "extraction_key": "fixture-key",
        "skill_version": "fixture",
        "agent_model": "opus",
        "reader_model": "haiku",
        "kit_version": "v5.2",
        "analysis_model": "claude-opus-5-5",
        "reads_cost_usd": 0.94,
        "agent_cost_usd": 1.37,
    }
    return RunStatus.model_validate(base | fields)


def write_run(
    runs_dir: Path,
    run: RunStatus,
    steps: list[t.Step],
    files: dict[str, Path | str],
) -> None:
    """Writes one run folder: stub PDFs, `files` (a source file or text), events, `run.json`."""
    workspace = Workspace(runs_dir / run.id).create()
    for name in run.files:
        (workspace.input / name).write_bytes(b"%PDF-1.4\n% fixture stub, not a real PDF\n")
    for relative, source in files.items():
        target = workspace.root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(source, Path):
            shutil.copyfile(source, target)
        else:
            target.write_text(source)
    with (workspace.root / "events.jsonl").open("w") as log:
        for index, (seconds, kind, text) in enumerate(steps, start=1):
            at = run.started + timedelta(seconds=seconds)
            log.write(RunEvent(index=index, at=at, kind=kind, text=text).model_dump_json() + "\n")
    run.results = sorted(
        workspace.rel(path) for path in workspace.results.iterdir() if path.is_file()
    )
    (workspace.root / "run.json").write_text(run.model_dump_json(indent=1))


def at(day: int, hour: int, minute: int) -> datetime:
    return datetime(2026, 12, day, hour, minute, tzinfo=UTC)


def done(runs_dir: Path) -> None:
    """Done, with a stop at checkpoint A: the results, the replay, the files of a review."""
    started = at(11, 13, 1)
    end_a = t.EXTRACTION_END + 720
    steps = [
        *t.EXTRACTION,
        (t.EXTRACTION_END, "checkpoint_reached", "A"),
        (end_a, "checkpoint_continued", "A"),
        *t.shifted(t.ANALYSIS, end_a),
        (end_a + t.ANALYSIS_END, "run_finished", "done"),
    ]
    finished = started + timedelta(seconds=end_a + t.ANALYSIS_END)
    run = status(DONE, started, verify=["A"], finished=finished, activity="run_finished: done")
    run.analysis_cost_usd, run.analysis_validator = 4.87, 0
    files = {**READING, **ANALYSIS, f"{OUT}/headline.json": headline()}
    write_run(runs_dir, run, steps, files)
    write_extraction(runs_dir / run.id, started)


def waiting_a(runs_dir: Path) -> None:
    """Waits at checkpoint A: the pieces and the rules text to check."""
    steps = [*t.EXTRACTION, (t.EXTRACTION_END, "checkpoint_reached", "A")]
    run = status("20261212-091500-a0a1", at(12, 9, 15), state="waiting", phase="extraction")
    run.verify, run.checkpoint, run.checkpoint_files = ["A", "B"], "A", CHECKPOINT_A_FILES
    run.kit_version = run.analysis_model = None
    run.activity = "checkpoint_reached: A"
    request = json.dumps(NO_DESIGNER_NUMBERS)
    write_run(runs_dir, run, steps, {**READING, "analysis_request.json": request})
    write_extraction(runs_dir / run.id, run.started)


def waiting_b(runs_dir: Path) -> None:
    """Waits at checkpoint B: the rules dossier and the durations to check."""
    end = t.EXTRACTION_END + 480
    steps = [
        *t.EXTRACTION,
        *t.shifted(t.ANALYSIS_TO_B, t.EXTRACTION_END),
        (end, "checkpoint_reached", "B"),
    ]
    run = status("20261212-101000-b0b2", at(12, 10, 10), state="waiting", verify=["B"])
    run.checkpoint, run.checkpoint_files = "B", CHECKPOINT_B_FILES
    run.analysis_session_id, run.analysis_cost_usd = "fixture-session", 1.62
    run.activity = "checkpoint_reached: B"
    request = json.dumps(NO_DESIGNER_NUMBERS)
    write_run(runs_dir, run, steps, {**READING, **TO_B, "analysis_request.json": request})


def failed(runs_dir: Path) -> None:
    """Failed in the analysis after two repair rounds. The reading is kept."""
    analysis = [step for step in t.ANALYSIS if step[2] != "The output check passed."]
    end = t.EXTRACTION_END + 1860
    steps = [
        *t.EXTRACTION,
        *t.shifted(analysis + t.REPAIRS, t.EXTRACTION_END),
        (end, "run_failed", t.REPAIR_ERROR),
    ]
    started = at(12, 11, 15)
    run = status("20261212-111500-fa17", started, state="failed", error=t.REPAIR_ERROR)
    run.finished, run.activity = started + timedelta(seconds=end), f"run_failed: {t.REPAIR_ERROR}"
    run.analysis_cost_usd, run.analysis_validator, run.analysis_repair_rounds = 6.12, 1, 2
    write_run(runs_dir, run, steps, {**READING, **TO_B})


def cancelled(runs_dir: Path) -> None:
    """Stopped by the designer while the files were read. Nothing is kept."""
    end = 900
    steps = [*[step for step in t.EXTRACTION if step[0] < end], (end, "run_cancelled", "cancelled")]
    started = at(12, 12, 5)
    run = status("20261212-120500-ca2c", started, state="cancelled", phase="extraction")
    run.finished, run.activity = started + timedelta(seconds=end), "run_cancelled: cancelled"
    run.reads_cost_usd, run.agent_cost_usd = 0.31, None
    run.kit_version = run.analysis_model = None
    write_run(runs_dir, run, steps, {})
    write_extraction(runs_dir / run.id, started, until_s=end)


def interrupted(runs_dir: Path) -> None:
    """InnerGames was closed while the game was simulated. The reading is kept."""
    analysis = [step for step in t.ANALYSIS if step[0] <= 840]
    steps = [*t.EXTRACTION, *t.shifted(analysis, t.EXTRACTION_END)]
    started = at(12, 12, 30)
    run = status("20261212-123000-1a7e", started, state="interrupted")
    run.finished = started + timedelta(seconds=t.EXTRACTION_END + 900)
    run.activity = f"tool_call: {analysis[-1][2]}"
    write_run(runs_dir, run, steps, {**READING, **TO_B})


def reused(runs_dir: Path) -> None:
    """Done on PDFs that were read before: it uses the reading of the done run."""
    steps = [
        (1, "extraction_reused", DONE),
        *t.shifted(t.ANALYSIS, 5),
        (5 + t.ANALYSIS_END, "run_finished", "done"),
    ]
    started = at(12, 13, 30)
    run = status("20261212-133000-5e0d", started, source_run=DONE, reader_model=None)
    run.finished = started + timedelta(seconds=5 + t.ANALYSIS_END)
    run.reads_cost_usd, run.agent_cost_usd = 0.0, None
    run.analysis_cost_usd, run.analysis_validator = 4.52, 0
    run.activity = "run_finished: done"
    files = {**READING, **ANALYSIS, f"{OUT}/headline.json": headline()}
    write_run(runs_dir, run, steps, files)


FIXTURES = [done, waiting_a, waiting_b, failed, cancelled, interrupted, reused]


MARKER = ".innergames-fixtures"


class NotAFixtureFolder(Exception):
    """The data folder holds runs that this script did not make."""


def make(data_dir: Path) -> list[str]:
    """Writes every fixture run into `data_dir/runs/`, in place of runs with the same id.

    Refuses a folder with runs but without the marker file, so that real runs never mix with
    fixtures, as when `INNERGAMES_DATA_DIR` points at `~/.innergames`.
    """
    runs_dir = data_dir / "runs"
    has_runs = runs_dir.is_dir() and any(runs_dir.iterdir())
    if has_runs and not (data_dir / MARKER).exists():
        raise NotAFixtureFolder(f"{data_dir} holds runs that are not fixtures; use another folder")
    runs_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / MARKER).write_text("Made by backend/tests/fixture_runs/make.py.\n")
    for fixture in FIXTURES:
        fixture(runs_dir)
    return sorted(path.name for path in runs_dir.iterdir())


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m tests.fixture_runs.make <data folder>")
    target = Path(sys.argv[1]).expanduser().resolve()
    try:
        run_ids = make(target)
    except NotAFixtureFolder as error:
        sys.exit(str(error))
    for run_id in run_ids:
        print(run_id)
    print(f"Start the backend with INNERGAMES_DATA_DIR={target}")
