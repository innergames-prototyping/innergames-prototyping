"""Loading the files in `work/`, validated against their types in `work_types.py`.

Validation makes a copy: it can change the order of keys and turn a whole number into a float. So
code that saves a file builds it itself and never saves a loaded copy.
"""

import json
from pathlib import Path

from pydantic import TypeAdapter

from .work_types import (
    AnalysisRequestFile,
    ComponentRead,
    CostRecord,
    Groups,
    ItemEntry,
    OrientRead,
    RegionConflict,
    RegionProof,
    RegionRead,
)
from .workspace import ExtractionError, Workspace

NO_DESIGNS = "there are no designs yet; call `crop`, then `group`"

_COMPONENT_READ = TypeAdapter(ComponentRead)
_ORIENT_READ = TypeAdapter(OrientRead)
_REGION_READ = TypeAdapter(RegionRead)
_REGION_PROOF = TypeAdapter(RegionProof)
_GROUPS = TypeAdapter(Groups)
_ITEMS = TypeAdapter(list[ItemEntry])
_RULES_CONFLICTS = TypeAdapter(list[RegionConflict])
_REGION_KEYS = TypeAdapter(dict[str, str])
_COST_RECORD = TypeAdapter(CostRecord)
_ANALYSIS_REQUEST = TypeAdapter(AnalysisRequestFile)


def _load[T](path: Path, adapter: TypeAdapter[T]) -> T | None:
    if not path.exists():
        return None
    return adapter.validate_python(json.loads(path.read_text()))


def _require[T](path: Path, adapter: TypeAdapter[T]) -> T:
    loaded = _load(path, adapter)
    if loaded is None:
        raise ExtractionError(f"{path.name} does not exist")
    return loaded


def load_component_read(path: Path) -> ComponentRead:
    """One read of a design. Raises `ExtractionError` when the file does not exist."""
    return _require(path, _COMPONENT_READ)


def load_orient_read(path: Path) -> OrientRead:
    """One orientation read. Raises `ExtractionError` when the file does not exist."""
    return _require(path, _ORIENT_READ)


def load_region_read(path: Path) -> RegionRead:
    """One transcription of a rules region. Raises `ExtractionError` when it does not exist."""
    return _require(path, _REGION_READ)


def load_region_proof(path: Path) -> RegionProof:
    """One proofreading of a rules region. Raises `ExtractionError` when it does not exist."""
    return _require(path, _REGION_PROOF)


def load_cost_record(path: Path) -> CostRecord:
    """The cost of one model call. Raises `ExtractionError` when the file does not exist."""
    return _require(path, _COST_RECORD)


def load_proposal_cost(workspace: Workspace) -> CostRecord:
    """The cost part of `work/proposal.json`; empty before the first `propose_model`."""
    return _load(workspace.work / "proposal.json", _COST_RECORD) or {}


def load_groups(workspace: Workspace) -> Groups | None:
    """`work/groups.json`, or None before the first `group`."""
    return _load(workspace.work / "groups.json", _GROUPS)


def require_groups(workspace: Workspace) -> Groups:
    """`work/groups.json`. Raises `ExtractionError` before the first `group`."""
    groups = load_groups(workspace)
    if groups is None:
        raise ExtractionError(NO_DESIGNS)
    return groups


def load_items(workspace: Workspace) -> list[ItemEntry] | None:
    """`work/items.json`, or None before the first `crop`."""
    return _load(workspace.work / "items.json", _ITEMS)


def require_items(workspace: Workspace) -> list[ItemEntry]:
    """`work/items.json`. Raises `ExtractionError` before the first `crop`."""
    items = load_items(workspace)
    if items is None:
        raise ExtractionError("there are no items yet; call `crop`")
    return items


def load_rules_conflicts(workspace: Workspace) -> list[RegionConflict]:
    """`work/rules_conflicts.json`; [] before the first rules report."""
    return _load(workspace.work / "rules_conflicts.json", _RULES_CONFLICTS) or []


def load_region_keys(workspace: Workspace) -> dict[str, str] | None:
    """`work/rules/regions.json`, the region keys of the last `read_rules`, or None before it."""
    return _load(workspace.work / "rules" / "regions.json", _REGION_KEYS)


def load_analysis_request(path: Path) -> AnalysisRequestFile:
    """The designer numbers saved for a run's analysis; empty when the file does not exist."""
    return _load(path, _ANALYSIS_REQUEST) or {}
