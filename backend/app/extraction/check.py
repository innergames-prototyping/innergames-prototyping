"""The checks after the reads: what is still open before the agent can assemble.

`build_report` finds the problems, `check_text.format_report` turns them into the text the agent
sees, and `run_check` does both and saves `work/check.json`. The report is in `check_report.py`.
"""

from collections import Counter, defaultdict
from dataclasses import asdict

from pydantic import TypeAdapter

from .check_report import Candidate, CheckReport
from .check_text import format_report
from .component_reads import noted
from .component_votes import apply_override, build_resolved
from .components import expand_rules_items
from .models import Expect, ExtractionConfig
from .orient import orientation_report
from .work_files import require_items
from .work_types import ResolvedDesign, UnresolvedSpan
from .workspace import Workspace, save_json

_SPANS = TypeAdapter(list[UnresolvedSpan])


# ---------------------------------------------------------------- building the report


def _design_flags(
    workspace: Workspace, designs: dict[str, ResolvedDesign], report: CheckReport
) -> None:
    """Conflicts, uncertain text and spelling flags, per design."""
    for design, values in designs.items():
        image = str(workspace.rel(workspace.work / "items" / values["members"][0] / "front.png"))
        if values["unsettled"]:
            report.conflicts.append(
                {
                    "design": design,
                    "image": image,
                    "unsettled": values["unsettled"],
                    "votes": values.get("votes", {}),
                    "members": values["members"],
                }
            )
        elif not values.get("text_settled", True) and not values.get("overridden"):
            # `resolve` puts the passages it could not settle under `text` and `back`.
            votes = values["votes"]
            spans = _SPANS.validate_python(votes.get("text", []) + votes.get("back", []))
            report.text_uncertain.append({"design": design, "image": image, "spans": spans})
        for flag in values.get("spelling", []):
            report.spelling.append({"design": design, "image": image, **flag})


def _kind_flags(designs: dict[str, ResolvedDesign], report: CheckReport) -> None:
    """Kinds whose description readers say does not match the image, and kinds set by override
    against what the reads chose."""
    against: dict[str | None, list[str]] = defaultdict(list)
    mismatches: dict[str | None, list[str | None]] = defaultdict(list)
    for design, values in designs.items():
        if values.get("overridden") and values.get("read_kind") not in (None, values.get("kind")):
            against[values.get("kind")].append(design)
        for kind, mismatch in values.get("mismatch", []):
            mismatches[kind].append(mismatch)

    for kind, said in sorted(mismatches.items(), key=lambda entry: str(entry[0])):
        said_wrong = [mismatch for mismatch in said if noted(mismatch)]
        if kind is not None and kind != "other" and len(said_wrong) * 2 > len(said):
            report.description.append(
                {
                    "kind": kind,
                    "reads": len(said),
                    "mismatch": len(said_wrong),
                    "examples": said_wrong[:3],
                }
            )
    for kind, overridden in sorted(against.items(), key=lambda entry: str(entry[0])):
        more = " ..." if len(overridden) > 8 else ""
        report.checks.append(
            f"kind {kind} is set by override on {len(overridden)} designs whose reads mostly "
            f"chose another kind ({' '.join(overridden[:8])}{more}): readers don't recognise it "
            "from its description. Rewrite the description for the crop as readers see it and "
            "call `read` again, rather than overriding"
        )


def _item_values(
    key: str,
    designs: dict[str, ResolvedDesign],
    item_design: dict[str, str],
    config: ExtractionConfig,
) -> ResolvedDesign:
    """The values of one item: its design's, with an override for this item key on top."""
    values = designs[item_design[key]].copy()
    if key in config.overrides:
        values["fields"] = dict(values.get("fields", {}))
        apply_override(values, config.overrides[key].set)
    return values


