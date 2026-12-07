---
name: extract-game-components
description: Extract a tabletop game's rules text and every physical component (cards, tiles, tokens, boards, sheets) from its PDF files into rules.txt and a game-agnostic components.json. Components the rules name that no file shows are added as entries too. Use when asked to transcribe or extract a game's rulebook and components from PDFs. Extraction only - no analysis.
---

# Extract a game's rules and components from PDFs

Turn the game PDFs the user names into two files:

- `results/rules.txt`: the rules, transcribed verbatim.
- `results/components.json`: every kind of physical component the game uses, and each different
  piece once with how many there are, in the format of `export.schema.json` (next to this file).
  `assemble` derives it from `work/components.json`, which lists every item on its own with where it
  came from, in the format of `components.schema.json`: every item the files show, plus every item
  the rules name that no file shows (see Round 3).

This is **extraction only**: record what is printed, exactly as printed. Don't explain, summarise,
model or critique the game, and don't resolve ambiguities.

**Never fix spelling, typos or grammar.** A later analysis stage looks for exactly these errors, so a
misspelling that you or a reader silently corrects is lost to it. A corrected typo is an extraction
error, just like a misread value.

## How the work is split

`extract.py` (next to this file) does everything mechanical and all the bulk reading. It cuts out
every item, groups pixel-identical copies into designs, reads every design and every rules region
with independent, tool-less model calls (each sees one item or one region), re-reads until every
value and word has a majority, flags what doesn't, runs consistency checks, and assembles and
validates the output. Where a PDF has a text layer, every reader also gets the text layer inside its
item or region as a hint. Where Tesseract confirms that layer is printed and it covers the reading,
the layer decides the words: every reading is made to agree with its letters (printed typos and
words broken at a line end included) before the vote, a rules region whose first read then has
the whole layer is done after that read, and the layer gives the colour of coloured dots set in
the text. The reading still decides layout, order, `[image]` and the words the layer lacks.
`check` and `rules` flag words the text layer has that the reading lacks.

A second, stronger model (Sonnet) checks the readers where more votes can't help: it decides values
the readers still split on after five reads (the **arbiter**), reads once every design whose text
and printed values a trusted text layer doesn't already settle and, where its read differs from the
majority, looks again at the image and decides (**second opinions**), and
goes over every rules page block by block against
`rules.txt` (the **audit**). Every word that Tesseract or a proofreader sees spelled differently from
the transcription is cut out and read on its own, which keeps printed typos that readers of a whole
region correct; where the word alone shows the printed spelling, the script puts it back.

Your job is the judgment: the layout, the fields, checking the overlays, and resolving what the
script flags. **Don't read component values yourself, and don't open item crops in bulk**: each image
you open costs more than dozens of script reads. Open only previews, overlays, contact sheets and
flagged crops. Don't hand work to subagents, except the one handover after Round 3; the script
already parallelises the reading.

**Never delete, move or edit reads** (`work/reads`, `work/rules/reads`) to get a different vote. When
readers disagree, decide from the image and record an override; if the image doesn't settle it,
leave it unresolved.

Run the script as `<this skill's directory>/extract.py <command>` from the working directory. It
starts its own nix-shell, so the first run takes a while. It works in `./work/` and reads
`work/config.json`, which you write (format at the end). `extract.py -h` lists the commands.

## Keep turns few

Every turn re-sends the whole conversation, and everything you add to it (an image, a script's
output, your own reasoning) is paid for once when it is added and again, more cheaply, on every later
turn. So the number of turns and what each adds drive your cost. Work in the five rounds below. Chain script commands with `&&` in one call, open all
the images a round needs in one turn as parallel Read calls, make each config change as one edit,
and don't print files you just wrote or that the script already summarises.

Every image you open stays in the conversation. A full page preview is about 2,000 tokens, so open the
survey sheets first and full previews only where they are needed.

**The run is unattended.** Nobody answers questions: never stop to ask. Where something is unclear,
take the most defensible choice, record it in `extraction_notes`, and finish the run with results.

