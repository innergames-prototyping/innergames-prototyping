"""What the readers of a rules region are asked: the transcription and the proofreading."""

from ..json_types import JsonObject

RULES_PROMPT = """This image is one region of a game's rulebook. Transcribe the rules text in it, exactly as
printed, in reading order: headings, paragraphs, list items, tables and captions printed next to pictures.
- Copy every word exactly as printed, letter by letter, including spelling mistakes, typos and odd grammar.
  A later step looks for these, so a corrected word is an error. Never fix, modernise or translate anything.
- Copy every symbol exactly: + - – — × = % / ( ) and the like. Do not drop or add any.
- Coloured dots or pips set in a line of text, which score or count something, are text: write each
  one where it stands as ● with its colour in brackets, e.g. ●(green) ●(red), one per dot, in printed
  order. Name colours with the closest of: red, orange, yellow, green, blue, purple, pink, brown,
  black, white, grey. List bullets are not such dots: start the list item with '- '.
- Write each picture (pictured cards, tokens, boards, sheets, diagrams, icons, logos, QR codes) as just
  [image], and do not transcribe text printed inside it.
- Leave out page numbers, headers and footers, and empty boxes or lines meant for writing in.
- Plain text only: no bold or italics markup. Start heading lines with '# '. Start list items with their
  number ('1. ') or with '- '. Write table rows with ' | ' between cells.
- Text cut off at the region's edge: transcribe what is visible.
Reply with the transcription only: no introduction, no comments."""  # noqa: E501

PROOF_PROMPT = """Proofread this image of printed text. List every word that is misspelled as printed: spelling
mistakes, typos, wrong letters, missing or doubled letters. Copy each misspelled word exactly as printed,
letter by letter, and give a few words around it as context. Ignore names, abbreviations and symbols.
If there are none, return an empty list."""  # noqa: E501

PROOF_SCHEMA: JsonObject = {
    "type": "object",
    "required": ["misspelled"],
    "properties": {
        "misspelled": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["printed", "context"],
                "properties": {"printed": {"type": "string"}, "context": {"type": "string"}},
            },
        }
    },
}
