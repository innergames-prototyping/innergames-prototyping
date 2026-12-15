"""Every flag of the extraction, open or resolved, in the order they came up."""

from .folder import RunFolder
from .open_flags import open_flags
from .parts import Parts
from .piece_models import Design, Flag
from .resolved_flags import Versions, decided, session_decisions, word_fixes


def flags(folder: RunFolder, parts: Parts, designs: list[Design]) -> list[Flag]:
    """Each source is a part of its own: the flags of the others still come."""
    versions: Versions = {
        (design.id, vote.attribute): [version.value for version in vote.versions]
        for design in designs
        for vote in design.votes
    }
    found = parts.read("open_flags", lambda skipped: open_flags(folder, skipped)) or []
    found += parts.read("decided_flags", lambda skipped: decided(folder, skipped)) or []
    found += parts.read("word_flags", lambda skipped: word_fixes(folder, skipped)) or []
    found += parts.read("ai_flags", lambda _: session_decisions(folder, versions)) or []
    # A file seen before the moment shown can hold a decision made after it, such as an override
    # added to `config.json` later.
    found = sorted(
        (flag for flag in found if folder.clock.shows(flag.at)), key=lambda flag: flag.at
    )
    seen: dict[str, int] = {}
    for flag in found:
        name = f"{flag.type}:{flag.target or ''}:{flag.attribute or ''}"
        seen[name] = seen.get(name, 0) + 1
        flag.id = f"{name}:{seen[name]}"
    return found


def doubted(flags: list[Flag]) -> set[str]:
    """The designs and regions the check still has no majority for."""
    split = ("conflicts", "text_uncertain", "rules_text")
    return {
        flag.target for flag in flags if flag.state == "open" and flag.type in split and flag.target
    }