## Round 1: Survey

Run `extract.py render <pdf> <pdf> ...`, then open every `work/survey/*.png` in one turn: each shows up
to 12 pages, labelled `p<page>`. Decide what each page is: rulebook, component sheet (fronts), backs of a sheet, board, or something else. Duplex
backs are usually mirrored left to right. `work/text/` has the PDF text layer. The script gives each
reader the part of it inside the item or region it reads, so you don't need to read it yourself; it
can hold hidden text and lose letters of ligatures (fi, fl), so the image always decides.

Open a full preview (`work/preview/<pdf stem>_p<page>.png`) only for a page the survey sheet doesn't
settle, or one you need to lay out: a page you cut items from or put rules regions on. Of pages that
look alike (a deck printed one card per page, a run of rules pages in one layout), open one or two;
the overlays of Round 2 show the rest.

## Round 2: Layout and regions

Write `work/config.json` with everything except `kinds` and `rules_items`: `game`, `sources`, `layouts`
(one per component page) and `rules_regions`. Run `extract.py crop && extract.py group && extract.py
orient && extract.py preview` (only `preview` when there are no component pages), then open in one
turn every output listed below. Fix and re-run until all are right. `orient` reads cheaply which way
each design's text runs and prints **ORIENTATION** lines for items to turn; it reads only changed
crops again.

**Items.** The default `segment` method finds every separate object on a page, drops thin lines (cut
lines, crop marks), and cuts each item out with its own shape. `row` follows vertical position
(offset hex rows count as rows), `col` the order within the row. Check:

- `work/preview/items_<page>.png`: exactly one red box per item; no missed items, boxes around two
  items, or items split in two.
- `work/contact/<page>.png`: the cut-out items, labelled `r<row>c<col>` **above** each thumbnail.
  Nothing clipped, and text upright.

Fix problems through the layout:

- Items split in two: raise `merge` (joining distance in pixels, default 4).
- Neighbours merged: lower `merge` or raise `line_width` (default 8). For items printed edge to edge,
  use `"method": "grid"` with cut lines from `extract.py lines <pdf stem>_p<page>` (`xs`/`ys`), or
  `box`, `rows` and `cols`. For irregular layouts, or touching items such as tiles on a photo, use
  `"method": "boxes"` with one page-fraction box per item.
- Junk (logos, page furniture): add its `r<row>c<col>` to `skip`. Every separate printed piece is a
  component, including filler or marker cards. A piece whose text reads like rules, such as a
  reference or summary card, is still a component. A card cut out like its neighbours is a component
  even when it looks like a placeholder (a grey card printed OUT, a blank, a spare): give it a kind and
  record it. Only print that isn't cut out (logos, page furniture) is skipped.
- A component the files show only as a picture in the rules (a box-contents page, cards or tiles
  pictured in an overview), with no component sheet of its own: its picture is the only print of it,
  so cut each pictured piece out of that page with `boxes` as an item, so readers read its printed
  text and values, and give it its number with `copies` from the rules' count. The picture stays out
  of `rules.txt` (Round 2, rules regions), except a pictured form or summary whose printed
  instructions are rules (a score sheet): that one is both an item and a rules region. A piece that a
  component sheet prints is cut from the sheet only, never also from its picture in the rules.
- Sideways items: `rotate` (degrees clockwise) for the page, `rotate_items` per item or row
  (`{"r3c2": 0, "r5": 90}`). Readers all misread sideways symbols the same way (a sideways minus looks
  like a zero), so voting can't catch it. `crop` levels text that runs at any other angle by itself,
  to the nearest of level, sideways or upside down (`level` in `work/items.json`, degrees
  counterclockwise); `rotate` then does the rest.
- Text running in several directions on one item, such as round a ring-shaped board: cut it with
  `boxes` into parts whose text runs one way, each with its labels whole. A part whose text all runs
  one way is levelled; one that mixes directions is left as it is.
- Cards with their own text on both sides (no back shared by the deck): pair them with `back_page`
  like any other back, and take the side with the card's name or number as the front. A back that
  no other design shares is read too, into the item's `back`.
