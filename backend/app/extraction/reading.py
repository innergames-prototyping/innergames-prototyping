"""The `read` step: reads every design and every rules region, then checks the result."""

from .check import run_check
from .component_reads import design_reads, mismatched_kinds, read_index
from .component_votes import build_resolved
from .components import design_targets
from .models import ExtractionConfig
from .orient import ORIENTATION_NEXT, orientation_report
from .queue import ReadLimits, ReadTarget, run_reads
from .reader import Reader
from .rules import region_targets, rules_report
from .work_files import require_groups
from .workspace import Workspace


def _stopped_early(workspace: Workspace, config: ExtractionConfig) -> list[str]:
    """Kinds whose reading stopped because most reads say the description does not fit."""
    groups = require_groups(workspace)
    index = read_index(workspace, config)
    reads = {design: design_reads(index, members) for design, members in groups["designs"].items()}
    stopped = mismatched_kinds(reads)
    if not stopped:
        return []
    return [
        f"Reading stopped early for {', '.join(sorted(stopped))}: most of their reads say the "
        "description doesn't match the image (see DESCRIPTION below)."
    ]


async def read_all(
    workspace: Workspace, reader: Reader, limits: ReadLimits, designs: list[str] | None = None
) -> str:
    """Reads the designs (only `designs`, when given) and, unless that filter is set, the rules
    regions, in one queue. Ends with the rules report and the check, or, when designs are read
    sideways, with what to turn."""
    config = workspace.load_config()
    targets: list[ReadTarget] = list(design_targets(workspace, config, reader, limits, designs))
    read_rules_too = bool(config.rules_regions) and not designs
    if read_rules_too:
        targets += region_targets(workspace, config, reader, limits)

    lines = [f"reading with {limits.parallel} parallel readers"]
    await run_reads(targets, limits.parallel)
    spent = sum(target.cost_usd for target in targets)  # type: ignore[attr-defined]
    lines.append(f"spent ${spent:.4f} on reads this run")
    lines += _stopped_early(workspace, config)
    if read_rules_too:
        lines.append(rules_report(workspace, config))

    sideways = orientation_report(workspace, build_resolved(workspace, config)[1])
    if sideways:
        return "\n".join([*lines, *sideways, ORIENTATION_NEXT])
    return "\n".join([*lines, run_check(workspace)])