def _back_checks(
    config: ExtractionConfig,
    item_kinds: dict[str, str | None],
    item_back: dict[str, str],
    report: CheckReport,
) -> None:
    per_back: dict[str, Counter[str | None]] = defaultdict(Counter)
    for key, kind in item_kinds.items():
        if key in item_back:
            per_back[item_back[key]][kind] += 1
    report.back_groups = {back: dict(counter) for back, counter in per_back.items()}
    for back, counter in per_back.items():
        allowed = config.back_kinds.get(back)
        if allowed is not None and set(counter) - set(allowed):
            report.back_checks.append(f"back group {back} allows {allowed} but has {dict(counter)}")
        elif allowed is None and len(counter) > 1:
            report.back_checks.append(
                f"back group {back} (identical backs) holds several kinds: {dict(counter)}"
            )


def _expect_checks(expect: Expect, candidates: list[Candidate], report: CheckReport) -> None:
    def matches(candidate: Candidate) -> bool:
        if candidate["kind"] != expect.kind:
            return False
        for name, wanted in expect.where.items():
            actual = candidate["title"] if name == "title" else candidate["fields"].get(name)
            if actual != wanted:
                return False
        return True

    selected = [candidate for candidate in candidates if matches(candidate)]
    label = f"expect {expect.kind} {expect.where}"
    if expect.count is not None and expect.count != len(selected):
        report.count_checks.append(f"{label}: expected {expect.count} items, found {len(selected)}")
    for name, distribution in expect.distribution.items():
        got = Counter(str(candidate["fields"].get(name)) for candidate in selected)
        want = {str(value): count for value, count in distribution.items()}
        if dict(got) != want:
            report.count_checks.append(f"{label}: {name} expected {want}, found {dict(got)}")


def _count_checks(
    config: ExtractionConfig, candidates: list[Candidate], report: CheckReport
) -> None:
    kind_count = Counter(candidate["kind"] for candidate in candidates)
    for kind in config.kinds:
        if kind.count_in_rules is not None and kind.count_in_rules != kind_count[kind.id]:
            report.count_checks.append(
                f"kind {kind.id}: rules say {kind.count_in_rules}, found {kind_count[kind.id]} "
                "(files plus rules_items)"
            )
    for expect in config.expect:
        _expect_checks(expect, candidates, report)


def build_report(workspace: Workspace, config: ExtractionConfig) -> CheckReport:
    """Everything that is still open. Raises `ExtractionError` before `crop` and `group`."""
    groups, designs = build_resolved(workspace, config)
    item_keys = [item["key"] for item in require_items(workspace)]
    item_design = {key: design for design, keys in groups["designs"].items() for key in keys}
    item_back = {key: back for back, keys in groups["backs"].items() for key in keys}

    report = CheckReport(orientation=orientation_report(workspace, designs))
    report.design_count = len(designs)
    report.settled = sum(1 for values in designs.values() if not values["unsettled"])
    report.unanimous = sum(1 for values in designs.values() if values.get("unanimous"))
    report.overridden = sum(1 for values in designs.values() if values.get("overridden"))

    _design_flags(workspace, designs, report)
    _kind_flags(designs, report)

    item_values = {key: _item_values(key, designs, item_design, config) for key in item_keys}
    item_kinds = {key: values.get("kind") for key, values in item_values.items()}
    _back_checks(config, item_kinds, item_back, report)

    # What the game has by now: the files' items plus the components only the rules name.
    candidates: list[Candidate] = [
        {
            "kind": values.get("kind"),
            "title": values.get("title"),
            "fields": values.get("fields") or {},
        }
        for values in item_values.values()
    ]
    candidates += [
        {"kind": item.kind, "title": item.title, "fields": item.fields}
        for item in expand_rules_items(config)
    ]
    _count_checks(config, candidates, report)
    return report


def run_check(workspace: Workspace) -> str:
    """Builds the report, saves it to `work/check.json` and returns its text."""
    report = build_report(workspace, workspace.load_config())
    saved = asdict(report)
    for summary_key in ("design_count", "settled", "unanimous", "overridden", "back_groups"):
        del saved[summary_key]
    save_json(workspace.work / "check.json", saved)
    return format_report(workspace, report)
