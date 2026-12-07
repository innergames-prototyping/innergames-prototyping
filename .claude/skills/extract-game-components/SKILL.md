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
  the files name that none of them shows.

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

Your job is the judgment, and it starts with **what the game has**. Before any layout you write the
inventory (`work/inventory.json`) from the documents' words: every type of piece, how many, what its
designs are called and what tells them apart. The script then checks the inventory against the
documents, makes the pieces it fully describes (those no file shows, the copies a count asks for),
and holds the config and the output to it: while they disagree, `assemble` ends with NOT FINISHED
and notes each disagreement in the output as unresolved. After that your judgment is the layout,
the fields, checking the overlays, and resolving what the script flags. **Don't read component values yourself, and don't open item crops in bulk**: each image
you open costs more than dozens of script reads. Open only previews, overlays, contact sheets and
flagged crops. Don't hand work to subagents, except the one handover after Round 3; the script
already parallelises the reading.

**Never delete, move or edit reads** (`work/reads`, `work/rules/reads`) to get a different vote. When
readers disagree, decide from the image and record an override; if the image doesn't settle it,
leave it unresolved.

Run the script as `<this skill's directory>/extract.py <command>` from the working directory. It
starts its own nix-shell, so the first run takes a while. It works in `./work/` and reads `work/inventory.json` and `work/config.json`, which you write (formats
at the end). `extract.py -h` lists the commands.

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

## Round 1: Survey and inventory

Run `extract.py render <pdf> <pdf> ...`. It prints, per document, the path of its words page by page
(`work/doctext/<pdf stem>.txt`: the text layer, or Tesseract's reading of a page that has none, marked
as OCR). Read every one of those files in full, and open every `work/survey/*.png` (each shows up to 12
pages, labelled `p<page>`), all in one turn. Decide what each page is: rulebook, component sheet
(fronts), backs of a sheet, board, or something else. Duplex backs are usually mirrored left to right.
The text layer can hold hidden text and lose letters of ligatures (fi, fl), and OCR misreads letters, so
for anything a reader later transcribes the image decides; for what the game has, the words are enough.

Open a full preview (`work/preview/<pdf stem>_p<page>.png`) only for a page the survey sheet doesn't
settle, or one you need to lay out: a page you cut items from or put rules regions on. Of pages that
look alike (a deck printed one card per page, a run of rules pages in one layout), open one or two;
the overlays of Round 2 show the rest.

**Then write `work/inventory.json`** (format at the end) and run `extract.py inventory`, before any
layout. It is the one place where you decide what the game has. Everything later is held to it, so a
fact you leave out here, or note elsewhere and don't put here, is a fact the output loses. Go through
the documents for each of these, and take every one from the files' own words or pictures:

- **Types.** One entry per sort of piece the files name or show apart (a contents list line, a sheet
  of them, a setup step). `piece_because` says why it is a piece: `shown` (a file prints or pictures
  it), `contents` (a contents list or setup counts it), `handled` (the rules tell players to take,
  place, move or give it, with a number). A thing the files only mention (no count, no contents list,
  no file shows it, or it belongs to another product or edition) is not a piece: list it under
  `not_pieces` with the sentence, so the choice can be seen. So is a thing seen only in a product
  photo or an illustration that no file counts, lists or prints as a sheet: a photo makes pieces only
  of what the files also count or list, or when it is the files' one showing of the game's material.
  Pieces that differ only in a value (a colour, a number) are one type, also when the contents list
  counts them per value: the type's `count` is then the sum of those lines, with the lines as `says`,
  and the per-value counts are `expect` entries (Round 3). Don't infer a piece or a count from
  grammar: a thing named with "the" is not thereby one counted piece.
  Every line of a contents list is a piece, also a line without a number: that is one of it
  (`piece_because: "contents"`, `count: null`, `count_from` saying the list gives no number; when no
  file shows it, the script makes the one piece). What such a piece is made up of, or what is taken
  from it and becomes part of another listed piece when the game is put together (stickers to put on
  the pawns, parts to glue into a figure), is not a type beside it: the list names the pieces.
  The listed thing itself stays a piece: a sticker sheet the list names is one piece of its own,
  although its stickers end up on other pieces.
  The documents themselves are not pieces: a rulebook, a manual, a guide for the game leader, and
  pages that are a cover, an introduction, a legend, instructions or credits, also when the PDF
  prints them at the size of the cards, and also when a sentence or a list of the package's files
  names them. Their text is rules text (Round 2). List them under `not_pieces`. That is for
  whole pages and booklets. An item printed on a sheet among the game's pieces, at their size and cut
  like them, is a piece whatever it prints: a credits card or a summary card on a card sheet is a
  card, and its text is copied like that of the other cards.
  So is a page printed like the deck's cards (the same size, the same frame and colours), also where
  the PDF prints one card a page: unless it is the cover, an introduction, a legend, instructions or
  credits, it is a card. A page that explains a part of the game (a threat type, a faction, a role)
  in the cards' design is such a card, not a legend, and a count in the files that leaves it out
  ("33 threat cards") counts another type: it doesn't make the page a document.
