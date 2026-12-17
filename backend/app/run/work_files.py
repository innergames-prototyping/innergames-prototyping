"""Loading the files of a run folder, validated against their types in `work_types.py`."""

import json
from pathlib import Path

from pydantic import TypeAdapter

from ..workspace import ExtractionError, Workspace
from .work_types import AnalysisRequestFile, CostRecord

_COST_RECORD = TypeAdapter(CostRecord)
_ANALYSIS_REQUEST = TypeAdapter(AnalysisRequestFile)


def _load[T](path: Path, adapter: TypeAdapter[T]) -> T | None:
    if not path.exists():
        return None
    return adapter.validate_python(json.loads(path.read_text()))


def load_cost_record(path: Path) -> CostRecord:
    """The cost of one model call. Raises `ExtractionError` when the file does not exist."""
    loaded = _load(path, _COST_RECORD)
    if loaded is None:
        raise ExtractionError(f"{path.name} does not exist")
    return loaded


def load_proposal_cost(workspace: Workspace) -> CostRecord:
    """The cost part of `work/proposal.json`; empty before the first `propose_model`."""
    return _load(workspace.work / "proposal.json", _COST_RECORD) or {}


def load_analysis_request(path: Path) -> AnalysisRequestFile:
    """The designer numbers saved for a run's analysis; empty when the file does not exist."""
    return _load(path, _ANALYSIS_REQUEST) or {}