- A component more than about 3,000 px across, such as a board, is also read in tiles at full
  resolution, so its labels are legible.
- A component printed in parts on several pages, such as a board in quarters or A4 tiles: first join
  the pages into one picture with `extract.py stitch <name> <pdf> "<grid>"`, which cuts each page to
  its trim box (without bleed and crop marks) and lays them edge to edge: `"1 2 / 3 4"` puts pages 1
  and 2 side by side and 3 and 4 below them, and `"1 2 / 4:180 3:180"` turns the bottom two pages
  first. Open `work/preview/<name>_p1.png`: every picture and label must run on across the seams
  (a track continues, a split word is whole); if not, try another order or turn. Then lay out the
  joined picture like a page (`"file": "<name>", "page": 1`), so no label is cut at a page edge.
  Where it has to be cut into several parts (text in several directions), list their keys in `join`
  as `{"keys": [...], "title": "<the component's printed name, or null>"}`, so `assemble` makes them
  one component. Cut the parts so each label is whole in exactly one part. Never leave a board unread
  or record it only from the rules.
- A piece assembled from several printed parts (two halves folded and glued into one standing
  figure) is one component: cut it as one item, or `join` the parts.

**Designs.** `group` puts pixel-identical fronts into one design; any small local difference keeps
them apart. Check `work/contact/designs_*.png` and `work/contact/backs.png`. Extra designs are
harmless.

**Rules regions.** What belongs in `rules.txt`:

- All rules text: headings, paragraphs, lists, tables, and captions next to pictures. Anything
  printed on a rules page is rules text unless listed below; when unsure, include it.
- Not text inside pictures (pictured cards, tokens, boards, decoration); readers write `[image]`.
  Exception: a pictured form or summary whose printed instructions are rules, such as a score sheet.
  Give its region a `note`, e.g. "This region is a pictured form whose printed instructions are part
  of the rules. Transcribe its numbered steps as a numbered list, with their instructions and
  formulas. Leave out the boxes to write in, as the instructions say." Readers already write fractions
  on one line and leave out the boxes, what is written in them and the signs between them; don't ask
  for those in the note.
- Not a divider page that only shows the name of the section that follows, when the next page starts
  with that name as a heading: put it in `rules_excluded`, or the heading is in `rules.txt` twice.
- Not page furniture: page numbers, and headers, footers and credit blocks repeated on pages.
  Credits go in `game.credits`, and so do copyright, trademark and customer-support notices. A one-off
  paragraph about the game's design, such as why it was made or what it simplifies, is rules text,
  even when it names the authors or asks for feedback.
- Not text on a component (a card, a reference card, a tile) on a component sheet: that is the
  component's `text`. Text printed on a component sheet outside every component, such as an
  assembly note, is rules text.
- Except in a game with no rulebook or rules page, whose rules are printed only on components:
  instruction cards, or a rules page laid out as cards or panels. Then cover those components with
  `rules_regions` as well, so their text is both the components' text and `rules.txt`. A game's
  rules.txt is never just a score sheet's header. A game with a rulebook keeps the text of its cards
  out of the rules, even cards that tell players what to do (story, event or instruction cards).
- Not instructions for printing, cutting, folding or assembling the material.

Add `rules_regions` in reading order, one box per column or block, as page fractions
`[x0, y0, x1, y1]`, each small enough to stay legible at 1568 px. On a page made of panels (a folded
leaflet, several pages printed on one sheet), finish each panel before the next, in the order the
panels are meant to be read, and keep numbered or counted-down sections in their printed order. Give a
region of sideways or upside-down text `rotate` (degrees clockwise that make it upright): readers,
Tesseract and proofreaders then all see it upright. Don't ask readers to turn it in a `note`; they
read turned text, but silently correct its typos. `preview` draws the regions on
`work/preview/regions_*.png`, flags printed text outside every region as **UNCOVERED**, and says
what to do with it. It also flags a region edge that goes through a line of text as **CUT**, with a
picture of each: every reader sees the same cut words, so no later check can catch them. Put each
edge in the gap beside the text. Where a CUT picture shows no text cut, such as a decorative border,
accept that edge in the region: `"edges_ok": {"L": "<why>"}`. An accepted edge doesn't make the
region be read again; a moved one does.