- **Counts.** `count` is the number the files print for the type, `says` the words that print it,
  `source` their page. No printed number: `count: null` and `count_from: "counted on the sheet"`.
  Never a number of your own.
  Where the files count more pieces of a type than the designs they show, and no file says which
  designs come more than once (a list gives a total for a range of values, the sheet prints one of
  each), the extra pieces are still copies of the designs shown, never pieces without a design.
  Spread the total over the designs by the best evidence there is, in this order: what the files
  say; the one spread the numbers allow; how a published game's set is made up, when you know the
  game for certain; else as evenly as the total goes. Write the spread as `copies` (Round 3) and say
  in `extraction_notes` which of these it rests on, so the inference can be seen.
- **Where it is printed.** `printed` lists every file and page that shows the pieces themselves (a
  sheet, a picture in the rules, a photo); empty when no file shows them.
- **What multiplies.** A sentence that makes the game hold more pieces than a file shows (print this
  sheet twice, one set per player, in each of four colours) goes in `multiply` with its factor. The
  type's `count` is then the total: what the sheet shows times the factor.
- **Designs.** Wherever the documents name the different pieces of a type one by one (a list of the
  cards with what each does, a name under each pictured piece, a legend), list each in `designs` with
  its printed name, its `count` when one is printed (per set, before `multiply`), and the words that
  give it. A design no file shows (it is only described in the rules) gets `"printed": "rules"` and,
  as `text`, what the rules print about it: every sentence of its description, copied letter for
  letter from `work/doctext`, sub-points included, without its name and count. The script checks that
  those words stand on that page. A description can run on over a page break (its outcomes or last
  sub-points at the top of the next page): copy all of it, with `source` the page where it starts.
  `inventory` prints a `short:` line for a text that stops where its page stops, with the next page's
  first words; add them when they belong to it. Give a printed design its `text` too where the rules print one:
  the script uses it when the picture of the piece shows no more than its name, and `check` tells you
  when the piece prints other words. Groups counted by a value rather than a name (so many of each colour or number)
  are not designs; they are an `expect` entry in the config (Round 3).
- **Names.** `names` says where a design's name is printed: `"on the piece"`, `"elsewhere"` (in the
  rules, in a caption beside its picture, in a legend: the piece itself shows only a symbol, a number
  or a picture), or `"none"` (the pieces have no names: plain tiles, tokens of one sort). A name the
  files print for a piece belongs in the output whether or not it is printed on the piece. Where all
  pieces of a type share one name that they don't print (the contents list names cards that show only
  a symbol), set `"elsewhere"` without designs: the script titles the items with the type's `name`,
  so write that `name` as the files print it. That is only for a name the files give each single
  piece. Pieces that are known by a value they print (a number, a colour) and that the files name
  only as a group have no name: `"none"`.
- **What tells the designs apart.** `told_apart_by`: each property that differs between the designs
  of the type, with its `sort`: `text`, `number`, `colour`, `picture` (a drawn shape, figure or
  symbol; also the shape of a path or outline) or `mark` (boxes, dots, slots to count). Round 3 gives
  each one a field. Where the files name the values (a legend), list them in `values`.
- **Sides.** For printed pieces, `sides`: `one-sided`, `two-sided` (each piece has its own print on
  both sides) or `shared back`, with the evidence. With `shared back`, `back_prints` says what the
  back prints: `nothing`, `pattern or logo`, `name` or `sentences`. A shared back is described once
  and not read, so a back that prints sentences (an instruction, a way to play) is never a shared
  back: its words must reach the output. Make those backs a type of their own, printed on their page
  and cut and read like any piece. Two pages are the two sides of the same pieces only
  on evidence: the files say so, or the pages pair up piece by piece (the same grid, and each back
  belongs to its front or is the one design a deck shares). A page of pieces with content of their
  own and no such evidence is a type of its own.
