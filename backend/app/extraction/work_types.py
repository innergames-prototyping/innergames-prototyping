"""Types of the reader answers and of the files in `work/` that the steps write and read again.

These are TypedDicts, not Pydantic models: the steps write them with `save_json` exactly as built,
so the files stay byte-identical, and the voting code and its tests work on plain dicts. The
extraction writes and reads these files itself; they are not validated when they are read.
"""

from typing import Required, TypedDict

from pydantic import ConfigDict, with_config

from ..json_types import JsonObject

PixelBox = tuple[int, int, int, int]
"""(x0, y0, x1, y1) in page-render pixels."""

# ---------------------------------------------------------------- reader answers


@with_config(ConfigDict(extra="allow"))
class ComponentAnswer(TypedDict, total=False):
    """What a reader answers about one component (see `component_prompt.reader_schema`).

    `back_text` is there only when the component was read with its own back."""

    observations: str
    text_direction: str
    kind: str
    title: str | None
    fields: dict[str, dict[str, object] | None]
    mismatch: str | None
    text: str | None
    misspelled: list[str]
    unreadable: str
    back_text: str | None


class OrientAnswer(TypedDict):
    """What a reader answers about which way the text of a component runs."""

    text_direction: str


class Proof(TypedDict):
    """A word a proofreader saw misspelled, with a few words around it."""

    printed: str
    context: str


class ProofAnswer(TypedDict):
    misspelled: list[Proof]


# ---------------------------------------------------------------- read files


class ComponentRead(TypedDict, total=False):
    """`work/reads/<design>/<n>.json`: one read of one item of a design.

    Reads made before `image` and `kind_def` were recorded have neither."""

    item: Required[str]
    image: str
    kind_def: str | None
    model: str
    output: Required[ComponentAnswer]
    cost_usd: float


class OrientRead(TypedDict, total=False):
    """`work/orient/<design>/<n>.json`: one read of which way the text of an item runs."""

    item: str
    image: str
    model: str
    output: Required[OrientAnswer]
    cost_usd: float


class RegionRead(TypedDict):
    """`work/rules/reads/<key>.read<n>.json`: one transcription of a rules region."""

    text: str
    cost_usd: float
    model: str


class RegionProof(TypedDict):
    """`work/rules/reads/<key>.proof<half>_<n>.json`: one proofreading of half a region."""

    misspelled: list[Proof]
    cost_usd: float
    model: str


# ---------------------------------------------------------------- items and designs


class ItemEntry(TypedDict, total=False):
    """One entry of `work/items.json`: an item cut out of a page, or taken from an image file.

    An item from a page has `row`, `col` and `box`, and `back_*` when its back was cut out too.
    An item from an image file has `label`, the part of the file name that names it."""

    key: Required[str]
    label: str
    file: str
    page: int
    row: int
    col: int
    rotate: int
    level: float
    box: PixelBox
    back_page: int | None
    back_row: int
    back_col: int


class BackPlace(TypedDict):
    """Where the back of an item was cut out of its back page."""

    back_page: int | None
    back_row: int
    back_col: int


class Groups(TypedDict, total=False):
    """`work/groups.json`: the item keys of each design (`dNNN`) and of each back group (`bNN`)."""

    designs: Required[dict[str, list[str]]]
    backs: dict[str, list[str]]


# ---------------------------------------------------------------- voting


class UnresolvedSpan(TypedDict):
    """A passage the reads could not settle: the kept words and what other reads have there."""

    kept: str
    alternatives: list[str]


class SpellingFlag(TypedDict, total=False):
    """A word a reader saw misspelled that the voted text has in a corrected form."""

    printed: Required[str]
    transcribed: Required[str]
    context: Required[str]
    tesseract_agrees: bool


class RegionConflict(TypedDict):
    """An entry of `work/rules_conflicts.json`: a rules region that needs a look."""

    region: int
    image: str
    reads: int
    unresolved: list[UnresolvedSpan]
    spelling: list[SpellingFlag]


class CostRecord(TypedDict, total=False):
    """The part of a read file or `work/proposal.json` that the cost report reads."""

    cost_usd: float


class AnalysisRequestFile(TypedDict, total=False):
    """`<run>/analysis_request.json`: the designer numbers of a run that has an analysis."""

    timings: JsonObject | None
    focus: JsonObject | None


Votes = dict[str, list[object]]
"""Per attribute without a majority (`kind`, `title`, `fields.<name>`): what each read gave. Under
`text` and `back`: the passages the reads could not settle (`UnresolvedSpan`)."""


class DesignOrientation(TypedDict, total=False):
    """What the orientation report needs of a design."""

    members: Required[list[str]]
    orientation: str | None
    kind: str | None
    votes: Votes


class VotedValues(TypedDict, total=False):
    """The values of a design that its reads voted on, with the votes of what is unsettled."""

    kind: str | None
    title: str | None
    fields: dict[str, object]
    text: str | None
    back: str | None
    votes: Votes


class ResolvedDesign(VotedValues, total=False):
    """A design with its voted values, the agent's overrides on top, and how sure they are.

    A design without reads has only `members`, `reads` and `unsettled`."""

    members: Required[list[str]]
    reads: Required[int]
    unsettled: Required[list[str]]
    orientation: str | None
    read_kind: str | None
    mismatch: list[tuple[str | None, str | None]]
    spelling: list[SpellingFlag]
    text_settled: bool
    unanimous: bool
    overridden: bool