## Round 3: Kinds and reading

Only once `orient` prints no ORIENTATION lines, write `kinds` from the design contact sheets, and
full-size crops (`work/items/<key>/front.png`) of the two or
three designs that differ most within each kind. One crop per kind misses values that
only some designs print, or print in another place.

- A kind's `id` and `name` are the name the files give that sort of piece (the rules' contents list
  or setup, the heading on a sheet): "Harvest Tokens" is `harvest_token`, not `picture_token`. Pieces
  the files name apart are kinds apart, even when they look alike.
- `fields` are the values printed on the item, especially those encoded as symbols: `integer` for
  counted symbols, `enum` (with `enum_values`) for colours and signs, `string` for printed values
  like "+ 3%", `list` only when nothing else fits. Title and other printed text go in no field;
  readers return `title` and `text` anyway.
- Each reader sees **one item and your text, nothing else**. The kind's `description` says how to
  recognise it; each field's says exactly where the value is printed and how to read it, e.g.
  "number of filled yellow circles in the column along the left edge; do not count hollow circles".
  Describe what is printed, never what it means in the game. When the marks in one place come in
  more than one type (colour, fill, shape), give each type its own field instead of deciding which
  ones matter.
- Describe every position (the left edge, a top corner, the strip along the bottom) on the crop as
  readers see it, `work/items/<key>/front.png`, never on the sheet. Positions turn with the item: a
  strip on the left of a sideways card runs along the top of the upright one.
- Name a field after where its value is printed (`wreath_number`, `token_numbers`), not after what
  it means (`victory_points`): readers fill a meaning-named field with whatever printed number seems
  to fit. When the same sort of mark (a number, a colour) appears in more than one place, say which
  place the field reads and which to ignore. For a colour, say which shape carries it (the fill of
  the small card symbol, not its frame or border). A value that isn't printed is null, never 0.
- A component whose content is pictures (symbols on a card, icons on a tile) needs a `list` field
  naming each picture, e.g. "one short name for each separate picture on the disc". A count of them
  alone loses what tells the designs apart.
- A field that names a symbol or picture is an `enum` of the names you give the ones the contact
  sheets show (leaf, coins, wheel), never free text: free names differ from reader to reader and from
  card to card for the same symbol, and each difference costs a second-opinion decision. Where the
  files print a name for the picture (a legend, a key, a rules sheet that shows the same figure with
  its name), the enum values are those printed names, and the field's description says which
  picture each name goes with.
- Options printed with labels (A and B, yes and no) get a field each, so the label stays with its
  option.
- A value printed only on a back that the deck shares, such as the team or colour of a card, is
  still a field: say in its description that it is printed on the back (image 2).
- Fields come on top of the text, not out of it: readers keep every printed word and number in
  `text` as well, labels included, so a field never takes words out of the transcription.
- A board: give it fields for what play needs from it, not only its labels: how many spaces its
  track has, and a `list` field of the special spaces, each with its number and what is printed in it,
  a picture included ("6: bridge picture, Bridge, go to 12", "5: goose"). Where the spaces are
  numbered, every numbered space goes in that list, whatever its colour or shape: a space that differs
  from the rest (a dark space next to a card deck, a corner) is the one most easily left out. A space
  without words of its own is described by what is printed beside it, such as the name of the card
  deck placed there ("6: card space, Kanskaart"), never as "no label". Describe the field so that a
  part's reader lists only spaces whose number is printed whole in that part.
- `count_in_rules` and `expect` come only from numbers printed in the files: `expect` entries look
  like `{"kind": "k", "where": {"field": "value"}, "count": 20, "distribution": {"gold": {"1": 8, "2": 12}},
  "says": "<the printed words>", "source": {"file": "<pdf>", "page": 2}}` (`where` can also filter on
  `title`, and take a list of values). They count the files' items plus `copies` plus `rules_items`.

