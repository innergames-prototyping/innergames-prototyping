# Component File

The extraction writes two files for every run: the rules text and the component file. Of the extraction's files, the analysis reads only these two (as `01_rules.txt` and `01_components.json`), and a person can correct either at checkpoint A. This page describes both. How a run produces them is in [Pipeline Flow](../backend/pipeline-flow.md); how the extraction was tested is in the [Extraction Dev Log](./extraction-dev-log.md).

## Where the files are

| File | What |
|---|---|
| `results/components.json` | The component file. Also served by `GET /api/v1/runs/{id}/components`. |
| `results/rules.md` | The rules text. Plain text, despite the `.md` name: it is the skill's `rules.txt`. |
| `work/skill/work/components.json` | The paper trail: every item on its own, with the file and page it came from. |

The format of the component file is `.claude/skills/extract-game-components/export.schema.json`. The backend's `ComponentsFile` model is generated from it ([ADR 0010](../decisions/0010-one-model-per-data-format.md)), and a test checks that the two agree. The paper trail follows `components.schema.json` in the same folder.

## The component file

Nothing in the format belongs to one game. Each run declares the kinds of component it found and the fields each kind carries, so a card game, a board game and a tile game all fit the same outer structure.

```json
{
  "game": {"title": "Harbour Run", "credits": ["Design: A. Example"]},
  "component_kinds": [
    {
      "id": "cargo_card",
      "name": "Cargo card",
      "fields": [
        {"name": "value", "type": "integer", "description": "the number in the top left corner"},
        {"name": "colour", "type": "enum", "enum_values": ["red", "blue"], "description": "the colour of the card's border"},
        {"name": "ports", "type": "list", "description": "one short name for each port picture along the bottom edge"}
      ],
      "back": "dark blue with a ship"
    },
    {"id": "board", "name": "Board"}
  ],
  "components": [
    {"kind": "cargo_card", "count": 3, "title": "Spices", "fields": {"value": 4, "colour": "red", "ports": ["anchor", "lighthouse"]}, "text": "Sell in any port. / Worth double in Groningen."},
    {"kind": "cargo_card", "count": 1, "title": "Tea", "fields": {"value": null, "colour": "blue", "ports": ["anchor"]}},
    {"kind": "board", "count": 1, "text": "Start / Amsterdam / Groningen"}
  ]
}
```

| Key | What it holds |
|---|---|
| `game.title` | The game's printed title. |
| `game.credits` | Authors, publisher, illustrators and copyright notices, as printed. |
| `component_kinds[]` | One entry per kind of component: a card type, a token type, a board. |
| `component_kinds[].id`, `name` | The name the files give this sort of piece, and an id made from it: lowercase letters, digits, `_`, `.` and `-`, starting with a letter or digit. |
| `component_kinds[].fields[]` | Every field the pieces of this kind carry: a `name`, written like an id, a `type` (`integer`, `string`, `enum` or `list`), the `enum_values` of an enum, and a `description` of where on the piece the value is printed. A kind without fields has no `fields` key, like the board in the example. |
| `component_kinds[].back` | What the back of this kind looks like, when known. |
| `components[]` | Each different piece once. Pieces that are the same in everything recorded here are one entry. |
| `components[].kind` | The id of its kind. |
| `components[].count` | How many of this piece the game has, at least 1. Pieces the rules name but no file shows are counted too. |
| `components[].title` | The printed name. |
| `components[].fields` | A value for each field of its kind; `null` where the value isn't printed or isn't known. A `list` value is an array of short strings or numbers, one per thing printed. Absent when the kind has no fields. |
| `components[].text` | All other printed text, word for word, with lines joined by ` / `. |
| `components[].back` | Only when this piece's back differs from its kind's back. |

Values are recorded as printed, typos included. The extraction never corrects spelling, because a later stage looks for exactly those errors.

The component file has no sources, ids, notes or confidence, and it doesn't list identical pieces one by one: the steps after the extraction don't need those (dev log, step 31). They stay in the paper trail.

## The rules text

The rules text is the rulebook transcribed word for word, in reading order, with its typos kept. It holds headings, paragraphs, lists, tables and the captions next to pictures. A pictured form whose printed instructions are rules, such as a score sheet, is written out as a numbered list.

It leaves out:

- text inside pictures of cards, tokens and boards, which readers write as `[image]`;
- page furniture: page numbers, and headers, footers and credits repeated on pages (credits go in `game.credits`);
- the text on components, which is in the component file. A game whose rules are printed only on cards keeps that text in both files;
- instructions for printing, cutting, folding or assembling the material.
