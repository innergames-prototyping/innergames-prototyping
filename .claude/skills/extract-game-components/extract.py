#!/usr/bin/env nix-shell
#!nix-shell -i python3 -p "python3.withPackages(p: [p.pillow p.numpy p.scipy p.jsonschema p.pypdfium2 p.claude-agent-sdk])" poppler-utils tesseract
"""Extract a tabletop game's rules text and components from its PDFs.

Layout, cropping, de-duplication, voting and checks are done here in code. Reading is done by
independent `claude -p` calls (Haiku by default) that each see one component or one rules region.

    extract.py render <pdf>...      page renders + small previews + text layer
    extract.py inventory            validate work/inventory.json (what the game has, written from the
                                    documents), check its quotes and sums, print it back short
    extract.py stitch <name> <pdf> <grid>
                                    join pages printed as parts of one component (a board in
                                    tiles), each cut to its trim box, into page 1 of <name>
    extract.py crop                 find every item on the configured pages (any shape), cut it out,
                                    or take items that come as one image file each
    extract.py lines <page>         cut lines and gutters on a page, for a `grid` layout
    extract.py group                group pixel-identical fronts (designs) and near-identical backs
    extract.py orient               read which way each design's text runs, and list what to turn
    extract.py read                 read every design until every value has a majority, and every
                                    rules region as `rules` does, in one queue; designs read sideways
                                    are not read further. Then the second model decides what
                                    readers still split on, each word Tesseract or a proofreader
                                    sees spelled otherwise is read alone, and the second model reads
                                    every design once; where it differs from the majority, the
                                    second model decides from the image as for a split
    extract.py check                vote, apply overrides, run the consistency checks
    extract.py preview              draw the rules regions on their pages and flag text outside them
    extract.py rules                transcribe every rules region until every word has a majority
                                    (or one read matches Tesseract's), and proofread it for
                                    misspellings the transcription corrected
    extract.py assemble             write <work>/components.json (every item and where it came
                                    from), <output>/rules.txt, <output>/components.json and
                                    <work>/review.html (rules regions beside their text)
    extract.py audit                the second model checks every rules page, block by block, against
                                    rules.txt (also run at the end of `assemble`)
    extract.py cost                 total cost of all `claude -p` calls so far
    extract.py export [<in> <out>]  <work>/components.json without its paper trail, identical
                                    items merged: what assemble writes to <output>/components.json

Everything lives in --work (default ./work); the config is <work>/config.json.
"""
import argparse
import asyncio
import base64
import ctypes
import difflib
import hashlib
import html
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
from collections import Counter, defaultdict, deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import aclosing
from dataclasses import replace
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKError, ResultMessage, query
from scipy import ndimage
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import inventory  # noqa: E402  (next to this file)

SKILL_DIR = Path(__file__).resolve().parent
MAX_SIDE = 1568  # the API downsizes larger images anyway
TILE_SIDE = 2000  # a component more than twice MAX_SIDE is also read in tiles of about this size
PREVIEW_SIDE = 1400
CALL_TIMEOUT = 600  # seconds for one reading session
SURVEY_PAGES = 12  # pages per survey sheet: one image instead of twelve previews

OCR_LANGS = "eng+nld"  # in tests as good as each game's own language, so it needn't be set per game
DIRECTIONS = ["upright", "bottom to top", "top to bottom", "upside down", "several directions", "no text"]
TURN = {"bottom to top": 90, "top to bottom": 270, "upside down": 180}  # clockwise turn that makes it upright
ORIENTATION_NEXT = (
    "Designs read sideways were read only twice. Check one crop per ORIENTATION line. If it is really not "
    "upright, fix `rotate` / `rotate_items` and run `crop && group`. Positions turn with the item (a strip "
    "on the left of a sideways card runs along the top of the upright one), so then open one turned crop of "
    "each kind named and rewrite every position in that kind's description and fields for the turned crop. "
    "Then run `read`; reads of unchanged crops are kept. If a crop is upright, or its text runs in several "
    "directions so that no turn makes it upright (a round board), record "
    "`{\"set\": {\"orientation\": \"upright\"}, \"reason\": \"...\"}` for its design in `overrides` and run `read` again.")
ONLY_THE_IMAGE = ("Decide only from the image: never guess, and never set a value to agree with the rules or a count "
                  "check. If the image doesn't settle it, leave it.")
HELP = {
    "conflict": "CONFLICT is a value without a majority. Record what the image shows in `overrides`: "
                "`\"d042\": {\"set\": {\"fields.gold\": 3}, \"reason\": \"counted 3 filled circles at full size\"}`. "
                "Keys are `kind`, `title`, `text`, `fields.<name>`; use an item key (`work/items/<key>`) instead of a "
                "design id when only one copy differs. Override `kind` only for a design or two that readers misjudge, "
                "and then also set its fields that stay in CONFLICT. " + ONLY_THE_IMAGE +
                " `assemble --force` marks what is left `low` confidence.",
    "text": "TEXT UNCERTAIN is text readers disagree on, often illegible decorative print. Set the text from the image "
            "with a `text` override (`back` for text on a component's own back), or drop the illegible part, "
            "with the reason.",
    "spelling": "SPELLING is a misspelled word a reader saw that the voted title or text has corrected. It is usually a "
                "real typo: if the image shows it, override `title` or `text` as printed.",
    "back": "Identical backs usually mean one kind. If the mix is real, record it in `back_kinds` "
            "(`{\"b02\": [\"kind_a\", \"kind_b\"]}`).",
    "count": "On a count mismatch, the total is the files' items plus `rules_items` plus `copies`. Re-check the designs "
             "involved at full size and fix only what the image shows. Where the files print a design fewer times than "
             "the rules count it, give it its number with `copies`, never with rules_items. If the files really differ "
             "from the rules, leave it and say so in `extraction_notes`. A mismatch caused by `rules_items` or `copies` "
             "is fixed there, not by overrides.",
    "no_majority": "NO MAJORITY includes passages only some readers transcribed: readers drop text far more often than "
                   "they invent it, so check the image before accepting the shorter version. Fix rules text with "
                   "`rules_fixes` (`{\"find\": \"...\", \"replace\": \"...\"}`, applied to the assembled text), with "
                   "`find` long enough to match only the intended place.",
    "layer": "TEXT LAYER lists words in the PDF's text layer inside an item's outline that its reading doesn't have: a "
             "dropped line, a misread code or number, a corrected typo. The text layer can also hold text that isn't "
             "visible, or text inside a picture. Open the crops (a contact sheet of several is fine): where the image shows "
             "the words, set them with an override; where it doesn't, leave it. " + ONLY_THE_IMAGE,
    "rules_layer": "TEXT LAYER here lists words that both the PDF's text layer and Tesseract see in a region but the "
                   "transcription lacks. Open the region image; if it shows them, restore them with `rules_fixes`.",
    "order": "ORDER: a region ends mid-sentence but the next starts a new section. Check that the regions are in "
             "reading order (panels of a folded leaflet in the order they are meant to be read) and fix their order.",
    "rules_spelling": "SPELLING here is a misspelled word proofreaders saw that the transcription has corrected: usually "
                      "a real typo, almost always when Tesseract also reads it as printed. Open the region image and "
                      "restore it with `rules_fixes` if the image shows it; never dismiss one without looking.",
}

SYSTEM = (
    "You transcribe printed tabletop-game material exactly as printed. You report only what you "
    "can see in the images. You never use knowledge of the game, never guess, never correct "
    "spelling and never fill in what would make sense."
)


# ---------------------------------------------------------------- helpers

def load_json(path, default=None):
    path = Path(path)
    return json.loads(path.read_text()) if path.exists() else default


def save_json(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, indent=1, ensure_ascii=False))


PDFIUM_LOCK = threading.Lock()


def render_page(pdf, page, dpi, box=None):
    """Page `page` (from 1) of `pdf` at `dpi`, or only the part inside `box` ([x0, y0, x1, y1] as
    fractions of the page, from the top left). pdfium isn't thread-safe, so one call at a time."""
    with PDFIUM_LOCK:
        doc = pdfium.PdfDocument(str(pdf))
        try:
            pg = doc[page - 1]
            w, h = pg.get_size()
            if pg.get_rotation() in (90, 270):
                w, h = h, w
            crop = (0, 0, 0, 0) if box is None else (box[0] * w, (1 - box[3]) * h, (1 - box[2]) * w, box[1] * h)
            return pg.render(scale=dpi / 72, crop=crop).to_pil().convert("RGB")
        finally:
            doc.close()


def layer_letters(pdf, page, size, min_pt=4.5):
    """Boxes (x0, y0, x1, y1, in pixels of the page's render of `size`) of the letters in the PDF's
    text layer on page `page`. Letters under `min_pt` (the font's height, or its width for
    turned text) are left out: print that small next to a card is a printer's mark in the margin."""
    W, H = size
    x, y = ctypes.c_int(), ctypes.c_int()

    def to_px(pg, box):
        corners = []
        for px, py in zip(*[iter(box)] * 2):
            pdfium_c.FPDF_PageToDevice(pg.raw, 0, 0, W, H, 0, px, py, ctypes.byref(x), ctypes.byref(y))
            corners.append((x.value, y.value))
        (x0, y0), (x1, y1) = corners
        return min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)

    with PDFIUM_LOCK:
        doc = pdfium.PdfDocument(str(pdf))
        try:
            pg = doc[page - 1]
            w, h = pg.get_size()
            px_per_pt = W / (h if pg.get_rotation() in (90, 270) else w)
            tp = pg.get_textpage()
            out = []
            for i in range(tp.count_chars()):
                lx0, ly0, lx1, ly1 = to_px(pg, tp.get_charbox(i, loose=True))
                if max(lx1 - lx0, ly1 - ly0) >= min_pt * px_per_pt:
                    out.append(to_px(pg, tp.get_charbox(i)))
        finally:
            doc.close()
    return np.array(out, int).reshape(-1, 4)


def pdf_pages(pdf):
    """Number of pages and the first page's size in points."""
    with PDFIUM_LOCK:
        doc = pdfium.PdfDocument(str(pdf))
        try:
            return len(doc), doc[0].get_size()
        finally:
            doc.close()


def page_path(work, stem, page):
    return work / "pages" / f"{stem}_p{page}.png"


def layer_text(pdf, page, box):
    """The PDF's text layer inside `box` ([x0, y0, x1, y1] as page fractions) on page `page`, in
    pdftotext's reading order, with ligatures as plain letters. Empty if the PDF has none there.
    A coloured symbol glyph (a dot or pip set in the text, Unicode category So) is written with the
    fill colour the PDF gives it, as readers write such dots: ●(green)."""
    with PDFIUM_LOCK:
        doc = pdfium.PdfDocument(str(pdf))
        try:
            w, h = doc[page - 1].get_size()
        finally:
            doc.close()
    x0, y0, x1, y1 = box
    crop = ["-f", str(page), "-l", str(page), "-r", "72", "-x", str(int(x0 * w)), "-y", str(int(y0 * h)),
            "-W", str(math.ceil((x1 - x0) * w)), "-H", str(math.ceil((y1 - y0) * h)), "-nopgbrk"]
    out = subprocess.run(["pdftotext", *crop, str(pdf), "-"], capture_output=True, text=True)
    text = unicodedata.normalize("NFKC", out.stdout).replace("\xad", "").strip()
    # pdftotext joins a word broken at a line end and drops its hyphen, also the hyphen of a compound
    # ("privacy-/by-design" becomes "privacyby-design"); its raw mode keeps the break. Put each break
    # back and let `layer_join` decide which hyphens stay.
    raw = subprocess.run(["pdftotext", "-raw", *crop, str(pdf), "-"], capture_output=True, text=True).stdout
    for a, b in re.findall(r"(\w+)-\n(\w+)", unicodedata.normalize("NFKC", raw).replace("\xad", "")):
        text = re.sub(rf"\b{re.escape(a + b)}(?!\w)", f"{a}-\n{b}", text, count=1)
    text = layer_join(text)
    glyphs = [c for c in text if unicodedata.category(c) == "So"]
    if glyphs:
        found = layer_glyphs(pdf, page, box)
        if [c for c, _ in found] == glyphs:
            colours = iter(c for _, c in found)
            out, line_start = [], True
            for c in text:
                if unicodedata.category(c) == "So":
                    colour = next(colours)
                    # A glyph that starts a line is a list bullet, not a dot that counts something.
                    out.append(c if line_start or colour in ("black", "grey", "white") else f" {c}({colour}) ")
                else:
                    out.append(c)
                line_start = c == "\n" or (line_start and c in " \t")
            text = re.sub(r"[ \t]{2,}", " ", re.sub(r" +\n|\n +", "\n", "".join(out))).strip()
    return text


GLYPH_COLOURS = {"red": (220, 30, 30), "orange": (240, 130, 0), "yellow": (240, 200, 0), "green": (30, 150, 60),
                 "blue": (30, 80, 200), "purple": (130, 40, 150), "pink": (240, 100, 170), "brown": (120, 70, 30),
                 "black": (0, 0, 0), "white": (255, 255, 255), "grey": (128, 128, 128)}


def colour_name(rgb):
    """The closest of the colour names readers are told to use."""
    return min(GLYPH_COLOURS, key=lambda n: sum((a - b) ** 2 for a, b in zip(rgb, GLYPH_COLOURS[n])))


def layer_glyphs(pdf, page, box):
    """(character, colour name) of every symbol glyph (Unicode category So) of the text layer whose
    centre is inside `box` (page fractions), in the text layer's character order."""
    S = 10000
    x, y = ctypes.c_int(), ctypes.c_int()
    rgba = [ctypes.c_uint() for _ in range(4)]
    out = []
    with PDFIUM_LOCK:
        doc = pdfium.PdfDocument(str(pdf))
        try:
            pg = doc[page - 1]
            tp = pg.get_textpage()
            for i in range(tp.count_chars()):
                ch = chr(pdfium_c.FPDFText_GetUnicode(tp.raw, i))
                if unicodedata.category(ch) != "So":
                    continue
                l, b, r, t = tp.get_charbox(i)
                pdfium_c.FPDF_PageToDevice(pg.raw, 0, 0, S, S, 0, (l + r) / 2, (b + t) / 2, ctypes.byref(x), ctypes.byref(y))
                fx, fy = x.value / S, y.value / S
                if not (box[0] <= fx <= box[2] and box[1] <= fy <= box[3]):
                    continue
                pdfium_c.FPDFText_GetFillColor(tp.raw, i, *(ctypes.byref(v) for v in rgba))
                out.append((ch, colour_name([v.value for v in rgba[:3]])))
        finally:
            doc.close()
    return out


GLYPH_TOKEN = re.compile(r"^[^\w\s]\([a-z]+\)[.,;:!?]?$")
CONJUNCTIONS = {"en", "of", "and", "or", "nor", "tot", "to", "noch"}


HYPHENATED = None
PLAIN = None


def hyphenated_words():
    """Words the PDFs print with a hyphen inside a line (`work/text`, written by `render`), case folded:
    a word broken at a line end that is one of these keeps its hyphen."""
    global HYPHENATED
    if HYPHENATED is None:
        HYPHENATED = frozenset(w.casefold() for f in Path("work/text").glob("*.txt")
                               for w in re.findall(r"\w+(?:-\w+)+", f.read_text(errors="ignore")))
    return HYPHENATED


def plain_words():
    """Every word the PDFs print (`work/text`), case folded."""
    global PLAIN
    if PLAIN is None:
        PLAIN = frozenset(w.casefold() for f in Path("work/text").glob("*.txt")
                          for w in re.findall(r"\w+", f.read_text(errors="ignore")))
    return PLAIN


def layer_join(layer):
    """The text layer with words broken at a line end joined: a hyphen at the end of a line before a
    lower-case letter splits a word, unless it is the shortened half of a pair (meso- en macroniveau,
    in- en uitstappen): the next word a conjunction, followed by a word of five letters or more, and the
    halves together no word the files print elsewhere ("buit- en de boot" is "buiten de boot"). The
    hyphen of a compound stays, on one line: one the files print with its hyphen elsewhere
    (proto-languages), or one whose next part is hyphenated itself (privacy-/by-design), unless the
    files print the joined word elsewhere (re-/gio-overleg is "regio-overleg")."""
    def join(m):
        a, b, tail, after = m.group(1), m.group(2), m.group(3) or "", m.group(4) or ""
        if not b[0].islower():
            return m.group(0)
        if (b.casefold() in CONJUNCTIONS and not tail and len(after) >= 5
                and (a + b).casefold() not in plain_words()):
            return m.group(0)
        hyphenated = hyphenated_words()
        if f"{a}-{b}{tail}".casefold() in hyphenated or (tail and f"{a}{b}{tail}".casefold() not in hyphenated):
            return f"{a}-{b}{tail}"
        return a + b + tail
    return re.sub(r"(\w+)-[ \t]*\n[ \t]*(\w+)((?:-\w+)+)?(?=[ \t\n]+(\w+))?", join, layer or "")


def is_word(t):
    return (t not in ("\n", "/") and not re.fullmatch(r"\[[^\]]*\]", t)
            and bool(GLYPH_TOKEN.match(t) or re.search(r"\w", t)))


def word_core(t):
    return t if GLYPH_TOKEN.match(t) else re.sub(r"^\W+|\W+$", "", t)


def ocr_wordset(*texts):
    """The words of Tesseract's readings (or of model reads) as a set, case folded, with words broken
    at a line-end hyphen also joined ("di-\\nmensies", "me- / vrouw")."""
    text = "\n".join(t for t in texts if t)
    return frozenset(re.findall(r"[^\W_]+", (text + "\n" + re.sub(r"(\w)-\s*(?:/\s*)?(?=\w)", r"\1", text)).casefold()))


def seen_word(core, seen):
    parts = re.findall(r"[^\W_]+", core.casefold())
    return bool(parts) and (all(p in seen for p in parts) or "".join(parts) in seen)


def layer_fit(text, layer, seen, exclude=frozenset()):
    """`text` (a transcription) with its words made to agree with the PDF's text layer, where the
    layer is trusted: Tesseract sees at least 75% of its words on the image (so it is printed, not
    hidden) and at least 70% of the transcription's words are in it (so it covers this text). The
    layer holds the exact printed letters, typos and words broken at line ends included, so where a
    transcription differs from it in a few words that Tesseract also sees, the layer's words replace
    them; a short run of layer words a transcription skipped is put back. The transcription keeps
    its layout ([image] markers, headings, line breaks, order) and any words the layer lacks.
    `exclude`: words never inserted (the item's title). Returns (text, trusted)."""
    if not text or not layer:
        return text, False
    toks = tokens(text)
    idx = [i for i, t in enumerate(toks) if is_word(t)]
    A = [word_core(toks[i]) for i in idx]
    L = [t for t in layer_join(layer).split() if is_word(t)]
    B = [word_core(t) for t in L]
    long_l = [b.casefold() for b in B if len(b) >= 3 and not GLYPH_TOKEN.match(b)]
    long_a = [a.casefold() for a in A if len(a) >= 3 and not GLYPH_TOKEN.match(a)]
    if len(long_l) < 3 or not long_a:
        return text, False
    have = set(long_l)
    if (sum(seen_word(w, seen) for w in long_l) < 0.75 * len(long_l)
            or sum(w in have for w in long_a) < 0.7 * len(long_a)):
        return text, False
    fa, fb = [a.casefold() for a in A], [b.casefold() for b in B]
    # A layer that runs in another order than the transcription (labels in columns, a title last)
    # aligns words that are both printed. Only a word the transcription has more often than the
    # layer can be a misreading, and only a word the layer has more often can be missing from it.
    ca, cb = Counter(fa), Counter(fb)
    extra = lambda ws: any(ca[w] > cb[w] for w in ws)
    short = lambda ws: all(cb[w] > ca[w] for w in ws)
    edits = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, fa, fb, autojunk=False).get_opcodes():
        if op in ("equal", "delete"):
            continue
        new = L[j1:j2]
        plain = [word_core(t) for t in new if not GLYPH_TOKEN.match(t)]
        # Words the layer runs together ("fiches.Wanneer") are no better than the transcription's.
        if not all(seen_word(w, seen) for w in plain) or any(re.search(r"\w[.,;:!?]\w", w) for w in plain):
            continue
        if op == "replace":
            old = [toks[idx[k]] for k in range(i1, i2)]
            glyphs = all(GLYPH_TOKEN.match(t) for t in old + new)
            if any(GLYPH_TOKEN.match(t) for t in old + new) and not glyphs:
                continue
            if not glyphs and (max(i2 - i1, j2 - j1) > 6 or difflib.SequenceMatcher(
                    None, " ".join(A[i1:i2]).casefold(), " ".join(B[j1:j2]).casefold()).ratio() < 0.6):
                continue
            if not extra(fa[i1:i2]) or not any(cb[w] > ca[w] for w in fb[j1:j2]):
                continue
            # Only spacing differs: a layer that runs two words together ("aRound") is wrong there,
            # unless the transcription keeps a line-end hyphen in the word ("me- vrouw").
            if (re.sub(r"\W", "", "".join(fa[i1:i2])) == re.sub(r"\W", "", "".join(fb[j1:j2]))
                    and i2 - i1 > j2 - j1 and not any(o.endswith(("-", "‐")) for o in old[:-1])):
                continue
            letters = [o for o in old if re.search(r"[^\W\d_]", o)]
            if letters and all(o.isupper() for o in letters):
                new = [t.upper() for t in new]
            if i2 - i1 == j2 - j1:
                edits += [(idx[i1 + k], idx[i1 + k] + 1, [new[k]]) for k in range(i2 - i1)]
            else:
                edits.append((idx[i1], idx[i2 - 1] + 1, new))
        else:
            if i1 == 0 or i1 == len(A) or not 2 <= j2 - j1 <= 12:
                continue
            between = toks[idx[i1 - 1] + 1:idx[i1]]
            words = [w.casefold() for w in B[j1:j2]]
            k = idx[i1 - 1]
            while k > 0 and toks[k - 1] != "\n":
                k -= 1
            # Only words skipped inside a line of running text: at a line or heading boundary, layer
            # text in another order (a pictured card's name, a column beside) is easily taken for it.
            if ("\n" in between or toks[k].startswith("#") or set(words) <= exclude
                    or any(re.fullmatch(r"\[[^\]]*\]", t) for t in between) or any(GLYPH_TOKEN.match(t) for t in new)):
                continue
            # Text the layer has in another order is already in the transcription: never add it twice.
            if not short(words):
                continue
            edits.append((idx[i1 - 1] + 1, idx[i1 - 1] + 1, new))
    if not edits:
        return text, True
    for s, e, new in sorted(edits, key=lambda x: (-x[0], -x[1])):
        toks[s:e] = new
    return detokenize(toks), True


def design_layer(work, members):
    key = next((k for k in members if (work / "items" / k).exists()), None)
    return load_json(work / "items" / key / "layer.json", {}) if key else {}


def layer_tokens(text):
    """Words to compare with the text layer: case folded, punctuation dropped, and hyphenated words
    joined, since readers and text layers break and join them at line ends differently."""
    text = unicodedata.normalize("NFKC", text or "").replace("\xad", "")
    return re.findall(r"[^\W_]+", re.sub(r"(\w)-\s*(\w)", r"\1\2", text).casefold())


def missing_from(layer, reading):
    """Words of the text layer that the reading lacks. A word counts as there when it is part of a
    read word, so letters the layer splits off a ligature (dol / fi / jn for dolfijn) don't count."""
    have = layer_tokens(reading)
    seen = set(have)
    return list(dict.fromkeys(t for t in layer_tokens(layer)
                              if len(t) > 1 and t not in seen and not any(t in w for w in have)))


LAYER_NOTE = ("It is a hint, not an answer: transcribe only what the image shows. The text layer can hold text that "
              "isn't printed visibly, leave out text printed as a picture, split letters off a word (fi, fl, ff) or run "
              "in another order. Where it agrees with the image, it gives the exact letters, typos included.")


def item_key(stem, page, row, col):
    return f"{stem}_p{page}_r{row:02d}_c{col:02d}"


def tiles(img, overlap=0.08):
    """A large component cut into a grid of tiles of about TILE_SIDE px that overlap, so small print
    survives the API's downsizing. Returns (rows, cols, tiles row by row), or (0, 0, []) when the
    image isn't large enough to need it."""
    w, h = img.size
    if max(w, h) <= 2 * MAX_SIDE:
        return 0, 0, []
    rows, cols = math.ceil(h / TILE_SIDE), math.ceil(w / TILE_SIDE)
    tw, th = w / cols, h / rows
    mx, my = tw * overlap, th * overlap
    out = [img.crop((int(max(0, c * tw - mx)), int(max(0, r * th - my)),
                     int(min(w, (c + 1) * tw + mx)), int(min(h, (r + 1) * th + my))))
           for r in range(rows) for c in range(cols)]
    return rows, cols, out


def png_b64(img):
    if max(img.size) > MAX_SIDE:
        img = img.copy()
        img.thumbnail((MAX_SIDE, MAX_SIDE))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode()


def ask(images, prompt, schema=None, model="haiku", tries=3, cache=True, effort="high"):
    """One independent, tool-less Agent SDK session. Returns (structured output or text, cost, usage).
    cache=False for a call whose images no later call repeats: a cache write is billed above plain input."""
    content = [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": png_b64(im)}}
               for im in images]
    content.append({"type": "text", "text": prompt})
    options = reader_options(schema, model, cache, effort)
    cost, err, failures, pause = 0.0, None, 0, 30
    while failures < tries:
        r, err = asyncio.run(session(content, options))
        if r is None:
            failures += 1
            continue
        cost += r.total_cost_usd or 0
        out = r.structured_output if schema else r.result
        if not r.is_error and out is not None:
            return out, cost, r.usage
        err = r.result or r.subtype
        if r.api_error_status == 429 and pause <= 480:
            # Rate limited even after claude's own retries: wait without using up a try.
            time.sleep(pause)
            pause *= 2
            continue
        failures += 1
    raise RuntimeError(f"claude -p failed: {err}")


def reader_options(schema, model, cache, effort="high"):
    """The options of one reading session: those of the backend's isolated sessions in
    backend/app/claude.py, which load nothing from the user's Claude Code setup."""
    env = {"CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS": "0", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
           "ENABLE_CLAUDEAI_MCP_SERVERS": "false"}
    if not cache:
        env["DISABLE_PROMPT_CACHING"] = "1"
    return ClaudeAgentOptions(
        # High effort, as the tested claude -p calls got it from the user settings of the machine.
        system_prompt=SYSTEM, model=model, effort=effort, setting_sources=[], strict_mcp_config=True, tools=[],
        permission_mode="dontAsk", env=env,
        output_format={"type": "json_schema", "schema": schema} if schema else None,
        max_buffer_size=2**26, extra_args={"safe-mode": None, "no-session-persistence": None},
        # The SDK's bundled claude is a generic Linux binary, which NixOS can't run.
        cli_path=shutil.which("claude"))


async def session(content, options):
    """Runs one session: (its result message or None, why there is none)."""
    async def prompt():
        yield {"type": "user", "message": {"role": "user", "content": content}}

    stderr = []
    result, why = None, "no result"
    try:
        async with asyncio.timeout(CALL_TIMEOUT), \
                aclosing(query(prompt=prompt(), options=replace(options, stderr=stderr.append))) as messages:
            async for message in messages:
                if isinstance(message, ResultMessage):
                    result = message
    except TimeoutError:
        why = "timeout"
    except ClaudeSDKError as e:
        # A ResultError follows the error result, which is kept for its cost.
        why = "\n".join([*stderr, str(e)])[-500:]
    return result, why



