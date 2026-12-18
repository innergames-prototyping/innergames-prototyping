"""What the model calls of a run cost, summed from the files on disk."""

import json
from pathlib import Path
from typing import TypedDict

from pydantic import TypeAdapter

from ..workspace import ExtractionError, Workspace


class CostRecord(TypedDict, total=False):
    """The part of a reader call file or `work/proposal.json` that the cost reads."""

    cost_usd: float


COST_RECORD = TypeAdapter(CostRecord)
"""Parses a reader call file or `work/proposal.json`."""


def proposal_cost(workspace: Workspace) -> float | None:
    """What the game model proposal cost, from the `work/proposal.json` it wrote."""
    if not workspace.proposal.is_file():
        return None
    return COST_RECORD.validate_json(workspace.proposal.read_text()).get("cost_usd")


class CostSum:
    """Sums the cost of a run's model calls, for the status the run saves on every event.

    A file is read again only when its size or time changed since the last sum: the reader call
    files and `work/proposal.json` stop changing once the extraction ends, and the run saves its
    status on every event of the analysis too. It remembers the files of one run folder."""

    def __init__(self) -> None:
        self._root: Path | None = None
        self._known: dict[Path, tuple[tuple[int, int], CostRecord]] = {}

    def total(self, workspace: Workspace) -> float | None:
        """What every model call of the run cost, in US dollars, or None when the cost of a call
        is unknown."""
        if workspace.root != self._root:
            self._root, self._known = workspace.root, {}
        costs = [self._call_cost(path) for path in workspace.reader_calls()]
        for path in (workspace.earlier_try(workspace.proposal), workspace.proposal):
            proposal = self._record(path) if path.exists() else {}
            costs.append(proposal.get("cost_usd") if proposal else 0.0)
        known = [cost for cost in costs if cost is not None]
        return sum(known) if len(known) == len(costs) else None

    def _call_cost(self, path: Path) -> float | None:
        """What one call cost, or None when its file doesn't say (yet)."""
        try:
            return self._record(path).get("cost_usd")
        except (json.JSONDecodeError, UnicodeDecodeError):
            # extract.py writes its files in place while a run saves its status on every event; a
            # file it is still writing makes the total unknown until the next save.
            return None

    def _record(self, path: Path) -> CostRecord:
        """The cost part of `path`. Raises `ExtractionError` when the file does not exist."""
        try:
            stat = path.stat()
        except FileNotFoundError as error:
            raise ExtractionError(f"{path.name} does not exist") from error
        written = (stat.st_mtime_ns, stat.st_size)
        known = self._known.get(path)
        if known is not None and known[0] == written:
            return known[1]
        record = COST_RECORD.validate_python(json.loads(path.read_text()))
        self._known[path] = (written, record)
        return record