- **What a piece carries.** `carries`: names that the documents say are printed on this piece but
  that belong to something else, such as the decks whose spaces a board has. They must come out in
  the piece's text.

`inventory` prints the inventory back short and flags a quote that isn't on its page and counts that
don't add up. Fix each from the page. After this round, change the inventory only when a page you
open shows it is wrong, never to make it agree with a reading; every version is kept.

## Round 2: Layout and regions

Write `work/config.json` with everything except `kinds`: `game`, `sources`, `layouts` (one per page
the inventory's `printed` names) and `rules_regions`. Run `extract.py crop && extract.py group && extract.py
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
  even when it looks like a placeholder (a grey card with one printed word, a blank, a spare): give it a kind and
  record it. Only print that isn't cut out (logos, page furniture) is skipped.
- A component the files show only as a picture in the rules (a box-contents page, cards or tiles
  pictured in an overview), with no component sheet of its own: its picture is the only print of it,
  so cut each pictured piece out of that page with `boxes` as an item, so readers read its printed
  text and values; its number comes from the inventory. A name printed beside the picture (a caption
  under it) is the piece's name: the inventory lists it, and Round 3 puts it on the item with `names`. The picture stays out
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

- Every kind is a type of the inventory: `"type": "<type id>"` (left out when the kind's `id` is the
  type's id). Write kinds only for types a file shows; a type no file shows gets its kind and its
  items from the inventory. A kind's `id` and `name` are the name the files give that sort of piece
  (the rules' contents list or setup, the heading on a sheet): "Harvest Tokens" is `harvest_token`,
  not `picture_token`. Pieces the files name apart are kinds apart, even when they look alike.
- Every property in the type's `told_apart_by` that isn't text gets a field that reads it, marked
  `"property": "<the property, as the inventory words it>"`. `check` flags a property without a
  field, a picture property read as free text, and a field that reads the same on every design.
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
- A field reads what belongs to the piece's design. Marks that someone made by hand on the one copy
  that was photographed or scanned (a tick, a cross in a corner, a number pencilled on), and that the
  files give no meaning, get no field.
- Describe every position (the left edge, a top corner, the strip along the bottom) on the crop as
  readers see it, `work/items/<key>/front.png`, never on the sheet. Positions turn with the item: a
  strip on the left of a sideways card runs along the top of the upright one.
- Name a field after where its value is printed (`corner_number`, `banner_numbers`), not after what
  it means (`points`): readers fill a meaning-named field with whatever printed number seems
  to fit. When the same sort of mark (a number, a colour) appears in more than one place, say which
  place the field reads and which to ignore. For a colour, say which shape carries it (the fill of
  the small card symbol, not its frame or border). A value that isn't printed is null, never 0.
- A component whose content is pictures (symbols on a card, icons on a tile) needs a `list` field
  naming each picture, e.g. "one short name for each separate picture on the card". A count of them
  alone loses what tells the designs apart.
- A field that names a symbol or picture is an `enum` of the names you give the ones the contact
  sheets show (circle, triangle, square), never free text: free names differ from reader to reader and from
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
  a picture included ("9: arrow picture, Shortcut, go to 15", "4: star picture"). Where the spaces are
  numbered, every numbered space goes in that list, whatever its colour or shape: a space that differs
  from the rest (a dark space next to a card deck, a corner) is the one most easily left out. A space
  without words of its own is described by what is printed beside it, such as the name of the card
  deck placed there ("8: card space, Event"), never as "no label". Describe the field so that a
  part's reader lists only spaces whose number is printed whole in that part.

**Meeting the inventory.** The inventory holds the counts and names; the config says how the printed
items meet them. Leave `count_in_rules` null.

1. A type no file shows, and a design printed only in the rules: nothing to write. The script makes
   those items from the inventory (name, text, count).
2. A design the files show fewer times than the inventory counts it: also nothing to write when the
   inventory has the type's `multiply` or the design's `count`; the script copies the printed design
   with its read values. A type of one design that a file shows only in part (a photo with
   some of the tokens the contents list counts) is filled up the same way.
3. A count the files give by a value, not by a name (two of each number, eight of each colour): give
   the printed designs their number with `copies`, `{"kind": "k", "where": {"field": ["v1", "v2"]},
   "each": 2, "says": "<printed words>", "source": {...}}`. Every printed design that fits `where`
   becomes `each` items in all (`each` is the total per design, not a factor). A kind with `copies`
   gets no copies from the inventory, so its `copies` must cover the whole kind. Write the same number
   as an `expect` entry, `{"kind": "k", "where": {"field": "value"}, "count": 19, "says": "<the
   printed words>", "source": {...}}` (`where` can also filter on `title` and take a list of values),
   so `check` compares it with what was read.
4. A design whose name is printed elsewhere than on the piece: `names`, one entry per design,
   `{"kind": "k", "where": {"<field>": "<value>"}, "design": "<name as in the inventory>"}`. The
   script puts the name in the title of every printed item that fits `where`. This needs a field that
   tells the designs apart, so define that field first.
5. `rules_items` is only for what none of the above covers: pieces of a type the files show in part,
   which no file shows and which differ from the printed ones (`{"kind", "count", "source", "title",
   "text", "fields"}`; `title` and `text` verbatim from the rules). Never use it for pieces the files
   print, or for a type or design the inventory already makes.

Then run `extract.py read` with a 10-minute timeout on the call. It reads every design and every
rules region in one queue, many at a time, and prints the component and rules flags. `rules_items` are
not read: they are not in the files.

Each kind is read by Haiku unless you set `"reader": "sonnet"` on it. Do that only for a kind whose
SECOND OPINION lines show Haiku readers sharing a mistake that a clearer description doesn't fix (a
Sonnet read costs about ten times as much).

A reader of one cut-out item doesn't see its neighbours, and takes what lies on a piece or beside it
for part of it. So on a page without a text layer (a photo, a scan), `read` has the strongest model
read every `enum` or `integer` field of a `picture` or `mark` property once more with the whole page
in view, each piece outlined and numbered, and uses that value unless it marks the piece partly
hidden. Nothing to set up: it follows from the field's `property`. For it to work, such a field must be one value per piece (an `enum` of the
shapes, a count), and its description must say what is drawn, in words that also hold when the piece
is seen on the page. `check` prints a PAGE READ line where the value differs from the item readers';
those need no answer unless a crop shows plainly that the value used is wrong.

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
   from pictures); each kind and what its fields read, with the inventory property each field reads; how the config
   meets the inventory (`copies`, `names`, `expect`, `rules_items`, each with the inventory line it
   answers); and anything you expect the flags to raise, with how it should be decided.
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
   still wrong (an AUDIT line not decided, a doubled heading or block, a count line, an INVENTORY line, a
   flag left open), then reply with the Round 5 reply, your fixes added.