def run_queue(start, jobs):
    """Runs reads `jobs` at a time. `start` holds (task, then) pairs: `task` runs in a worker, then
    `then(result)` runs in this thread (result None if the task failed) and returns follow-up pairs.
    Follow-ups run before pairs not yet started, so each design or region finishes as soon as its
    own reads agree, instead of everything waiting for the slowest read of a round."""
    pending, running = deque(start), {}
    with ThreadPoolExecutor(jobs) as ex:
        while pending or running:
            while pending and len(running) < jobs:
                task, then = pending.popleft()
                running[ex.submit(task)] = then
            done, _ = wait(running, return_when=FIRST_COMPLETED)
            for f in done:
                then = running.pop(f)
                try:
                    result = f.result()
                except RuntimeError as e:
                    print(e, file=sys.stderr, flush=True)
                    result = None
                pending.extendleft(reversed(then(result)))


def ink_mask(arr, bg):
    return np.abs(arr.astype(np.int16) - bg).max(-1) > 40


def page_background(arr):
    border = np.concatenate([arr[0], arr[-1], arr[:, 0], arr[:, -1]])
    return np.median(border, axis=0).astype(np.int16)


def trim(img, bg=(255, 255, 255), min_frac=0.01, text=None, allow=None):
    """The box of the connected ink regions that are not small, which drops cut marks, dashes and
    thin lines in the margins. Regions close to each other count together, so the letters of a
    card printed in plain text are kept; long thin or sparse marks (lines, brackets, crop marks)
    don't join a group. A group with letters of the text layer (`text`, a mask over `img`) is kept
    whatever its size, so an identifier or a value set apart from the rest of the card stays, but
    only inside `allow` when that is given. Returns None for an empty cell."""
    ink = ink_mask(np.asarray(img.convert("RGB")), np.array(bg, np.int16))
    if ink.mean() < min_frac:
        return None
    labels, _ = ndimage.label(ink, structure=np.ones((3, 3)))
    sizes = np.bincount(labels.ravel())
    min_size, side = 0.005 * ink.size, min(ink.shape)
    line = np.zeros(len(sizes), bool)
    for n, (ys, xs) in enumerate(ndimage.find_objects(labels), 1):
        h, w = ys.stop - ys.start, xs.stop - xs.start
        line[n] = max(h, w) >= 0.1 * side and (min(h, w) <= 0.01 * side or sizes[n] < 0.25 * h * w)
    near = ink & ~line[labels]
    r = max(1, round(0.015 * side))
    groups, _ = ndimage.label(ndimage.maximum_filter(near, size=2 * r + 1))
    group_sizes = np.bincount(groups[near], minlength=groups.max() + 1)
    kept = (sizes[labels] >= min_size) & ink | near & (group_sizes[groups] >= min_size)
    if text is not None:
        lettered = np.unique(groups[near & text])
        lettered = lettered[lettered > 0]
        if allow is not None:
            objs = ndimage.find_objects(groups)
            lettered = [k for k in lettered if objs[k - 1][1].start >= allow[0] and objs[k - 1][0].start >= allow[1]
                        and objs[k - 1][1].stop <= allow[2] and objs[k - 1][0].stop <= allow[3]]
        kept |= near & np.isin(groups, lettered)
    if not kept.any():
        return None
    ys, xs = np.flatnonzero(kept.any(1)), np.flatnonzero(kept.any(0))
    return xs[0], ys[0], xs[-1] + 1, ys[-1] + 1


def rotate(img, deg):
    return img.rotate(-deg, expand=True) if deg % 360 else img


def line_sharpness(mask, deg):
    m = np.asarray(mask.rotate(deg, expand=True), np.float32)
    return float(sum(np.sum(np.diff(m.sum(axis)) ** 2) for axis in (0, 1)))


