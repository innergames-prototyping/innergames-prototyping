"""The text of the check report: what the agent sees after `read` and `check`."""

import json

from .check_help import HELP
from .check_report import CheckReport
from .cost import total_cost
from .orient import ORIENTATION_NEXT
from .workspace import Workspace


def format_report(workspace: Workspace, report: CheckReport) -> str:
    """The text the agent sees: a summary, then every open problem with how to solve it."""
    lines = [
        f"designs: {report.design_count}, settled: {report.settled}, "
        f"unanimous: {report.unanimous}, overridden: {report.overridden}"
    ]
    if report.back_groups:
        per_back = "; ".join(
            f"{back}: {kinds}" for back, kinds in sorted(report.back_groups.items())
        )
        lines.append(f"items per back group and kind: {per_back}")
    lines += _with_help(_conflict_lines(report), "conflict")
    lines += _with_help(_text_lines(report), "text")
    lines += _with_help(_spelling_lines(report), "spelling")
    lines += _with_help(_description_lines(report), "description")
    lines += report.orientation
    if report.orientation:
        lines.append(ORIENTATION_NEXT)
    lines += [f"CHECK {check}" for check in report.checks]
    lines += _with_help([f"CHECK {check}" for check in report.back_checks], "back")
    lines += _with_help([f"CHECK {check}" for check in report.count_checks], "count")
    details = workspace.rel(workspace.work / "check.json")
    lines.append(f"total cost so far: ${total_cost(workspace):.4f}; details in {details}")
    return "\n".join(lines)


def _with_help(lines: list[str], topic: str) -> list[str]:
    return [*lines, HELP[topic]] if lines else []


def _conflict_lines(report: CheckReport) -> list[str]:
    lines = []
    for conflict in report.conflicts:
        votes = json.dumps(conflict["votes"], ensure_ascii=False)
        lines.append(
            f"CONFLICT {conflict['design']} {conflict['unsettled']} votes={votes} "
            f"image={conflict['image']}"
        )
    return lines


def _text_lines(report: CheckReport) -> list[str]:
    lines = []
    for uncertain in report.text_uncertain:
        lines.append(f"TEXT UNCERTAIN {uncertain['design']} image={uncertain['image']}")
        for span in uncertain["spans"][:5]:
            lines.append(f"    kept: {span['kept']!r}  alternatives: {span['alternatives']!r}")
    return lines


def _spelling_lines(report: CheckReport) -> list[str]:
    return [
        f"SPELLING {flag['design']}: a reader saw {flag['printed']!r} printed; "
        f"the title/text has {flag['transcribed']!r} image={flag['image']}"
        for flag in report.spelling
    ]


def _description_lines(report: CheckReport) -> list[str]:
    lines = []
    for flag in report.description:
        examples = " | ".join(repr(example) for example in flag["examples"])
        lines.append(
            f"DESCRIPTION kind {flag['kind']}: {flag['mismatch']} of {flag['reads']} reads say "
            f"its description doesn't match the image, e.g. {examples}"
        )
    return lines
