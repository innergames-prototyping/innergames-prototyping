"""The files of a run besides `run.json`: a new run folder, the results it copies, the designer
numbers of its analysis (`<run>/analysis_request.json`), and the files a person replaced at
checkpoint A."""

import json
import secrets
import shutil
from collections.abc import Iterable
from pathlib import Path
from typing import TypedDict

from pydantic import TypeAdapter

from ..analysis.kit import AnalysisError
from ..json_types import JsonObject
from ..workspace import Workspace, save_json
from .run_models import AnalysisRequest, CheckpointASteering
from .run_store import now


def new_workspace(runs_dir: Path) -> Workspace:
    """The folder of a new run, with a new id."""
    return Workspace(runs_dir / f"{now():%Y%m%d-%H%M%S}-{secrets.token_hex(2)}").create()


def new_run_folder(
    runs_dir: Path, files: dict[str, bytes], source: Workspace | None, reused: Iterable[str]
) -> Workspace:
    """A new run folder with the uploaded `files`, or with the `reused` extraction results of the
    run folder `source`."""
    workspace = new_workspace(runs_dir)
    if source is None:
        for name, data in files.items():
            (workspace.input / Path(name).name).write_bytes(data)
    else:
        copy_results(source, workspace, reused)
    return workspace


def copy_results(source: Workspace, workspace: Workspace, names: Iterable[str]) -> None:
    """Copies the result files `names` of the run `source` into `workspace`."""
    for name in names:
        shutil.copy(source.results / name, workspace.results / name)


class _RequestFile(TypedDict, total=False):
    """`<run>/analysis_request.json`: the designer numbers of a run that has an analysis."""

    timings: JsonObject | None
    focus: JsonObject | None


_REQUEST_FILE = TypeAdapter(_RequestFile)


def save_request(workspace: Workspace, analysis: AnalysisRequest) -> None:
    save_json(workspace.request_file, {"timings": analysis.timings, "focus": analysis.focus})


def load_request(workspace: Workspace) -> AnalysisRequest:
    """The designer numbers saved for a run's analysis; none when the file does not exist."""
    path = workspace.request_file
    request = _REQUEST_FILE.validate_python(json.loads(path.read_text())) if path.exists() else {}
    return AnalysisRequest(request.get("timings"), request.get("focus"))


def replace_results(workspace: Workspace, steering: CheckpointASteering | None) -> list[str]:
    """Writes the files a person replaced at checkpoint A, and returns their paths relative to
    the run folder."""
    if steering is None or (steering.rules is None and steering.components is None):
        return []
    if steering.components is not None:
        try:
            if not isinstance(json.loads(steering.components), dict):
                raise ValueError
        except ValueError as error:
            raise AnalysisError("components.json must be a JSON object") from error
    if steering.rules is not None:
        try:
            if not steering.rules.decode().strip():
                raise ValueError
        except ValueError as error:
            raise AnalysisError("rules.md must be text and not empty") from error
        workspace.rules.write_bytes(steering.rules)
    if steering.components is not None:
        workspace.components.write_bytes(steering.components)
    replaced = [(Workspace.RULES, steering.rules), (Workspace.COMPONENTS, steering.components)]
    return [name for name, data in replaced if data is not None]
