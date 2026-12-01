"""What the model calls of a run cost, summed from the files on disk."""

import json
from pathlib import Path

from .work_files import load_cost_record, load_proposal_cost
from .workspace import Workspace


def _skill_calls(workspace: Workspace) -> list[Path]:
    """Every `claude -p` call of the skill session, as `extract.py cost` counts them."""
    work = workspace.skill / "work"
    patterns = ("reads/*/*.json", "orient/*/*.json", "rules/reads/*.json", "calls/*/*.json")
    return [path for pattern in patterns for path in work.glob(pattern)]


def _call_cost(path: Path) -> float:
    try:
        return load_cost_record(path).get("cost_usd", 0)
    except (json.JSONDecodeError, UnicodeDecodeError):
        # extract.py writes its files in place while a run saves its status on every event; a
        # file it is still writing is counted at the next save.
        return 0


def total_cost(workspace: Workspace) -> float:
    """What every model call of the run cost, in US dollars."""
    calls = sum(_call_cost(path) for path in _skill_calls(workspace))
    return calls + load_proposal_cost(workspace).get("cost_usd", 0)
