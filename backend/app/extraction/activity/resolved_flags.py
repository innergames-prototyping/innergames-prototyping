"""How flags were settled: by the second model (`calls/`), by reading a word alone (`spell/`,
`rules_conflicts.json`), or by the session itself (`overrides`, `rules_fixes` and
`inventory_waive` in `config.json`)."""

from pydantic import BaseModel, JsonValue

from .folder import RunFolder
from .open_flags import FlagFactory
from .parts import Skipped
from .piece_models import Flag
from .regions import written_keys

DECIDING_STEPS = {
    "arbiter": "conflicts",
    "opinion": "second_opinion",
    "rules_arbiter": "rules_text",
}
"""The folders in `calls/` with a second model's decisions, and the type of flag each one ends."""
Versions = dict[tuple[str, str], list[JsonValue]]
"""What the readers said, by target and attribute."""


class Dispute(BaseModel):
    attr: str
    versions: list[JsonValue] = []


class Decision(BaseModel):
    value: JsonValue = None
    sure: bool = False
    why: str = ""


class DecisionFile(BaseModel):
    disputes: list[Dispute]
    output: dict[str, Decision | None]


class WordFix(BaseModel):
    was: str
    now: str
    image: str | None = None


class SpellFile(BaseModel):
    title: list[WordFix] = []
    text: list[WordFix] = []
    back: list[WordFix] = []


class RegionFixes(BaseModel):
    region: int
    fixed: list[WordFix] = []


class Override(BaseModel):
    set: dict[str, JsonValue]
    reason: str = ""


class TextFix(BaseModel):
    find: str
    replace: str


class Waiver(BaseModel):
    flag: str
    reason: str = ""


class Decisions(BaseModel):
    """What the session decided, in `config.json`."""

    overrides: dict[str, Override] = {}
    rules_fixes: list[TextFix] = []
    inventory_waive: list[Waiver] = []


def decided(folder: RunFolder, skipped: Skipped) -> list[Flag]:
    """Each value the second model was sure of."""
    found: list[Flag] = []
    regions = {key: f"region {number}" for number, key in written_keys(folder, skipped).items()}
    for step, type_ in DECIDING_STEPS.items():
        files = folder.inside(f"calls/{step}", ".json")
        for file, call in folder.load_each(files, DecisionFile, skipped):
            target = regions.get(file.stem, file.stem) if step == "rules_arbiter" else file.stem
            found += _decisions(FlagFactory(folder, file.at), type_, target, call)
    return found


def _decisions(make: FlagFactory, type_: str, target: str, call: DecisionFile) -> list[Flag]:
    flags = []
    for number, dispute in enumerate(call.disputes, 1):
        decision = call.output.get(f"d{number}")
        if decision is None or not decision.sure:
            continue  # still open: the check lists it
        flags.append(
            make.flag(
                type_,
                f"The second model decided the {dispute.attr.removeprefix('fields.')} "
                "from the picture",
                target,
                attribute=dispute.attr,
                versions=dispute.versions,
                state="resolved",
                resolved_by="second_model",
                resolution=decision.value,
                reason=decision.why,
            )
        )
    return flags


def word_fixes(folder: RunFolder, skipped: Skipped) -> list[Flag]:
    """Words a reader read alone, as printed, in place of what the readers had."""
    found: list[Flag] = []
    for file, fixes in folder.load_each(folder.inside("spell", ".json"), SpellFile, skipped):
        for attribute, words in (
            ("title", fixes.title),
            ("text", fixes.text),
            ("back", fixes.back),
        ):
            make = FlagFactory(folder, file.at)
            found += [_word_flag(make, file.stem, attribute, fix) for fix in words]
    conflicts = folder.work("rules_conflicts.json")
    if conflicts is not None:
        try:
            regions = skipped.entries(
                "rules_conflicts.json", folder.json_of(conflicts), RegionFixes
            )
        except (OSError, ValueError) as error:
            skipped.add("rules_conflicts.json", error)
            regions = []
        for region in regions:
            target = f"region {region.region}"
            make = FlagFactory(folder, conflicts.at)
            found += [_word_flag(make, target, "text", fix) for fix in region.fixed]
    return found


def _word_flag(make: FlagFactory, target: str, attribute: str, fix: WordFix) -> Flag:
    return make.flag(
        "spelling",
        f"Spelling set to {fix.now!r} from a picture of the word alone",
        target,
        attribute=attribute,
        versions=[fix.was, fix.now],
        state="resolved",
        resolved_by="word_image",
        resolution=fix.now,
        image=make.picture(fix.image),
    )


def session_decisions(folder: RunFolder, versions: Versions) -> list[Flag]:
    """What the session set by hand, each with its reason. Raises when `config.json` is missing or
    its decisions are in an unknown shape."""
    file = folder.required("config.json")
    config = Decisions.model_validate(folder.json_of(file))
    make = FlagFactory(folder, file.written)
    return _overrides(make, config, versions) + _rules_and_inventory(make, config)


def _overrides(make: FlagFactory, config: Decisions, versions: Versions) -> list[Flag]:
    return [
        make.flag(
            "override",
            f"The AI set the {attribute.removeprefix('fields.')} itself",
            target,
            attribute=attribute,
            versions=versions.get((target, attribute), []),
            state="resolved",
            resolved_by="ai",
            resolution=value,
            reason=override.reason,
        )
        for target, override in config.overrides.items()
        for attribute, value in override.set.items()
    ]


def _rules_and_inventory(make: FlagFactory, config: Decisions) -> list[Flag]:
    flags = [
        make.flag(
            "rules_text",
            f"The AI changed the rules text: {fix.find!r} to {fix.replace!r}",
            None,
            versions=[fix.find, fix.replace],
            state="resolved",
            resolved_by="ai",
            resolution=fix.replace,
        )
        for fix in config.rules_fixes
    ]
    flags += [
        make.flag(
            "inventory",
            f"The AI left inventory line {waiver.flag} open",
            None,
            state="resolved",
            resolved_by="ai",
            reason=waiver.reason,
        )
        for waiver in config.inventory_waive
    ]
    return flags
