"""What the reader calls cost per step, as `extract.py cost` counts them."""

import math

from pydantic import BaseModel

from .folder import FoundFile, RunFolder
from .parts import Skipped
from .piece_models import CostStep

STEPS = (
    ("orient", "Orientation reads", "orient", ""),
    ("reads", "Component reads", "reads", ""),
    ("rules", "Rules reads", "rules/reads", ".read"),
    ("proofs", "Proofreading reads", "rules/reads", ".proof"),
)
CALLS = {
    "arbiter": "Arbiter (designs)",
    "rules_arbiter": "Arbiter (rules)",
    "spell": "Word images",
    "second": "Second opinions",
    "opinion": "Arbiter (second opinions)",
    "audit": "Rules audit",
    "pageread": "Whole-page reads",
}
"""The folders of `calls/` the script names; another folder there is a step under its own name."""


class CallCost(BaseModel):
    cost_usd: float | None = None


def cost_steps(folder: RunFolder, skipped: Skipped) -> list[CostStep]:
    """Every step with calls so far."""
    steps = []
    for step, name, where, marker in STEPS:
        calls = folder.below(where) if where in ("orient", "reads") else folder.inside(where)
        calls = [call for call in calls if call.name.endswith(".json") and marker in call.name]
        steps.append(_step(folder, (step, name), calls, skipped))
    called = sorted({file.parent for file in folder.below("calls", ".json")})
    for step in sorted(called, key=lambda step: (step not in CALLS, step)):
        name = CALLS.get(step, step.replace("_", " ").capitalize())
        steps.append(_step(folder, (step, name), folder.inside(f"calls/{step}", ".json"), skipped))
    return [step for step in steps if step.calls]


def _step(
    folder: RunFolder, step: tuple[str, str], calls: list[FoundFile], skipped: Skipped
) -> CostStep:
    costs = [
        cost
        for _, call in folder.load_each(calls, CallCost, skipped)
        if _is_known(cost := call.cost_usd)
    ]
    known = sum(cost for cost in costs if cost is not None)
    return CostStep(
        id=step[0],
        name=step[1],
        calls=len(calls),
        cost_usd=known if len(costs) == len(calls) else None,
        known_usd=known,
    )


def _is_known(cost: float | None) -> bool:
    return cost is not None and math.isfinite(cost)