**The count ledger.** Every number any file gives for components (a contents list, a setup
section, a note on a sheet such as "print this page twice") is one `expect` entry, with the words
that say it in `says`: the ledger of what the game has. Compare each with the design contact
sheets, and meet it in exactly one of three ways:

1. The files show every piece: nothing to add.
2. The files show the design, but fewer times than the ledger counts it (one of each number card
   where the rules say two of each, a sheet to be printed twice): give those designs their number
   with `copies`, `{"kind": "k", "where": {"field": ["v1", "v2"]}, "each": 2, "says": "<printed
   words>", "source": {...}}`. `assemble` makes every printed design that fits `where` `each` items in
   all, copying its read values.
3. No file shows the piece at all (dice, a pawn, tokens the rules only list): `rules_items`, below.

Never meet a count with `rules_items` for pieces the files print: they would be pieces without the
values their designs carry, and the printed designs would keep too few copies. `check` prints a
CHECK line for a `rules_items` entry that leaves empty a field most printed pieces of its kind fill,
and for each `expect` count the items don't meet.

**Components the rules name that no file shows** still belong in `components.json`. Add them to
`rules_items`, one entry per group:

- `kind`: a kind in `kinds`. A sub-type the rules count separately ("2 red, 4 blue") gets its own
  entry, with the sub-type as a declared field value.
- `count`: how many the files don't show.
- `source`: the rules document and page that print the number.
- `title` and `text`: the printed name and the rules' description, verbatim, when the rules give them.
- `fields`: only values the rules state. Other declared fields come out as null.

`assemble` adds `count` items per entry, marked `"from_rules": true`. Set the kind's `count_in_rules`
to the rules' total, so the count check compares it with the files' items plus `copies` plus
`rules_items`. Don't add a component the rules only mention in passing or as an example, or one that
belongs to another product or edition (a full version, an expansion, an advert for the retail game),
and don't guess a count. This is only about `rules_items` and `copies`: text about another product
printed on a rules page is still rules text.

Then run `extract.py read` with a 10-minute timeout on the call. It reads every design and every
rules region in one queue, many at a time, and prints the component and rules flags. `rules_items` are
not read: they are not in the files.

Each kind is read by Haiku unless you set `"reader": "sonnet"` on it. Do that only for a kind whose
SECOND OPINION lines show Haiku readers sharing a mistake that a clearer description doesn't fix (a
Sonnet read costs about ten times as much).

Each design is read once first. A design still read sideways is read only twice, and a
kind whose reads mostly say its description doesn't match the image isn't read further; `read` says
what to do next.
Every other design is read a second time (another copy where one exists) and gets more reads, up to
5, wherever something has no majority; then `read` runs `check`. Changing a kind's name, description
or fields makes `read` read every design of that kind again from the start (`read` prints
**REREAD** lines saying how many), which costs as much as the first reading. Rewrite a kind only when
its values come out wrong; when readers only word a value differently, decide it with an override.

After the reading, `read` sends what readers still split on to the arbiter, checks spelling word by
word, and gets the second opinions, all before `check`. Every SECOND OPINION and SAME WORDS line that
`check` prints is one the script couldn't settle: answer each one before you finish, by opening its
crop and either overriding the value or deciding the majority is right. A kind whose description most readers say
doesn't match, and designs read sideways, are left out of that until you fix them.

Each rules region is also transcribed by Tesseract (OCR). A region whose first read has exactly
Tesseract's words is done; any other is read until every word has a majority and proofread in
enlarged halves for misspellings. Reads are cached per region definition, so after editing regions,
`extract.py rules` reads only the changed ones, then runs `preview` again.

## Hand over after Round 3

Rounds 4 and 5 are done by a fresh subagent, so that the page images you opened in Rounds 1–3 are
not sent again with every later turn. When `read` has finished and printed its flags:

1. Write `work/notes.md` in one Write call: what each file and page is; every layout and rules
   decision you made and why (what you left out, the order of panels, a board's parts, pieces cut
   from pictures); each kind and what its fields read; the count ledger (each `expect` and how it is
   met); and anything you expect the flags to raise, with how it should be decided.
2. Start one subagent with the Agent tool (`subagent_type` "general-purpose", `model` "sonnet") and
   this task, with the paths filled in: "You finish a game extraction in <working directory>. Read
   <skill directory>/SKILL.md in full, then work/notes.md: Rounds 1–3 are done, their results are
   work/config.json and work/. Do Round 4 and Round 5 as SKILL.md says, running <skill
   directory>/extract.py <command> from the working directory. Don't install or delete anything,
   don't change the files in <skill directory>, and never stop to ask: decide, note it in
   extraction_notes, and finish. End with the Round 5 reply."
3. When it returns, check that `results/rules.txt` and `results/components.json` exist; if not, do
   Rounds 4 and 5 yourself. If they do, make one check of your own, in as few turns as you can: run
   `extract.py check` and `extract.py assemble` again and read what they print, and fix only what is
   still wrong (an AUDIT line not decided, a doubled heading or block, a count line, a flag left
   open), then reply with the Round 5 reply, your fixes added.

Don't start Round 4 yourself before the handover, and don't redo the subagent's decisions: reopen
only what the check shows open or wrong.

## Round 4: Resolve

`check` (also run at the end of `read`) and `rules` print every flag with what to do about it:
component flags (CONFLICT, TEXT UNCERTAIN, SPELLING, DESCRIPTION, ORIENTATION, TEXT LAYER, SECOND
OPINION, CHECK) and rules flags (NO MAJORITY, SPELLING, TEXT LAYER, ORDER; region images in
`work/rules/region_NN.png`). What is left of CONFLICT, TEXT UNCERTAIN and NO MAJORITY is what the
arbiter wasn't sure of. They also list what was settled for you: ARBITER lines (the arbiter's
decisions, used as they are) and SPELLING FIXED lines (a word put back to its printed spelling, with
the picture of the word alone). Look at those that matter for play (values, names) and override any
the image contradicts; don't reopen the rest.

`assemble` ends with the audit: AUDIT MISSING, TWICE and NOT FOUND lines name a block of a rules page
whose status the script confirmed in `rules.txt` by its first words. Open the page and decide each by
the rules of Round 2: add or move a region for rules text that is missing, remove a doubled one, or
keep your choice and say why in your reply. The auditor sees only the page, so it can be wrong about
what belongs in the rules; it is right far more often about what is on the page. A page whose every
region the text layer settled, with no text outside the regions and exclusions, isn't sent to the
auditor: the layer already shows every block is in, once. AUDIT TWICE (text layer) lines name a
passage rules.txt has more often than the PDF prints it in the regions: remove the doubled region or
line.
CHECK and TEXT LAYER lines catch what voting can't, because every reader can make the same mistake. A
TEXT LAYER word missing from most designs of a kind is usually a label or code the kind doesn't ask
for: add a field for it if the game needs it (an identifier, a value), and run `read`. Open every flagged crop and region
image in one turn, record all decisions in one config edit, and run `extract.py check && extract.py
assemble && extract.py cost`. Repeat only if something is left.

Decide every flag from the image alone. An override or rules fix records only what the image shows:
never guess, and never set a value to agree with the rules or a count check. If the image doesn't
settle it, leave it and say so in your reply.

## Round 5: Reply

`assemble` writes `work/components.json` and validates it (fix the config until it prints `VALID`),
then writes `results/rules.txt`, `results/components.json` (the same without sources, ids, notes and
confidence, identical items merged with a count, for the steps after extraction) and
`work/review.html` with each rules region beside its text. Reply with:

- the two paths, and the review page for the user to read;
- the validation result and the item count per kind, with how many of each came from `rules_items`;
- the model cost from `extract.py cost`;
- every override, fix and exclusion you made, and anything left unresolved;
- the three things you are least sure about.

## Config format (`work/config.json`)

