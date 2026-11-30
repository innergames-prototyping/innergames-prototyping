"""What readers are asked about a component: the JSON schema of the answer and the prompt."""

from ..json_types import JsonObject
from .models import ExtractionConfig, Kind, KindField
from .orient import DIRECTIONS


def field_schema(field: KindField) -> JsonObject:
    """The JSON schema of one field's value in a reader's answer; null when it is not printed."""
    match field.type:
        case "integer":
            return {"type": ["integer", "null"]}
        case "enum":
            return {"enum": [*(field.enum_values or []), None]}
        case "list":
            return {"type": ["array", "null"], "items": {"type": ["string", "integer"]}}
        case _:
            return {"type": ["string", "null"]}


def _kind_schema(kind: Kind) -> JsonObject:
    return {
        "type": ["object", "null"],
        "additionalProperties": False,
        "required": [field.name for field in kind.fields],
        "properties": {field.name: field_schema(field) for field in kind.fields},
    }


ANSWER_KEYS = [
    "observations",
    "text_direction",
    "kind",
    "title",
    "fields",
    "mismatch",
    "text",
    "misspelled",
    "unreadable",
]


def reader_schema(config: ExtractionConfig, own_back: bool = False) -> JsonObject:
    """The JSON schema of a reader's answer about one component (`work_types.ComponentAnswer`).

    `own_back` adds `back_text`, the text of a back that belongs to this component alone."""
    kind_ids = [kind.id for kind in config.kinds]
    required = list(ANSWER_KEYS)
    properties: JsonObject = {
        "observations": {"type": "string"},
        "text_direction": {"enum": DIRECTIONS},
        "kind": {"enum": [*kind_ids, "other"]},
        "title": {"type": ["string", "null"]},
        "fields": {
            "type": "object",
            "additionalProperties": False,
            "required": kind_ids,
            "properties": {kind.id: _kind_schema(kind) for kind in config.kinds},
        },
        "text": {"type": ["string", "null"]},
        "misspelled": {"type": "array", "items": {"type": "string"}},
        "mismatch": {"type": "string"},
        "unreadable": {"type": "string"},
    }
    if own_back:
        required.append("back_text")
        properties["back_text"] = {"type": ["string", "null"]}
    return {
        "type": "object",
        "additionalProperties": False,
        "required": required,
        "properties": properties,
    }


def _tiles_line(has_back: bool, rows: int, cols: int) -> str:
    first = 3 if has_back else 2
    last = first + rows * cols - 1
    return (
        f"The front is large, so image 1 is scaled down. Images {first} to {last} are the same "
        f"front cut into {rows} rows of {cols} tiles at higher resolution, row by row from the "
        "top left, overlapping a little at the edges. Read the print from the tiles, and "
        "transcribe each piece of text once even where two tiles show it. On a large component "
        "such as a board, the names and labels printed on it (spaces, areas, slots, tracks, "
        "pictured pieces) are its content, not decoration: transcribe every one, tile by tile in "
        "that order."
    )


ANSWER_INSTRUCTIONS = [
    "Fill in the JSON:",
    "- observations: first, briefly, for the fields of this kind only: where each value is "
    "printed, and for every counted symbol, each one with its position, counted one by one; "
    "tell symbol types apart (filled or hollow, colour, shape). Don't describe pictures or "
    "decoration.",
    "- text_direction: which way the main printed text (title, labels) runs in image 1 as you "
    "see it: 'upright', 'bottom to top' (lines run upwards), 'top to bottom' (lines run "
    "downwards), 'upside down', or 'no text'.",
    "- kind: which kind this is, judged only from what is printed.",
    "- fields: fill only the object for that kind, using your observations; set every other "
    "kind's object to null. Use null for a value that is not printed or cannot be read.",
    "- mismatch: anything in the description of the kind you chose, or of its fields, that "
    "does not match image 1 as you see it, for example a strip described on the left that is "
    "printed along the top, or symbols that are not where a field says they are; empty string "
    "if it all matches.",
    "- title: the printed name on the front (image 1), exactly as printed, letter by letter, "
    "including spelling mistakes and typos (a later step looks for these, so a corrected word "
    "is an error); capitals and punctuation as printed; null if none.",
    "- text: all other printed text on the front, verbatim and letter by letter in the same "
    "way, with dashes (- – —) and quotes (' ’ \" “ ”) as printed, lines joined with ' / '. "
    "Leave out the title, values already recorded in fields, and illegible decorative fine "
    "print. null if none.",
    "- misspelled: every word in the title or text that is printed with a spelling mistake or "
    "typo, copied exactly as printed; [] if none.",
    "- unreadable: anything you could not read, and why; empty string if none.",
]
"""What the reader is asked to fill in, after the list of kinds."""

OWN_BACK_LINE = (
    "This back is printed for this component alone, not shared with other components, "
    "so its text is part of the component."
)
BACK_TEXT_INSTRUCTION = (
    "- back_text: all printed text on the back (image 2), verbatim and letter by letter "
    "in the same way as text, lines joined with ' / ', including a name printed on the "
    "back; null if the back has no text. Words misspelled on the back go in misspelled "
    "too."
)


def _kind_lines(kind: Kind) -> list[str]:
    lines = [f"- kind `{kind.id}` ({kind.name}): {kind.description}"]
    for field in kind.fields:
        enum_values = field.enum_values or []
        allowed = f" Allowed values: {', '.join(enum_values)}." if field.type == "enum" else ""
        lines.append(f"    - field `{field.name}` ({field.type}): {field.description}{allowed}")
    return lines


def reader_prompt(
    config: ExtractionConfig,
    has_back: bool,
    own_back: bool = False,
    grid: tuple[int, int] = (0, 0),
) -> str:
    """`own_back`: the back belongs to this component alone, so its text is read too. `grid` is
    the (rows, cols) of the tiles sent after the front and back of a large component."""
    lines = [
        "Image 1 is the front of ONE physical game component"
        + (", image 2 is its back." if has_back else ".")
    ]
    rows, cols = grid
    if rows:
        lines.append(_tiles_line(has_back, rows, cols))
    if own_back:
        lines.append(OWN_BACK_LINE)
    lines += ["", "Possible kinds of component:"]
    for kind in config.kinds:
        lines += _kind_lines(kind)
    lines += ["- kind `other`: it matches none of the above.", "", *ANSWER_INSTRUCTIONS]
    if own_back:
        lines.append(BACK_TEXT_INSTRUCTION)
    elif has_back:
        lines.append("Image 2 only helps recognise the kind: take no title or text from the back.")
    return "\n".join(lines)