def text_tilt(img, side=300):
    """Degrees counterclockwise, within 45 of level, that the image's lines of text run at: the turn
    at which rows or columns of thin strokes (letters, not the edges of coloured areas) are sharpest. 0 when no
    angle stands out, as on a crop with text in several directions."""
    g = img.convert("L")
    g.thumbnail((side, side))
    a = np.asarray(g, np.float32)
    k = max(5, min(a.shape) // 40)
    strokes = np.maximum(ndimage.white_tophat(a, size=k), ndimage.black_tophat(a, size=k)) > 40
    if strokes.mean() < 0.005:
        return 0.0
    mask = Image.fromarray(strokes.astype(np.uint8) * 255)
    coarse = {d: line_sharpness(mask, d) for d in range(-45, 46)}
    best = max(coarse, key=coarse.get)
    fine = {d: line_sharpness(mask, d) for d in np.arange(max(best - 1, -45), min(best + 1, 45) + 0.01, 0.25)}
    best = max(fine, key=fine.get)
    # Tilted labels score at least 1.8 times their score at 0; on upright cards no angle beats 0.
    return -float(best) if abs(best) >= 1 and fine[best] >= 1.5 * coarse[0] else 0.0


def level(img):
    tilt = text_tilt(img)
    if not tilt:
        return img, 0.0
    bg = tuple(int(v) for v in page_background(np.asarray(img.convert("RGB"))))
    return img.convert("RGB").rotate(-tilt, expand=True, resample=Image.BICUBIC, fillcolor=bg), tilt


def contact_sheet(entries, out, width=1600, thumb=150):
    """entries: [(label, image)]. Thumbnails in a grid, each labelled underneath."""
    per_row = max(1, width // (thumb + 10))
    rows = (len(entries) + per_row - 1) // per_row
    sheet = Image.new("RGB", (per_row * (thumb + 10), rows * (thumb + 26)), "white")
    d = ImageDraw.Draw(sheet)
    for i, (label, im) in enumerate(entries):
        t = im.copy()
        t.thumbnail((thumb, thumb))
        x, y = (i % per_row) * (thumb + 10) + 5, (i // per_row) * (thumb + 26) + 3
        d.text((x, y), label, fill="red")
        sheet.paste(t, (x, y + 14))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out




# ---------------------------------------------------------------- render / lines / preview

def cmd_render(a):
    work = Path(a.work)
    for pdf in a.pdfs:
        pdf = Path(pdf)
        pages, (pw, ph) = pdf_pages(pdf)
        size = f"{pw:g} x {ph:g} pts"
        (work / "pages").mkdir(parents=True, exist_ok=True)
        (work / "preview").mkdir(parents=True, exist_ok=True)
        (work / "text").mkdir(parents=True, exist_ok=True)
        for n in range(1, pages + 1):
            out = page_path(work, pdf.stem, n)
            im = render_page(pdf, n, a.dpi)
            im.save(out)
            small = im.copy()
            small.thumbnail((PREVIEW_SIDE, PREVIEW_SIDE))
            small.save(work / "preview" / out.name)
            print(f"{pdf.name} page {n}: {im.size[0]}x{im.size[1]} px at {a.dpi} dpi ({size}) -> {out}")
        subprocess.run(["pdftotext", "-layout", str(pdf), str(work / "text" / f"{pdf.stem}.txt")])
        print(document_text(work, pdf, pages))
        for i in range(0, pages, SURVEY_PAGES):
            entries = [(f"p{n}", Image.open(work / "preview" / page_path(work, pdf.stem, n).name))
                       for n in range(i + 1, min(pages, i + SURVEY_PAGES) + 1)]
            print("survey sheet:", contact_sheet(entries, work / "survey" / f"{pdf.stem}_{i // SURVEY_PAGES + 1}.png",
                                                 width=1600, thumb=390))
    print(f"Previews (max {PREVIEW_SIDE} px) in {work / 'preview'}; survey sheets of {SURVEY_PAGES} pages each in "
          f"{work / 'survey'}; each document's words page by page in {work / 'doctext'}/<pdf stem>.txt.")


def layer_garbled(text):
    """A text layer that isn't the page's words (a broken font map): few of its tokens look like words."""
    toks = text.split()
    good = sum(bool(re.fullmatch(r"[^\W\d_]{2,}[.,;:!?)]*|\(?\d+[.,:%)]*|[^\W\d_]", t)) for t in toks)
    return len(toks) >= 20 and good / len(toks) < 0.7


def document_text(work, pdf, pages):
    """The document's words page by page, for reading before any layout: the text layer in reading
    order, or Tesseract's words for a page without a usable layer (a scan, a photo, a broken font map).
    `work/doctext/<stem>.txt` is for reading; `<stem>.json` is what the inventory's quotes are checked
    against. Kept apart from `work/text`, whose words decide line-end hyphens."""
    out = work / "doctext"
    out.mkdir(parents=True, exist_ok=True)

    def one(n):
        page = ["-f", str(n), "-l", str(n), "-nopgbrk"]
        layer = subprocess.run(["pdftotext", *page, str(pdf), "-"], capture_output=True, text=True).stdout
        layout = subprocess.run(["pdftotext", "-layout", *page, str(pdf), "-"], capture_output=True, text=True).stdout
        layer = unicodedata.normalize("NFKC", layer).replace("\xad", "")
        ocr = None
        if len(re.findall(r"\w+", layer)) < 15 or layer_garbled(layer):
            ocr = tesseract(Image.open(page_path(work, pdf.stem, n)).convert("RGB"), 3)
        return {"page": n, "layer": "" if ocr is not None and layer_garbled(layer) else layer.strip(),
                "layout": "" if ocr is not None and layer_garbled(layer) else layout, "ocr": ocr}

    with ThreadPoolExecutor(os.cpu_count()) as ex:
        found = list(ex.map(one, range(1, pages + 1)))
    save_json(out / f"{pdf.stem}.json", {"file": pdf.name, "pages": found})
    parts = []
    for p in found:
        how = "text layer" if p["ocr"] is None else "OCR of the page image: letters can be wrong, so check what matters on the page"
        if p["ocr"] is not None and p["layer"]:
            how += "; the few words of the text layer come first"
        body = "\n".join(x for x in (p["layer"], (p["ocr"] or "").strip()) if x)
        parts.append(f"=== {pdf.name} page {p['page']} ({how}) ===\n{body or '(no words found)'}\n")
    (out / f"{pdf.stem}.txt").write_text("\n".join(parts))
    ocr_pages = [p["page"] for p in found if p["ocr"] is not None]
    words = sum(len((p["layer"] + " " + (p["ocr"] or "")).split()) for p in found)
    return (f"{pdf.name}: {words} words in {out / (pdf.stem + '.txt')}"
            + (f"; no usable text layer on page{'s' if len(ocr_pages) > 1 else ''} "
               f"{', '.join(map(str, ocr_pages[:12]))}{' ...' if len(ocr_pages) > 12 else ''} (OCR)" if ocr_pages else ""))


def trim_fractions(pdf, page):
    """The page's trim box (where it is cut, without bleed or crop marks) as page fractions."""
    with PDFIUM_LOCK:
        doc = pdfium.PdfDocument(str(pdf))
        try:
            pg = doc[page - 1]
            w, h = pg.get_size()
            cl, cb, _, ct = pg.get_cropbox()
            l, b, r, t = pg.get_trimbox()
        finally:
            doc.close()
    return [max(0, (l - cl) / w), max(0, (ct - t) / h), min(1, (r - cl) / w), min(1, (ct - b) / h)]


def cmd_stitch(a):
    """Pages that are parts of one component, each cut to its trim box and laid edge to edge in the
    order of `grid` ("1 2 / 4:180 3:180": pages 1 and 2 side by side, 4 and 3 below them, each turned
    180 degrees clockwise), saved as page 1 of `name`."""
    work = Path(a.work)
    rows = [[tuple(map(int, (p + ":0").split(":")[:2])) for p in row.split()] for row in a.grid.split("/")]
    imgs = [[rotate(render_page(a.pdf, p, a.dpi, trim_fractions(a.pdf, p)), deg) for p, deg in row] for row in rows]
    W = max(sum(im.width for im in row) for row in imgs)
    H = sum(max(im.height for im in row) for row in imgs)
    out, y = Image.new("RGB", (W, H), "white"), 0
    for row in imgs:
        x = 0
        for im in row:
            out.paste(im, (x, y))
            x += im.width
        y += max(im.height for im in row)
    path = page_path(work, a.name, 1)
    out.save(path)
    small = out.copy()
    small.thumbnail((PREVIEW_SIDE, PREVIEW_SIDE))
    small.save(work / "preview" / path.name)
    print(f"{a.name}: pages {a.grid} of {a.pdf}, cut to their trim boxes, {W}x{H} px -> {path}\n"
          f"    preview: {work / 'preview' / path.name}. In a layout, use \"file\": \"{a.name}\", \"page\": 1.")


def longest_runs(cont):
    """Longest run of True down each column of a 2-D boolean array."""
    run = np.zeros(cont.shape[1], np.int32)
    best = np.zeros(cont.shape[1], np.int32)
    for row in cont:
        run = (run + 1) * row
        np.maximum(best, run, out=best)
    return best


def clusters(mask):
    out, start = [], None
    for i, m in enumerate(list(mask) + [False]):
        if m and start is None:
            start = i
        elif not m and start is not None:
            out.append(((start + i - 1) / 2, i - start))
            start = None
    return out


def cmd_lines(a):
    work = Path(a.work)
    path = Path(a.page) if Path(a.page).exists() else work / "pages" / f"{a.page}.png"
    arr = np.asarray(Image.open(path).convert("RGB"))
    result = {"page": str(path), "width": arr.shape[1], "height": arr.shape[0]}
    for name, a2 in (("x", arr), ("y", arr.transpose(1, 0, 2))):
        # Full resolution, in blocks: cut lines are often 1 px wide and vanish when downscaled.
        frac, ink = [], []
        for i in range(0, a2.shape[1], 512):
            b = a2[:, i:i + 512].astype(np.int16)
            nw = b.min(-1) < 200
            cont = nw[1:] & nw[:-1] & (np.abs(b[1:] - b[:-1]).sum(-1) < 40)
            frac.append(longest_runs(cont) / cont.shape[0])
            ink.append(nw.mean(0))
        frac, ink = np.concatenate(frac), np.concatenate(ink)
        lines = [(round(p), w) for p, w in clusters(frac >= a.min_frac)]
        gaps = [(round(p), w) for p, w in clusters(ink < 0.003) if w >= 8]
        result[f"{name}_lines"] = [{"pos": p, "width": w} for p, w in lines]
        result[f"{name}_gaps"] = [{"pos": p, "width": w} for p, w in gaps]
    print(json.dumps(result, indent=1))
    print("x_lines/y_lines: straight lines spanning at least "
          f"{a.min_frac:.0%} of the page (cut lines); *_gaps: blank gutters. Positions in page-render pixels.",
          file=sys.stderr)


def region_box(box, size):
    """[x0, y0, x1, y1] in page-render pixels, or as fractions of the page if all values are <= 1."""
    x0, y0, x1, y1 = box
    if max(box) <= 1:
        x0, x1, y0, y1 = x0 * size[0], x1 * size[0], y0 * size[1], y1 * size[1]
    return tuple(int(round(v)) for v in (x0, y0, x1, y1))


CONFIG_KEYS = {
    "config": {"game", "output", "sources", "layouts", "kinds", "rules_items", "copies", "names", "back_kinds", "expect",
               "separate", "join", "overrides", "rules_regions", "rules_fixes", "rules_excluded", "extraction_notes",
               "inventory_waive"},
    "kinds": {"id", "name", "type", "description", "reader", "fields", "count_in_rules", "back", "notes"},
    "fields": {"name", "type", "enum_values", "description", "property"},
    "rules_items": {"kind", "count", "source", "title", "text", "fields"},
    "copies": {"kind", "where", "each", "says", "source"},
    "names": {"kind", "where", "design"},
    "expect": {"kind", "where", "count", "distribution", "says", "source"},
    "inventory_waive": {"flag", "reason"},
}


def load_config(a):
    """The config, refused when it has a key the script doesn't know: a mistyped key was ignored
    silently, and with it the decision it stood for. Types no file shows get their kind from the
    inventory, and kinds told apart by pictures or marks their stronger reader."""
    cfg = load_json(Path(a.work) / "config.json")
    if cfg is None:
        sys.exit(f"missing {Path(a.work) / 'config.json'}")
    bad = [f"`{k}`" for k in sorted(set(cfg) - CONFIG_KEYS["config"])]
    for name in ("kinds", "rules_items", "copies", "names", "expect", "inventory_waive"):
        for i, e in enumerate(cfg.get(name, [])):
            bad += [f"`{k}` in {name}[{i}]" for k in sorted(set(e) - CONFIG_KEYS[name])]
    for k in cfg.get("kinds", []):
        for f in k.get("fields", []):
            bad += [f"`{x}` in field {f.get('name')} of kind {k.get('id')}" for x in sorted(set(f) - CONFIG_KEYS["fields"])]
    if bad:
        sys.exit("work/config.json has keys the script doesn't know: " + ", ".join(bad) + ". The format is at the end "
                 "of the instructions.")
    inventory.inject_kinds(cfg, inventory.load(a.work))
    return cfg


def printed_kinds(cfg):
    """The kinds readers can meet: not those of pieces no file shows."""
    return [k for k in cfg["kinds"] if not k.get("unprinted")]


def detect_segment(page, L):
    """Every separate object on the page, whatever its shape. Works on a reduced copy. Thin lines
    (cut lines, crop marks, dashes) are dropped: an opening finds the solid cores, and only ink close
    to a core is kept, so an object keeps its own thin outlines. Nearby parts of
    one object are joined by a closing and holes are filled. Returns [(bbox, mask)] at full resolution."""
    f = L.get("scale", 4)
    small = np.asarray(page.reduce(f))
    ink = ink_mask(small, page_background(small))
    k = max(1, round(L.get("line_width", 8) / f))
    cores = ndimage.binary_opening(ink, structure=np.ones((k + 1, k + 1)))
    ink &= ndimage.binary_dilation(cores, iterations=k + 1)
    m = max(1, round(L.get("merge", 4) / f))
    ink = ndimage.binary_closing(ink, structure=np.ones((m, m)), iterations=1)
    ink = ndimage.binary_fill_holes(ink)
    labels, _ = ndimage.label(ink)
    sizes = np.bincount(labels.ravel())
    out = []
    pad = k + 2
    for n, (ys, xs) in enumerate(ndimage.find_objects(labels), 1):
        if sizes[n] < L.get("min_area", 0.0005) * ink.size:
            continue
        y0, x0 = max(0, ys.start - pad), max(0, xs.start - pad)
        y1, x1 = min(ink.shape[0], ys.stop + pad), min(ink.shape[1], xs.stop + pad)
        # Grown by more than the opening removed, so thin outer outlines are not clipped.
        mask = ndimage.binary_dilation(labels[y0:y1, x0:x1] == n, iterations=pad)
        mask = np.kron(mask, np.ones((f, f), bool))
        out.append(((x0 * f, y0 * f, x1 * f, y1 * f), mask))
    return out


def detect_grid(page, L):
    if "xs" in L:
        xs, ys = L["xs"], L["ys"]
    else:
        x0, y0, x1, y1 = region_box(L["box"], page.size)
        xs = [x0 + (x1 - x0) * c / L["cols"] for c in range(L["cols"] + 1)]
        ys = [y0 + (y1 - y0) * r / L["rows"] for r in range(L["rows"] + 1)]
    i = L.get("inset", 4)
    return [((round(xs[c]) + i, round(ys[r]) + i, round(xs[c + 1]) - i, round(ys[r + 1]) - i), None, r, c)
            for r in range(len(ys) - 1) for c in range(len(xs) - 1)]


def assign_rows(found):
    """Row = band of similar centre height (offset hex rows included), col = order within the row."""
    found = sorted(found, key=lambda t: (t[0][1] + t[0][3]) / 2)
    if not found:
        return []
    height = np.median([b[3] - b[1] for b, _ in found])
    rows, cur = [], [found[0]]
    for t in found[1:]:
        if (t[0][1] + t[0][3]) / 2 - np.mean([(b[1] + b[3]) / 2 for b, _ in cur]) > height / 2:
            rows.append(cur)
            cur = []
        cur.append(t)
    rows.append(cur)
    return [(b, m, r, c) for r, row in enumerate(rows) for c, (b, m) in enumerate(sorted(row, key=lambda t: t[0][0]))]


def detect(page, L):
    method = L.get("method", "segment")
    if method == "grid":
        return detect_grid(page, L)
    if method == "boxes":
        return assign_rows([(region_box(b, page.size), None) for b in L["boxes"]])
    return assign_rows(detect_segment(page, L))


def letters_in(letters, box):
    """A mask over `box` of the letters wholly inside it: a letter the box cuts belongs to the item
    next to it."""
    text = np.zeros((box[3] - box[1], box[2] - box[0]), bool)
    inside = letters[(letters[:, 0] >= box[0]) & (letters[:, 1] >= box[1]) & (letters[:, 2] <= box[2]) & (letters[:, 3] <= box[3])]
    for x0, y0, x1, y1 in inside - [box[0], box[1], box[0], box[1]]:
        text[y0:y1, x0:x1] = True
    return text


def masked(page, box, mask):
    img = page.crop(box)
    if mask is None:
        return img
    arr = np.asarray(img).copy()
    arr[~mask[:arr.shape[0], :arr.shape[1]]] = 255
    return Image.fromarray(arr)


def common_area(boxes, sizes):
    """For each cell, the part of it that the trimmed boxes of at least half the cells cover, as
    fractions of each cell's size, so cells a few pixels apart in size compare."""
    grid, n = np.zeros((200, 200), int), 0
    for b, (w, h) in zip(boxes, sizes):
        if b is not None:
            n += 1
            grid[int(b[1] / h * 200):math.ceil(b[3] / h * 200), int(b[0] / w * 200):math.ceil(b[2] / w * 200)] += 1
    ys, xs = np.nonzero(grid >= max(1, n / 2))
    if not len(xs):
        return [None] * len(sizes)
    out = []
    for w, h in sizes:
        r = max(1, round(0.015 * min(w, h)))
        out.append((xs.min() / 200 * w - r, ys.min() / 200 * h - r, (xs.max() + 1) / 200 * w + r, (ys.max() + 1) / 200 * h + r))
    return out


def trim_cells(page, cells, letters):
    """Each (box, mask) of `page` cut out, with the box (in the cut-out) that trims it to its print. On a sheet of three or more items,
    letters keep print only where most items have print: past that is the sheet's margin, with
    labels such as a page number, a file name or "Front"."""
    imgs = [masked(page, box, mask) for box, mask in cells]
    texts = [None if letters is None else letters_in(letters, box) for box, _ in cells]
    boxes = [trim(img, text=t) for img, t in zip(imgs, texts)]
    if letters is not None and len(cells) >= 3:
        allows = common_area(boxes, [img.size for img in imgs])
        boxes = [b if b is None or al is None or (b[0] >= al[0] and b[1] >= al[1] and b[2] <= al[2] and b[3] <= al[3])
                 else trim(img, text=t, allow=al) for img, t, b, al in zip(imgs, texts, boxes, allows)]
    return list(zip(imgs, boxes))


def crop_files(work, L, n):
    """Items that come as one image file each. The part of the file name matched by the `*` in
    `fronts` names the item, and finds its back through the `*` in `backs`."""
    pre, _, post = L["fronts"].partition("*")
    bpre, _, bpost = L.get("backs", "").partition("*")
    rot = L.get("rotate_items", {})
    entries, thumbs, no_back = [], [], []
    for path in sorted(Path().glob(L["fronts"])):
        name = str(path)[len(pre):len(str(path)) - len(post)]
        if name in L.get("skip", []):
            continue
        deg = rot.get(name, L.get("rotate", 0))
        key = re.sub(r"[^\w.-]", "_", name)
        d = work / "items" / key
        d.mkdir(parents=True)
        front, tilt = level(rotate(Image.open(path).convert("RGB"), deg))
        front.save(d / "front.png")
        if L.get("backs"):
            if Path(bpre + name + bpost).exists():
                level(rotate(Image.open(bpre + name + bpost).convert("RGB"), deg))[0].save(d / "back.png")
            else:
                no_back.append(name)
        entries.append({"key": key, "label": name, "file": str(path), "page": 1, "rotate": deg, "level": tilt})
        thumbs.append((name, front))
    sheets = [contact_sheet(thumbs[i:i + 100], work / "contact" / f"files{n}_{i // 100 + 1}.png") for i in range(0, len(thumbs), 100)]
    print(f"{L['fronts']}: {len(entries)} items\n    contact sheets: {' '.join(map(str, sheets))}")
    if no_back:
        print(f"    no back found for: {' '.join(no_back)}")
    return entries


def cmd_crop(a):
    work, cfg = Path(a.work), load_config(a)
    if (work / "items").exists():
        shutil.rmtree(work / "items")
    manifest = []
    for n, L in enumerate(cfg["layouts"], 1):
        if L.get("method") == "files":
            manifest += crop_files(work, L, n)
            continue
        stem = Path(L["file"]).stem
        front = Image.open(page_path(work, stem, L["page"])).convert("RGB")
        back = Image.open(page_path(work, stem, L["back_page"])).convert("RGB") if L.get("back_page") else None
        pdf = str(L["file"]).lower().endswith(".pdf")
        letters = layer_letters(L["file"], L["page"], front.size) if pdf else None
        bletters = layer_letters(L["file"], L["back_page"], back.size) if pdf and back is not None else None
        found = [t for t in detect(front, L) if f"r{t[2]}c{t[3]}" not in L.get("skip", [])]
        row_len = Counter(r for _, _, r, _ in found)
        n_rows = max(row_len, default=-1) + 1
        mirror = L.get("back_mirror", "horizontal")
        overlay = front.copy()
        overlay.thumbnail((PREVIEW_SIDE * 2, PREVIEW_SIDE * 2))
        f = overlay.width / front.width
        draw = ImageDraw.Draw(overlay)
        thumbs = []
        mirrored = []
        if back is not None:
            # The back of an item sits at the mirrored position, with a mirrored outline.
            W, H = back.size
            for box, mask, r, c in found:
                if mirror == "horizontal":
                    mirrored.append(((W - box[2], box[1], W - box[0], box[3]), mask[:, ::-1] if mask is not None else None, r, row_len[r] - 1 - c))
                elif mirror == "vertical":
                    mirrored.append(((box[0], H - box[3], box[2], H - box[1]), mask[::-1] if mask is not None else None, n_rows - 1 - r, c))
                else:
                    mirrored.append((box, mask, r, c))
        cut = lambda img, b: None if b is None else img.crop(b)
        cells = [cut(*t) for t in trim_cells(front, [(box, mask) for box, mask, _, _ in found], letters)]
        bcells = [cut(*t) for t in trim_cells(back, [(b, m) for b, m, _, _ in mirrored], bletters)] if back is not None else [None] * len(found)
        for (box, mask, r, c), cell, bcell, bk in zip(found, cells, bcells, mirrored or [None] * len(found)):
            if cell is None:
                continue
            rot = L.get("rotate_items", {})
            deg = rot.get(f"r{r}c{c}", rot.get(f"r{r}", L.get("rotate", 0)))
            key = item_key(stem, L["page"], r, c)
            d = work / "items" / key
            d.mkdir(parents=True)
            upright, tilt = level(rotate(cell, deg))
            upright.save(d / "front.png")
            entry = {"key": key, "file": L["file"], "page": L["page"], "row": r, "col": c, "rotate": deg, "level": tilt,
                     "box": box}
            if bcell is not None:
                bbox, _, br, bc = bk
                level(rotate(bcell, deg))[0].save(d / "back.png")
                entry |= {"back_page": L["back_page"], "back_row": br, "back_col": bc, "back_box": bbox}
            manifest.append(entry)
            thumbs.append((f"r{r}c{c}", upright))
            draw.rectangle([box[0] * f, box[1] * f, box[2] * f, box[3] * f], outline="red", width=2)
            draw.text((box[0] * f + 4, box[1] * f + 3), f"r{r}c{c}", fill="red")
        ov = work / "preview" / f"items_{stem}_p{L['page']}.png"
        overlay.save(ov)
        cs = contact_sheet(thumbs, work / "contact" / f"{stem}_p{L['page']}.png")
        print(f"{stem} p{L['page']}: {len(thumbs)} items in {len(row_len)} rows {dict(sorted(row_len.items()))}\n"
              f"    outlines on the page: {ov}\n    contact sheet: {cs}")
        areas = {f"r{r}c{c}": (b[2] - b[0]) * (b[3] - b[1]) for b, _, r, c in found}
        med = np.median(list(areas.values())) if areas else 0
        odd = {k: round(v / med, 2) for k, v in areas.items() if v < med / 3 or v > med * 3}
        if odd:
            print(f"    size outliers (area / median): {odd} - split or merged objects? "
                  "Check the outlines; adjust merge/line_width or use a grid or boxes layout.")
    save_json(work / "items.json", manifest)
    with_layer = 0
    for e in manifest:
        if "box" not in e or not str(e["file"]).lower().endswith(".pdf"):
            continue
        W, H = Image.open(page_path(work, Path(e["file"]).stem, e["page"])).size
        frac = lambda b: [b[0] / W, b[1] / H, b[2] / W, b[3] / H]
        layer = {"front": layer_text(e["file"], e["page"], frac(e["box"]))}
        if "back_box" in e:
            layer["back"] = layer_text(e["file"], e["back_page"], frac(e["back_box"]))
        save_json(work / "items" / e["key"] / "layer.json", layer)
        with_layer += bool(layer["front"])
    print(f"{len(manifest)} items, {with_layer} with text in the PDF's text layer")


def uncovered_text(img, boxes, min_glyphs=15):
    """Blocks of print outside every box: glyph-sized marks grouped into lines and paragraphs, on a
    plain background (texture in pictures has little of it)."""
    arr = np.asarray(img.convert("RGB")).astype(np.int16)
    ink = np.abs(arr - page_background(arr)).max(-1) > 80
    H = arr.shape[0]
    lab, _ = ndimage.label(ink)
    objs = ndimage.find_objects(lab)
    if not objs:
        return []
    hs = np.array([s[0].stop - s[0].start for s in objs])
    ws = np.array([s[1].stop - s[1].start for s in objs])
    cy = np.array([(s[0].start + s[0].stop) // 2 for s in objs])
    cx = np.array([(s[1].start + s[1].stop) // 2 for s in objs])
    covered = np.zeros(ink.shape, bool)
    for b in boxes:
        x0, y0, x1, y1 = region_box(b, img.size)
        covered[y0:y1, x0:x1] = True
    keep = (hs >= 0.003 * H) & (hs <= 0.03 * H) & (ws <= 4 * hs) & ~covered[cy, cx]
    if not keep.any():
        return []
    glyph = np.isin(lab, np.flatnonzero(keep) + 1)
    g = int(np.median(hs[keep]))
    blocks, _ = ndimage.label(ndimage.maximum_filter(glyph, size=(g, 2 * g)))
    counts = np.bincount(blocks[cy[keep], cx[keep]], minlength=blocks.max() + 1)
    plain = ~ndimage.maximum_filter(ink, size=7)
    W = arr.shape[1]
    return [([round(sl[1].start / W, 3), round(sl[0].start / H, 3), round(sl[1].stop / W, 3), round(sl[0].stop / H, 3)], int(counts[i]))
            for i, sl in enumerate(ndimage.find_objects(blocks), 1) if counts[i] >= min_glyphs and plain[sl].mean() >= 0.3]


def overlap(a0, a1, b0, b1):
    return np.maximum(0, np.minimum(a1, b1) - np.maximum(a0, b0))


def line_count(ys, g):
    ys = np.sort(ys)
    return 1 + int((np.diff(ys) > 0.6 * g).sum())


def cut_edges(img, boxes, others):
    """Region edges that cut printed lines. boxes: {region index: pixel box}; others: pixel boxes of
    every region and excluded box on the page. A glyph-sized mark on plain background counts when the
    edge goes through its middle, or when it sits just outside the edge, isn't in another box and (for
    a left or right edge) its line goes on inside the region. A top or bottom edge needs 5 marks.
    Tuned on 94 saved runs, then tried on 9 new ones: every real cut found; the false alarms were
    decoration (a border of small repeated shapes) and the descenders of a line that the next region
    already has."""
    arr = np.asarray(img.convert("RGB")).astype(np.int16)
    ink = np.abs(arr - page_background(arr)).max(-1) > 80
    plain = ~ndimage.maximum_filter(ink, size=7)
    H = arr.shape[0]
    lab, _ = ndimage.label(ink)
    G = np.array([(s[1].start, s[0].start, s[1].stop, s[0].stop) for s in ndimage.find_objects(lab)
                  if 0.003 * H <= s[0].stop - s[0].start <= 0.03 * H and s[1].stop - s[1].start <= 4 * (s[0].stop - s[0].start)],
                 int).reshape(-1, 4)
    if not len(G):
        return []
    gx0, gy0, gx1, gy1 = G.T
    h, w = gy1 - gy0, gx1 - gx0
    g = float(np.median(h))
    cx, cy = (gx0 + gx1) / 2, (gy0 + gy1) / 2
    m = int(g)
    on_plain = lambda k: plain[max(0, gy0[k] - m):gy1[k] + m, max(0, gx0[k] - m):gx1[k] + m].mean() >= 0.3
    cuts = []
    for i, box in boxes.items():
        x0, y0, x1, y1 = box
        in_other = np.zeros(len(G), bool)
        for b in others:
            if tuple(b) != tuple(box):
                in_other |= (b[0] <= cx) & (cx <= b[2]) & (b[1] <= cy) & (cy <= b[3])
        inside = (gx0 >= x0) & (gx1 <= x1)
        for edge in "LRTB":
            if edge in "LR":
                e = x0 if edge == "L" else x1
                rows = overlap(gy0, gy1, y0, y1) >= h / 2
                cross = (gx0 + 0.1 * w <= e) & (e <= gx1 - 0.1 * w)
                near = (gx1 <= e) & (e - gx1 <= 0.5 * g) if edge == "L" else (gx0 >= e) & (gx0 - e <= 0.5 * g)
                dist = gx0 - e if edge == "L" else e - gx1
                start = inside & (dist >= 0) & (dist <= 1.5 * g)
                hit = [k for k in np.flatnonzero(rows & (cross | near & ~in_other))
                       if (start & (np.minimum(gy1, gy1[k]) - np.maximum(gy0, gy0[k]) > h[k] / 2)).any() and on_plain(k)]
            else:
                e = y0 if edge == "T" else y1
                cols = overlap(gx0, gx1, x0, x1) >= w / 2
                cross = (gy0 + 0.1 * h <= e) & (e <= gy1 - 0.1 * h)
                near = (gy1 <= e) & (e - gy1 <= 0.25 * g) if edge == "T" else (gy0 >= e) & (gy0 - e <= 0.25 * g)
                hit = [k for k in np.flatnonzero(cols & (cross | near & ~in_other)) if on_plain(k)]
                if len(hit) < 5:
                    hit = []
            if hit:
                along = cy[hit] if edge in "LR" else cx[hit]
                cuts.append({"region": i, "edge": edge, "lines": line_count(cy[hit], g) if edge in "LR" else 1,
                             "glyphs": len(hit), "g": g, "box": [int(v) for v in box],
                             "span": [int(along.min()), int(along.max())]})
    return cuts


def layer_cut_edges(pdf, page, size, boxes):
    """Region edges that cut words of the PDF's text layer: letters the edge goes through, and, for a
    left or right edge, letters just outside it on a line whose word goes on inside. The letters' own
    boxes say where each word is, so this sees cuts that the picture check misses (an edge a few letters
    into a column). boxes: {region index: pixel box}. Same shape as `cut_edges`."""
    L = layer_letters(pdf, page, size)
    if not len(L):
        return []
    lx0, ly0, lx1, ly1 = L.T
    lh = np.maximum(ly1 - ly0, 1)
    g = float(np.median(lh))
    cuts = []
    for i, (x0, y0, x1, y1) in boxes.items():
        rows = (ly0 + lh / 2 >= y0) & (ly0 + lh / 2 <= y1)
        cols = ((lx0 + lx1) / 2 >= x0) & ((lx0 + lx1) / 2 <= x1)
        inside = rows & cols
        for edge in "LRTB":
            if edge in "LR":
                e = x0 if edge == "L" else x1
                lw = lx1 - lx0
                cross = rows & (lx0 + 0.25 * lw < e) & (e < lx1 - 0.25 * lw)
                out = rows & ((lx1 <= e) & (e - lx1 < 0.6 * g) if edge == "L" else (lx0 >= e) & (lx0 - e < 0.6 * g))
                # A letter just outside counts when a letter of its line starts just inside: one word.
                ins = inside & ((lx0 >= e) & (lx0 - e < 0.6 * g) if edge == "L" else (lx1 <= e) & (e - lx1 < 0.6 * g))
                hit = [k for k in np.flatnonzero(cross | out)
                       if cross[k] or (ins & (np.abs((ly0 + ly1) / 2 - (ly0[k] + ly1[k]) / 2) < lh[k] / 2)).any()]
                need = 2
            else:
                e = y0 if edge == "T" else y1
                hit = list(np.flatnonzero(cols & (ly0 + 0.25 * lh < e) & (e < ly1 - 0.25 * lh)))
                need = 5
            if len(hit) >= need:
                along = (ly0[hit] + ly1[hit]) / 2 if edge in "LR" else (lx0[hit] + lx1[hit]) / 2
                cuts.append({"region": i, "edge": edge, "lines": line_count(along, g) if edge in "LR" else 1,
                             "glyphs": len(hit), "g": g, "box": [int(v) for v in (x0, y0, x1, y1)],
                             "span": [int(along.min()), int(along.max())]})
    return cuts


def edge_picture(img, cut, rot):
    """The cut edge with some page around it and the region in red, turned upright like the region."""
    x0, y0, x1, y1 = cut["box"]
    W, H = img.size
    m = int(4 * cut["g"])
    a, b = cut["span"]
    if cut["edge"] == "L":
        c = (max(0, x0 - m), max(0, a - m), min(W, x0 + 3 * m), min(H, b + m))
    elif cut["edge"] == "R":
        c = (max(0, x1 - 3 * m), max(0, a - m), min(W, x1 + m), min(H, b + m))
    else:
        e = y0 if cut["edge"] == "T" else y1
        c = (max(0, x0 - m), max(0, e - 2 * m), min(W, x1 + m), min(H, e + 2 * m))
    im = img.convert("RGB").crop(c)
    ImageDraw.Draw(im).rectangle((x0 - c[0], y0 - c[1], x1 - c[0], y1 - c[1]), outline=(255, 0, 0), width=2)
    im = rotate(im, rot)
    im.thumbnail((900, 900))
    return im


def region_cuts(work, cfg):
    """Cut edges per page, leaving out those a region accepts in `edges_ok`."""
    found = {}
    regions = cfg.get("rules_regions", [])
    for stem, page in rules_pages(work, cfg):
        same = lambda e: Path(e["file"]).stem == stem and e["page"] == page
        img = Image.open(page_path(work, stem, page))
        boxes = {i: region_box(r["box"], img.size) for i, r in enumerate(regions) if same(r)}
        others = list(boxes.values()) + [region_box(e["box"], img.size) for e in cfg.get("rules_excluded", []) if same(e) and "box" in e]
        cuts = cut_edges(img, boxes, others)
        pdf = next((r["file"] for r in regions if same(r) and str(r["file"]).lower().endswith(".pdf")), None)
        if pdf and not any(r.get("rotate") for r in regions if same(r)):
            seen = {(c["region"], c["edge"]) for c in cuts}
            cuts += [c for c in layer_cut_edges(pdf, page, img.size, boxes) if (c["region"], c["edge"]) not in seen]
        cuts = [c for c in cuts if c["edge"] not in regions[c["region"]].get("edges_ok", {})]
        if cuts:
            found[(stem, page)] = (img, cuts)
    return found


def rules_pages(work, cfg):
    """Every page of the files that have rules regions, except component pages."""
    stems = {Path(r["file"]).stem for r in cfg.get("rules_regions", [])}
    components = {(Path(l["file"]).stem, p) for l in cfg.get("layouts", []) if "page" in l for p in (l["page"], l.get("back_page"))}
    pages = []
    for p in sorted(work.glob("pages/*.png")):
        stem, _, n = p.stem.rpartition("_p")
        if stem in stems and n.isdigit() and (stem, int(n)) not in components:
            pages.append((stem, int(n)))
    return sorted(pages, key=lambda x: (x[0], x[1]))


def coverage(work, cfg):
    """Text blocks outside every rules region and every `rules_excluded` box, per page."""
    found = {}
    for stem, page in rules_pages(work, cfg):
        same = lambda e: Path(e["file"]).stem == stem and e["page"] == page
        excluded = [e for e in cfg.get("rules_excluded", []) if same(e)]
        if any("box" not in e for e in excluded):
            continue
        boxes = [r["box"] for r in cfg.get("rules_regions", []) if same(r)] + [e["box"] for e in excluded]
        blocks = uncovered_text(Image.open(page_path(work, stem, page)), boxes)
        if blocks:
            found[(stem, page)] = blocks
    return found


def cmd_preview(a):
    """Rules regions drawn on their pages, with text left outside them."""
    work, cfg = Path(a.work), load_config(a)
    uncovered = coverage(work, cfg)
    cuts = region_cuts(work, cfg)
    regions = cfg.get("rules_regions", [])
    for stem, page in rules_pages(work, cfg):
        full = Image.open(page_path(work, stem, page))
        im = full.convert("RGB")
        im.thumbnail((PREVIEW_SIDE, PREVIEW_SIDE))
        f = im.width / full.width
        d = ImageDraw.Draw(im)
        same = lambda e: Path(e["file"]).stem == stem and e["page"] == page
        for i, r in enumerate(cfg.get("rules_regions", [])):
            if same(r):
                x0, y0, x1, y1 = region_box(r["box"], full.size)
                d.rectangle([x0 * f, y0 * f, x1 * f, y1 * f], outline="blue", width=3)
                d.text((x0 * f + 5, y0 * f + 5), f"#{i}", fill="blue")
        for e in cfg.get("rules_excluded", []):
            if same(e) and "box" in e:
                x0, y0, x1, y1 = region_box(e["box"], full.size)
                d.rectangle([x0 * f, y0 * f, x1 * f, y1 * f], outline="gray", width=3)
        for n, (box, _) in enumerate(uncovered.get((stem, page), [])):
            x0, y0, x1, y1 = region_box(box, full.size)
            d.rectangle([x0 * f, y0 * f, x1 * f, y1 * f], outline="red", width=3)
            d.text((x0 * f + 5, y0 * f + 5), f"u{n}", fill="red")
        for c in cuts.get((stem, page), (None, []))[1]:
            x0, y0, x1, y1 = c["box"]
            a, b = c["span"][0] - 2 * c["g"], c["span"][1] + 2 * c["g"]
            line = {"L": (x0, a, x0, b), "R": (x1, a, x1, b), "T": (a, y0, b, y0), "B": (a, y1, b, y1)}[c["edge"]]
            d.line([v * f for v in line], fill="red", width=6)
        out = work / "preview" / f"regions_{stem}_p{page}.png"
        im.save(out)
        print(out)
    for (stem, page), blocks in uncovered.items():
        print(f"UNCOVERED {stem} page {page}: text outside every region, in red on regions_{stem}_p{page}.png: "
              + "; ".join(f"u{n} {box} ({count} letters)" for n, (box, count) in enumerate(blocks)))
    if uncovered:
        print("Cover each UNCOVERED block with a rules region, or list it in `rules_excluded` with the reason (leave "
              "out `box` to exclude a whole page, such as a cover). `assemble` refuses while any are left.")
    for (stem, page), (img, page_cuts) in cuts.items():
        for c in page_cuts:
            out = work / "preview" / f"cut_{stem}_p{page}_r{c['region']:02d}{c['edge']}.png"
            edge_picture(img, c, regions[c["region"]].get("rotate", 0)).save(out)
            what = f"{c['lines']} lines" if c["edge"] in "LR" else f"a line ({c['glyphs']} letters)"
            print(f"CUT region {c['region']} ({stem} page {page}): its {c['edge']} edge (on the page as drawn, before "
                  f"`rotate`) goes through {what}; see {out}")
    if cuts:
        print("Open every CUT picture in one turn. Where the edge goes through letters, or leaves the start or end of a "
              "line outside, move that edge into the gap beside the text so whole lines are inside, then run `rules` "
              "again. Where no text is cut (a border of repeated shapes, a picture, the edge of a line that a "
              "neighbouring region has whole), accept the edge in that region: \"edges_ok\": {\"R\": \"<why>\"}. "
              "`assemble` refuses while any CUT is left.")
    print("This check misses page numbers, very short lines, and light text on dark or coloured bands: check the "
          "previews for headings yourself.")
    return uncovered, cuts


SHIFT_POOL = ThreadPoolExecutor(os.cpu_count())


def similar(a, b, shift=3, tol=0.001, block=12, block_tol=0.05):
    """Pixel comparison of two RGB arrays, allowing a small misalignment. Identical only if few
    pixels differ overall AND no small block differs much: a single changed symbol (a pip, a sign) is
    a tiny fraction of the whole item but fills a block. Colour, not grey: printed reds and greens
    can have the same brightness."""
    if abs(a.shape[0] - b.shape[0]) > 2 * shift or abs(a.shape[1] - b.shape[1]) > 2 * shift:
        return False, 1.0
    h, w = min(a.shape[0], b.shape[0]) - 2 * shift, min(a.shape[1], b.shape[1]) - 2 * shift
    ref = a[shift:shift + h, shift:shift + w]
    diffs = SHIFT_POOL.map(lambda s: np.abs(ref - b[s[0]:s[0] + h, s[1]:s[1] + w]).max(-1) > 80,
                           [(dy, dx) for dy in range(2 * shift + 1) for dx in range(2 * shift + 1)])
    best = min(diffs, key=lambda d: d.mean())
    hb, wb = h // block * block, w // block * block
    worst_block = best[:hb, :wb].reshape(hb // block, block, wb // block, block).mean((1, 3)).max()
    return best.mean() <= tol and worst_block <= block_tol, float(best.mean())


def differs_small(a, b, shift=1, frac=0.01):
    """Cheap first test on 1/8-size images: True only when the items clearly differ. Identical prints
    differ in no pixel at this size; items that differ only in a small symbol look identical here and
    are left to `similar`."""
    if abs(a.shape[0] - b.shape[0]) > 2 * shift or abs(a.shape[1] - b.shape[1]) > 2 * shift:
        return True
    h, w = min(a.shape[0], b.shape[0]) - 2 * shift, min(a.shape[1], b.shape[1]) - 2 * shift
    if h < 1 or w < 1:
        return False
    ref = a[shift:shift + h, shift:shift + w]
    return min((np.abs(ref - b[dy:dy + h, dx:dx + w]).max(-1) > 80).mean()
               for dy in range(2 * shift + 1) for dx in range(2 * shift + 1)) > frac


def cluster(paths, **tol):
    imgs = {}
    for k, p in paths.items():
        im = Image.open(p).convert("RGB")
        imgs[k] = (np.asarray(im.resize((im.width // 2, im.height // 2))).astype(np.int16),
                   np.asarray(im.resize((16, 16))).astype(np.int16),
                   np.asarray(im.resize((max(1, im.width // 8), max(1, im.height // 8)))).astype(np.int16))
    groups = []
    # numpy releases the GIL, so threads compare against several groups at once; the first matching
    # group in order still wins, as in a sequential search.
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        for k, (arr, sig, small) in imgs.items():
            cands = [g for g in groups if np.abs(sig - imgs[g[0]][1]).mean() < 25
                     and not differs_small(imgs[g[0]][2], small)]
            hits = pool.map(lambda g: similar(imgs[g[0]][0], arr, **tol)[0], cands)
            match = next((g for g, hit in zip(cands, hits) if hit), None)
            if match:
                match.append(k)
            else:
                groups.append([k])
    return groups


def cmd_group(a):
    work, cfg = Path(a.work), load_config(a)
    items = load_json(work / "items.json")
    separate = set(cfg.get("separate", []))
    fronts = {i["key"]: work / "items" / i["key"] / "front.png" for i in items if i["key"] not in separate}
    designs = cluster(fronts) + [[k] for k in sorted(separate)]
    # Backs only drive a consistency check, so near-identical is close enough.
    backs = cluster({i["key"]: work / "items" / i["key"] / "back.png" for i in items
                     if (work / "items" / i["key"] / "back.png").exists()}, tol=0.02, block_tol=0.4)
    out = {"designs": {f"d{n:03d}": g for n, g in enumerate(designs, 1)},
           "backs": {f"b{n:02d}": g for n, g in enumerate(backs, 1)}}
    save_json(work / "groups.json", out)
    entries = [(f"{d} x{len(g)}", Image.open(work / "items" / g[0] / "front.png")) for d, g in out["designs"].items()]
    sheets = [contact_sheet(entries[i:i + 60], work / "contact" / f"designs_{i // 60 + 1}.png") for i in range(0, len(entries), 60)]
    bsheet = contact_sheet([(f"{b} x{len(g)}", Image.open(work / "items" / g[0] / "back.png")) for b, g in out["backs"].items()],
                           work / "contact" / "backs.png") if out["backs"] else None
    print(f"{len(items)} items -> {len(designs)} designs, {len(backs)} back groups")
    if any(re.fullmatch(r"d\d{3}", k) for k in cfg.get("overrides", {})):
        print("Designs are numbered afresh on every `group`: check that each override keyed by a design id (dNNN) "
              "still points at the design it was written for.")
    print("design contact sheets:", *map(str, sheets))
    print("back contact sheet:", bsheet)


# ---------------------------------------------------------------- read / check

def field_schema(f):
    t = f["type"]
    if t == "integer":
        return {"type": ["integer", "null"]}
    if t == "enum":
        return {"enum": f["enum_values"] + [None]}
    if t == "list":
        return {"type": ["array", "null"], "items": {"type": ["string", "integer"]}}
    return {"type": ["string", "null"]}


def reader_schema(cfg, own_back=False):
    kinds = printed_kinds(cfg)
    schema = {
        "type": "object", "additionalProperties": False,
        "required": ["observations", "text_direction", "kind", "title", "fields", "mismatch", "text", "misspelled",
                     "unreadable"],
        "properties": {
            "observations": {"type": "string"},
            "text_direction": {"enum": DIRECTIONS},
            "kind": {"enum": [k["id"] for k in kinds] + ["other"]},
            "title": {"type": ["string", "null"]},
            "fields": {
                "type": "object", "additionalProperties": False, "required": [k["id"] for k in kinds],
                "properties": {k["id"]: {
                    "type": ["object", "null"], "additionalProperties": False,
                    "required": [f["name"] for f in k.get("fields", [])],
                    "properties": {f["name"]: field_schema(f) for f in k.get("fields", [])}} for k in kinds}},
            "text": {"type": ["string", "null"]},
            "misspelled": {"type": "array", "items": {"type": "string"}},
            "mismatch": {"type": "string"},
            "unreadable": {"type": "string"},
        },
    }
    if own_back:
        schema["required"].append("back_text")
        schema["properties"]["back_text"] = {"type": ["string", "null"]}
    return schema


def reader_prompt(cfg, has_back, own_back=False, grid=(0, 0), layer=None):
    lines = ["Image 1 is the front of ONE physical game component" + (", image 2 is its back." if has_back else ".")]
    if grid[0]:
        first = 3 if has_back else 2
        lines.append(f"The front is large, so image 1 is scaled down. Images {first} to {first + grid[0] * grid[1] - 1} "
                     f"are the same front cut into {grid[0]} rows of {grid[1]} tiles at higher resolution, row by row "
                     "from the top left, overlapping a little at the edges. Read the print from the tiles, and "
                     "transcribe each piece of text once even where two tiles show it. On a large component such as a "
                     "board, the names and labels printed on it (spaces, areas, slots, tracks, pictured pieces) are "
                     "its content, not decoration: transcribe every one, tile by tile in that order.")
    if own_back:
        lines.append("This back is printed for this component alone, not shared with other components, so its text "
                     "is part of the component.")
    lines += ["", "Possible kinds of component:"]
    for k in printed_kinds(cfg):
        lines.append(f"- kind `{k['id']}` ({k['name']}): {k.get('description', '')}")
        for f in k.get("fields", []):
            ev = f" Allowed values: {', '.join(f['enum_values'])}." if f["type"] == "enum" else ""
            lines.append(f"    - field `{f['name']}` ({f['type']}): {f['description']}{ev}")
    lines += [
        "- kind `other`: it matches none of the above.",
        "",
        "Fill in the JSON:",
        "- observations: first, briefly, for the fields of this kind only: where each value is printed, "
        "and for every counted symbol, each one with its position, counted one by one; tell symbol types "
        "apart (filled or hollow, colour, shape). Don't describe pictures or decoration.",
        "- text_direction: which way the main printed text (title, labels) runs in image 1 as you see it: "
        "'upright', 'bottom to top' (lines run upwards), 'top to bottom' (lines run downwards), "
        "'upside down', 'several directions' (the main text runs different ways, as around a round board, so no single turn makes it upright), or 'no text'.",
        "- kind: which kind this is, judged only from what is printed.",
        "- fields: fill only the object for that kind, using your observations; set every other kind's "
        "object to null. Use null for a value that is not printed or cannot be read.",
        "- mismatch: anything in the description of the kind you chose, or of its fields, that does not match "
        "image 1 as you see it, for example a strip described on the left that is printed along the top, or "
        "symbols that are not where a field says they are; empty string if it all matches.",
        "- title: the printed name on the front (image 1), exactly as printed, letter by letter, including spelling mistakes and "
        "typos (a later step looks for these, so a corrected word is an error); capitals and punctuation "
        "as printed; null if none.",
        "- text: all other printed text on the front, verbatim and letter by letter in the same way, with dashes "
        "(- – —) and quotes (' ’ \" “ ”) as printed, lines joined with ' / '. Leave out only the title and "
        "illegible decorative fine print. Printed words and numbers you also record in fields stay in the text "
        "too (a label and its value, such as 'Cost: 3'), so the text is everything printed. Text printed more "
        "than once is written each time: a name printed again upside down at the bottom, a number in each of "
        "two corners. Only what is printed: no remarks such as '(upside down)'; those go in unreadable. "
        "null if none.",
        "- misspelled: every word in the title or text that is printed with a spelling mistake or typo, "
        "copied exactly as printed; [] if none.",
        "- unreadable: anything you could not read, and why; empty string if none.",
    ]
    if own_back:
        lines += ["- back_text: all printed text on the back (image 2), verbatim and letter by letter in the same way "
                  "as text, lines joined with ' / ', including a name printed on the back; null if the back has no "
                  "text. Words misspelled on the back go in misspelled too."]
    elif has_back:
        lines += ["Image 2 is the back, shared with other components: take no title or text from it. It helps "
                  "recognise the kind, and gives the value of a field whose description says it is printed on the back."]
    layer = layer or {}
    for side, label in (("front", "front (image 1)"), ("back", "back (image 2)")):
        if layer.get(side) and (side == "front" or own_back):
            lines += ["", f"The PDF's text layer inside this component's outline on the {label} reads:",
                      "<<<", layer[side][:3000], ">>>", LAYER_NOTE]
    return "\n".join(lines)


def vote(values, key=lambda v: json.dumps(v, sort_keys=True)):
    """Winner if it has at least two votes and strictly more than any other value."""
    groups = defaultdict(list)
    for v in values:
        groups[key(v)].append(v)
    ranked = sorted(groups.values(), key=len, reverse=True)
    if ranked and len(ranked[0]) >= 2 and (len(ranked) == 1 or len(ranked[0]) > len(ranked[1])):
        return True, Counter(map(json.dumps, ranked[0])).most_common(1)[0][0], len(ranked[0])
    return False, None, 0


LIST_FILLER = {"a", "an", "the", "de", "het", "een", "le", "la", "les", "un", "une", "des"}


def entry_key(x):
    """A list entry as voted: case, punctuation, articles and readers' notes in brackets left out."""
    x = re.sub(r"\([^)]*\)", " ", str(x).casefold())
    return " ".join(w for w in re.sub(r"[^\w\s]", " ", x).split() if w not in LIST_FILLER)


def vote_list(got, seen=frozenset()):
    """Per entry rather than per list: one misread or cut-off entry no longer costs a whole board
    its majority. An entry stays when two reads list it, or one does and Tesseract sees all its
    words; entries one read alone lists are returned as dropped. Entries keep the order the reads
    give them (median relative position)."""
    if len(got) < 2:
        return False, None, []
    count, forms, pos = Counter(), defaultdict(Counter), defaultdict(list)
    for v in got:
        if not isinstance(v, list):
            continue
        keys = [entry_key(x) for x in v]
        for i, (k, x) in enumerate(zip(keys, v)):
            if k and k not in keys[:i]:
                count[k] += 1
                forms[k][json.dumps(x, ensure_ascii=False)] += 1
                pos[k].append(i / max(1, len(v) - 1))
    keep = [k for k, n in count.items() if n >= 2 or all(w in seen for w in k.split())]
    keep.sort(key=lambda k: sorted(pos[k])[len(pos[k]) // 2])
    form = lambda k: json.loads(forms[k].most_common(1)[0][0])
    value = [form(k) for k in keep] or None
    filled = sum(1 for v in got if isinstance(v, list) and v)
    return value is not None or filled < 2, value, [form(k) for k in count if k not in keep]


def clean(out):
    """Undo reader quirks: HTML entities (&amp;) and the word null instead of a JSON null."""
    out = dict(out)
    for k in ("title", "text", "back_text"):
        if isinstance(out.get(k), str):
            v = html.unescape(out[k]).strip()
            out[k] = None if v.lower() in ("", "null", "none") else v
    return out


def placed_elsewhere(spans, text):
    """Disputed passages whose every word is in the voted text anyway: readers listed the same
    labels in another order. On a component that isn't a disagreement about what is printed."""
    have = set(text.split())
    return [s for s in spans if any(w not in have for alt in s["alternatives"] for w in alt.split() if w != "/")]


def resolve(cfg, reads, kind=None, seen=frozenset(), layer=None):
    """Per-attribute majority over a design's reads. Returns (values, unsettled, text_settled).
    `kind` comes from an override; its fields are then voted among the reads that filled them in,
    so fields the override doesn't set still need a majority. `seen` holds the words Tesseract
    reads on the item; it settles passages and list entries that only some readers wrote. `layer`
    (the item's text layer, front and back): each read's text is first made to agree with it
    (`layer_fit`), so readers differ only where the layer can't settle the words."""
    outs = [clean(r["output"]) for r in reads]
    if kind is None:
        ok, kind, _ = vote([o["kind"] for o in outs])
        if not ok:
            return {"votes": {"kind": [o["kind"] for o in outs]}}, ["kind"], False
        kind = json.loads(kind)
    same = [o for o in outs if o["kind"] == kind]
    if len(same) < 2:
        same = outs
    vals, unsettled, votes = {"kind": kind}, [], {}
    if kind == "other":
        unsettled.append("kind")
    ok, title, _ = vote([o["title"] for o in same], key=lambda v: re.sub(r"\s+", " ", v or "").strip())
    vals["title"] = json.loads(title) if ok else None
    if not ok:
        unsettled.append("title")
        votes["title"] = [o["title"] for o in same]
    fields = {}
    kdef = next((k for k in cfg["kinds"] if k["id"] == kind), {"fields": []})
    for f in kdef.get("fields", []):
        got = [o["fields"][kind].get(f["name"]) for o in same if o["fields"].get(kind) is not None]
        if f["type"] == "list":
            ok, v, dropped = vote_list(got, seen)
            if dropped:
                votes[f"dropped.{f['name']}"] = dropped
        else:
            ok, v, _ = vote(got)
            v = json.loads(v) if ok else None
        fields[f["name"]] = v if ok else None
        if not ok:
            unsettled.append(f"fields.{f['name']}")
            votes[f"fields.{f['name']}"] = got
    vals["fields"] = fields
    layer = layer or {}
    title_words = frozenset(re.findall(r"[^\W_]+", (vals.get("title") or "").casefold()))
    # A layer word counts as printed where Tesseract or any reader saw it (`ocr_wordset`); `seen`
    # itself stays Tesseract's alone for settling votes below.
    witnessed = seen | ocr_wordset(*(t for o in same for t in (o.get("title"), o.get("text"), o.get("back_text"))))
    texts = [layer_fit(o["text"], layer.get("front"), witnessed, title_words)[0] for o in same]
    # Tesseract not seeing a word only counts against it on an item it reads well: on curved or
    # decorated text it sees next to nothing, and would side with whatever fragment it does see.
    agreed = set.intersection(*(set(re.findall(r"[^\W_]+", (t or "").casefold())) for t in texts)) if texts else set()
    picker = seen if agreed and len(agreed & seen) >= 0.8 * len(agreed) else frozenset()
    ok, unresolved = True, []
    if any(texts):
        text, unresolved = merge_reads([t or "" for t in texts], picker)
        unresolved = placed_elsewhere(unresolved, text)
        vals["text"], ok = text.strip() or None, not unresolved
        if unresolved:
            votes["text"] = unresolved
    else:
        vals["text"] = None
    backs = [layer_fit(o.get("back_text"), layer.get("back"), witnessed)[0] for o in same if "back_text" in o]
    vals["back"] = None
    if any(backs):
        back, back_unresolved = merge_reads([b or "" for b in backs], picker)
        back_unresolved = placed_elsewhere(back_unresolved, back)
        vals["back"] = back.strip() or None
        if back_unresolved:
            votes["back"], ok = back_unresolved, False
    vals["votes"] = votes
    return vals, unsettled, ok


def image_id(work, key):
    h = hashlib.sha1()
    for name in ("front.png", "back.png"):
        if (work / "items" / key / name).exists():
            h.update((work / "items" / key / name).read_bytes())
    return h.hexdigest()[:12]


def kind_hashes(cfg):
    """What readers are told about each kind. `other` depends on every kind's description."""
    def told(k):  # a field's `property` links it to the inventory; readers never see it
        return [k.get("name"), k.get("description"),
                None if k.get("fields") is None else [{x: v for x, v in f.items() if x != "property"} for f in k["fields"]]]

    h = {k["id"]: hashlib.sha1(json.dumps(told(k)).encode()).hexdigest()[:12] for k in printed_kinds(cfg)}
    h["other"] = hashlib.sha1(json.dumps(h, sort_keys=True).encode()).hexdigest()[:12]
    return h


def own_backs(groups):
    """Designs whose backs no other design shares. A back shared across designs is the deck's back
    (its kind or a logo); a back of one design alone carries the component's own information."""
    item_design = {k: d for d, ms in groups["designs"].items() for k in ms}
    with_back, shared = set(), set()
    for ms in groups.get("backs", {}).values():
        ds = {item_design.get(k) for k in ms} - {None}
        with_back |= ds
        if len(ds) > 1:
            shared |= ds
    return with_back - shared


def kind_reader(cfg, kind):
    """The model a kind is read with when its config names one (`"reader": "sonnet"`), else None."""
    return next((k.get("reader") for k in cfg["kinds"] if k["id"] == kind), None)


def read_index(work, cfg):
    """Reads per item, keeping only reads of the item's current crop, made while the kind the reader
    chose was described as it is now, and by the model that kind is read with: re-cropping,
    rotating, regrouping or rewriting a kind never reuses a read made under other conditions."""
    ids, index, hashes = {}, defaultdict(list), kind_hashes(cfg)
    groups = load_json(work / "groups.json", {"designs": {}})
    own = {k for d in own_backs(groups) for k in groups["designs"][d]}
    for p in sorted((work / "reads").glob("*/*.json")):
        r = load_json(p)
        key = r["item"]
        if key in own and "back_text" not in r["output"]:
            continue  # read before its back counted as part of it
        if key not in ids:
            ids[key] = image_id(work, key) if (work / "items" / key).exists() else None
        reader = kind_reader(cfg, r["output"]["kind"])
        if (r.get("image") == ids[key] and r.get("kind_def", hashes.get(r["output"]["kind"])) == hashes.get(r["output"]["kind"])
                and reader in (None, r.get("model"))):
            index[key].append(r)
    return index


def design_reads(index, members):
    return [r for k in members for r in index.get(k, [])]


def orientation(reads):
    """The direction most reads see the text running in, if that is sideways or upside down."""
    c = Counter(r["output"].get("text_direction") for r in reads)
    n, d = max(((n, d) for d, n in c.items() if d in TURN), default=(0, None))
    return d if n * 2 > len(reads) else None


def read_as_text(kinds):
    return f" Read as: {', '.join(sorted(kinds))}." if kinds else ""


ORIENT_PROMPT = ("Image 1 is one printed game component. Which way does its main printed text (title, labels) run "
                 "in the image as you see it: 'upright', 'bottom to top' (lines run upwards), 'top to bottom' (lines "
                 "run downwards), 'upside down', 'several directions' (the main text runs different ways, as around a round board, so no single turn makes it upright), or 'no text'?")
ORIENT_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["text_direction"],
                 "properties": {"text_direction": {"enum": DIRECTIONS}}}


def cmd_orient(a):
    """Two cheap reads per design, front only, asking only which way the text runs; a third where they
    differ. Reads are kept per crop image, so after turning items only the changed crops are read."""
    work = Path(a.work)
    groups = load_json(work / "groups.json")
    reads, spent = defaultdict(list), []
    for p in sorted((work / "orient").glob("*/*.json")):
        r = load_json(p)
        if (work / "items" / r["item"]).exists() and r["image"] == image_id(work, r["item"]):
            reads[r["item"]].append(r)
    design_reads = {d: [r for k in ms for r in reads[k]] for d, ms in groups["designs"].items()}
    nxt = {d: len(list((work / "orient").glob(f"{d}/*.json"))) for d in groups["designs"]}

    def task(design, n):
        def run():
            members = groups["designs"][design]
            key = members[n % len(members)]
            out, cost, usage = ask([Image.open(work / "items" / key / "front.png")], ORIENT_PROMPT, ORIENT_SCHEMA,
                                   a.model)
            r = {"item": key, "image": image_id(work, key), "model": a.model, "output": out, "cost_usd": cost,
                 "usage": usage}
            save_json(work / "orient" / design / f"{n:02d}.json", r)
            return r
        return run

    def more(design):
        rs = design_reads[design]
        ok = vote([r["output"]["text_direction"] for r in rs])[0]
        if (len(rs) >= 2 and ok) or len(rs) >= 3:
            return []
        nxt[design] += 1
        return [(task(design, nxt[design] - 1), lambda r, d=design: done(d, r))]

    def done(design, r):
        if r is None:
            return []
        design_reads[design].append(r)
        spent.append(r["cost_usd"])
        return more(design)

    run_queue([e for d in groups["designs"] for e in more(d)], a.jobs)
    designs, unsure = {}, []
    for d, rs in design_reads.items():
        ok, v, _ = vote([r["output"]["text_direction"] for r in rs])
        if not ok:
            unsure.append(f"{d} ({', '.join(r['output']['text_direction'] for r in rs)})")
        designs[d] = {"members": groups["designs"][d], "orientation": json.loads(v) if ok else None}
    print(f"spent ${sum(spent):.4f} on orientation reads this run")
    lines = orientation_report(work, designs)
    print(*lines, sep="\n")
    if unsure:
        print("UNSURE: readers disagree on which way the text runs on " + "; ".join(unsure)
              + ". Open one crop of each and turn it with `rotate_items` if it isn't upright.")
    if lines or unsure:
        print("Turn the items, then run `crop && group && orient` again until no ORIENTATION lines are left; only "
              "changed crops are read again. Write `kinds` only after that, from the upright contact sheets and crops: "
              "every position in a description is a position on the upright item.")
    else:
        print("All designs read upright. Write `kinds` from the upright contact sheets and crops.")


def orientation_report(work, designs):
    """Sideways items per page and direction, as r<row>c<col>, or r<row> when the whole row is.
    Items from image files are listed by name."""
    items = {i["key"]: i for i in load_json(work / "items.json")}
    flagged, named, kinds = defaultdict(set), defaultdict(list), defaultdict(set)
    for v in designs.values():
        if v.get("orientation") in TURN:
            read_as = [v["kind"]] if v.get("kind") else v.get("votes", {}).get("kind", [])
            read_as = [k for k in read_as if k]
            for k in v["members"]:
                if "row" in items[k]:
                    where = (items[k]["file"], items[k]["page"], v["orientation"])
                    flagged[where].add((items[k]["row"], items[k]["col"]))
                else:
                    where = v["orientation"]
                    named[where].append(items[k]["label"])
                kinds[where].update(read_as)
    lines = [f"ORIENTATION item files: readers see the text running {d} on {len(names)} items: {' '.join(sorted(names))}. "
             f"Turn them a further {TURN[d]} degrees clockwise (`rotate_items`)." + read_as_text(kinds[d])
             for d, names in sorted(named.items())]
    for (file, page, d), cells in sorted(flagged.items()):
        row_len = Counter(i["row"] for i in items.values() if i["file"] == file and i["page"] == page)
        labels = []
        for row in sorted({r for r, _ in cells}):
            cols = sorted(c for r, c in cells if r == row)
            labels += [f"r{row}"] if len(cols) == row_len[row] else [f"r{row}c{c}" for c in cols]
        lines.append(f"ORIENTATION {file} page {page}: readers see the text running {d} on {len(cells)} items: "
                     f"{' '.join(labels)}. Turn them a further {TURN[d]} degrees clockwise (`rotate` / `rotate_items`)."
                     + read_as_text(kinds[(file, page, d)]))
    return lines


def noted(mismatch):
    return (mismatch or "").strip(" \"'.").lower() not in ("", "none")


def mismatched_kinds(reads):
    """Kinds that most of their reads say are described wrongly, once at least four reads chose them."""
    c = defaultdict(lambda: [0, 0])
    for rs in reads.values():
        for r in rs:
            k = r["output"]["kind"]
            c[k][0] += noted(r["output"].get("mismatch"))
            c[k][1] += 1
    return {k for k, (n, t) in c.items() if k != "other" and t >= 4 and n * 2 > t}


def component_reads(a, work, cfg, spent):
    """Queue entries that read every design until every value has a majority. A design gets one
    read first; one read sideways gets a second and no more, so the bulk of its reading waits until
    it is turned, while a component no turn makes upright still has two reads to vote with."""
    groups = load_json(work / "groups.json")
    own = own_backs(groups)
    overrides = cfg.get("overrides", {})
    index = read_index(work, cfg)
    reads = {d: design_reads(index, ms) for d, ms in groups["designs"].items() if not a.designs or d in a.designs}
    nxt = {d: len(list((work / "reads" / d).glob("*.json"))) for d in reads}
    # The kind most reads of the current crop chose, by any model: it decides which model reads next.
    guess = {d: Counter(r["output"]["kind"] for r in map(load_json, (work / "reads" / d).glob("*.json"))
                        if r.get("image") == image_id(work, r["item"])) for d in reads}
    busy, failed = Counter(), Counter()

    def task(design, n):
        model = (kind_reader(cfg, guess[design].most_common(1)[0][0]) if guess[design] else None) or a.model

        def run():
            members = groups["designs"][design]
            key = members[n % len(members)]
            d = work / "items" / key
            front = Image.open(d / "front.png")
            imgs = [front] + ([Image.open(d / "back.png")] if (d / "back.png").exists() else [])
            own_back = len(imgs) == 2 and design in own
            rows, cols, parts = tiles(front)
            layer = load_json(d / "layer.json", {})
            out, cost, usage = ask(imgs + parts, reader_prompt(cfg, len(imgs) == 2, own_back, (rows, cols), layer),
                                   reader_schema(cfg, own_back), model)
            r = {"item": key, "image": image_id(work, key), "kind_def": kind_hashes(cfg).get(out["kind"]),
                 "model": model, "output": out, "cost_usd": cost, "usage": usage}
            save_json(work / "reads" / design / f"{n:02d}.json", r)
            return r
        return run

    def done(design, r):
        busy[design] -= 1
        if r is None:
            failed[design] += 1
        else:
            guess[design][r["output"]["kind"]] += 1
            if kind_reader(cfg, r["output"]["kind"]) in (None, r["model"]):
                reads[design].append(r)
            spent.append(r["cost_usd"])
        return more(design)

    def more(design):
        rs = reads[design]
        ov = overrides.get(design, {}).get("set", {})
        upright = any(overrides.get(k, {}).get("set", {}).get("orientation") == "upright"
                      for k in [design] + groups["designs"][design])
        sideways = orientation(rs) and not upright
        if (busy[design] or failed[design] >= 2 or len(rs) >= a.max_reads or (sideways and len(rs) >= a.reads)
                or nxt[design] >= 3 * a.max_reads):
            return []
        if rs and not ov.get("kind") and Counter(r["output"]["kind"] for r in rs).most_common(1)[0][0] in mismatched_kinds(reads):
            return []
        if not rs:
            need = 1
        elif len(rs) < a.reads:
            need = a.reads - len(rs)
        else:
            vals, unsettled, text_ok = resolve(cfg, rs, ov.get("kind"), design_ocr(work, groups["designs"][design]),
                                               design_layer(work, groups["designs"][design]))
            # An entry one read alone lists gets one more read to be confirmed or dropped.
            dropped = any(k.startswith("dropped.") for k in vals.get("votes", {})) and len(rs) < 3
            need = 1 if unsettled or not text_ok or dropped else 0
        out = []
        for _ in range(need):
            busy[design] += 1
            nxt[design] += 1
            out.append((task(design, nxt[design] - 1), lambda r, d=design: done(d, r)))
        return out

    return [e for d in reads for e in more(d)]


def reread_note(work, cfg, only):
    """Says which designs are read again from the start because their kind was rewritten."""
    index, stale = read_index(work, cfg), Counter()
    for d, ms in load_json(work / "groups.json")["designs"].items():
        old = sorted((work / "reads" / d).glob("*.json"))
        if old and not design_reads(index, ms) and (not only or d in only):
            last = load_json(old[-1])
            if (work / "items" / last["item"]).exists() and last.get("image") == image_id(work, last["item"]):
                stale[last["output"]["kind"]] += 1
    for kind, n in stale.most_common():
        print(f"REREAD: {n} designs read as {kind} are read again from the start, because what readers are told "
              "about the kind changed (its name, description or fields). That costs as much as reading them the "
              "first time; rewrite a kind only when its values come out wrong, not for wording readers differ on.")


def cmd_read(a):
    work, cfg = Path(a.work), load_config(a)
    spent = []
    with ThreadPoolExecutor(a.jobs) as ex:
        list(ex.map(lambda k: item_ocr(work, k), [k for ms in load_json(work / "groups.json")["designs"].values()
                                                   for k in ms[:1] if (work / "items" / k).exists()]))
    queue = component_reads(a, work, cfg, spent)
    reread_note(work, cfg, a.designs)
    do_rules = bool(cfg.get("rules_regions")) and not a.designs
    if do_rules:
        queue += rules_reads(a, work, cfg, spent)
    print(f"reading with {a.jobs} parallel readers", flush=True)
    run_queue(queue, a.jobs)
    print(f"spent ${sum(spent):.4f} on reads this run")
    second_pass(a, work, cfg)
    page_reads(a, work, cfg)
    index = read_index(work, cfg)
    stopped = mismatched_kinds({d: design_reads(index, ms) for d, ms in load_json(work / "groups.json")["designs"].items()})
    if stopped:
        print(f"Reading stopped early for {', '.join(sorted(stopped))}: most of their reads say the description "
              "doesn't match the image (see DESCRIPTION below).")
    if do_rules:
        rules_report(a, work, cfg)
    sideways = orientation_report(work, build_resolved(work, cfg)[1])
    if sideways:
        print(*sideways, ORIENTATION_NEXT, sep="\n")
        return
    cmd_check(a)


# ---------------------------------------------------------------- second opinions
# Model calls that check the Haiku majority where more votes can't: a word looked at alone (spelling),
# the second model choosing between the versions readers split on (arbiter), the second model reading
# every design once and deciding where that read differs from the majority (second opinion), and the
# second model going over every rules page
# (audit). Each call is saved under work/calls/<step>/ with its cost, and kept while what it was shown
# stays the same.

def sig(*parts):
    return hashlib.sha1(json.dumps(parts, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:12]


def parallel(fn, jobs, n):
    if not jobs:
        return []
    with ThreadPoolExecutor(max(1, min(n, len(jobs)))) as ex:
        return list(ex.map(fn, jobs))


SPELL_PROMPT = ("This image shows one printed word, cut out of a page of a game. Spell it exactly as printed, letter by "
                "letter, even if it is misspelled: a later step looks for printing errors, so a corrected word is an "
                "error. In `word`, write the word with its capitals as printed and without punctuation around it. If "
                "the image doesn't show one whole word, write an empty `word`.")
SPELL_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["letters", "word"],
                "properties": {"letters": {"type": "string"}, "word": {"type": "string"}}}


def word_boxes(im):
    """Tesseract's words on an image with their boxes: [text, confidence, x0, y0, x1, y1]."""
    buf = io.BytesIO()
    im.convert("L").save(buf, "PNG")
    tsv = subprocess.run(["tesseract", "-", "-", "-l", OCR_LANGS, "--psm", "3", "tsv"], input=buf.getvalue(),
                         capture_output=True, env=os.environ | {"OMP_THREAD_LIMIT": "1"}, check=True).stdout.decode()
    out = []
    for line in tsv.splitlines()[1:]:
        c = line.split("\t")
        if len(c) == 12 and c[11].strip():
            x, y, w, h = map(int, c[6:10])
            out.append([c[11].strip(), float(c[10]), x, y, x + w, y + h])
    return out


def region_image(work, r):
    """A rules region at 400 dpi, turned upright, as `ocr_region` renders it."""
    box = r["box"]
    if max(box) > 1:
        w, h = Image.open(page_path(work, Path(r["file"]).stem, r["page"])).size
        box = [box[0] / w, box[1] / h, box[2] / w, box[3] / h]
    return rotate(render_page(r["file"], r["page"], 400, box), r.get("rotate", 0))


def region_words(work, rdir, key, r):
    p = rdir / "ocr" / f"{key}.json"
    words = load_json(p)
    if words is None:
        words = word_boxes(region_image(work, r).convert("L").point(lambda v: 255 if v > 160 else 0))
        save_json(p, words)
    return words


def item_image(work, key, side):
    """An item's front or back, enlarged as for `item_ocr`."""
    im = Image.open(work / "items" / key / f"{side}.png").convert("RGB")
    if max(im.size) < 2000:
        s = 2000 / max(im.size)
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    return im


def item_words(work, key, side):
    p = work / "items" / key / f"words_{side}.json"
    iid, cached = image_id(work, key), load_json(p, {})
    if cached.get("image") != iid:
        cached = {"image": iid, "words": word_boxes(item_image(work, key, side))}
        save_json(p, cached)
    return cached["words"]


def word_spans(text):
    return [(m.start(), m.end(), m.group()) for m in re.finditer(r"\S+", text or "")]


def similar_word(x, y):
    if x == y or len(x) < 4 or len(y) < 4:
        return False
    short, long = sorted((x, y), key=len)
    if len(long) - len(short) >= 3 and (long.startswith(short) or long.endswith(short)):
        return False  # half of a word split at a line end ("kracht" of "veer-kracht"), or two words run together
    return difflib.SequenceMatcher(None, x, y).ratio() >= 0.75


def spell_candidates(text, words, proofs=()):
    """Words of a transcription that Tesseract reads a letter or two differently, and words that
    proofreaders saw misspelled where the transcription has a corrected form: [(index in word_spans,
    Tesseract's word with its box)]. Tesseract never corrects, so a typo every reader corrected still
    shows up as such a pair; so does a letter Tesseract misreads, which the word image settles."""
    spans = word_spans(text)
    idx = [i for i, (_, _, t) in enumerate(spans) if bare(t).isalpha() and len(bare(t)) >= 4]
    a = [bare(spans[i][2]) for i in idx]
    # Neither half of a word broken at a line-end hyphen is a word of its own: its second half
    # ("mensies" of "di-mensies") would look like a misspelling of the whole word. Tesseract can put
    # a stray mark between the halves, so the last word with letters before it decides.
    def after_break(k):
        prev = next((p[0] for p in reversed(words[max(0, k - 3):k]) if re.search(r"[^\W\d_]", p[0])), "")
        return prev.endswith(("-", "‐"))
    ws = [w for k, w in enumerate(words) if w[1] >= 50 and bare(w[0]).isalpha() and len(bare(w[0])) >= 4
          and not w[0].endswith(("-", "‐")) and not after_break(k)]
    b = [bare(w[0]) for w in ws]
    pair, found = {}, {}
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            pair.update(zip(range(i1, i2), range(j1, j2)))
        elif op == "replace":
            # Pair each word with the most alike unpaired word of the block, in order.
            j0 = j1
            for i in range(i1, i2):
                best = max(range(j0, j2), key=lambda j: difflib.SequenceMatcher(None, a[i], b[j]).ratio(), default=None)
                if best is not None and similar_word(a[i], b[best]):
                    pair[i], found[idx[i]], j0 = best, ws[best], best + 1
    for p in {bare(m) for m in proofs} - set(a):
        for i in [i for i, x in enumerate(a) if similar_word(p, x)]:
            j = pair.get(i)
            if j is None:
                near = [j for j, y in enumerate(b) if y == p or similar_word(p, y)]
                j = near[0] if len(near) == 1 else None
            if j is not None:
                found.setdefault(idx[i], ws[j])
    return sorted(found.items())


def word_image(im, box):
    x0, y0, x1, y1 = box[2:]
    h = max(1, y1 - y0)
    crop = im.crop((max(0, x0 - h), max(0, y0 - h // 2), min(im.width, x1 + h), min(im.height, y1 + h // 2)))
    s = min(4.0, max(1.0, 100 / h))
    return crop.resize((round(crop.width * s), round(crop.height * s)), Image.LANCZOS)


def spell_word(a, work, im):
    """(spelling, image path) of the word in a word image: two reads by the reading model, and where
    they differ, the second model's read picks one of them. Spelling None if nothing settles it."""
    buf = io.BytesIO()
    im.save(buf, "PNG")
    path = work / "calls" / "spell" / f"{hashlib.sha1(buf.getvalue()).hexdigest()[:16]}.json"
    rec = load_json(path)
    if rec is None:
        rec, cost = {"reads": []}, 0.0
        try:
            for model in (a.model, a.model):
                out, c, _ = ask([im], SPELL_PROMPT, SPELL_SCHEMA, model)
                rec["reads"].append([model, out["word"].strip()])
                cost += c
            w1, w2 = (w for _, w in rec["reads"])
            word = w1 if bare(w1) == bare(w2) else None
            if word is None:
                out, c, _ = ask([im], SPELL_PROMPT, SPELL_SCHEMA, a.second_model, cache=False)
                rec["reads"].append([a.second_model, out["word"].strip()])
                cost += c
                word = next((w for w in (w1, w2) if bare(w) and bare(w) == bare(out["word"])), None)
        except RuntimeError as e:
            print(e, file=sys.stderr, flush=True)
            return None, None
        rec |= {"word": word, "cost_usd": cost}
        path.parent.mkdir(parents=True, exist_ok=True)
        im.save(path.with_suffix(".png"))
        save_json(path, rec)
    return rec["word"], str(path.with_suffix(".png"))


def respell(tok, word):
    """A token with its letters replaced by `word`, keeping the punctuation around it and its capitals."""
    lead, core, trail = re.match(r"^(\W*)(.*?)(\W*)$", tok).groups()
    if len(core) > 1 and core.isupper():
        word = word.upper()
    elif core[:1].isupper():
        word = word[:1].upper() + word[1:]
    elif core[:1].islower():
        word = word[:1].lower() + word[1:]
    return lead + word + trail


def spell_fixes(a, work, text, image, words, proofs=(), jobs=1, printed=frozenset()):
    """Words of `text` that the word image alone shows spelled otherwise, as [{start, end, was, now,
    image}], and the words it shows as transcribed. `image` is called only when there is a candidate.
    `printed`: words (bare) a trusted text layer prints; those are never respelled."""
    spans = word_spans(text)
    cands = [c for c in spell_candidates(text, words, proofs) if bare(spans[c[0]][2]) not in printed]
    if not cands:
        return [], set()
    im = image()
    got = parallel(lambda c: spell_word(a, work, word_image(im, c[1])), cands, jobs)
    fixes, confirmed = [], set()
    for (i, _), (word, img) in zip(cands, got):
        if not word:
            continue
        start, end, tok = spans[i]
        if bare(word) == bare(tok):
            confirmed.add(bare(tok))
        elif (re.fullmatch(r"[^\W\d_][\w'’-]*", word)
                and difflib.SequenceMatcher(None, bare(word), bare(tok)).ratio() >= 0.6):
            fixes.append({"start": start, "end": end, "was": tok, "now": respell(tok, word), "image": img})
    return fixes, confirmed


QUOTE_SWAPS = [("'", "’"), ("’", "'"), ("‘", "'"), ('"', "“"), ('"', "”"), ("“", '"'), ("”", '"')]


def layer_forms(text, layer, ocr=""):
    """Apostrophes, quotation marks and words broken at a line end as the PDF's text layer has them.
    Readers straighten curly quotes and keep the hyphen of a word they join across a line end
    ("beleids-makers"), and neither changes the words that let Tesseract settle a read. Where the
    text layer lacks the word (no layer, or one in scattered letters), Tesseract's reading gives the
    quotes only: it doesn't straighten them, but it keeps line-end hyphens, so it can't say which
    words are joined."""
    if not text:
        return text
    have = set((layer or "").split())
    cores = {re.sub(r"^\W+|\W+$", "", w) for w in have}
    seen = set((ocr or "").split())

    def requote(tok, words):
        for a, b in QUOTE_SWAPS:
            for cand in (tok.replace(a, b), tok.replace(a, b, 1), tok[::-1].replace(a, b, 1)[::-1]):
                if cand != tok and cand in words:
                    return cand
        return None

    def fix(m):
        tok = m.group()
        if tok in have:
            return tok
        cand = requote(tok, have)
        if cand:
            return cand
        lead, core, trail = re.match(r"^(\W*)(.*?)(\W*)$", tok).groups()
        if "-" in core and core not in cores and core.replace("-", "") in cores:
            return lead + core.replace("-", "") + trail
        if tok in seen:
            return tok
        return requote(tok, seen) or tok
    return re.sub(r"\S+", fix, text)


def apply_fixes(text, fixes):
    for f in sorted(fixes, key=lambda f: -f["start"]):
        if text and text[f["start"]:f["end"]] == f["was"]:
            text = text[:f["start"]] + f["now"] + text[f["end"]:]
    return text


def disputes_of(cfg, vals, unsettled):
    """What the readers of a design still split on once its kind is settled: title, fields, passages."""
    if "kind" in unsettled or vals.get("kind") in (None, "other"):
        return []
    kdef = next((k for k in cfg["kinds"] if k["id"] == vals["kind"]), {"fields": []})
    ftype = {f"fields.{f['name']}": field_schema(f) for f in kdef.get("fields", [])}
    votes, out = vals.get("votes", {}), []
    for u in unsettled:
        if u == "title":
            out.append({"attr": "title", "versions": votes.get("title", []), "schema": {"type": ["string", "null"]}})
        elif u in ftype:
            out.append({"attr": u, "versions": votes.get(u, []), "schema": ftype[u]})
    for side in ("text", "back"):
        for span in votes.get(side) or []:
            out.append({"attr": side, "kept": span["kept"], "versions": [span["kept"]] + span["alternatives"],
                        "schema": {"type": "string"}})
    return out


ARBITER_PROMPT = """{images} Independent readers transcribed it and disagree on the values below. For each,
look closely at the image and give the value exactly as printed: letter by letter, with typos and spelling as
printed (never correct them){how}. Use one of the readers' versions when one is right; otherwise give what the
image shows. Set sure to false when the image doesn't settle it.
{about}
Disputed values:
{disputes}"""
WHAT = {"title": "the printed name (title)", "text": "this passage, with the words around it",
        "back": "this passage of the back, with the words around it"}


def arbiter_call(a, path, imgs, images_text, about, disputes, how=""):
    """One call of the second model on a list of disputes, saved with the signature of the disputes."""
    lines = [f"d{n}: {x.get('what') or WHAT.get(x['attr'], 'field `' + x['attr'][7:] + '`')}. Versions: "
             + " | ".join(json.dumps(v, ensure_ascii=False) for v in x["versions"]) for n, x in enumerate(disputes, 1)]
    schema = {"type": "object", "additionalProperties": False, "required": [f"d{n}" for n in range(1, len(disputes) + 1)],
              "properties": {f"d{n}": {"type": "object", "additionalProperties": False, "required": ["value", "sure", "why"],
                                       "properties": {"value": x["schema"], "sure": {"type": "boolean"},
                                                      "why": {"type": "string"}}}
                             for n, x in enumerate(disputes, 1)}}
    prompt = ARBITER_PROMPT.format(images=images_text, how=how, about=about, disputes="\n".join(lines))
    try:
        out, cost, usage = ask(imgs, prompt, schema, a.second_model, cache=False)
    except RuntimeError as e:
        print(e, file=sys.stderr, flush=True)
        return
    save_json(path, {"sig": sig(disputes), "model": a.second_model, "disputes": disputes, "output": out,
                     "cost_usd": cost, "usage": usage})


def arbitrate_design(a, work, cfg, design, members, kind, disputes, step="arbiter"):
    path = work / "calls" / step / f"{design}.json"
    if (load_json(path) or {}).get("sig") == sig(disputes):
        return
    d = work / "items" / members[0]
    front = Image.open(d / "front.png")
    imgs = [front] + ([Image.open(d / "back.png")] if (d / "back.png").exists() else [])
    rows, cols, parts = tiles(front)
    text = "Image 1 is the front of ONE printed game component" + (", image 2 its back." if len(imgs) == 2 else ".")
    if parts:
        text += (f" Images {len(imgs) + 1} to {len(imgs) + len(parts)} are the same front cut into {rows} rows of "
                 f"{cols} tiles at higher resolution, row by row from the top left.")
    kdef = next(k for k in cfg["kinds"] if k["id"] == kind)
    names = {x["attr"][7:] for x in disputes if x["attr"].startswith("fields.")}
    about = f"\nThe component is a {kdef['name']}: {kdef.get('description', '')}\n" + "".join(
        f"- field `{f['name']}` ({f['type']}): {f['description']}"
        + (f" Allowed values: {', '.join(f['enum_values'])}." if f["type"] == "enum" else "") + "\n"
        for f in kdef.get("fields", []) if f["name"] in names)
    arbiter_call(a, path, imgs + parts, text, about, disputes, ", and for a field, as its description says to read it")


def fit_passage(v, kept, before, after):
    """The arbiter's passage without words it added from around it: words at its start or end that the
    text already has just before or after the passage, where the passage itself starts or ends
    otherwise."""
    vt, kt = (v or "").split(), kept.split()
    if not kt:
        return v
    head = next((k for k in range(min(len(before), len(vt) - 1), 0, -1)
                 if vt[:k] == before[-k:] and vt[k] == kt[0] and vt[0] != kt[0]), 0)
    tail = next((k for k in range(min(len(after), len(vt) - head - 1), 0, -1)
                 if vt[-k:] == after[:k] and vt[-k - 1] == kt[-1] and vt[-1] != kt[-1]), 0)
    return " ".join(vt[head:len(vt) - tail]) if head or tail else v


def apply_arbiter(path, vals, unsettled, text_ok, disputes):
    """Values the arbiter was sure of replace the split vote; the others stay open. vals["arbiter"]
    lists the decisions with the number of their dispute."""
    rec = load_json(path)
    if not disputes or not rec or rec.get("sig") != sig(disputes):
        return vals, unsettled, text_ok
    decided, open_text = [], False
    for n, x in enumerate(disputes, 1):
        o = rec["output"].get(f"d{n}") or {}
        v = o.get("value")
        if not o.get("sure"):
            open_text |= x["attr"] in ("text", "back")
            continue
        if x["attr"] in ("text", "back") and not x["kept"] and not vals.get(x["attr"]):
            vals[x["attr"]] = v
        elif x["attr"] in ("text", "back"):
            text = vals.get(x["attr"]) or ""
            m = re.search(r"\s+".join(map(re.escape, x["kept"].split())), text) if x["kept"].strip() else None
            if not m:
                open_text = True
                continue
            v = fit_passage(v, x["kept"], text[:m.start()].split(), text[m.end():].split())
            vals[x["attr"]] = text[:m.start()] + v + text[m.end():]
        elif x["attr"] == "title":
            vals["title"] = v
        else:
            vals.setdefault("fields", {})[x["attr"][7:]] = v
        unsettled = [u for u in unsettled if u != x["attr"]]
        decided.append({"n": n, "attr": x["attr"], "value": v, "why": o.get("why", ""),
                        "kept": x.get("second", False) and v == x["versions"][0]})
    vals["arbiter"] = vals.get("arbiter", []) + decided
    return vals, unsettled, text_ok or not open_text


def resolve_design(work, cfg, design, members, reads, kind=None, spelling=True, opinions=True):
    """`resolve`, then the arbiter's decisions, the spelling the word images showed and, where the
    second opinion differs, the second model's decisions."""
    vals, unsettled, text_ok = resolve(cfg, reads, kind, design_ocr(work, members), design_layer(work, members))
    disputes = disputes_of(cfg, vals, unsettled)
    vals, unsettled, text_ok = apply_arbiter(work / "calls" / "arbiter" / f"{design}.json", vals, unsettled, text_ok,
                                             disputes)
    layer = load_json(work / "items" / members[0] / "layer.json", {})
    ocr = load_json(work / "items" / members[0] / "ocr.json", {}).get("text", "")
    for attr, side in (("title", "front"), ("text", "front"), ("back", "back")):
        vals[attr] = layer_forms(vals.get(attr), layer.get(side), ocr)
    if spelling:
        rec = load_json(work / "spell" / f"{design}.json")
        if rec and rec.get("sig") == sig(vals.get("title"), vals.get("text"), vals.get("back")):
            for attr in ("title", "text", "back"):
                vals[attr] = apply_fixes(vals.get(attr), rec.get(attr, []))
            vals["spelled"] = [f for attr in ("title", "text", "back") for f in rec.get(attr, [])]
        if opinions:
            disputes = opinion_disputes(work, cfg, design, members, vals, unsettled)
            vals, unsettled, text_ok = apply_arbiter(work / "calls" / "opinion" / f"{design}.json", vals, unsettled,
                                                     text_ok, disputes)
    return vals, unsettled, text_ok


def spell_design(a, work, groups, own, design, vals, reads):
    members = groups["designs"][design]
    s = sig(vals.get("title"), vals.get("text"), vals.get("back"))
    path = work / "spell" / f"{design}.json"
    if (load_json(path) or {}).get("sig") == s:
        return
    key = members[0]
    proofs = [w for r in reads for w in r["output"].get("misspelled") or []]
    title = vals.get("title") or ""
    front = f"{title}\n{vals.get('text') or ''}"
    layer = design_layer(work, members)

    def printed(side, text):
        """The bare words of the side's text layer where it is trusted for this text: what it prints
        is printed, so the word images never respell them."""
        seen = design_ocr(work, members) | ocr_wordset(text)
        trusted = layer_fit(text, layer.get(side), seen)[1]
        return frozenset(bare(w) for w in layer_join(layer.get(side) or "").split()) if trusted else frozenset()
    fx, _ = spell_fixes(a, work, front, lambda: item_image(work, key, "front"), item_words(work, key, "front"), proofs,
                        printed=printed("front", vals.get("text")))
    rec = {"sig": s, "title": [f for f in fx if f["end"] <= len(title)],
           "text": [f | {"start": f["start"] - len(title) - 1, "end": f["end"] - len(title) - 1}
                    for f in fx if f["start"] > len(title)]}
    if vals.get("back") and design in own and (work / "items" / key / "back.png").exists():
        rec["back"], _ = spell_fixes(a, work, vals["back"], lambda: item_image(work, key, "back"),
                                     item_words(work, key, "back"), proofs, printed=printed("back", vals.get("back")))
    save_json(path, rec)


PAGE_READ_NOTE = ("PAGE READ lines: the strongest model read these fields once more with the whole page in view, "
                  "each piece among its neighbours, and its value is used where it differs from the readers of the "
                  "single cut-out item, except where it marks the piece partly hidden: there the item readers' value "
                  "stands. Nothing to do for these, unless a crop shows plainly that the value used is wrong: then "
                  "override it. Open the page, not only the crop, before you overrule a line marked (partly hidden).")
SECOND_NOTE = ("SECOND OPINION lines: the second model ({model}) read every design once, and where its read differs "
               "from the majority it looked again at the image and decided (ARBITER lines). These lines are what it "
               "could not settle, and designs it read as another kind. Answer every one: open the crop, and override "
               "the value where the image shows the second model is right; where the majority is right, leave it. "
               "Where many designs of a kind differ the same way, the readers share a mistake: rewrite the kind's "
               "description where it misleads them, or set {q}\"reader\": \"{model}\"{q} on the kind so that every "
               "design of it is read by the second model, then run {q}read{q}.")


WHOLE_TEXT = {"text": "the whole text of the front: every printed word and number except the title, each as often as "
                      "it is printed (a name printed a second time, as upside down at the bottom, is written once "
                      "here, the other print being the title; a number in two corners is written twice), lines "
                      "joined with ' / '",
              "back": "the whole text of the back, each word and number as often as it is printed, lines joined "
                      "with ' / '"}


def passage_disputes(side, mine, theirs, most=6, whole=40):
    """The passages where two transcriptions differ, each with two words around it, as disputes; a
    difference only in the ' / ' between lines doesn't count. A text of up to `whole` words, or with
    more than `most` such passages, is one dispute as a whole: a passage cut out of a short text, where
    the same words come twice, is hard to judge."""
    a, b = tokens(mine), tokens(theirs)
    words = lambda seq: [t for t in seq if t not in ("/", "\n")]
    spans = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        # A word broken at a line end ("me- vrouw", "me- / vrouw") against the same word whole is no
        # difference in what is printed.
        joined = lambda seq: re.sub(r"(\w)- (?=\w)", r"\1", " ".join(words(seq)))
        if op == "equal" or words(a[i1:i2]) == words(b[j1:j2]) or joined(a[max(i1 - 1, 0):i2 + 1]) == joined(b[max(j1 - 1, 0):j2 + 1]):
            continue
        if spans and i1 - spans[-1][1] <= 4:
            spans[-1][1], spans[-1][3] = i2, j2
        else:
            spans.append([i1, i2, j1, j2])
    if spans and (len(words(a)) <= whole or len(spans) > most):
        return [{"attr": side, "kept": mine or "", "versions": [mine or "", theirs or ""],
                 "schema": {"type": "string"}, "what": WHOLE_TEXT[side]}]
    out = []
    for i1, i2, j1, j2 in spans:
        lo, hi = max(i1 - 2, 0), i2 + 2
        kept = " ".join(a[lo:hi])
        out.append({"attr": side, "kept": kept, "versions": [kept, " ".join(a[lo:i1] + b[j1:j2] + a[i2:hi])],
                    "schema": {"type": "string"}})
    return out


def opinion_disputes(work, cfg, design, members, vals, unsettled):
    """Where the second model's read of a design differs from its resolved values, as disputes for the
    arbiter: the title, each field and each passage of the text. Values still unsettled are left out."""
    rec = load_json(work / "calls" / "second" / f"{design}.json")
    if (not rec or "kind" in unsettled or rec["output"]["kind"] != vals.get("kind")
            or rec.get("sig") != sig(image_id(work, members[0]), kind_hashes(cfg).get(vals.get("kind")), rec.get("model"))):
        return []
    out = clean(rec["output"])
    layer = load_json(work / "items" / members[0] / "layer.json", {})
    ocr = load_json(work / "items" / members[0] / "ocr.json", {}).get("text", "")
    norm = lambda x: None if x is None else re.sub(r"\s+", " ", str(x)).strip()
    disputes = []
    title = layer_forms(out.get("title"), layer.get("front"), ocr)
    if "title" not in unsettled and norm(vals.get("title")) != norm(title):
        disputes.append({"attr": "title", "versions": [vals.get("title"), title], "schema": {"type": ["string", "null"]}})
    theirs = out["fields"].get(vals["kind"]) or {}
    kdef = next(k for k in cfg["kinds"] if k["id"] == vals["kind"])
    for f in kdef.get("fields", []):
        x, y = (vals.get("fields") or {}).get(f["name"]), theirs.get(f["name"])
        if f["type"] == "list":
            same = sorted(map(entry_key, x or [])) == sorted(map(entry_key, y or []))
        else:
            same = norm(x) == norm(y)
        if not same and f"fields.{f['name']}" not in unsettled:
            disputes.append({"attr": f"fields.{f['name']}", "versions": [x, y], "schema": field_schema(f)})
    # A layer word counts as printed where Tesseract or a model reader saw it: Tesseract misses text
    # on coloured or pictured backgrounds, and a reader alone vouches for what it transcribed.
    seen = design_ocr(work, members) | ocr_wordset(out.get("text"), out.get("back_text"), vals.get("text"), vals.get("back"))
    title_words = frozenset(re.findall(r"[^\W_]+", (vals.get("title") or "").casefold()))
    text = layer_fit(out.get("text"), layer.get("front"), seen, title_words)[0]
    disputes += passage_disputes("text", vals.get("text"), layer_forms(text, layer.get("front"), ocr))
    if "back_text" in out:
        back = layer_fit(out["back_text"], layer.get("back"), seen)[0]
        disputes += passage_disputes("back", vals.get("back"), layer_forms(back, layer.get("back"), ocr))
    return [x | {"second": True} for x in disputes]


def short(v, n=160):
    v = json.dumps(v, ensure_ascii=False)
    return v if len(v) <= n else v[:n] + '..."'


def layer_settled(work, cfg, members, v):
    """Whether a trusted text layer already settles what a second model's read would check on this
    design: it has text, every side with text is fitted to a trusted layer, every printed `string` or
    `list` field's words are in that layer, and every token with a digit in the text or those fields
    (a code, a number, a link to another card) is printed as such in the layer ("5€" is not "5C").
    Fields that name pictures, colours or counts are not printed as words; where the readers share a
    mistake on those, it is on designs without a usable layer (photos, image-only PDFs), which keep
    their second read."""
    if not v.get("text"):
        return False
    layer = design_layer(work, members)
    seen = design_ocr(work, members) | ocr_wordset(v.get("text"), v.get("back"))
    for attr, side in (("text", "front"), ("back", "back")):
        if v.get(attr) and not layer_fit(v[attr], layer.get(side), seen)[1]:
            return False
    both = layer_join(layer.get("front") or "") + "\n" + layer_join(layer.get("back") or "")
    printed = ocr_wordset(both)
    whole = lambda s: {t.strip(".,;:!?()[]\"'“”‘’").casefold() for t in re.findall(r"\S+", s or "")}
    tokens = whole(both)
    numbered = lambda s: {t for t in whole(s) if re.search(r"\d", t)}
    if numbered(v.get("text")) - tokens or numbered(v.get("back")) - tokens:
        return False
    kdef = next((k for k in cfg["kinds"] if k["id"] == v.get("kind")), {"fields": []})
    for f in kdef.get("fields", []):
        x = (v.get("fields") or {}).get(f["name"])
        values = ([str(e) for e in x] if f["type"] == "list" and isinstance(x, list)
                  else [str(x)] if f["type"] == "string" and x else [])
        for s in values:
            if not ocr_wordset(s) <= printed or numbered(s) - tokens:
                return False
    return True


def second_opinions(a, work, cfg, groups, designs, reads):
    """The second model reads every design whose kind is settled once, unless a trusted text layer
    already settles it (`layer_settled`); where that read differs from the majority, it decides from
    the image as the arbiter does for a split. Readers of one model share mistakes (a symbol they all
    misname, a value they all take from the wrong place, a line they all skip) that voting can't see;
    a model that reads differently can."""
    own, hashes, overrides = own_backs(groups), kind_hashes(cfg), cfg.get("overrides", {})
    ready = [d for d, v in designs.items() if "kind" not in v["unsettled"] and v.get("kind") in hashes
             and v["kind"] != "other" and kind_reader(cfg, v["kind"]) in (None, a.model)]
    settled = [d for d in ready if layer_settled(work, cfg, groups["designs"][d], designs[d])]
    picks = [d for d in ready if d not in settled]

    def one(design):
        key = groups["designs"][design][0]
        path = work / "calls" / "second" / f"{design}.json"
        s = sig(image_id(work, key), hashes.get(designs[design]["kind"]), a.second_model)
        rec = load_json(path)
        if rec and rec.get("sig") == s:
            return rec
        d = work / "items" / key
        front = Image.open(d / "front.png")
        imgs = [front] + ([Image.open(d / "back.png")] if (d / "back.png").exists() else [])
        own_back = len(imgs) == 2 and design in own
        rows, cols, parts = tiles(front)
        prompt = reader_prompt(cfg, len(imgs) == 2, own_back, (rows, cols), load_json(d / "layer.json", {}))
        try:
            out, cost, usage = ask(imgs + parts, prompt, reader_schema(cfg, own_back), a.second_model, cache=False)
        except RuntimeError as e:
            print(e, file=sys.stderr, flush=True)
            return None
        rec = {"sig": s, "item": key, "model": a.second_model, "output": out, "cost_usd": cost, "usage": usage}
        save_json(path, rec)
        return rec

    report, jobs = [], []
    for design, rec in zip(picks, parallel(one, picks, a.jobs)):
        ms = groups["designs"][design]
        image = str(work / "items" / ms[0] / "front.png")
        if not rec:
            continue
        if rec["output"]["kind"] != designs[design]["kind"]:
            report.append({"design": design, "kind": designs[design]["kind"], "image": image,
                           "diffs": [f"kind: majority {designs[design]['kind']}, {a.second_model} {rec['output']['kind']}"]})
            continue
        kind = overrides.get(design, {}).get("set", {}).get("kind")
        vals, unsettled, _ = resolve_design(work, cfg, design, ms, reads[design], kind, opinions=False)
        disputes = opinion_disputes(work, cfg, design, ms, vals, unsettled)
        if disputes:
            jobs.append((design, ms, vals["kind"], disputes))
    parallel(lambda j: arbitrate_design(a, work, cfg, *j, step="opinion"), jobs, a.jobs)
    for design, ms, kind, disputes in jobs:
        rec = load_json(work / "calls" / "opinion" / f"{design}.json") or {}
        got = rec.get("output", {}) if rec.get("sig") == sig(disputes) else {}
        open_ = [x for n, x in enumerate(disputes, 1) if not (got.get(f"d{n}") or {}).get("sure")]
        if open_:
            report.append({"design": design, "kind": kind, "image": str(work / "items" / ms[0] / "front.png"),
                           "diffs": [f"{x['attr']}: majority {short(x['versions'][0])}, {a.second_model} {short(x['versions'][1])}"
                                     for x in open_]})
    save_json(work / "second.json", {"model": a.second_model, "checked": picks, "layer_settled": settled,
                                     "differ": report})
    print(f"second opinions: {len(picks)} designs read by {a.second_model}; {len(settled)} settled by the text layer, not read again")


def second_pass(a, work, cfg):
    """After the reading: the arbiter on what readers still split on, the word images on spelling, and
    the second opinions. Designs read sideways, or of a kind most readers say is described wrongly,
    are left to the agent: their reads need fixing first."""
    groups = load_json(work / "groups.json")
    index, overrides, own = read_index(work, cfg), cfg.get("overrides", {}), own_backs(groups)
    reads = {d: design_reads(index, ms) for d, ms in groups["designs"].items()}
    stopped = mismatched_kinds(reads)
    before = total_cost(work)
    todo, jobs = [], []
    for d, ms in groups["designs"].items():
        if not reads[d] or orientation(reads[d]):
            continue
        kind = overrides.get(d, {}).get("set", {}).get("kind")
        vals, unsettled, _ = resolve(cfg, reads[d], kind, design_ocr(work, ms), design_layer(work, ms))
        if vals.get("kind") in stopped:
            continue
        todo.append((d, ms, kind))
        disputes = disputes_of(cfg, vals, unsettled)
        if disputes:
            jobs.append((d, ms, vals["kind"], disputes))
    parallel(lambda j: arbitrate_design(a, work, cfg, *j), jobs, a.jobs)

    def spell(job):
        d, ms, kind = job
        vals, _, _ = resolve_design(work, cfg, d, ms, reads[d], kind, spelling=False)
        spell_design(a, work, groups, own, d, vals, reads[d])
    parallel(spell, todo, a.jobs)
    second_opinions(a, work, cfg, groups, build_resolved(work, cfg)[1], reads)
    print(f"spent ${total_cost(work) - before:.4f} on the arbiter ({len(jobs)} designs), word images and second opinions")


def rules_second_pass(a, work, rdir, key, r, crop, text, unresolved, proofs, spelling=True):
    """A region's passages without a majority go to the arbiter; then the words that Tesseract or the
    proofreaders see spelled otherwise are looked at alone. Returns (text, passages still unresolved,
    spelling fixes, words the word images confirmed as transcribed)."""
    if unresolved:
        disputes = [{"attr": "text", "kept": u["kept"], "versions": [u["kept"]] + u["alternatives"],
                     "schema": {"type": "string"}} for u in unresolved]
        path = work / "calls" / "rules_arbiter" / f"{key}.json"
        if (load_json(path) or {}).get("sig") != sig(disputes):
            arbiter_call(a, path, [enlarge(crop)], "Image 1 is one region of a game's rulebook.", "", disputes)
        vals, _, _ = apply_arbiter(path, {"text": text}, ["text"], False, disputes)
        text = vals["text"]
        done = {x["n"] for x in vals.get("arbiter", [])}
        unresolved = [u for n, u in enumerate(unresolved, 1) if n not in done]
    if not spelling:
        return text, unresolved, [], set()
    path = rdir / "spell" / f"{key}.json"
    rec = load_json(path)
    if not rec or rec.get("sig") != sig(text, proofs):
        fixes, confirmed = spell_fixes(a, work, text, lambda: region_image(work, r), region_words(work, rdir, key, r),
                                       proofs, a.jobs)
        rec = {"sig": sig(text, proofs), "fixes": fixes, "confirmed": sorted(confirmed)}
        save_json(path, rec)
    return apply_fixes(text, rec["fixes"]), unresolved, rec["fixes"], set(rec["confirmed"])


AUDIT_PROMPT = """The images show one page of a game's rulebook{how}. Blue numbered boxes mark the regions whose text
was transcribed into the rules; grey boxes mark parts left out on purpose. The page's transcription follows.

Go through the page from top to bottom and list every block of printed text on it: each heading, paragraph, list,
table, caption, form, sidebar or box, also those outside every box. For each, give its first five or six words
exactly as printed, and its status:
- "in": the transcription has it, once.
- "missing": the transcription doesn't have it.
- "twice": the transcription has it more than once.
- "left_out": it belongs out of the rules: text inside a picture (a pictured card, token, board or sheet), a page
  number, a running header or footer, a cover's title, a table of contents, credits or a copyright notice, or
  instructions for printing, cutting or assembling the material.
Judge from the page and the transcription only. A block that is none of the left-out sorts and that the
transcription doesn't have is "missing", even when a grey box covers it.

Left out on purpose on this page: {excluded}

Transcription of this page:
<<<
{text}
>>>"""
AUDIT_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["blocks"], "properties": {"blocks": {
    "type": "array", "items": {"type": "object", "additionalProperties": False,
                               "required": ["first_words", "status", "why"],
                               "properties": {"first_words": {"type": "string"},
                                              "status": {"enum": ["in", "missing", "twice", "left_out"]},
                                              "why": {"type": "string"}}}}}}


def audit_pages(cfg):
    """Every page of a PDF that has rules regions, except component pages without regions: a rules
    page left out entirely is audited too."""
    regions = cfg.get("rules_regions", [])
    comp = ({(L.get("file"), L.get("page")) for L in cfg.get("layouts", [])}
            | {(L.get("file"), L.get("back_page")) for L in cfg.get("layouts", []) if L.get("back_page")})
    with_regions = {(r["file"], r["page"]) for r in regions}
    files = list(dict.fromkeys(r["file"] for r in regions if str(r["file"]).lower().endswith(".pdf")))
    return [(f, p) for f in files for p in range(1, pdf_pages(f)[0] + 1) if (f, p) in with_regions or (f, p) not in comp]


def ngram_count(first, toks):
    """How often the start of a block is in the rules text, by its first words; None if too short to tell."""
    w = layer_tokens(first)[:6]
    n = min(4, len(w))
    if n < 3:
        return None
    grams = Counter(tuple(toks[i:i + n]) for i in range(len(toks) - n + 1))
    return max(grams[tuple(w[i:i + n])] for i in range(len(w) - n + 1))


def audit_page(a, work, cfg, file, page):
    stem = Path(file).stem
    full = Image.open(page_path(work, stem, page)).convert("RGB")
    regions = [(i, r) for i, r in enumerate(cfg.get("rules_regions", [])) if r["file"] == file and r["page"] == page]
    excluded = [x for x in cfg.get("rules_excluded", []) if x["file"] == file and x["page"] == page]
    texts = [(work / "rules" / f"region_{i:02d}.txt").read_text().strip() for i, _ in regions]
    path = work / "calls" / "audit" / f"{stem}_p{page}.json"
    s = sig(image_id_of(page_path(work, stem, page)), [r for _, r in regions], excluded, texts)
    rec = load_json(path)
    if not rec or rec.get("sig") != s:
        draw, lw = ImageDraw.Draw(full), max(4, full.width // 300)
        for x in excluded:
            if x.get("box"):
                draw.rectangle(region_box(x["box"], full.size), outline=(150, 150, 150), width=lw)
        for i, r in regions:
            b = region_box(r["box"], full.size)
            draw.rectangle(b, outline=(0, 80, 255), width=lw)
            draw.text((b[0] + lw * 2, b[1] + lw * 2), str(i), fill=(0, 80, 255), font_size=full.width // 40)
        w, h = full.size
        if h >= w:
            halves = [full.crop((0, 0, w, int(h * 0.54))), full.crop((0, int(h * 0.46), w, h))]
            how = ", in two overlapping halves, top then bottom"
        else:
            halves = [full.crop((0, 0, int(w * 0.54), h)), full.crop((int(w * 0.46), 0, w, h))]
            how = ", in two overlapping halves, left then right"
        small = full.copy()
        small.thumbnail((PREVIEW_SIDE, PREVIEW_SIDE))
        (work / "audit").mkdir(exist_ok=True)
        small.save(work / "audit" / f"{stem}_p{page}.png")
        ex = "; ".join(f"{'the whole page' if not x.get('box') else 'a grey box'}: {x.get('reason', '')}" for x in excluded) or "nothing"
        text = "\n\n".join(f"[region {i}]\n{t}" for (i, _), t in zip(regions, texts)) or "(nothing from this page)"
        try:
            out, cost, usage = ask(halves, AUDIT_PROMPT.format(how=how, excluded=ex, text=text[:20000]), AUDIT_SCHEMA,
                                   a.second_model, cache=False)
        except RuntimeError as e:
            print(e, file=sys.stderr, flush=True)
            return None
        rec = {"sig": s, "model": a.second_model, "output": out, "cost_usd": cost, "usage": usage}
        save_json(path, rec)
    return rec


def image_id_of(path):
    return hashlib.sha1(Path(path).read_bytes()).hexdigest()[:12]


AUDIT_NOTE = ("AUDIT: the second model went over each rules page, block by block, against the transcription; each line "
              "is a block whose status the script confirmed in rules.txt by its first words. Open the page "
              "(work/pages/<pdf stem>_p<page>.png, or the marked-up copy in work/audit/) and decide from it: add or move a "
              "region for a block that is rules text, remove a doubled one, or leave it and say why in your reply. The "
              "auditor can misjudge what belongs in the rules; the rules in Round 2 decide.")


def layer_audited(work, cfg, file, page, uncovered):
    """Whether the text layer already audits a rules page: it has rules regions, no printed text lies
    outside them and the exclusions (`coverage`), every region's transcription is settled by its trusted
    layer (`layer_settles`: all the layer's words, next to no other words), and the page's whole layer,
    outside the exclusions, runs on in the regions' transcriptions (95% of its runs of four words): a
    region edge through a column cuts its own layer the same way as its reading, so only the whole page
    shows it. Then each block of the page is in rules.txt as the PDF prints it, and a model audit of the
    page adds nothing; a block transcribed twice, `doubled_by_layer` finds for every page."""
    regions = [r for r in cfg.get("rules_regions", []) if r["file"] == file and r["page"] == page]
    if not regions or not str(file).lower().endswith(".pdf") or (Path(file).stem, page) in uncovered:
        return False
    rdir = work / "rules"
    texts = []
    for r in regions:
        i, key = cfg["rules_regions"].index(r), region_key(r)
        ocr = rdir / "reads" / f"{key}.ocr.txt"
        text = rdir / f"region_{i:02d}.txt"
        if not (ocr.exists() and text.exists()):
            return False
        texts.append(text.read_text())
        if not layer_settles(texts[-1], region_layer(work, rdir, key, r), ocr.read_text()):
            return False
    boxes = [x["box"] for x in cfg.get("rules_excluded", []) if x["file"] == file and x["page"] == page and x.get("box")]
    boxes += [b for L in cfg.get("layouts", []) if L.get("file") == file and L.get("page") == page for b in L.get("boxes", [])]
    aside = {t for b in boxes for t in layer_tokens(layer_text(file, page, b))}
    whole = layer_tokens(layer_text(file, page, [0, 0, 1, 1]))
    grams = lambda seq: {tuple(seq[k:k + 4]) for k in range(len(seq) - 3)}
    want = {g for g in grams(whole) if not set(g) & aside}
    have = grams(layer_tokens("\n".join(texts)))
    return bool(want) and len(want & have) >= 0.95 * len(want)


def doubled_by_layer(work, cfg, text, n=8):
    """Passages that rules.txt (`text`) has more often than the text layers of all rules regions
    together: a block transcribed twice (two regions over one block, a heading repeated). Runs of `n`
    words, and lines shorter than that (a heading); only where a layer has the words at all. Returns
    the first words of each doubled passage."""
    rdir = work / "rules"
    layer = []
    for r in cfg.get("rules_regions", []):
        if str(r["file"]).lower().endswith(".pdf"):
            layer += layer_tokens(layer_join(region_layer(work, rdir, region_key(r), r)))
    toks = layer_tokens(text)
    if len(layer) < n:
        return []
    grams = lambda seq, m: Counter(tuple(seq[k:k + m]) for k in range(len(seq) - m + 1))
    have, printed = grams(toks, n), grams(layer, n)
    out, last = [], -n
    for k in range(len(toks) - n + 1):
        g = tuple(toks[k:k + n])
        if printed[g] and have[g] > printed[g] and k - last >= n:
            out.append(" ".join(g[:6]))
            last = k
    for line in text.split("\n"):
        t = tuple(layer_tokens(line))
        if 2 <= len(t) < n:
            m = len(t)
            p = grams(layer, m)[t]
            if p and grams(toks, m)[t] > p:
                out.append(" ".join(t))
    return list(dict.fromkeys(out))


def cmd_audit(a):
    work, cfg = Path(a.work), load_config(a)
    out = Path(cfg.get("output", "results")) / "rules.txt"
    if not cfg.get("rules_regions") or not out.exists():
        print(f"audit: skipped, {'no rules regions' if not cfg.get('rules_regions') else f'no {out} yet (run assemble)'}")
        return
    toks = layer_tokens(out.read_text())
    uncovered = coverage(work, cfg)
    every = audit_pages(cfg)
    by_layer = [fp for fp in every if layer_audited(work, cfg, *fp, uncovered)]
    pages = [fp for fp in every if fp not in by_layer]
    before = total_cost(work)
    recs = parallel(lambda fp: audit_page(a, work, cfg, *fp), pages, a.jobs)
    flags = [f"AUDIT TWICE (text layer): {w!r}... is in rules.txt more often than the PDF prints it"
             for w in doubled_by_layer(work, cfg, out.read_text())]
    for (file, page), rec in zip(pages, recs):
        where = f"{Path(file).stem} p{page}"
        lines = {tuple(layer_tokens(l)) for i, r in enumerate(cfg["rules_regions"]) if r["file"] == file and r["page"] == page
                 for l in (work / "rules" / f"region_{i:02d}.txt").read_text().split("\n")}
        for b in (rec or {}).get("output", {}).get("blocks", []):
            n = ngram_count(b["first_words"], toks)
            if n is None:
                # A heading or label of a word or two: its words are usually in the text elsewhere, so it is
                # missing when no line of the page's transcription is just those words.
                short = tuple(layer_tokens(b["first_words"]))
                if b["status"] == "missing" and short and short not in lines:
                    flags.append(f"AUDIT MISSING {where}: {b['first_words']!r} is on no line of its own in this page's "
                                 f"transcription ({b['why']})")
                continue
            if b["status"] == "missing" and n == 0:
                flags.append(f"AUDIT MISSING {where}: {b['first_words']!r} is not in rules.txt ({b['why']})")
            elif b["status"] == "twice" and n >= 2:
                flags.append(f"AUDIT TWICE {where}: {b['first_words']!r} is in rules.txt {n} times ({b['why']})")
            elif b["status"] == "in" and n == 0 and len(layer_tokens(b["first_words"])) >= 4:
                flags.append(f"AUDIT NOT FOUND {where}: {b['first_words']!r} is said to be transcribed, but rules.txt "
                             "doesn't have those words (misread by the auditor, or missing)")
    save_json(work / "audit.json", {"pages": [f"{Path(f).stem}_p{p}" for f, p in pages],
                                    "by_layer": [f"{Path(f).stem}_p{p}" for f, p in by_layer], "flags": flags})
    print(f"audit: {len(pages)} rules pages checked by {a.second_model}, {len(by_layer)} settled by the text layer; "
          f"${total_cost(work) - before:.4f} spent this time")
    print(*flags, sep="\n") if flags else print("audit: no block missing or doubled")
    if flags:
        print(AUDIT_NOTE)


# ---------------------------------------------------------------- whole-page reads
# A value that only a picture gives (the shape of a drawn path, how many boxes a piece has) is where
# readers of one cut-out item share mistakes: they see the piece without its neighbours, and what lies
# on it or beside it looks like part of it. On a page without a text layer (a photo, a scan) the
# strongest model therefore reads those fields once more with the whole page in view: one call per kind
# and page, each piece outlined and numbered. Its value stands in place of the item readers' unless it
# marks it unsure (an override still wins); `check` lists where the two differ (PAGE READ lines), and the readers' value is
# kept beside it. It only fills fields of items that exist: it never adds, removes or renames a piece
# and never writes text.

PAGE_READ_MODEL = "opus"
PAGE_READ_PROMPT = """Image 1 shows part of one page of a game's files. On it, {n} pieces of one sort are outlined in red and numbered 1 to {n}. The other images show the same part of the page larger, in {parts} overlapping part{s}: each part first as it is printed, then once more with the same outlines and numbers.

The pieces are: {name}. {description}

For every numbered piece, give:
{fields}

How to look. Read the print from the unmarked images; use the marked ones only to find which piece is which. Judge each piece from its own print, and use its neighbours to understand it: pieces laid side by side often continue each other's lines, and pieces of one sort are drawn in the same way, so compare a piece you doubt with the ones that are clear. A piece, token, card or label that lies on a piece or beside it is not part of it: judge from what still shows of the piece itself. Marks added by hand that are not part of the piece's design don't count. Give null only where what shows does not settle the value; where you gave your best reading of a piece that is partly hidden, also put the field's name in that piece's `unsure`. Decide from the images alone: never from what a game's rules say, and never to make the numbers of each value come out even. Give every number from 1 to {n} exactly once."""


def page_read_fields(cfg, inv):
    """{kind id: [fields]}: the fields that read a picture or mark property as one value per piece."""
    if not inv:
        return {}
    sorts = {(t["id"], p["property"]): p["sort"] for t in inv["types"] for p in t.get("told_apart_by", [])}
    out = {}
    for k in printed_kinds(cfg):
        fs = [f for f in k.get("fields") or [] if f["type"] in ("enum", "integer")
              and sorts.get((k.get("type"), f.get("property"))) in ("picture", "mark")]
        if fs:
            out[k["id"]] = fs
    return out


def page_read_sig(kind, fields):
    told = [kind.get("name"), kind.get("description"), [{x: v for x, v in f.items() if x != "property"} for f in fields]]
    return hashlib.sha1(json.dumps(told, sort_keys=True).encode()).hexdigest()[:12]


def image_only(work, file, page):
    pg = inventory.doc_pages(work, file).get(page)
    return bool(pg) and not (pg.get("layer") or "").strip()


def page_read_images(work, its):
    """The overview with outlines and numbers, then the same region in parts: plain, then marked."""
    from PIL import ImageDraw, ImageFont
    page = Image.open(page_path(work, Path(its[0]["file"]).stem, its[0]["page"])).convert("RGB")
    W, H = page.size
    x0, y0 = min(i["box"][0] for i in its), min(i["box"][1] for i in its)
    x1, y1 = max(i["box"][2] for i in its), max(i["box"][3] for i in its)
    mx, my = int(0.03 * W), int(0.03 * H)
    region = (max(0, x0 - mx), max(0, y0 - my), min(W, x1 + mx), min(H, y1 + my))
    plain = page.crop(region)
    marked = plain.copy()
    draw = ImageDraw.Draw(marked)
    small = min(min(i["box"][2] - i["box"][0], i["box"][3] - i["box"][1]) for i in its)
    size = int(max(18, min(44, small * 0.16)))
    try:
        font = ImageFont.load_default(size)
    except TypeError:
        font = ImageFont.load_default()
    for n, i in enumerate(its, 1):
        b = [i["box"][0] - region[0], i["box"][1] - region[1], i["box"][2] - region[0], i["box"][3] - region[1]]
        draw.rectangle(b, outline=(230, 0, 0), width=max(2, size // 9))
        label = str(n)
        tw = draw.textlength(label, font=font)
        draw.rectangle([b[0], b[1], b[0] + tw + 8, b[1] + size + 6], fill=(230, 0, 0))
        draw.text((b[0] + 4, b[1] + 2), label, fill=(255, 255, 255), font=font)
    w, h = plain.size
    cols, rows = math.ceil(w / (MAX_SIDE * 0.9)), math.ceil(h / (MAX_SIDE * 0.9))
    if cols * rows == 1:
        return [marked, plain], 1
    while cols * rows > 9:  # at most nine parts: shrink the region rather than send more images
        plain, marked = (im.resize((int(im.width * 0.85), int(im.height * 0.85))) for im in (plain, marked))
        w, h = plain.size
        cols, rows = math.ceil(w / (MAX_SIDE * 0.9)), math.ceil(h / (MAX_SIDE * 0.9))
    tw, th = w / cols, h / rows
    out = [marked]
    for r in range(rows):
        for c in range(cols):
            box = (int(max(0, c * tw - 0.1 * tw)), int(max(0, r * th - 0.1 * th)),
                   int(min(w, (c + 1) * tw + 0.1 * tw)), int(min(h, (r + 1) * th + 0.1 * th)))
            out += [plain.crop(box), marked.crop(box)]
    return out, cols * rows


def page_read_jobs(work, cfg, designs):
    """[(path, kind, fields, items)] for every kind and image-only page with such fields."""
    fields = page_read_fields(cfg, inventory.load(work))
    if not fields:
        return []
    items = {i["key"]: i for i in load_json(work / "items.json", [])}
    by = defaultdict(list)
    for v in designs.values():
        if v.get("kind") in fields:
            for key in v["members"]:
                it = items.get(key)
                if it and (work / "pages" / f"{Path(it['file']).stem}_p{it['page']}.png").exists() \
                        and image_only(work, it["file"], it["page"]):
                    by[(v["kind"], it["file"], it["page"])].append(it)
    kinds = {k["id"]: k for k in cfg["kinds"]}
    return [(work / "calls" / "pageread" / f"{kind}_{Path(file).stem}_p{page}.json", kinds[kind], fields[kind],
             sorted(its, key=lambda i: (i["row"], i["col"])))
            for (kind, file, page), its in sorted(by.items())]


def page_reads(a, work, cfg):
    """Run the whole-page reads that are missing or were made for other boxes or another description."""
    jobs = []
    for path, kind, fields, its in page_read_jobs(work, cfg, build_resolved(work, cfg)[1]):
        rec = load_json(path)
        boxes = {i["key"]: i["box"] for i in its}
        if not (rec and rec.get("sig") == page_read_sig(kind, fields) and rec.get("boxes") == boxes):
            jobs.append((path, kind, fields, its, boxes))

    def one(job):
        path, kind, fields, its, boxes = job
        images, parts = page_read_images(work, its)
        props = {f["name"]: field_schema(f) for f in fields}
        schema = {"type": "object", "additionalProperties": False, "required": ["pieces"], "properties": {"pieces": {
            "type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["n"] + list(props),
                                       "properties": {"n": {"type": "integer"}, **props,
                                                      "unsure": {"type": "array", "items": {"type": "string"}}}}}}}
        prompt = PAGE_READ_PROMPT.format(
            n=len(its), parts=parts, s="" if parts == 1 else "s", name=kind.get("name") or kind["id"],
            description=kind.get("description") or "",
            fields="\n".join(f"- `{f['name']}`: {f.get('description') or ''}"
                             + (f" One of: {', '.join(map(str, f['enum_values']))}." if f["type"] == "enum" else " A whole number.")
                             for f in fields))
        try:
            out, cost, usage = ask(images, prompt, schema, PAGE_READ_MODEL, cache=False, effort="high")
        except RuntimeError as e:
            print(f"whole-page read of {kind['id']} failed ({e}); the item readers' values stand", file=sys.stderr)
            return 0
        numbers, wanted = Counter(p.get("n") for p in out.get("pieces", [])), range(1, len(its) + 1)
        wrong = [f"{what} {', '.join(map(str, ns))}" for what, ns in (
            ("missing", [n for n in wanted if not numbers[n]]),
            ("more than once", sorted(n for n, c in numbers.items() if c > 1 and n in wanted)),
            ("not a piece", [n for n in numbers if n not in wanted])) if ns]
        if wrong:
            print(f"WARNING: the whole-page read of {kind['id']} on {its[0]['file']} page {its[0]['page']} didn't give "
                  f"each number from 1 to {len(its)} once ({'; '.join(wrong)}), so some of its values may belong to "
                  "another piece: compare its PAGE READ lines with the page", flush=True)
        values, unsure = {}, {}
        for p in out.get("pieces", []):
            if isinstance(p.get("n"), int) and 1 <= p["n"] <= len(its):
                key = its[p["n"] - 1]["key"]
                values[key] = {f["name"]: p.get(f["name"]) for f in fields}
                if p.get("unsure"):
                    unsure[key] = [u for u in p["unsure"] if u in props]
        save_json(path, {"kind": kind["id"], "file": its[0]["file"], "page": its[0]["page"], "model": PAGE_READ_MODEL,
                         "sig": page_read_sig(kind, fields), "boxes": boxes, "values": values, "unsure": unsure,
                         "images": len(images), "cost_usd": cost, "usage": usage})
        return cost

    if jobs:
        with ThreadPoolExecutor(min(4, len(jobs))) as ex:
            spent = sum(ex.map(one, jobs))
        print(f"whole-page reads ({PAGE_READ_MODEL}): {len(jobs)} calls, ${spent:.4f}", flush=True)


def page_read_values(work, cfg):
    """{item key: (kind, {field: value}, [unsure fields])} from the whole-page reads that still hold: made
    for the item's present box and the kind's present description."""
    out = {}
    fields = page_read_fields(cfg, inventory.load(work))
    if not fields:
        return out
    kinds = {k["id"]: k for k in cfg["kinds"]}
    boxes = {i["key"]: i["box"] for i in load_json(work / "items.json", [])}
    for p in sorted((work / "calls" / "pageread").glob("*.json")):
        rec = load_json(p)
        k = rec.get("kind")
        if k in fields and rec.get("sig") == page_read_sig(kinds[k], fields[k]):
            for key, vals in rec.get("values", {}).items():
                if boxes.get(key) == rec["boxes"].get(key):
                    out[key] = (k, vals, rec.get("unsure", {}).get(key, []))
    return out


def apply_page_read(vals, members, page_values):
    """Put the whole-page reader's values on a design; `page_read` keeps what the item readers had. A
    value the whole-page reader marks unsure (the piece is partly hidden) only fills a field the item
    readers left empty."""
    got = next((page_values[k] for k in members if k in page_values), None)
    if not got or got[0] != vals.get("kind"):
        return
    kept = {}
    for f, v in got[1].items():
        old = (vals.get("fields") or {}).get(f)
        if v is not None and v != old:
            kept[f] = {"readers": old, "page": v, "unsure": f in got[2]}
            if f not in got[2] or old is None:
                vals.setdefault("fields", {})[f] = v
    if kept:
        vals["page_read"] = kept


def apply_override(vals, ov):
    for k, v in ov.items():
        if k.startswith("fields."):
            vals.setdefault("fields", {})[k[7:]] = v
        else:
            vals[k] = v


def build_resolved(work, cfg):
    groups = load_json(work / "groups.json")
    overrides = cfg.get("overrides", {})
    index = read_index(work, cfg)
    page_values = page_read_values(work, cfg)
    designs = {}
    for design, members in groups["designs"].items():
        reads = design_reads(index, members)
        if not reads:
            designs[design] = {"members": members, "reads": 0, "unsettled": ["unread"]}
            continue
        vals, unsettled, text_ok = resolve_design(work, cfg, design, members, reads,
                                                  overrides.get(design, {}).get("set", {}).get("kind"))
        unanimous = all(r["output"] == reads[0]["output"] for r in reads) or (
            not unsettled and len({json.dumps(r["output"]["fields"], sort_keys=True) for r in reads}) == 1
            and len({r["output"]["kind"] for r in reads}) == 1)
        vals["orientation"] = orientation(reads)
        ok, majority, _ = vote([r["output"]["kind"] for r in reads])
        vals["read_kind"] = json.loads(majority) if ok else None
        vals["mismatch"] = [(r["output"]["kind"], r["output"].get("mismatch", "")) for r in reads]
        apply_page_read(vals, members, page_values)
        overridden = design in overrides
        if overridden:
            apply_override(vals, overrides[design].get("set", {}))
            unsettled = [u for u in unsettled if u not in overrides[design].get("set", {})]
        proofs = [{"printed": w, "context": ""} for r in reads for w in r["output"].get("misspelled") or []]
        vals["spelling"] = spelling_flags(f"{vals.get('title') or ''}\n{vals.get('text') or ''}\n{vals.get('back') or ''}", proofs)
        designs[design] = vals | {"members": members, "reads": len(reads), "unsettled": unsettled,
                                  "text_settled": text_ok, "unanimous": unanimous, "overridden": overridden}
    return groups, designs


def expand_rules_items(cfg):
    """Components the rules name that no file shows: one dict per physical item, in the shape of `items`."""
    if "not_in_files" in cfg:
        sys.exit("not_in_files is no longer used: list each missing component under rules_items with its count")
    kinds = {k["id"]: k for k in cfg.get("kinds", [])}
    out, seen = [], Counter()
    for e in cfg.get("rules_items", []):
        kind, src = e["kind"], e["source"]
        if kind not in kinds:
            sys.exit(f"rules_items: kind {kind!r} is not in kinds")
        declared = [f["name"] for f in kinds[kind].get("fields", [])]
        bad = sorted(set(e.get("fields", {})) - set(declared))
        if bad:
            sys.exit(f"rules_items {kind}: fields {bad} are not declared for that kind")
        stem = Path(src["file"]).stem
        for _ in range(int(e["count"])):
            seen[(stem, src["page"], kind)] += 1
            n = seen[(stem, src["page"], kind)]
            out.append({"id": f"{stem}#p{src['page']}_{kind}_{n:02d}", "kind": kind,
                        "source": {"file": src["file"], "page": src["page"]},
                        "title": e.get("title"), "fields": {f: e.get("fields", {}).get(f) for f in declared},
                        "text": e.get("text"), "from_rules": True, "confidence": "high", "notes": ""})
    return out


def matches(v, where):
    """Whether item values `v` fit `where`: each field (or `title`) equal to the value given, or one
    of the values when a list is given."""
    for f, want in (where or {}).items():
        got = v.get("title") if f == "title" else (v.get("fields") or {}).get(f)
        if not (got in want if isinstance(want, list) else got == want):
            return False
    return True


def expand_copies(cfg, shown):
    """Copies of printed designs that the files show fewer times than the rules say (two of each
    number card where the sheet prints one, a sheet to be printed twice): for each `copies` entry,
    every printed design of its kind that fits `where` is made `each` items in all. `shown` are the
    files' items (dicts with kind, title, fields, text, back). Returns (items to add, problems)."""
    out, problems, seen = [], [], Counter()
    for e in cfg.get("copies", []):
        kind, src, each = e["kind"], e["source"], int(e["each"])
        groups = defaultdict(list)
        for v in shown:
            if v.get("kind") == kind and matches(v, e.get("where")):
                groups[json.dumps([v.get("title"), v.get("fields"), v.get("text"), v.get("back")], sort_keys=True,
                                  ensure_ascii=False)].append(v)
        label = f"copies {kind} {e.get('where', {})} each {each}"
        if not groups:
            problems.append(f"{label}: no printed item fits; `copies` only adds copies of printed designs")
        stem = Path(src["file"]).stem
        for vs in groups.values():
            if len(vs) > each:
                problems.append(f"{label}: the files print {len(vs)} of {vs[0].get('title') or vs[0].get('fields')}")
            for _ in range(each - len(vs)):
                seen[(stem, src["page"], kind)] += 1
                n = seen[(stem, src["page"], kind)]
                v = vs[0]
                out.append({"id": f"{stem}#p{src['page']}_{kind}_copy{n:02d}", "kind": kind,
                            "source": {"file": src["file"], "page": src["page"]}, "title": v.get("title"),
                            "fields": dict(v.get("fields") or {}), "text": v.get("text"), "back": v.get("back"),
                            "from_rules": True, "confidence": "high",
                            "notes": f"another copy of a printed design, as the rules say: {e.get('says', '')}"})
    return out, problems


def unprinted_check(cfg, shown):
    """rules_items entries that leave a field empty that most printed pieces of their kind fill: usually
    the rules' count of pieces the files do print (every number card twice), which belongs in `copies`."""
    out = []
    kinds = {k["id"]: k for k in cfg.get("kinds", [])}
    for e in cfg.get("rules_items", []):
        printed = [v for v in shown if v.get("kind") == e["kind"]]
        empty = [f["name"] for f in kinds.get(e["kind"], {}).get("fields", [])
                 if (e.get("fields") or {}).get(f["name"]) is None
                 and sum((v.get("fields") or {}).get(f["name"]) is not None for v in printed) * 2 > len(printed)]
        if printed and empty:
            out.append(f"rules_items {e['kind']} x{e['count']} ({e.get('title') or e.get('text') or ''!s:.60}) leaves "
                       f"{', '.join(empty)} empty, which most of the {len(printed)} printed pieces of this kind fill. If "
                       "these pieces are printed, they are not rules_items: give the printed designs their number with "
                       "`copies`. rules_items are only for pieces no file shows.")
    return out


def join_parts(parts, title):
    """Parts printed or cut apart that make one component, merged into the first: the join's title,
    the parts' texts in order, list fields concatenated. A part's own title is print too (a reader
    takes a name box on a board part for a title), so it stays in that part's text unless it is the
    component's title or already in the text."""
    whole = parts[0]
    name = inventory.tokens(title or "")
    texts = []
    for p in parts:
        t = inventory.tokens(p.get("title") or "")
        own = p["title"] if t and t != name and not inventory.contains(inventory.tokens(p.get("text") or ""), t) else None
        text = " / ".join(x for x in (own, p.get("text")) if x)
        if text:
            texts.append(text)
    whole["title"] = title
    whole["text"] = " / ".join(texts) or None
    for f in list(whole.get("fields") or {}):
        vals = [p["fields"].get(f) for p in parts if (p.get("fields") or {}).get(f) is not None]
        whole["fields"][f] = ([x for v_ in vals for x in v_] if vals and isinstance(vals[0], list)
                              else vals[0] if vals else None)
    return whole


def joined_items(cfg, keys, vals):
    """`vals` (one per item key) with every `join` of the config merged into its first part."""
    keys, vals = list(keys), list(vals)
    for join in cfg.get("join", []):
        ks = join["keys"] if isinstance(join, dict) else join
        if any(k not in keys for k in ks):
            continue
        parts = [vals[keys.index(k)] for k in ks]
        join_parts(parts, join["title"] if isinstance(join, dict) else parts[0].get("title"))
        for part in parts[1:]:
            i = next(n for n, v in enumerate(vals) if v is part)
            del vals[i], keys[i]
    return vals


def print_inventory(opened, waived):
    for fid, msg in opened:
        print(f"INVENTORY [{fid}] {msg}")
    for fid, msg, why in waived:
        print(f"INVENTORY waived [{fid}]: {why}")
    if opened:
        print(inventory.HELP)


def cmd_inventory(a):
    """Validate work/inventory.json, check it against the documents, and print it back short."""
    work = Path(a.work)
    inv = inventory.load(work)
    if inv is None:
        sys.exit(f"missing {work / 'inventory.json'}: write it from the documents (the format is at the end of the instructions)")
    errs = inventory.validate(inv)
    if errs:
        print("work/inventory.json is not in the format:")
        for e in errs[:40]:
            print("  ", e)
        sys.exit(1)
    inventory.log_version(work, inv)
    cfg = load_json(work / "config.json", {})
    print(f"inventory: {len(inv['types'])} types of piece, {sum(t['count'] or 0 for t in inv['types'])} pieces counted by the files")
    print(inventory.summary(inv))
    opened, waived = inventory.open_flags(cfg, inventory.document_flags(work, inv, cfg))
    print_inventory(opened, waived)
    if not opened:
        print("The quotes are on their pages and the counts add up. `check` and `assemble` hold the output to this.")


def cmd_check(a):
    work, cfg = Path(a.work), load_config(a)
    groups, designs = build_resolved(work, cfg)
    items = {i["key"]: i for i in load_json(work / "items.json")}
    item_design = {k: d for d, ms in groups["designs"].items() for k in ms}
    item_back = {k: b for b, ms in groups["backs"].items() for k in ms}
    overrides = cfg.get("overrides", {})

    def item_vals(key):
        v = dict(designs[item_design[key]])
        if key in overrides:
            v["fields"] = dict(v.get("fields", {}))
            apply_override(v, overrides[key].get("set", {}))
        return v

    report = {"conflicts": [], "text_uncertain": [], "spelling": [], "description": [], "checks": [],
              "back_checks": [], "count_checks": [], "orientation": orientation_report(work, designs)}
    for design, v in designs.items():
        img = str(work / "items" / v["members"][0] / "front.png")
        if v["unsettled"]:
            report["conflicts"].append({"design": design, "image": img, "unsettled": v["unsettled"],
                                        "votes": v.get("votes", {}), "members": v["members"]})
        elif not v.get("text_settled", True) and not v.get("overridden"):
            report["text_uncertain"].append({"design": design, "image": img,
                                             "spans": v["votes"].get("text", []) + v["votes"].get("back", [])})
        for f in v.get("spelling", []):
            report["spelling"].append({"design": design, "image": img} | f)

    against, mismatch = defaultdict(list), defaultdict(list)
    for design, v in designs.items():
        if v.get("overridden") and v.get("read_kind") not in (None, v.get("kind")):
            against[v["kind"]].append(design)
        for k, m in v.get("mismatch", []):
            mismatch[k].append(m)
    for k, said in sorted(mismatch.items(), key=lambda x: str(x[0])):
        noted_ = [m for m in said if noted(m)]
        if k not in (None, "other") and len(noted_) * 2 > len(said):
            report["description"].append({"kind": k, "reads": len(said), "mismatch": len(noted_), "examples": noted_[:3]})
    for k, ds in sorted(against.items()):
        report["checks"].append(
            f"kind {k} is set by override on {len(ds)} designs whose reads mostly chose another kind "
            f"({' '.join(ds[:8])}{' ...' if len(ds) > 8 else ''}): readers don't recognise it from its description. "
            "Rewrite the description for the crop as readers see it and run `read` again, rather than overriding")

    back_kinds = defaultdict(Counter)
    for key in items:
        if key in item_back:
            back_kinds[item_back[key]][item_vals(key).get("kind")] += 1
    allowed = cfg.get("back_kinds", {})
    for b, c in back_kinds.items():
        if b in allowed and set(c) - set(allowed[b]):
            report["back_checks"].append(f"back group {b} allows {allowed[b]} but has {dict(c)}")
        elif b not in allowed and len(c) > 1:
            report["back_checks"].append(f"back group {b} (identical backs) holds several kinds: {dict(c)}")

    shown = [item_vals(k) for k in items]
    inv, inv_flags = inventory.load(work), []
    if inv:
        inv_flags += inventory.apply_names(cfg, inv, shown)
    copies, copy_problems = expand_copies(cfg, shown)
    cands = shown + expand_rules_items(cfg) + copies
    if inv:
        inventory.log_version(work, inv)
        # Parts joined into one component count as that one piece.
        keys = list(items)
        whole = joined_items(cfg, keys, [dict(v, fields=dict(v.get("fields") or {})) for v in shown])
        pieces = whole + expand_rules_items(cfg) + copies
        more, flags = inventory.expand(cfg, inv, pieces)
        read = defaultdict(list)
        for v in designs.values():
            if not v["unsettled"]:
                read[v.get("kind")].append(v)
        inv_flags += flags + inventory.document_flags(work, inv, cfg) + inventory.output_flags(cfg, inv, pieces + more, read)
        cands += more
    report["inventory"], report["inventory_waived"] = inventory.open_flags(cfg, inv_flags) if inv else (
        [("missing", "work/inventory.json is missing: write the inventory from the documents and run `inventory`")], [])
    report["count_checks"] += copy_problems + unprinted_check(cfg, shown)
    kind_count = Counter(v.get("kind") for v in cands)
    for k in cfg["kinds"]:
        if k.get("count_in_rules") is not None and k["count_in_rules"] != kind_count[k["id"]]:
            report["count_checks"].append(f"kind {k['id']}: rules say {k['count_in_rules']}, found {kind_count[k['id']]} "
                                          "(files plus rules_items plus copies)")
    for e in cfg.get("expect", []):
        sel = [v for v in cands if v.get("kind") == e["kind"] and matches(v, e.get("where"))]
        label = f"expect {e['kind']} {e.get('where', {})}" + (f" ({e['says']!r})" if e.get("says") else "")
        if "count" in e and e["count"] != len(sel):
            report["count_checks"].append(f"{label}: expected {e['count']} items, found {len(sel)}")
        for f, dist in e.get("distribution", {}).items():
            got = Counter(str(v["fields"].get(f)) for v in sel)
            want = {str(k): n for k, n in dist.items()}
            if dict(got) != want:
                report["count_checks"].append(f"{label}: {f} expected {want}, found {dict(got)}")

    own = own_backs(groups)
    report["layer"] = []
    for design, v in designs.items():
        layer = load_json(work / "items" / v["members"][0] / "layer.json", {})
        text = layer.get("front", "") + ("\n" + layer.get("back", "") if design in own else "")
        if not text.strip():
            continue
        fields = " ".join(" ".join(map(str, x)) if isinstance(x, list) else str(x)
                          for x in (v.get("fields") or {}).values() if x is not None)
        missing = missing_from(text, f"{v.get('title') or ''}\n{v.get('text') or ''}\n{v.get('back') or ''}\n{fields}")
        if missing:
            report["layer"].append({"design": design, "kind": v.get("kind"), "missing": missing,
                                    "image": str(work / "items" / v["members"][0] / "front.png")})
    kind_designs = Counter(v.get("kind") for v in designs.values())
    common = defaultdict(Counter)
    for t in report["layer"]:
        common[t["kind"]].update(t["missing"])
    report["layer_common"] = {k: [w for w, n in c.items() if kind_designs[k] >= 3 and n * 2 >= kind_designs[k]]
                              for k, c in common.items()}
    for t in report["layer"]:
        t["missing"] = [w for w in t["missing"] if w not in report["layer_common"].get(t["kind"], [])]
    report["layer"] = [t for t in report["layer"] if t["missing"]]
    by_kind = defaultdict(list)
    for design, v in designs.items():
        if not v["unsettled"]:
            by_kind[v.get("kind")].append((design, v))
    for k in cfg["kinds"]:
        ds = by_kind.get(k["id"], [])
        if len(ds) < 2:
            continue
        for f in k.get("fields", []):
            if all(v["fields"].get(f["name"]) is None for _, v in ds):
                report["checks"].append(
                    f"field {f['name']} of kind {k['id']} is null on all {len(ds)} designs: either it isn't printed "
                    "(remove it) or its description sends readers to the wrong place (open one crop and rewrite it)")
        same = defaultdict(list)
        for d, v in ds:
            same[json.dumps([v.get(x) for x in ("title", "text", "fields", "back")], sort_keys=True)].append(d)
        for group in same.values():
            if len(group) >= 3:
                report["checks"].append(
                    f"{len(group)} designs of kind {k['id']} differ in their pictures but read identically "
                    f"({' '.join(group[:8])}{' ...' if len(group) > 8 else ''}): if what tells them apart is a picture, "
                    "symbol or colour, the kind needs a field for it (a list field naming each picture); if they really "
                    "are the same, ignore this")
    if cfg.get("rules_regions"):
        rules_words = sum(len(p.read_text().split()) for p in (work / "rules").glob("region_*.txt"))
        comp_words = sum(len(f"{v.get('title') or ''} {v.get('text') or ''} {v.get('back') or ''}".split())
                         for v in designs.values())
        if rules_words < 100 and comp_words > 300:
            report["checks"].append(
                f"the rules regions hold only {rules_words} words while the components carry {comp_words}: if the rules "
                "are printed on components (instruction cards, a rules page laid out as cards), cover those with "
                "rules_regions too, so their text is both rules and the components' text")

    save_json(work / "check.json", report)
    n = len(designs)
    settled = sum(1 for v in designs.values() if not v["unsettled"])
    print(f"designs: {n}, settled: {settled}, unanimous: {sum(1 for v in designs.values() if v.get('unanimous'))}, "
          f"overridden: {sum(1 for v in designs.values() if v.get('overridden'))}")
    if back_kinds:
        print(f"items per back group and kind: " + "; ".join(f"{b}: {dict(c)}" for b, c in sorted(back_kinds.items())))
    for c in report["conflicts"]:
        print(f"CONFLICT {c['design']} {c['unsettled']} votes={json.dumps(c['votes'], ensure_ascii=False)} image={c['image']}")
    if report["conflicts"]:
        print(HELP["conflict"])
    for t in report["text_uncertain"]:
        print(f"TEXT UNCERTAIN {t['design']} image={t['image']}")
        for u in t["spans"][:5]:
            print(f"    kept: {u['kept']!r}  alternatives: {u['alternatives']!r}")
    if report["text_uncertain"]:
        print(HELP["text"])
    for f in report["spelling"]:
        print(f"SPELLING {f['design']}: a reader saw {f['printed']!r} printed; the title/text has {f['transcribed']!r} image={f['image']}")
    if report["spelling"]:
        print(HELP["spelling"])
    for d in report["description"]:
        print(f"DESCRIPTION kind {d['kind']}: {d['mismatch']} of {d['reads']} reads say its description doesn't match "
              f"the image, e.g. " + " | ".join(repr(m) for m in d["examples"]))
    if report["description"]:
        print("Readers take values from the wrong place when a description doesn't match, often all in the same "
              "way, so voting can't catch it. Rewrite each flagged description where they say, checking one crop, "
              "and run `read`: it reads that kind again.")
    for line in report["orientation"]:
        print(line)
    if report["orientation"]:
        print(ORIENTATION_NEXT)
    for k, ws in report["layer_common"].items():
        if ws:
            print(f"TEXT LAYER kind {k}: most designs' readings lack these words of the text layer: {' '.join(ws[:20])} "
                  "(a label, logo or code readers leave out, or hidden text)")
    by_kind_layer = defaultdict(list)
    for t in report["layer"]:
        by_kind_layer[t["kind"]].append(t)
    for k, ts in by_kind_layer.items():
        shown = "; ".join(f"{t['design']}: {' '.join(t['missing'][:8])}" for t in ts[:25])
        print(f"TEXT LAYER kind {k}, words the reading lacks per design: {shown}{' ...' if len(ts) > 25 else ''} "
              f"(images: work/items/<first member>/front.png, listed in check.json)")
    if report["layer"] or any(report["layer_common"].values()):
        print(HELP["layer"])
    decided = [(d, x) for d, v in designs.items() for x in v.get("arbiter", []) if not x.get("kept")]
    for d, x in decided:
        print(f"ARBITER {d}: {x['attr']} = {json.dumps(x['value'], ensure_ascii=False)} ({x['why']}) "
              f"image={work / 'items' / designs[d]['members'][0] / 'front.png'}")
    if decided:
        print("ARBITER lines are values readers split on that the second model decided from the image. They are used "
              "as they are; check the ones that matter and override any that the image contradicts.")
    for d, v in designs.items():
        for f in v.get("spelled", []):
            print(f"SPELLING FIXED {d}: {f['was']!r} -> {f['now']!r}, as the word alone shows it ({f['image']})")
    paged = [(d, v) for d, v in designs.items() if v.get("page_read")]
    for d, v in paged:
        print(f"PAGE READ {d} ({v.get('kind')}): " + "; ".join(
            f"{f}: item readers {json.dumps(x['readers'])}, whole page {json.dumps(x['page'])}"
            + (" (partly hidden: the item readers' value stands)" if x["unsure"] and x["readers"] is not None
               else " (partly hidden)" if x["unsure"] else "") for f, x in v["page_read"].items())
            + f" image={work / 'items' / v['members'][0] / 'front.png'}")
    if paged:
        print(PAGE_READ_NOTE)
    second = load_json(work / "second.json", {})
    for s in second.get("differ", []):
        if s["design"] in designs and designs[s["design"]].get("kind") == s["kind"]:
            print(f"SECOND OPINION {s['design']} ({s['kind']}): " + "; ".join(s["diffs"]) + f" image={s['image']}")
    if second.get("differ"):
        print(SECOND_NOTE.format(model=second.get("model"), q="`"))
    same_words = defaultdict(list)
    for d, v in designs.items():
        if v.get("kind") not in (None, "other"):
            same_words[(v["kind"], tuple(layer_tokens(f"{v.get('title') or ''} {v.get('text') or ''}")))].append(d)
    split = [ds for ds in same_words.values() if len({designs[d].get("title") for d in ds}) > 1]
    for ds in split:
        print("SAME WORDS " + ", ".join(f"{d} (title {designs[d].get('title')!r})" for d in ds)
              + f" image={work / 'items' / designs[ds[0]]['members'][0] / 'front.png'}")
    if split:
        print("SAME WORDS lines are designs that print the same words but were given different titles. Open them: "
              "where the print is the same, override them to the same title and text.")
    for c in report["checks"]:
        print(f"CHECK {c}")
    for c in report["back_checks"]:
        print(f"CHECK {c}")
    if report["back_checks"]:
        print(HELP["back"])
    for c in report["count_checks"]:
        print(f"CHECK {c}")
    if report["count_checks"]:
        print(HELP["count"])
    print_inventory(report["inventory"], report["inventory_waived"])
    print(f"total cost so far: ${total_cost(work):.4f}; details in {work / 'check.json'}")


# ---------------------------------------------------------------- rules

RULES_PROMPT = """This image is one region of a game's rulebook. Transcribe the rules text in it, exactly as
printed, in reading order: headings, paragraphs, list items, tables and captions printed next to pictures.
- Copy every word exactly as printed, letter by letter, including spelling mistakes, typos and odd grammar.
  A later step looks for these, so a corrected word is an error. Never fix, modernise or translate anything.
- Copy every symbol exactly: + - – — × = % / ( ) and the like. Do not drop or add any. Apostrophes and
  quotation marks as printed: curly (’ ‘ “ ”) or straight (' ").
- Join the lines of a paragraph with spaces. A word split over two lines with a hyphen at the line end
  is written whole, without that hyphen; a hyphen that belongs to the word stays (Keren-Senior).
- A fraction, printed as one expression above a line and another below it, goes on one line as
  top / bottom. Put a side in brackets when it has more than one term and isn't bracketed already:
  (a + b) / (c + d), Total FCF / (10 × WACC), D / 3.
- Coloured dots or pips set in a line of text, which score or count something, are text: write each
  one where it stands as ● with its colour in brackets, e.g. ●(green) ●(red), one per dot, in printed
  order. Name colours with the closest of: red, orange, yellow, green, blue, purple, pink, brown,
  black, white, grey. List bullets are not such dots: start the list item with '- '.
- Write each picture (pictured cards, tokens, boards, sheets, diagrams, icons, logos, QR codes) as just
  [image], and do not transcribe text printed inside it.
- Leave out page numbers, headers and footers.
- Write each box or line meant for writing in as [box], and leave out whatever is written in it. Write
  the signs and labels around such boxes as printed: 'D = [box]', 'G = [box] Gold',
  '[box] + [box] = [box]'. A later step removes the boxes.
- Plain text only: no bold or italics markup. Start heading lines with '# '. Start list items with their
  number ('1. ') or with '- '. Write table rows with ' | ' between cells.
- Text cut off at the region's edge: transcribe what is visible.
Reply with the transcription only: no introduction, no comments."""

PROOF_PROMPT = """Proofread this image of printed text. List every word that is misspelled as printed: spelling
mistakes, typos, wrong letters, missing or doubled letters. Copy each misspelled word exactly as printed,
letter by letter, and give a few words around it as context. Ignore names, abbreviations and symbols.
If there are none, return an empty list."""

PROOF_SCHEMA = {"type": "object", "required": ["misspelled"], "properties": {"misspelled": {"type": "array", "items": {
    "type": "object", "required": ["printed", "context"],
    "properties": {"printed": {"type": "string"}, "context": {"type": "string"}}}}}}


def enlarge(img):
    f = MAX_SIDE / max(img.size)
    return img.resize((round(img.width * f), round(img.height * f)), Image.LANCZOS) if f > 1 else img


def halves(img):
    """Two overlapping halves along the longer side. Readers spot misspellings far more reliably in
    an enlarged half than in the whole region."""
    w, h = img.size
    n = w if w >= h else h
    spans = [(0, int(n * 0.55)), (int(n * 0.45), n)]
    return [img.crop((a, 0, b, h) if w >= h else (0, a, w, b)) for a, b in spans]


def bare(word):
    return re.sub(r"[^\w]", "", word).casefold()


def spelling_flags(text, proofs):
    """Misspellings the proofreaders saw that the transcription has in a corrected form."""
    words = {bare(t): t for t in tokens(text)}
    flags = {}
    for m in proofs:
        printed = bare(m["printed"])
        if not printed or printed in words or printed in flags:
            continue
        close = difflib.get_close_matches(printed, words, n=1, cutoff=0.75)
        if close:
            flags[printed] = {"printed": m["printed"], "transcribed": words[close[0]], "context": m["context"]}
    return list(flags.values())


def tokens(text):
    return re.findall(r"\S+|\n", (text or "").replace("**", "").replace("__", ""))


def detokenize(toks):
    out = ""
    for t in toks:
        out = out.rstrip(" ") + "\n" if t == "\n" else out + t + " "
    return re.sub(r"\n{3,}", "\n\n", "\n".join(l.rstrip() for l in out.split("\n"))).strip() + "\n"


def words_only(toks):
    """Tokens without layout and [image]-style markers, which readers place inconsistently."""
    return tuple(t for t in toks if t not in ("\n", "[", "]") and not re.fullmatch(r"\[[^\]]*\]", t))


def space_dots(text):
    """Readers glue score dots to each other and to the word before them in different ways, which
    would split the word vote; one dot is one word."""
    return re.sub(r"(●\([a-z]+\))(?=[●\w])", r"\1 ", re.sub(r"(\S)(?=●\()", r"\1 ", text))


def ocr_pick(versions, seen):
    """The one version of a disputed passage whose own words Tesseract all sees, where every other
    version either lacks words (a reader skipped them) or has a word Tesseract doesn't see. None if
    Tesseract doesn't single one out."""
    ws = [set(re.findall(r"[^\W_]+", " ".join(words_only(v)).casefold())) for v in versions]
    own = [w - set().union(*(o for j, o in enumerate(ws) if j != i)) for i, w in enumerate(ws)]
    ok = [i for i, o in enumerate(own) if o and o <= seen]
    if len(ok) == 1 and all(not o or not o <= seen for i, o in enumerate(own) if i != ok[0]):
        return versions[ok[0]]
    return None


def merge_reads(texts, seen=frozenset()):
    """Word-level majority over independent transcriptions. Start from the read closest to the
    others; a differing span is replaced when more reads agree on the replacement than on the
    base, or when Tesseract (`seen`) singles out one version. Returns (text, unresolved spans)."""
    ts = [tokens(t) for t in texts]
    ratio = lambda a, b: difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
    b = max(range(len(ts)), key=lambda j: sum(ratio(ts[j], t) for t in ts))
    base = ts[b]
    alts = defaultdict(Counter)
    for j, t in enumerate(ts):
        if j == b:
            continue
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, base, t, autojunk=False).get_opcodes():
            if op != "equal":
                alts[(i1, i2)][tuple(t[j1:j2])] += 1
    out, unresolved = list(base), []
    for (i1, i2), votes in sorted(alts.items(), reverse=True):
        alt, n = votes.most_common(1)[0]
        keep = len(ts) - sum(votes.values())
        ctx = lambda seq: " ".join(x for x in seq if x != "\n")
        # Readers drop text far more often than they invent it, so a passage that only a minority
        # transcribed is flagged rather than voted away.
        dropped = any(len(words_only(v)) >= len(words_only(base[i1:i2])) + 5 for v in votes)
        picked = ocr_pick([tuple(base[i1:i2])] + list(votes), seen) if seen and n <= keep else None
        if n > keep:
            out[i1:i2] = list(alt)
        elif picked is not None:
            out[i1:i2] = list(picked)
        elif (n == keep or len(votes) > 1 or dropped) and len({words_only(base[i1:i2])} | {words_only(v) for v in votes}) > 1:
            unresolved.append({"kept": ctx(base[max(0, i1 - 4):i2 + 4]),
                               "alternatives": [ctx(base[max(0, i1 - 4):i1] + list(v) + base[i2:i2 + 4]) for v in votes]})
    return detokenize(out), unresolved[::-1]


def ocr_region(work, r):
    """Tesseract's transcription of a rules region, rendered on its own at 400 dpi and
    thresholded (its best setting in tests). Free, and wrong in different places than the model
    readers: it keeps typos but garbles pictured forms and text between pictures."""
    box = r["box"]
    if max(box) > 1:
        w, h = Image.open(page_path(work, Path(r["file"]).stem, r["page"])).size
        box = [box[0] / w, box[1] / h, box[2] / w, box[3] / h]
    crop = render_page(r["file"], r["page"], 400, box).convert("L")
    crop = rotate(crop, r.get("rotate", 0)).point(lambda v: 255 if v > 160 else 0)
    buf = io.BytesIO()
    crop.save(buf, "PNG")
    return subprocess.run(["tesseract", "-", "-", "-l", OCR_LANGS, "--psm", "3"], input=buf.getvalue(),
                          capture_output=True, env=os.environ | {"OMP_THREAD_LIMIT": "1"}, check=True).stdout.decode()


def item_ocr(work, key):
    """The words Tesseract reads on an item, cached next to its crop: upright, and as sparse text at
    four turns, which catches sideways labels. Only used to confirm what a reader wrote."""
    d = work / "items" / key
    iid, cached = image_id(work, key), load_json(d / "ocr.json", {})
    if cached.get("image") != iid:
        texts = []
        for name in ("front.png", "back.png"):
            if (d / name).exists():
                im = Image.open(d / name).convert("RGB")
                if max(im.size) < 2000:
                    s = 2000 / max(im.size)
                    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
                texts.append(tesseract(im, 3))
                texts += [tesseract(im.rotate(-t, expand=True), 11) for t in (0, 90, 180, 270)]
        cached = {"image": iid, "text": "\n".join(texts)}
        save_json(d / "ocr.json", cached)
    t = cached["text"]
    # Joining words broken at a line-end hyphen too, as readers write them.
    return frozenset(re.findall(r"[^\W_]+", (t + "\n" + re.sub(r"-\n\s*", "", t)).casefold()))


def design_ocr(work, members):
    key = next((k for k in members if (work / "items" / k).exists()), None)
    return item_ocr(work, key) if key else frozenset()


def tesseract(im, psm):
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return subprocess.run(["tesseract", "-", "-", "-l", OCR_LANGS, "--psm", str(psm)], input=buf.getvalue(),
                          capture_output=True, env=os.environ | {"OMP_THREAD_LIMIT": "1"}, check=True).stdout.decode()


def ocr_words(text):
    """Words to compare a transcription with Tesseract's: case and spelling kept; markup, [image]
    markers, list bullets and punctuation around words dropped; quotes straightened."""
    text = re.sub(r"\[[^\]]*\]", " ", text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"'))
    words = (w.strip(".,:;!?()[]{}\"'*_#|>-–—•·") for w in text.split())
    return [w for w in words if re.search(r"\w", w)]


def ocr_confirms(read, ocr):
    return bool(ocr and ocr_words(ocr)) and ocr_words(read) == ocr_words(ocr)


def region_layer(work, rdir, key, r):
    """The PDF's text layer inside a rules region, cached next to its reads."""
    p = rdir / "reads" / f"{key}.layer.txt"
    if not p.exists():
        box = r["box"]
        if max(box) > 1:
            w, h = Image.open(page_path(work, Path(r["file"]).stem, r["page"])).size
            box = [box[0] / w, box[1] / h, box[2] / w, box[3] / h]
        p.write_text(layer_text(r["file"], r["page"], box) if str(r["file"]).lower().endswith(".pdf") else "")
    return p.read_text()


def layer_settles(read, layer, ocr):
    """A first read the text layer can finish: the layer is trusted (`layer_fit`) and, once fitted, the
    read has nearly every word of the layer (it skipped no line) and next to no word the layer lacks
    (it added no remark or picture text). More reads and proofreading then add nothing the layer
    doesn't already give letter for letter."""
    if not ocr or not layer:
        return False
    text, trusted = layer_fit(read, layer, ocr_wordset(ocr, read))
    if not trusted:
        return False
    rw = [word_core(t).casefold() for t in tokens(text) if is_word(t) and len(word_core(t)) >= 2]
    lw = [word_core(t).casefold() for t in layer_join(layer).split() if is_word(t) and len(word_core(t)) >= 2]
    have, printed = set(rw), set(lw)
    extra = sum(w not in printed for w in rw)
    return bool(lw) and sum(w in have for w in lw) >= 0.97 * len(lw) and extra <= min(3, 0.03 * len(rw))


def layer_confirms(read, layer, ocr):
    """A read with exactly the text layer's words, where Tesseract sees most of those words too (so
    they are printed visibly, not hidden in the PDF): the PDF's own text and a reader agree."""
    lw = layer_tokens(layer)
    if not lw or layer_tokens(read) != lw or not ocr:
        return False
    seen = set(layer_tokens(ocr))
    return sum(w in seen for w in lw) >= 0.8 * len(lw)


def region_key(r):
    """Hash of what is read, so accepting an edge in `edges_ok` doesn't read the region again."""
    r = {k: v for k, v in r.items() if k != "edges_ok"}
    return hashlib.sha1(json.dumps(r, sort_keys=True).encode()).hexdigest()[:12]


def rules_setup(work, cfg):
    regions = cfg.get("rules_regions", [])
    rdir = work / "rules"
    # Reads are stored under a hash of the region's definition, so editing or reordering regions
    # never reuses a read of a different crop.
    keys = {i: region_key(r) for i, r in enumerate(regions)}
    (rdir / "reads").mkdir(parents=True, exist_ok=True)
    crops = {}
    for i, r in enumerate(regions):
        full = Image.open(page_path(work, Path(r["file"]).stem, r["page"]))
        crop = rotate(full.crop(region_box(r["box"], full.size)), r.get("rotate", 0))
        crop.save(rdir / f"region_{i:02d}.png")
        crops[i] = crop
        if max(crop.size) > MAX_SIDE * 1.5:
            print(f"warning: region {i} is {crop.size[0]}x{crop.size[1]} px and will be shrunk to {MAX_SIDE} px; "
                  "split it if the text gets small", file=sys.stderr)
    return regions, rdir, keys, crops


LABEL = r"[^\s=\[\]]{1,4} ?="
BOX = r"\[box\](?:\s*%)?"


def drop_boxes(text):
    """Writing boxes go, with the signs that only join them; a label printed before a box stays
    ('D = [box]' is 'D =', as printed on the form), and so does a caption of up to three words after
    a box ('G = [box] Gold' is G = Gold)."""
    out = []
    for line in text.split("\n"):
        if "[box]" not in line:
            out.append(line)
            continue
        line = re.sub(rf"^\s*({LABEL}) ?{BOX}\s*$", r"\1", line)
        line = re.sub(rf"({LABEL} ?){BOX} (?=[^\W\d_][^\s=]*(?: [^\s=]+){{0,2}}(?:$| {LABEL}))", r"\1", line)
        line = re.sub(rf"^\s*({LABEL}) ?{BOX}\s*", r"\1 ", line)
        line = re.sub(rf"(\s*[=+×*/−-]\s*)?{BOX}", "", line)
        line = re.sub(r" {2,}", " ", re.sub(r"^\s*[=+×]?\s*", "", line)).rstrip()
        if line.strip():
            out.append(line)
    return "\n".join(out)


def region_reads(rdir, key):
    return [drop_boxes(load_json(p)["text"]) for p in sorted((rdir / "reads").glob(f"{key}.read*.json"))]


def rules_reads(a, work, cfg, spent):
    """Queue entries that transcribe every rules region until every word has a majority, then
    proofread it in enlarged halves. A region whose first read has exactly Tesseract's words is
    done after that read: two independent methods agree."""
    regions, rdir, keys, crops = rules_setup(work, cfg)
    reads = {i: region_reads(rdir, keys[i]) for i in crops}
    nxt = {i: len(list((rdir / "reads").glob(f"{keys[i]}.read*.json"))) for i in crops}
    ocr_path = {i: rdir / "reads" / f"{keys[i]}.ocr.txt" for i in crops}
    ocr = {i: p.read_text() if p.exists() else None for i, p in ocr_path.items()}
    busy, failed, proofed = Counter(), Counter(), set()
    layer = {i: region_layer(work, rdir, keys[i], regions[i]) for i in crops}

    def read_task(i, n):
        def run():
            prompt = RULES_PROMPT + (f"\n\nNote for this region: {regions[i]['note']}" if regions[i].get("note") else "")
            if layer[i]:
                prompt += ("\n\nThe PDF's text layer inside this region reads:\n<<<\n" + layer[i][:6000] + "\n>>>\n"
                           + LAYER_NOTE + " Text inside pictures is still left out as [image].")
            text, cost, usage = ask([enlarge(crops[i])], prompt, None, a.model)
            text = space_dots(html.unescape(text))
            save_json(rdir / "reads" / f"{keys[i]}.read{n}.json", {"text": text, "cost_usd": cost, "model": a.model,
                                                                         "usage": usage})
            spent.append(cost)
            return drop_boxes(text)
        return run

    def ocr_task(i):
        def run():
            try:
                text = ocr_region(work, regions[i])
            except (subprocess.CalledProcessError, OSError) as e:
                print(f"OCR of region {i} failed: {e}", file=sys.stderr)
                text = ""
            ocr_path[i].write_text(text)
            return text
        return run

    def proof_task(i, h, n):
        def run():
            out, cost, usage = ask([enlarge(halves(crops[i])[h])], PROOF_PROMPT, PROOF_SCHEMA, a.model)
            save_json(rdir / "reads" / f"{keys[i]}.proof{h}_{n}.json", {**out, "cost_usd": cost, "model": a.model,
                                                                                     "usage": usage})
            spent.append(cost)
        return run

    def read_done(i, text):
        busy[i] -= 1
        if text is None:
            failed[i] += 1
        else:
            reads[i].append(text)
        return more(i)

    def ocr_done(i, text):
        busy[i] -= 1
        ocr[i] = text
        return more(i)

    def more(i):
        rs = reads[i]
        if busy[i] or failed[i] >= 2:
            return []
        if len(rs) == 1 and (ocr_confirms(rs[0], ocr[i]) or layer_confirms(rs[0], layer[i], ocr[i])
                             or layer_settles(rs[0], layer[i], ocr[i])):
            return []
        if len(rs) < a.reads:
            need = a.reads - len(rs)
        elif len(rs) < a.max_reads and len({tuple(tokens(t)) for t in rs}) > 1 and (len(rs) < 3 or merge_reads(rs)[1]):
            need = 1
        else:
            if i in proofed:
                return []
            proofed.add(i)
            return [(proof_task(i, h, n), lambda _: [])
                    for h in range(2) for n in range(a.reads)
                    if not (rdir / "reads" / f"{keys[i]}.proof{h}_{n}.json").exists()]
        out = []
        for _ in range(need):
            busy[i] += 1
            nxt[i] += 1
            out.append((read_task(i, nxt[i] - 1), lambda t, i=i: read_done(i, t)))
        return out

    queue = []
    for i in crops:
        if ocr[i] is None:
            busy[i] += 1
            queue.append((ocr_task(i), lambda t, i=i: ocr_done(i, t)))
        if not reads[i]:
            busy[i] += 1
            nxt[i] += 1
            queue.append((read_task(i, nxt[i] - 1), lambda t, i=i: read_done(i, t)))
        else:
            queue += more(i)
    return queue


def rules_report(a, work, cfg):
    regions, rdir, keys, crops = rules_setup(work, cfg)
    conflicts, confirmed, by_layer, order = [], 0, 0, []
    texts = {}
    for i in crops:
        rs = region_reads(rdir, keys[i])
        ocr_file = rdir / "reads" / f"{keys[i]}.ocr.txt"
        ocr_text = ocr_file.read_text() if ocr_file.exists() else ""
        layer = region_layer(work, rdir, keys[i], regions[i])
        one = len(rs) == 1 and ocr_file.exists()
        confirmed += one and ocr_confirms(rs[0], ocr_text)
        by_layer += one and not ocr_confirms(rs[0], ocr_text) and layer_confirms(rs[0], layer, ocr_text)
        seen = ocr_wordset(ocr_text, *rs)
        trusted = bool(rs) and bool(ocr_text) and layer_fit(rs[0], layer, seen)[1]
        if trusted:
            rs = [layer_fit(t, layer, seen)[0] for t in rs]
        text, unresolved = merge_reads(rs) if rs else ("", [])
        proofs = [m for p in sorted((rdir / "reads").glob(f"{keys[i]}.proof*.json")) for m in load_json(p)["misspelled"]]
        fixes, spelled_ok = [], set()
        if rs:
            text, unresolved, fixes, spelled_ok = rules_second_pass(a, work, rdir, keys[i], regions[i], crops[i], text,
                                                                   unresolved, [m["printed"] for m in proofs],
                                                                   spelling=not trusted)
        text = layer_forms(text, layer, ocr_text)
        texts[i] = text
        (rdir / f"region_{i:02d}.txt").write_text(text)
        spelling = [f for f in spelling_flags(text, proofs) if bare(f["transcribed"]) not in spelled_ok]
        if trusted:
            # The trusted text layer has the printed spelling; a proofreader's other spelling is its own.
            printed = {bare(w) for w in layer_join(layer).split()}
            spelling = [f for f in spelling if bare(f["transcribed"]) not in printed]
        ocr_seen = {bare(w) for w in ocr_words(ocr_file.read_text())} if ocr_file.exists() else set()
        for f in spelling:
            f["tesseract_agrees"] = bare(f["printed"]) in ocr_seen
        if not rs:
            unresolved = [{"kept": "", "alternatives": ["(no read succeeded; run `rules` again)"]}]
        ocr_tokens = set(layer_tokens(ocr_text))
        lost = [w for w in missing_from(layer, text) if w in ocr_tokens]
        if unresolved or spelling or lost or fixes:
            conflicts.append({"region": i, "image": str(rdir / f"region_{i:02d}.png"), "reads": len(rs),
                              "unresolved": unresolved, "spelling": spelling, "layer": lost, "fixed": fixes})
    order_ids = sorted(texts)
    for i, j in zip(order_ids, order_ids[1:]):
        lines_i = [l for l in texts[i].strip().split("\n") if l.strip()]
        lines_j = [l for l in texts[j].strip().split("\n") if l.strip()]
        if not lines_i or not lines_j:
            continue
        last, first = lines_i[-1].strip(), lines_j[0].strip()
        if (not last.startswith("#") and len(last.split()) >= 6 and re.search(r"[\w,]$", last)
                and re.fullmatch(r"[^\W\d_]+,?", last.split()[-1]) and last.split()[-1][:1].islower()
                and (first.startswith("#") or re.match(r"(\d+[.)]|- )", first))):
            order.append((i, j, last[-60:], first[:60]))
    save_json(work / "rules_conflicts.json", conflicts)
    save_json(rdir / "regions.json", keys)
    same = sum(1 for i in crops if len({tuple(tokens(t)) for t in region_reads(rdir, keys[i])}) == 1)
    print(f"{len(crops)} regions transcribed; {confirmed} confirmed by Tesseract and {by_layer} by the PDF's text layer "
          f"after one read, {same - confirmed - by_layer} with all reads identical")
    for c in conflicts:
        print(f"REGION {c['region']} ({c['image']}):")
        for u in c["unresolved"][:10]:
            print(f"    NO MAJORITY after {c['reads']} reads. kept: {u['kept']!r}\n        alternatives: {u['alternatives']!r}")
        for f in c.get("fixed", []):
            print(f"    SPELLING FIXED: {f['was']!r} -> {f['now']!r}, as the word alone shows it ({f['image']})")
        for f in c["spelling"]:
            print(f"    SPELLING: proofreaders saw {f['printed']!r} ({f['context']!r}); transcription has {f['transcribed']!r}"
                  + ("; Tesseract also reads it as printed" if f["tesseract_agrees"] else ""))
        if c.get("layer"):
            print(f"    TEXT LAYER: in the text layer and Tesseract's reading, not in the transcription: {' '.join(c['layer'][:15])}")
    for i, j, last, first in order:
        print(f"ORDER: region {i} ends mid-sentence ({last!r}) and region {j} starts a new section ({first!r})")
    if any(c.get("layer") for c in conflicts):
        print(HELP["rules_layer"])
    if order:
        print(HELP["order"])
    if any(c["unresolved"] for c in conflicts):
        print(HELP["no_majority"])
    if any(c["spelling"] for c in conflicts):
        print(HELP["rules_spelling"])
    print(f"details in {work / 'rules_conflicts.json'}; total cost so far: ${total_cost(work):.4f}")
    cmd_preview(a)


def cmd_rules(a):
    work, cfg = Path(a.work), load_config(a)
    spent = []
    run_queue(rules_reads(a, work, cfg, spent), a.jobs)
    print(f"spent ${sum(spent):.4f} on rules reads this run")
    rules_report(a, work, cfg)


# ---------------------------------------------------------------- assemble / cost

def cmd_assemble(a):
    work, cfg = Path(a.work), load_config(a)
    out = Path(cfg.get("output", "results"))
    out.mkdir(parents=True, exist_ok=True)

    regions = cfg.get("rules_regions", [])
    keys = {str(i): region_key(r) for i, r in enumerate(regions)}
    if load_json(work / "rules" / "regions.json") != keys:
        sys.exit("rules_regions changed since the last `rules` run; run `rules` again")
    if coverage(work, cfg) and not a.force:
        sys.exit("text outside every rules region; run `preview`, then cover it or list it in `rules_excluded`")
    if region_cuts(work, cfg) and not a.force:
        sys.exit("a rules region edge cuts text; run `preview`, then move the edge or accept it in `edges_ok`")
    rules = []
    for i in range(len(regions)):
        p = work / "rules" / f"region_{i:02d}.txt"
        if not p.exists():
            sys.exit(f"rules region {i} not transcribed; run `rules` first")
        rules.append(p.read_text().strip())
    text = "\n\n".join(rules) + "\n"
    for fix in cfg.get("rules_fixes", []):
        if fix["find"] not in text:
            sys.exit(f"rules_fixes: {fix['find']!r} not found")
        text = text.replace(fix["find"], fix["replace"])
    (out / "rules.txt").write_text(text)
    write_review(work, cfg)

    groups, designs = build_resolved(work, cfg)
    declared = {k["id"]: {f"fields.{f['name']}" for f in k.get("fields", [])} for k in cfg["kinds"]}
    blank = [d for d, v in designs.items() if declared.get(v.get("kind")) and declared[v["kind"]] <= set(v["unsettled"])]
    if blank:
        sys.exit(f"designs {blank} have no value for any field of their kind, so readers didn't read them as that kind. "
                 "Rewrite the kind's description for the crop as readers see it and run `read` again; --force doesn't "
                 "cover these. If the image really shows no legible value, set each field to null by override with the reason.")
    open_conflicts = [d for d, v in designs.items() if v["unsettled"] or v.get("orientation") in TURN]
    if open_conflicts and not a.force:
        sys.exit(f"unresolved or sideways designs {open_conflicts}; resolve them (see `check`), or pass --force to mark them low confidence")
    items = load_json(work / "items.json")
    item_design = {k: d for d, ms in groups["designs"].items() for k in ms}
    overrides = cfg.get("overrides", {})
    kinds = {k["id"]: k for k in cfg["kinds"]}
    out_items, out_keys = [], []
    for it in items:
        out_keys.append(it["key"])
        d = item_design[it["key"]]
        v = dict(designs[d])
        v["fields"] = dict(v.get("fields") or {})
        notes = [f"design {d} ({len(v['members'])} identical copies); {v['reads']} independent reads"]
        if it["key"] in overrides:
            apply_override(v, overrides[it["key"]].get("set", {}))
            notes.append(f"overridden: {overrides[it['key']].get('reason', '')}")
        if v.get("overridden"):
            notes.append(f"design overridden: {overrides[d].get('reason', '')}")
        if v.get("orientation") in TURN:
            v["unsettled"] = v["unsettled"] + ["orientation"]
        conf = "low" if v["unsettled"] else "high" if v.get("unanimous") and not v.get("overridden") else "medium"
        if v["unsettled"]:
            notes.append(f"unresolved: {v['unsettled']} votes {json.dumps(v.get('votes', {}), ensure_ascii=False)}")
        if not v.get("text_settled", True):
            notes.append("text: reads differed; closest-to-consensus read kept")
        if v.get("arbiter"):
            notes.append("decided by the second model where readers split: " + ", ".join(x["attr"] for x in v["arbiter"]))
        if v.get("spelled"):
            notes.append("spelling from the word alone: " + ", ".join(f"{f['was']} -> {f['now']}" for f in v["spelled"]))
        kind = v.get("kind") if v.get("kind") in kinds else "other"
        if "row" in it:
            src = {"file": it["file"], "page": it["page"], "row": it["row"], "col": it["col"]}
            src |= {k: it[k] for k in ("back_page", "back_row", "back_col") if k in it}
            item_id = f"{Path(it['file']).stem}#p{it['page']}_r{it['row']}_c{it['col']}"
        else:
            src, item_id = {"file": it["file"], "page": it["page"]}, it["label"]
        out_items.append({
            "id": item_id, "kind": kind, "source": src,
            "title": v.get("title"), "fields": {f["name"]: v["fields"].get(f["name"]) for f in kinds.get(kind, {}).get("fields", [])},
            "text": v.get("text"), "back": v.get("back"), "from_rules": False, "confidence": conf,
            "notes": "; ".join(notes)})
    for join in cfg.get("join", []):
        keys = join["keys"] if isinstance(join, dict) else join
        missing = [k for k in keys if k not in out_keys]
        if missing:
            sys.exit(f"join: items {missing} not found (keys as in work/items)")
        parts = [out_items[out_keys.index(k)] for k in keys]
        whole = join_parts(parts, join["title"] if isinstance(join, dict) else parts[0].get("title"))
        whole["notes"] += f"; joined from {len(parts)} parts printed apart: {' '.join(keys)}"
        whole["confidence"] = min((p["confidence"] for p in parts), key=["low", "medium", "high"].index)
        for p in parts[1:]:
            i = out_items.index(p)
            del out_items[i], out_keys[i]
    inv, inv_flags = inventory.load(work), []
    if inv:
        inventory.log_version(work, inv)
        inv_flags += inventory.apply_names(cfg, inv, out_items)
    out_items += expand_rules_items(cfg) + expand_copies(cfg, [i for i in out_items if not i["from_rules"]])[0]
    if inv:
        more, flags = inventory.expand(cfg, inv, out_items)
        out_items += more
        read = defaultdict(list)
        for v in designs.values():
            if not v["unsettled"]:
                read[v.get("kind")].append(v)
        inv_flags += flags + inventory.document_flags(work, inv, cfg) + inventory.output_flags(cfg, inv, out_items, read)
    opened, waived = inventory.open_flags(cfg, inv_flags) if inv else (
        [("missing", "work/inventory.json is missing: write the inventory from the documents and run `inventory`")], [])
    count = Counter(i["kind"] for i in out_items)
    kind_list = [{"id": k["id"], "name": k["name"],
                  "fields": [{x: v for x, v in f.items() if x != "property"} for f in k.get("fields", [])],
                  "count_found": count[k["id"]],
                  "count_in_rules": k.get("count_in_rules"), "back": k.get("back"), "notes": k.get("notes", "")}
                 for k in cfg["kinds"]]
    if count["other"]:
        kind_list.append({"id": "other", "name": "Unclassified", "fields": [], "count_found": count["other"],
                          "count_in_rules": None, "back": None, "notes": "Readers could not agree on a kind."})
    doc = {"spec_version": "extraction-1.0", "game": cfg["game"], "sources": cfg["sources"],
           "component_kinds": kind_list, "items": out_items,
           "extraction_notes": cfg.get("extraction_notes", []) + [
               f"Inventory line left open by decision ({fid}): {msg} Reason: {why}" for fid, msg, why in waived] + [
               f"Inventory line unresolved ({fid}): {msg}" for fid, msg in opened] + [
               f"Each of {len(designs)} unique designs (pixel-identical fronts grouped) was read by independent "
               f"single-component model calls until every value had a majority; {sum(1 for v in designs.values() if v.get('unanimous'))} "
               f"designs were unanimous, {sum(1 for v in designs.values() if v.get('overridden'))} were resolved by hand.",
               f"Model cost of all reads: ${total_cost(work):.4f}."]}
    save_json(work / "components.json", doc)
    exported = export(doc)
    save_json(out / "components.json", exported)
    errs = validate(doc) + validate(exported, "export.schema.json")
    print(f"wrote {work / 'components.json'}, {out / 'rules.txt'} and {out / 'components.json'}: "
          f"{'VALID' if not errs else 'INVALID'}")
    for e in errs[:30]:
        print("  ", e)
    print("items per kind:", dict(count))
    cmd_audit(a)
    print_inventory(opened, waived)
    if opened:
        sys.exit(f"NOT FINISHED: {len(opened)} INVENTORY line{'s' if len(opened) > 1 else ''} open. The files above are "
                 "written, with these lines in the notes of work/components.json as unresolved, but the output doesn't "
                 "yet agree with what the documents say the game has. Close each line "
                 "(fix it, or waive it with the reason) and run `assemble` again.")


def export(doc):
    """The extraction for the steps after it: no sources, ids, notes or confidence, and items that are
    identical without them merged into one entry with a count. An item counted from the rules joins
    the one variant shown in the files whose kind and fields it matches; the rules' name for it
    doesn't keep it apart."""
    merged = {}

    def add(i, key=None):
        piece = {k: i[k] for k in ("title", "fields", "text", "back") if i.get(k) not in (None, {})}
        key = key or json.dumps([i["kind"], piece], sort_keys=True)
        entry = merged.setdefault(key, {"kind": i["kind"], "count": 0} | piece)
        entry["count"] += 1
        for k in ("title", "text"):
            if i.get(k) and k not in entry:
                entry[k] = i[k]

    for i in doc["items"]:
        if not i["from_rules"]:
            add(i)
    shown = dict(merged)
    for i in doc["items"]:
        if i["from_rules"]:
            # A piece from the rules with a name of its own is not the printed piece with another name.
            same = [k for k, e in shown.items() if e["kind"] == i["kind"] and e.get("fields", {}) == (i["fields"] or {})
                    and (not i.get("title") or not e.get("title")
                         or inventory.tokens(i["title"]) == inventory.tokens(e["title"]))]
            add(i, same[0] if len(same) == 1 else None)
    kinds = [{k: v for k, v in kind.items() if k in ("id", "name", "fields", "back") and v not in (None, [])}
             for kind in doc["component_kinds"]]
    return {"game": doc["game"], "component_kinds": kinds, "components": list(merged.values())}


def cmd_export(a):
    save_json(a.out, export(load_json(a.file or Path(a.work) / "components.json")))
    print(f"wrote {a.out}")


def write_review(work, cfg):
    """Each rules region beside its transcription, with fixes and flags, for a final read by a person."""
    from html import escape
    flags = {c["region"]: c for c in load_json(work / "rules_conflicts.json", [])}
    fixes = cfg.get("rules_fixes", [])
    parts = []
    for i, r in enumerate(cfg.get("rules_regions", [])):
        text = escape((work / "rules" / f"region_{i:02d}.txt").read_text())
        for fix in fixes:
            text = text.replace(escape(fix["find"]), f"<mark>{escape(fix['replace'])}</mark>")
        notes = [f"no majority: {escape(u['kept'])} / {' / '.join(map(escape, u['alternatives']))}"
                 for u in flags.get(i, {}).get("unresolved", [])]
        notes += [f"proofreaders saw {escape(f['printed'])}, transcribed {escape(f['transcribed'])}"
                  for f in flags.get(i, {}).get("spelling", [])]
        parts.append(f"<h2>Region {i}: {escape(Path(r['file']).name)} page {r['page']}</h2>"
                     + "".join(f"<p class=flag>{n}</p>" for n in notes)
                     + f"<div class=row><img src='rules/region_{i:02d}.png'><pre>{text}</pre></div>")
    (work / "review.html").write_text(
        "<!doctype html><meta charset=utf-8><title>Rules review</title><style>"
        "body{font-family:sans-serif;margin:16px}.row{display:grid;grid-template-columns:1fr 1fr;gap:16px}"
        "img{width:100%;border:1px solid #ccc}pre{white-space:pre-wrap;font-size:15px;margin:0}"
        "mark{background:#ff0}.flag{color:#b00;margin:4px 0}</style>"
        "<p>Each rules region beside its transcription. Fixes from the config are highlighted; flags from the "
        "readers are in red. Read every region against its image.</p>" + "".join(parts))
    print(f"review page: {work / 'review.html'}")


def validate(doc, schema="components.schema.json"):
    from jsonschema import Draft202012Validator
    schema = json.loads((SKILL_DIR / schema).read_text())
    errs = [f"{'/'.join(map(str, e.absolute_path))}: {e.message[:200]}" for e in Draft202012Validator(schema).iter_errors(doc)]
    ids = [i["id"] for i in doc.get("items", [])]
    if len(ids) != len(set(ids)):
        errs.append("duplicate item ids")
    return errs


def total_cost(work):
    paths = (list((work / "reads").glob("*/*.json")) + list((work / "orient").glob("*/*.json"))
             + list((work / "rules" / "reads").glob("*.json")) + list((work / "calls").glob("*/*.json")))
    return sum(load_json(p).get("cost_usd", 0) for p in paths)


def cmd_cost(a):
    work = Path(a.work)
    reads = [load_json(p) for p in (work / "reads").glob("*/*.json")]
    orient = [load_json(p) for p in (work / "orient").glob("*/*.json")]
    rules = [load_json(p) for p in (work / "rules" / "reads").glob("*.read*.json")]
    proofs = [load_json(p) for p in (work / "rules" / "reads").glob("*.proof*.json")]
    print(f"orientation reads: {len(orient)} calls, ${sum(r['cost_usd'] for r in orient):.4f}")
    print(f"component reads: {len(reads)} calls, ${sum(r['cost_usd'] for r in reads):.4f}")
    print(f"rules reads: {len(rules)} calls, ${sum(r['cost_usd'] for r in rules):.4f}")
    print(f"proofreading reads: {len(proofs)} calls, ${sum(r['cost_usd'] for r in proofs):.4f}")
    for step, what in (("arbiter", "arbiter (designs)"), ("rules_arbiter", "arbiter (rules)"), ("spell", "word images"),
                       ("second", "second opinions"), ("opinion", "arbiter (second opinions)"), ("audit", "rules audit"),
                       ("pageread", "whole-page reads")):
        calls = [load_json(p) for p in (work / "calls" / step).glob("*.json")]
        print(f"{what}: {len(calls)} calls, ${sum(r.get('cost_usd', 0) for r in calls):.4f}")
    print(f"total: ${total_cost(work):.4f}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--work", default="work")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("render")
    s.add_argument("pdfs", nargs="+")
    s.add_argument("--dpi", type=int, default=300)
    s = sub.add_parser("stitch")
    s.add_argument("name", help="name of the joined page, used as a layout's file")
    s.add_argument("pdf")
    s.add_argument("grid", help='page numbers row by row, rows split by "/", each with an optional turn in degrees '
                                'clockwise, e.g. "1 2 / 4:180 3:180"')
    s.add_argument("--dpi", type=int, default=300)
    s = sub.add_parser("lines")
    s.add_argument("page", help="page render path or name, e.g. <pdf stem>_p1")
    s.add_argument("--min-frac", type=float, default=0.5)
    sub.add_parser("preview")
    sub.add_parser("crop")
    sub.add_parser("inventory")
    s = sub.add_parser("export")
    s.add_argument("file", nargs="?")
    s.add_argument("out", nargs="?", default="results/components.json")
    sub.add_parser("group")
    s = sub.add_parser("orient")
    s.add_argument("--model", default="haiku")
    s.add_argument("--jobs", type=int, default=12)
    for name in ("read", "check", "rules", "assemble", "audit", "cost"):
        s = sub.add_parser(name)
        s.add_argument("--model", default="haiku")
        s.add_argument("--second-model", default="sonnet",
                       help="the arbiter, second opinions, rules audit, and word images the reading model splits on")
        s.add_argument("--jobs", type=int, default=12)
        s.add_argument("--reads", type=int, default=2)
        s.add_argument("--max-reads", type=int, default=5)
        s.add_argument("--designs", nargs="*", help="only these designs")
        s.add_argument("--force", action="store_true")
    a = p.parse_args()
    globals()[f"cmd_{a.cmd}"](a)


if __name__ == "__main__":
    main()
