"""Voting a design's reads into one value per attribute, and the resolved designs."""

import json
import re

from .component_reads import design_reads, read_index
from .models import ExtractionConfig
from .orient import orientation
from .voting import clean, merge_reads, placed_elsewhere, spelling_flags, vote
from .work_files import require_groups
from .work_types import (
    ComponentAnswer,
    ComponentRead,
    Groups,
    Proof,
    ResolvedDesign,
    UnresolvedSpan,
    VotedValues,
    Votes,
)
from .workspace import ExtractionError, Workspace


def _normalised_title(title: str | None) -> str:
    return re.sub(r"\s+", " ", title or "").strip()


def _vote_kind(outs: list[ComponentAnswer]) -> str | None:
    """The kind most reads chose, or None when there is no majority."""
    ok, winner, _ = vote([o["kind"] for o in outs])
    return json.loads(winner) if ok else None


def _vote_text(texts: list[str | None]) -> tuple[str | None, list[UnresolvedSpan]]:
    """The merged text of the reads, and the passages they could not settle."""
    if not any(texts):
        return None, []
    merged, unresolved = merge_reads([t or "" for t in texts])
    return merged.strip() or None, placed_elsewhere(unresolved, merged)


def resolve(
    cfg: ExtractionConfig, reads: list[ComponentRead], kind: str | None = None
) -> tuple[VotedValues, list[str], bool]:
    """Per-attribute majority over a design's reads. Returns (values, unsettled, text_settled).

    `kind` comes from an override; its fields are then voted among the reads that filled them
    in, so fields the override doesn't set still need a majority."""
    outs = [clean(r["output"]) for r in reads]
    if kind is None:
        kind = _vote_kind(outs)
        if kind is None:
            return {"votes": {"kind": [o["kind"] for o in outs]}}, ["kind"], False
    same = [o for o in outs if o["kind"] == kind]
    if len(same) < 2:
        same = outs
    values: VotedValues = {"kind": kind}
    unsettled: list[str] = []
    votes: Votes = {}
    if kind == "other":
        unsettled.append("kind")

    ok, title, _ = vote([o["title"] for o in same], key=_normalised_title)
    values["title"] = json.loads(title) if ok else None
    if not ok:
        unsettled.append("title")
        votes["title"] = [o["title"] for o in same]

    kind_def = next((k for k in cfg.kinds if k.id == kind), None)
    fields: dict[str, object] = {}
    for f in kind_def.fields if kind_def else []:
        got = [
            kind_fields.get(f.name)
            for o in same
            if (kind_fields := o["fields"].get(kind)) is not None
        ]
        ok, value, _ = vote(got)
        fields[f.name] = json.loads(value) if ok else None
        if not ok:
            unsettled.append(f"fields.{f.name}")
            votes[f"fields.{f.name}"] = got
    values["fields"] = fields

    values["text"], unresolved = _vote_text([o["text"] for o in same])
    if unresolved:
        votes["text"] = list(unresolved)
    values["back"], back_unresolved = _vote_text([o["back_text"] for o in same if "back_text" in o])
    if back_unresolved:
        votes["back"] = list(back_unresolved)
    values["votes"] = votes
    return values, unsettled, not unresolved and not back_unresolved


def override_values(cfg: ExtractionConfig, design: str) -> dict[str, object]:
    """The values the agent set for a design or an item key; {} when it set none."""
    override = cfg.overrides.get(design)
    return override.set if override else {}


def override_kind(override: dict[str, object]) -> str | None:
    """The kind an override sets, or None when it sets none.

    Raises `ExtractionError` when the kind it sets is not text."""
    kind = override.get("kind")
    if kind is not None and not isinstance(kind, str):
        raise ExtractionError(f"an override sets kind {kind!r}; a kind is the id of a kind")
    return kind


def apply_override(values: VotedValues, set_values: dict[str, object]) -> None:
    """Put the agent's values over the voted ones (`fields.<name>` sets one field)."""
    for key, value in set_values.items():
        if key.startswith("fields."):
            values.setdefault("fields", {})[key.removeprefix("fields.")] = value
        else:
            values[key] = value  # type: ignore[literal-required]  # `Override` allows only known keys


def _unanimous(reads: list[ComponentRead], unsettled: list[str]) -> bool:
    """All reads gave the same answer, or at least the same kind and fields with all settled."""
    if all(r["output"] == reads[0]["output"] for r in reads):
        return True
    same_fields = len({json.dumps(r["output"]["fields"], sort_keys=True) for r in reads}) == 1
    same_kind = len({r["output"]["kind"] for r in reads}) == 1
    return not unsettled and same_fields and same_kind


def build_resolved(
    ws: Workspace, cfg: ExtractionConfig
) -> tuple[Groups, dict[str, ResolvedDesign]]:
    """The groups, and for each design its voted values with how sure they are.

    Raises `ExtractionError` when there are no designs yet."""
    groups = require_groups(ws)
    index = read_index(ws, cfg)
    designs: dict[str, ResolvedDesign] = {}
    for design, members in groups["designs"].items():
        reads = design_reads(index, members)
        if not reads:
            designs[design] = {"members": members, "reads": 0, "unsettled": ["unread"]}
            continue
        designs[design] = _resolve_design(cfg, design, members, reads)
    return groups, designs


def _resolve_design(
    cfg: ExtractionConfig, design: str, members: list[str], reads: list[ComponentRead]
) -> ResolvedDesign:
    override = override_values(cfg, design)
    voted, unsettled, text_settled = resolve(cfg, reads, override_kind(override))
    unanimous = _unanimous(reads, unsettled)
    ok, majority, _ = vote([r["output"]["kind"] for r in reads])
    values: ResolvedDesign = {
        **voted,
        "members": members,
        "reads": len(reads),
        "unsettled": unsettled,
        "orientation": orientation(reads),
        "read_kind": json.loads(majority) if ok else None,
        "mismatch": [(r["output"]["kind"], r["output"].get("mismatch", "")) for r in reads],
    }
    overridden = design in cfg.overrides
    if overridden:
        apply_override(values, override)
        unsettled = [u for u in unsettled if u not in override]
    proofs: list[Proof] = [
        {"printed": w, "context": ""} for r in reads for w in r["output"].get("misspelled") or []
    ]
    printed = [values.get("title"), values.get("text"), values.get("back")]
    values["spelling"] = spelling_flags("\n".join(part or "" for part in printed), proofs)
    values["unsettled"] = unsettled
    values["text_settled"] = text_settled
    values["unanimous"] = unanimous
    values["overridden"] = overridden
    return values
