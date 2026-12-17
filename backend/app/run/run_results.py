"""The results of a run as typed JSON, for the result endpoints of the run API.

Each response model has a `schema_version`. Raise it when a response changes in a way a client
must adapt to.
"""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..extraction.components_file import ComponentsFile
from ..workspace import Workspace
from .headline_file import DesignerQuestion, Headline, ScaleFactors

HEADLINE_FILE = "headline.json"
DURATION_TABLE_FILE = "D03_duration_table.json"


class ResultNotReadyError(Exception):
    """The run has not written the file yet."""


class ResultInvalidError(Exception):
    """The file exists but does not match its model."""


class RunResult(BaseModel):
    """What every result response starts with."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    schema_version: Literal[1] = 1
    run_id: str


class HeadlineResult(RunResult):
    headline: Headline


class ComponentsResult(RunResult):
    components: ComponentsFile
    """`results/components.json`, after checkpoint A with the person's replacement."""


class DesignerQuestionsResult(RunResult):
    questions: list[DesignerQuestion]
    """At most five, in rank order: the D10 questions as `headline.json` holds them."""


class AssumedDurations(BaseModel):
    low_s: float
    typical_s: float
    high_s: float


class DurationTableRow(BaseModel):
    id: str
    category: str
    per: str
    in_play: bool
    low_s: float
    typical_s: float
    high_s: float
    value_source: Literal["provided", "inferred", "assumed"]
    assumed: AssumedDurations
    """The run's own estimate, also when a provided value replaced it."""
    note: str | None


class DurationTable(BaseModel):
    """`analysis/out/D03_duration_table.json`, written before checkpoint B."""

    schema_: Literal["duration_table_v1"] = Field(alias="schema")
    timings_file: str | None
    rows: list[DurationTableRow]
    scale_factors: ScaleFactors


class MissingNumbersResult(RunResult):
    """The durations no designer number gave: what `01_timings.json` can still supply (D11)."""

    rows: list[DurationTableRow]
    """The rows of the duration table that are `assumed` or `inferred`."""
    scale_factors: ScaleFactors
    timings_file: str | None


def _read[M: BaseModel](path: Path, model: type[M]) -> M:
    """The file in `path` as `model`.

    Raises `ResultNotReadyError` when the file does not exist and `ResultInvalidError` when it
    does not match `model`."""
    if not path.is_file():
        raise ResultNotReadyError(path.name)
    try:
        return model.model_validate_json(path.read_bytes())
    except ValidationError as error:
        first = error.errors()[0]
        where = ".".join(str(part) for part in first["loc"]) or "the file"
        raise ResultInvalidError(
            f"{path.name} does not match {model.__name__}: {where}: {first['msg']}"
        ) from error


def headline(run_id: str, run_folder: Path) -> HeadlineResult:
    """`headline.json`. Raises the errors of `_read`."""
    return HeadlineResult(
        run_id=run_id, headline=_read(Workspace(run_folder).analysis_out / HEADLINE_FILE, Headline)
    )


def components(run_id: str, run_folder: Path) -> ComponentsResult:
    """`results/components.json`. Raises the errors of `_read`."""
    return ComponentsResult(
        run_id=run_id, components=_read(Workspace(run_folder).components, ComponentsFile)
    )


def designer_questions(run_id: str, run_folder: Path) -> DesignerQuestionsResult:
    """The designer questions in `headline.json`. Raises the errors of `_read`."""
    questions = _read(
        Workspace(run_folder).analysis_out / HEADLINE_FILE, Headline
    ).designer_questions
    return DesignerQuestionsResult(run_id=run_id, questions=questions)


def missing_numbers(run_id: str, run_folder: Path) -> MissingNumbersResult:
    """The rows of `D03_duration_table.json` no designer number gave. Raises the errors of
    `_read`."""
    table = _read(Workspace(run_folder).analysis_out / DURATION_TABLE_FILE, DurationTable)
    return MissingNumbersResult(
        run_id=run_id,
        rows=[row for row in table.rows if row.value_source != "provided"],
        scale_factors=table.scale_factors,
        timings_file=table.timings_file,
    )
