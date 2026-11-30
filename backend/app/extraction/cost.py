"""What the model calls of a run cost, summed from the read files on disk."""

from pathlib import Path

from .work_files import load_cost_record, load_proposal_cost
from .workspace import Workspace


def _costs(paths: list[Path]) -> list[float]:
    return [load_cost_record(path).get("cost_usd", 0) for path in sorted(paths)]


def _component_reads(workspace: Workspace) -> list[Path]:
    return list((workspace.work / "reads").glob("*/*.json"))


def _orientation_reads(workspace: Workspace) -> list[Path]:
    return list((workspace.work / "orient").glob("*/*.json"))


def _rules_reads(workspace: Workspace, pattern: str = "*.json") -> list[Path]:
    return list((workspace.work / "rules" / "reads").glob(pattern))


def _proposal_cost(workspace: Workspace) -> float:
    """The `propose_model` step stores its cost next to the model it proposed."""
    return load_proposal_cost(workspace).get("cost_usd", 0)


def _skill_calls(workspace: Workspace) -> list[Path]:
    """Every `claude -p` call of the skill session, as `extract.py cost` counts them."""
    work = workspace.skill / "work"
    patterns = ("reads/*/*.json", "orient/*/*.json", "rules/reads/*.json", "calls/*/*.json")
    return [path for pattern in patterns for path in work.glob(pattern)]


def total_cost(workspace: Workspace) -> float:
    """What every model call of the run cost, in US dollars."""
    paths = (
        _component_reads(workspace)
        + _orientation_reads(workspace)
        + _rules_reads(workspace)
        + _skill_calls(workspace)
    )
    return sum(_costs(paths)) + _proposal_cost(workspace)


def cost_report(workspace: Workspace) -> str:
    """The number of calls and their cost per step, and the total."""

    def line(label: str, paths: list[Path]) -> str:
        return f"{label}: {len(paths)} calls, ${sum(_costs(paths)):.4f}"

    return "\n".join(
        [
            line("orientation reads", _orientation_reads(workspace)),
            line("component reads", _component_reads(workspace)),
            line("rules reads", _rules_reads(workspace, "*.read*.json")),
            line("proofreading reads", _rules_reads(workspace, "*.proof*.json")),
            f"model proposal: ${_proposal_cost(workspace):.4f}",
            f"total: ${total_cost(workspace):.4f}",
        ]
    )
