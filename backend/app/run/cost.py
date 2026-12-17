"""What the model calls of a run cost, summed from the files on disk."""

import json
from pathlib import Path

from ..workspace import Workspace
from .work_files import load_cost_record, load_proposal_cost


def _skill_calls(workspace: Workspace) -> list[Path]:
    """Every reader call of the skill session, as `extract.py cost` counts them."""
    work = workspace.skill / "work"
    patterns = ("reads/*/*.json", "orient/*/*.json", "rules/reads/*.json", "calls/*/*.json")
    return [path for pattern in patterns for path in work.glob(pattern)]


def _call_cost(path: Path) -> float | None:
    """What one call cost, or None when its file doesn't say (yet)."""
    try:
        return load_cost_record(path).get("cost_usd")
    except (json.JSONDecodeError, UnicodeDecodeError):
        # extract.py writes its files in place while a run saves its status on every event; a
        # file it is still writing makes the total unknown until the next save.
        return None


def total_cost(workspace: Workspace) -> float | None:
    """What every model call of the run cost, in US dollars, or None when the cost of a call
    is unknown."""
    costs = [_call_cost(path) for path in _skill_calls(workspace)]
    proposal = load_proposal_cost(workspace)
    costs.append(proposal.get("cost_usd") if proposal else 0.0)
    known = [cost for cost in costs if cost is not None]
    return sum(known) if len(known) == len(costs) else None
