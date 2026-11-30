"""Voting a design's reads into one value per attribute, and the resolved designs."""

import json
import re

from .component_reads import design_reads, read_index
from .models import ExtractionConfig, KindField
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


def _vote_kind(answers: list[ComponentAnswer]) -> str | None:
    """The kind most reads chose, or None when there is no majority."""
    ok, winner, _ = vote([answer["kind"] for answer in answers])
    return json.loads(winner) if ok else None


def _vote_text(texts: list[str | None]) -> tuple[str | None, list[UnresolvedSpan]]:
    """The merged text of the reads, and the passages they could not settle."""
    if not any(texts):
        return None, []
    merged, unresolved = merge_reads([text or "" for text in texts])
    return merged.strip() or None, placed_elsewhere(unresolved, merged)


def resolve(
    config: ExtractionConfig, reads: list[ComponentRead], kind: str | None = None
) -> tuple[VotedValues, list[str], bool]:
    """Per-attribute majority over a design's reads. Returns (values, unsettled, text_settled).

    `kind` comes from an override; its fields are then voted among the reads that filled them
    in, so fields the override doesn't set still need a majority."""
    answers = [clean(read["output"]) for read in reads]
    if kind is None:
        kind = _vote_kind(answers)
        if kind is None:
            return {"votes": {"kind": [answer["kind"] for answer in answers]}}, ["kind"], False
    same = [answer for answer in answers if answer["kind"] == kind]
    if len(same) < 2:
        same = answers
    values: VotedValues = {"kind": kind}
    unsettled = ["kind"] if kind == "other" else []
    votes: Votes = {}

    ok, title, _ = vote([answer["title"] for answer in same], key=_normalised_title)
    values["title"] = json.loads(title) if ok else None
    if not ok:
        unsettled.append("title")
        votes["title"] = [answer["title"] for answer in same]

    kind_def = next((known for known in config.kinds if known.id == kind), None)
    values["fields"], field_votes = _vote_fields(kind_def.fields if kind_def else [], kind, same)
    unsettled += field_votes
    votes |= field_votes

    values["text"], unresolved = _vote_text([answer["text"] for answer in same])
    if unresolved:
        votes["text"] = list(unresolved)
    back_texts = [answer["back_text"] for answer in same if "back_text" in answer]
    values["back"], back_unresolved = _vote_text(back_texts)
    if back_unresolved:
        votes["back"] = list(back_unresolved)
    values["votes"] = votes
    return values, unsettled, not unresolved and not back_unresolved


def _vote_fields(
    fields: list[KindField], kind: str, answers: list[ComponentAnswer]
) -> tuple[dict[str, object], Votes]:
    """The voted value of each field of `kind`, None without a majority, and the votes of the
    fields without one (`fields.<name>`). Only reads that filled in the kind's fields count."""
    values: dict[str, object] = {}
    votes: Votes = {}
    for field in fields:
        got = [
            kind_fields.get(field.name)
            for answer in answers
            if (kind_fields := answer["fields"].get(kind)) is not None
        ]
        ok, value, _ = vote(got)
        values[field.name] = json.loads(value) if ok else None
        if not ok:
            votes[f"fields.{field.name}"] = got
    return values, votes


def override_values(config: ExtractionConfig, design: str) -> dict[str, object]:
    """The values the agent set for a design or an item key; {} when it set none."""
    override = config.overrides.get(design)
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
    if all(read["output"] == reads[0]["output"] for read in reads):
        return True
    same_fields = len({json.dumps(read["output"]["fields"], sort_keys=True) for read in reads}) == 1
    same_kind = len({read["output"]["kind"] for read in reads}) == 1
    return not unsettled and same_fields and same_kind


def build_resolved(
    workspace: Workspace, config: ExtractionConfig
) -> tuple[Groups, dict[str, ResolvedDesign]]:
    """The groups, and for each design its voted values with how sure they are.

    Raises `ExtractionError` when there are no designs yet."""
    groups = require_groups(workspace)
    index = read_index(workspace, config)
    designs: dict[str, ResolvedDesign] = {}
    for design, members in groups["designs"].items():
        reads = design_reads(index, members)
        if not reads:
            designs[design] = {"members": members, "reads": 0, "unsettled": ["unread"]}
            continue
        designs[design] = _resolve_design(config, design, members, reads)
    return groups, designs


def _resolve_design(
    config: ExtractionConfig, design: str, members: list[str], reads: list[ComponentRead]
) -> ResolvedDesign:
    override = override_values(config, design)
    voted, unsettled, text_settled = resolve(config, reads, override_kind(override))
    unanimous = _unanimous(reads, unsettled)
    ok, majority, _ = vote([read["output"]["kind"] for read in reads])
    values: ResolvedDesign = {
        **voted,
        "members": members,
        "reads": len(reads),
        "unsettled": unsettled,
        "orientation": orientation(reads),
        "read_kind": json.loads(majority) if ok else None,
        "mismatch": [
            (read["output"]["kind"], read["output"].get("mismatch", "")) for read in reads
        ],
    }
    overridden = design in config.overrides
    if overridden:
        apply_override(values, override)
        unsettled = [field for field in unsettled if field not in override]
    proofs: list[Proof] = [
        {"printed": word, "context": ""}
        for read in reads
        for word in read["output"].get("misspelled") or []
    ]
    printed = [values.get("title"), values.get("text"), values.get("back")]
    values["spelling"] = spelling_flags("\n".join(part or "" for part in printed), proofs)
    values["unsettled"] = unsettled
    values["text_settled"] = text_settled
    values["unanimous"] = unanimous
    values["overridden"] = overridden
    return values