Don't start Round 4 yourself before the handover, and don't redo the subagent's decisions: reopen
only what the check shows open or wrong.

## Round 4: Resolve

`check` (also run at the end of `read`) and `rules` print every flag with what to do about it:
component flags (CONFLICT, TEXT UNCERTAIN, SPELLING, DESCRIPTION, ORIENTATION, TEXT LAYER, SECOND
OPINION, PAGE READ, CHECK, INVENTORY) and rules flags (NO MAJORITY, SPELLING, TEXT LAYER, ORDER; region images in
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

**INVENTORY lines** say where the output doesn't have what the inventory says the game has: a count
not met, a design without its name, a rules-only design without its text, a kind the inventory
doesn't cover, a property no field reads, a name a board should carry. Each line says what to do, and
has an id in brackets. Close every one: fix the config where the output is wrong, or correct the
inventory from the page where the inventory is wrong. A line the files themselves leave open is
closed with `"inventory_waive": [{"flag": "<id>", "reason": "<what the files show>"}]`, which goes
into the output's notes. A `quote:` or `file:` line can't be waived: correct the inventory.
`assemble` writes the files but ends with NOT FINISHED while a line is open, and writes each open
line into the output's notes as unresolved: the run is not done until `assemble` ends without it.

Decide every reading flag from the image alone. An override or rules fix records only what the image
shows: never guess, and never set a read value to agree with the rules or a count. If the image
doesn't settle it, leave it and say so in your reply.

## Round 5: Reply

`assemble` writes `work/components.json` and validates it (fix the config until it prints `VALID`),
then writes `results/rules.txt`, `results/components.json` (the same without sources, ids, notes and
confidence, identical items merged with a count, for the steps after extraction) and
`work/review.html` with each rules region beside its text. Reply with:

- the two paths, and the review page for the user to read;
- the validation result and the item count per kind, with how many of each came from `rules_items`;
- the model cost from `extract.py cost`;
- every override, fix and exclusion you made, every inventory line you waived or changed after
  Round 1, and anything left unresolved;
- the three things you are least sure about.

## Config format (`work/config.json`)

```json
{
  "game": {"title": "<as printed>", "credits": ["<as printed>"]},
  "output": "results",
  "sources": [
    {"file": "<file>.pdf", "pages": 2, "content": "component sheet: fronts on page 1, backs on page 2",
     "layout": "3 x 3 cards, backs mirrored left to right"}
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
    {"id": "kind_a", "type": "<inventory type id>", "name": "<name>", "description": "<how to recognise it>",
     "reader": "<only when needed: sonnet>",
     "fields": [{"name": "field_a", "type": "integer", "description": "<where and how to count>"},
                {"name": "field_b", "type": "enum", "enum_values": ["x", "y"], "description": "...",
                 "property": "<the inventory property this field reads>"}],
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
  "names": [{"kind": "kind_a", "where": {"field_b": "x"}, "design": "<design name in the inventory>"}],
  "inventory_waive": [{"flag": "<id of an INVENTORY line>", "reason": "<what the files show>"}],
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
- `rules_items`, `copies`, `names`, `expect`: see Round 3, "Meeting the inventory".
- A key the script doesn't know is refused, so a mistyped key can't be ignored silently.
- Pixel coordinates refer to the page renders in `work/pages/` (300 dpi by default).

## Inventory format (`work/inventory.json`)

```json
{
  "documents": [{"file": "<rules>.pdf", "pages": 6, "what": "rulebook"},
                {"file": "<sheet>.pdf", "pages": 2, "what": "card sheet: fronts p1, backs p2"}],
  "types": [
    {"id": "event_card", "name": "<the files' name for these pieces>",
     "piece_because": "contents",
     "count": 24, "says": "<the printed words that give the count>", "source": {"file": "<rules>.pdf", "page": 2},
     "printed": [{"file": "<sheet>.pdf", "page": 1, "how": "sheet"}],
     "multiply": [{"factor": 2, "says": "<printed words, e.g. a note to print the sheet twice>",
                   "source": {"file": "<rules>.pdf", "page": 4}}],
     "sides": {"decision": "shared back", "back_prints": "pattern or logo", "evidence": "<what the files show or say>"},
     "names": "on the piece", "naming": "<where the name is printed>",
     "told_apart_by": [{"property": "<what differs>", "sort": "picture", "values": ["<name>", "<name>"]}],
     "carries": [],
     "designs": [
       {"name": "<printed name>", "count": 2, "says": "<printed words>", "source": {"file": "<rules>.pdf", "page": 5}},
       {"name": "<printed name>", "count": 3, "printed": "rules", "says": "<printed words>",
        "source": {"file": "<rules>.pdf", "page": 5}, "text": "<the rules' description of it, verbatim>"}],
     "notes": ""},
    {"id": "die", "name": "<as printed>", "piece_because": "contents", "count": 2,
     "says": "<printed words>", "source": {"file": "<rules>.pdf", "page": 2}, "printed": []}
  ],
  "not_pieces": [{"name": "<thing>", "says": "<the sentence>", "source": {"file": "<rules>.pdf", "page": 3},
                  "why": "mentioned in passing: no count, no contents list, no file shows it"}]
}
```

- Required per type: `id`, `name`, `piece_because` (`shown`, `contents`, `handled`), `count` (or null
  with `count_from`: counted on the sheet, or a contents-list line without a number, which is one), `printed` (`how`: `sheet`, `picture`, `photo`; `page`, or `pages` as "3-12").
  The rest where it applies.
- `count` is the total the game has, `multiply` included; a design's `count` is per set, before
  `multiply`. Where every design has a count, they must add up to the type's.
- A design is `"printed": "files"` by default. In a rules-only design, `kind` and `fields` name the
  config kind and declared field values for its items when the type has more than one kind.
- No key `cost_usd` anywhere in this file.