```json
{
  "game": {"title": "<as printed>", "credits": ["<as printed>"]},
  "output": "results",
  "sources": [
    {"file": "<file>.pdf", "pages": 2, "content": "component sheet: fronts on page 1, backs on page 2",
     "layout": "10 x 11 cards, backs mirrored left to right"}
  ],
  "layouts": [
    {"file": "<file>.pdf", "page": 1, "back_page": 2, "back_mirror": "horizontal",
     "method": "segment", "merge": 4, "line_width": 8, "min_area": 0.0005,
     "rotate": 0, "rotate_items": {"r3c2": 90}, "skip": []},
    {"file": "<file>.pdf", "page": 1, "method": "grid", "xs": [0, 500, 1000], "ys": [0, 700], "inset": 4},
    {"file": "<file>.pdf", "page": 1, "method": "grid", "box": [0.05, 0.05, 0.95, 0.95], "rows": 3, "cols": 3},
    {"file": "<file>.pdf", "page": 1, "method": "boxes", "boxes": [[0.1, 0.1, 0.4, 0.3]]}
  ],
  "kinds": [
    {"id": "kind_a", "name": "<name>", "description": "<how to recognise it>", "reader": "<only when needed: sonnet>",
     "fields": [{"name": "field_a", "type": "integer", "description": "<where and how to count>"},
                {"name": "field_b", "type": "enum", "enum_values": ["x", "y"], "description": "..."}],
     "count_in_rules": null, "back": "<what the back looks like>", "notes": ""}
  ],
  "rules_items": [
    {"kind": "kind_a", "count": 12, "source": {"file": "<rules>.pdf", "page": 2},
     "title": "<printed name, if the rules give one>", "text": "<rules description, verbatim, optional>",
     "fields": {"field_b": "x"}}
  ],
  "copies": [
    {"kind": "kind_a", "where": {"field_b": ["x", "y"]}, "each": 2, "says": "<printed words>",
     "source": {"file": "<rules>.pdf", "page": 2}}
  ],
  "back_kinds": {},
  "expect": [{"kind": "kind_a", "where": {"field_b": "x"}, "count": 19, "says": "<printed words>",
              "source": {"file": "<rules>.pdf", "page": 2}}],
  "separate": [],
  "join": [{"keys": ["<item key>", "<item key>"], "title": "<printed name, or null>"}],
  "overrides": {},
  "rules_regions": [{"file": "<file>.pdf", "page": 1, "box": [0.03, 0.05, 0.5, 0.5]},
                    {"file": "<file>.pdf", "page": 2, "box": [0.5, 0.6, 0.97, 0.95], "rotate": 180},
                    {"file": "<file>.pdf", "page": 2, "box": [0.03, 0.6, 0.5, 0.95], "note": "<only when needed>"}],
  "rules_fixes": [],
  "rules_excluded": [{"file": "<file>.pdf", "page": 1, "reason": "cover"},
                     {"file": "<file>.pdf", "page": 2, "box": [0.03, 0.02, 0.95, 0.05], "reason": "credits header"}],
  "extraction_notes": []
}
```

- `back_mirror`: `horizontal` (default), `vertical` or `none`. A page of backs belongs to its fronts'
  layout as `back_page`; don't list it as a layout of its own, or every back becomes an item. Leave
  out `back_page` only when a page has no backs.
- `separate`: item keys that must never be grouped with anything (use this if a group looks wrong).
- `join`: item keys (as in `work/items`) of parts printed or cut apart that make one component, with
  its title; `assemble` merges them into the first key's item (text joined, list fields concatenated).
- `rules_items`: one entry per group of components the rules name that the files don't show (see
  Round 3). `assemble` turns each into `count` entries in `items`. A config still using `not_in_files`
  is refused; move those names into `rules_items` with their counts.
- `copies`: printed designs the files show fewer times than a file counts them (see Round 3,
  the count ledger). `assemble` adds copies of each design that fits `where` until it has `each`.
- Pixel coordinates refer to the page renders in `work/pages/` (300 dpi by default).
