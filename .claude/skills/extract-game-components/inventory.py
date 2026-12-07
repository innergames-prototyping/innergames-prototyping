#!/usr/bin/env python3
"""The inventory: what the game has, written from the documents before any layout, and the checks
that hold the documents, the config and the output to it. Imported by extract.py; no model calls.

`work/inventory.json` lists every type of piece the files name. The script
- checks it against the documents (`document_flags`): every quoted sentence is on the page it is
  said to be on, a text given for a piece is the documents' own words, the arithmetic closes;
- makes the pieces it fully describes (`expand`): designs printed only in the rules, pieces no file
  shows, and the copies a printing note or a count per design asks for;
- holds the output to it (`output_flags`).
Each flag has an id, so one can be waived in the config with a reason (`inventory_waive`), except
a line about a quote or a file name.
"""
import difflib
import hashlib
import json
import re
import time
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

SORTS = ["text", "number", "colour", "picture", "mark"]
BECAUSE = ["shown", "contents", "handled"]
SOURCE = {"type": "object", "additionalProperties": False, "required": ["file", "page"],
          "properties": {"file": {"type": "string"}, "page": {"type": "integer", "minimum": 1}}}
SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["documents", "types"],
    "properties": {
        "documents": {"type": "array", "minItems": 1, "items": {
            "type": "object", "additionalProperties": False, "required": ["file", "what"],
            "properties": {"file": {"type": "string"}, "pages": {"type": "integer"}, "what": {"type": "string"}}}},
        "types": {"type": "array", "minItems": 1, "items": {
            "type": "object", "additionalProperties": False, "required": ["id", "name", "piece_because", "count", "printed"],
            "properties": {
                "id": {"type": "string", "pattern": "^[a-z][a-z0-9_]*$"},
                "name": {"type": "string", "minLength": 1},
                "piece_because": {"enum": BECAUSE},
                "count": {"type": ["integer", "null"], "minimum": 1},
                "says": {"type": "string"}, "source": SOURCE,
                "count_from": {"type": "string"},
                "printed": {"type": "array", "items": {
                    "type": "object", "additionalProperties": False, "required": ["file", "how"],
                    "properties": {"file": {"type": "string"}, "page": {"type": "integer"},
                                   "pages": {"type": "string"}, "how": {"enum": ["sheet", "picture", "photo"]}}}},
                "multiply": {"type": "array", "items": {
                    "type": "object", "additionalProperties": False, "required": ["factor", "says", "source"],
                    "properties": {"factor": {"type": "integer", "minimum": 2}, "says": {"type": "string"},
                                   "source": SOURCE}}},
                "sides": {"type": "object", "additionalProperties": False, "required": ["decision", "evidence"],
                          "properties": {"decision": {"enum": ["one-sided", "two-sided", "shared back"]},
                                         "back_prints": {"enum": ["nothing", "pattern or logo", "name", "sentences"]},
                                         "evidence": {"type": "string", "minLength": 1}}},
                "names": {"enum": ["on the piece", "elsewhere", "none"]},
                "naming": {"type": "string"},
                "told_apart_by": {"type": "array", "items": {
                    "type": "object", "additionalProperties": False, "required": ["property", "sort"],
                    "properties": {"property": {"type": "string", "minLength": 1}, "sort": {"enum": SORTS},
                                   "values": {"type": "array", "items": {"type": "string"}}}}},
                "carries": {"type": "array", "items": {"type": "string", "minLength": 1}},
                "designs": {"type": "array", "items": {
                    "type": "object", "additionalProperties": False, "required": ["name"],
                    "properties": {"name": {"type": "string", "minLength": 1},
                                   "count": {"type": "integer", "minimum": 1},
                                   "printed": {"enum": ["files", "rules"]},
                                   "says": {"type": "string"}, "source": SOURCE,
                                   "text": {"type": "string"}, "kind": {"type": "string"},
                                   "fields": {"type": "object"}}}},
                "notes": {"type": "string"}}}},
        "not_pieces": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["name", "why"],
            "properties": {"name": {"type": "string"}, "says": {"type": "string"}, "source": SOURCE,
                           "why": {"type": "string", "minLength": 1}}}},
        "notes": {"type": "string"}}}

HELP = (
    "INVENTORY lines compare work/inventory.json with the documents, the config and the items. The inventory "
    "says what the game has; the config and the readings must meet it. Decide each line from the documents: "
    "where the output is wrong, fix the config (a kind's `type`, a field's `property`, `names`, `copies`, an "
    "override from the image); where the inventory is wrong, correct it from the page that shows it and run "
    "`inventory` again (every version is kept in work/inventory.log). Never change the inventory just to "
    "make a line go away. `assemble` ends with NOT FINISHED while a line is open, and notes it as unresolved. "
    "A line the files really leave open (they contradict each other, a piece is covered on the only picture of "
    "it) is closed with "
    "`\"inventory_waive\": [{\"flag\": \"<the id in brackets>\", \"reason\": \"<what the files show>\"}]`; "
    "it is then written into the output's notes. A quote: or file: line can't be waived.")


def load(work):
    p = Path(work) / "inventory.json"
    return json.loads(p.read_text()) if p.exists() else None


def tokens(text):
    """Words for comparing: case folded, punctuation dropped, a word broken or joined by a hyphen as one."""
    text = unicodedata.normalize("NFKC", text or "").replace("\xad", "")
    return re.findall(r"[^\W_]+", re.sub(r"(\w)-\s*(\w)", r"\1\2", text).casefold())


def contains(hay, needle):
    """Whether the token list `needle` is a contiguous run of `hay`."""
    n = len(needle)
    if not n:
        return True
    first = needle[0]
    return any(hay[i] == first and hay[i:i + n] == needle for i in range(len(hay) - n + 1))


def has_name(where, name):
    """Whether the token list `where` holds the name: its words in a row, or written together or with a
    hyphen (a title printed "Night-Watch" for the rules' "Night Watch")."""
    n = tokens(name) if isinstance(name, str) else name
    return contains(where, n) or (len("".join(n)) >= 5 and "".join(n) in ["".join(where[i:j]) for i in range(len(where))
                                                                         for j in range(i + 1, min(len(where), i + len(n) + 1) + 1)])


def factor(t):
    f = 1
    for m in t.get("multiply", []):
        f *= m["factor"]
    return f


def validate(inv):
    from jsonschema import Draft202012Validator
    errs = [f"{'/'.join(map(str, e.absolute_path)) or 'inventory'}: {e.message[:200]}"
            for e in Draft202012Validator(SCHEMA).iter_errors(inv)]
    if errs:
        return errs
    files = {d["file"] for d in inv["documents"]}
    ids = Counter(t["id"] for t in inv["types"])
    errs += [f"type id {i!r} is used {n} times" for i, n in ids.items() if n > 1]
    for t in inv["types"]:
        where = f"type {t['id']}"
        if t["count"] is not None and not (t.get("says") and t.get("source")):
            errs.append(f"{where}: a count needs `says` (the printed words that give it) and `source`")
        if t["count"] is None and not t.get("count_from"):
            errs.append(f"{where}: `count` is null, so say in `count_from` where the number comes from "
                        "(\"counted on the sheet\"), or give the printed count")
        if t["piece_because"] == "shown" and not t["printed"]:
            errs.append(f"{where}: piece_because is \"shown\" but `printed` is empty: name the file and page that "
                        "shows it, or give the contents list or instruction that makes it a piece")
        if t["piece_because"] != "shown" and not t.get("says"):
            errs.append(f"{where}: piece_because {t['piece_because']!r} needs `says` and `source`")
        sides = t.get("sides") or {}
        if sides.get("decision") == "shared back" and "back_prints" not in sides:
            errs.append(f"{where}: sides is \"shared back\", so say in `back_prints` what the back prints: "
                        "\"nothing\", \"pattern or logo\", \"name\" or \"sentences\"")
        if sides.get("decision") == "shared back" and sides.get("back_prints") == "sentences":
            errs.append(f"{where}: a shared back is described once and not read, so the sentences it prints would be "
                        "lost. Words printed on a back must reach the output: make the backs a type of their own, "
                        "printed on their page (they are then cut and read like any piece), and set this type to "
                        "\"one-sided\"; or, where each back belongs to its own front, \"two-sided\"")
        if not t["printed"] and t["count"] is None and t["piece_because"] != "contents":
            errs.append(f"{where}: no file shows it and no count is given; a piece only in the rules needs the "
                        "printed number, or it belongs in `not_pieces`. (A line of a contents list without a "
                        "number is one piece: piece_because \"contents\" with the line as `says`.)")
        for p in t["printed"]:
            if p["file"] not in files:
                errs.append(f"{where}: printed file {p['file']!r} is not in `documents`")
        for s in [t.get("source")] + [m["source"] for m in t.get("multiply", [])] + [d.get("source") for d in t.get("designs", [])]:
            if s and s["file"] not in files:
                errs.append(f"{where}: source file {s['file']!r} is not in `documents`")
        names = Counter(" ".join(tokens(d["name"])) for d in t.get("designs", []))
        errs += [f"{where}: design name {n!r} is listed {c} times" for n, c in names.items() if c > 1]
        for d in t.get("designs", []):
            if d.get("printed") == "rules" and not (d.get("count") and d.get("source")):
                errs.append(f"{where}, design {d['name']!r}: a design printed only in the rules needs `count` and `source`")
            if d.get("text") and not d.get("source"):
                errs.append(f"{where}, design {d['name']!r}: `text` needs the `source` page it is copied from")
    return errs


# ---------------------------------------------------------------- the documents' text

def doctext_path(work, file):
    return Path(work) / "doctext" / f"{Path(file).stem}.json"


def doc_pages(work, file):
    """{page: {"layer": text in reading order, "layout": text as laid out, "ocr": Tesseract's or None}}."""
    path = doctext_path(work, file)
    d = json.loads(path.read_text()) if path.exists() else {"pages": []}
    return {p["page"]: p for p in d["pages"]}


def rendered(work):
    """The names of the rendered documents, or None for a replay of a run from before work/doctext."""
    d = Path(work) / "doctext"
    return sorted(json.loads(p.read_text())["file"] for p in d.glob("*.json")) if d.is_dir() else None


def not_rendered(work, file):
    """A message when `file` is not a rendered document (a misspelled or invented name), else None."""
    have = rendered(work)
    if have is None or doctext_path(work, file).exists():
        return None
    return (f"{file!r} was not rendered (work/doctext has: {', '.join(have) or 'nothing'}): name the file as "
            "the folder names it")


def rules_text(work, cfg, file, page):
    """The rules regions already transcribed on that page (the voted reading of a scan beats its OCR)."""
    out = []
    for i, r in enumerate((cfg or {}).get("rules_regions", [])):
        p = Path(work) / "rules" / f"region_{i:02d}.txt"
        if r.get("file") == file and r.get("page") == page and p.exists():
            out.append(p.read_text())
    return "\n".join(out)


def find_quote(work, cfg, quote, source, exact):
    """None when the quote is on its page, else a message. `exact`: its words must stand there in a row
    (a text copied for a piece); otherwise nearly all of them must be on the page (a count sentence, which
    a table or a column layout can break up). A page read by OCR only is held to 85% of the words."""
    q = tokens(quote)
    if not q:
        return None
    missing = not_rendered(work, source["file"])
    if missing:
        return missing
    pages = doc_pages(work, source["file"])
    if not pages:
        return None  # a replay without doctext: nothing to compare with
    pg = pages.get(source["page"])
    if pg is None:
        return f"{source['file']} has no page {source['page']}"

    def on(p, page_no):
        texts = [p.get("layer") or "", p.get("layout") or "", rules_text(work, cfg, source["file"], page_no)]
        if any(contains(tokens(t), q) for t in texts + [p.get("ocr") or ""]):
            return True
        nxt = pages.get(page_no + 1)
        if exact and page_no == source["page"] and nxt:
            # A text that runs on over the page break: its first words end this page (a page number may
            # follow) and the rest stands in a row near the top of the next page.
            for k in ("layer", "layout", "ocr"):
                words, top = tokens(p.get(k) or ""), tokens(nxt.get(k) or "")[:120]
                for i in range(len(q) - 1, 0, -1):
                    if any(words[len(words) - s - i:len(words) - s] == q[:i] for s in range(4)) and contains(top, q[i:]):
                        return True
        have = set(w for t in texts for w in tokens(t))
        ocr = set(tokens(p.get("ocr") or ""))
        share = sum(w in have for w in q) / len(q)
        if not exact and share >= 0.9:
            return True
        return bool(ocr) and not have and sum(w in ocr for w in q) / len(q) >= 0.85

    if on(pg, source["page"]):
        return None
    others = [n for n, p in pages.items() if n != source["page"] and on(p, n)]
    if others:
        return f"not on page {source['page']} of {source['file']}, but on page {', '.join(map(str, others[:4]))}: correct the page"
    words = tokens((pg.get("layer") or "") + " " + rules_text(work, cfg, source["file"], source["page"])) or tokens(pg.get("ocr") or "")
    m = difflib.SequenceMatcher(None, words, q, autojunk=False).find_longest_match(0, len(words), 0, len(q))
    near = " ".join(words[max(0, m.a - m.b):m.a - m.b + len(q) + 2]) if m.size >= 2 else ""
    return (f"these words are not on page {source['page']} of {source['file']} as written"
            + (f"; the page has: \"{near[:240]}\"" if near else "")
            + ". Copy the page's own words, letter for letter (work/doctext), typos included")


def page_break(work, quote, source, slack=3):
    """The first words of the next page when the quote stops where its page stops (at most `slack` words
    before the end: a page number), else None. A description cut at a page break looks complete."""
    q = tokens(quote)
    pages = doc_pages(work, source["file"])
    pg, nxt = pages.get(source["page"]), pages.get(source["page"] + 1)
    if not q or not pg or not nxt:
        return None
    for k in ("layer", "ocr"):
        words = tokens(pg.get(k) or "")
        after = (nxt.get(k) or nxt.get("layer") or nxt.get("ocr") or "").split()
        if words and after and any(words[len(words) - s - len(q):len(words) - s] == q for s in range(slack + 1)):
            return " ".join(after[:30])
    return None


def document_flags(work, inv, cfg=None):
    """Flags from comparing the inventory with the documents and with itself."""
    flags = []
    for d in inv["documents"]:
        missing = not_rendered(work, d["file"])
        if missing:
            flags.append((f"file:{slug(d['file'])}", f"documents: {missing}"))
    for t in inv["types"]:
        tid = t["id"]
        if t.get("says") and t.get("source"):
            why = find_quote(work, cfg, t["says"], t["source"], False)
            if why:
                flags.append((f"quote:{tid}", f"type {tid}: \"{t['says'][:80]}\": {why}"))
        for i, m in enumerate(t.get("multiply", [])):
            why = find_quote(work, cfg, m["says"], m["source"], False)
            if why:
                flags.append((f"quote:{tid}:multiply{i}", f"type {tid}, multiply: \"{m['says'][:80]}\": {why}"))
        for d in t.get("designs", []):
            for key, exact in (("says", False), ("text", True)):
                if d.get(key) and d.get("source"):
                    why = find_quote(work, cfg, d[key], d["source"], exact)
                    if why:
                        flags.append((f"quote:{tid}:{slug(d['name'])}:{key}",
                                      f"type {tid}, design {d['name']!r}, {key} \"{d[key][:60]}\": {why}"))
            more = page_break(work, d["text"], d["source"]) if d.get("text") and d.get("source") else None
            if more:
                flags.append((f"short:{tid}:{slug(d['name'])}",
                              f"type {tid}, design {d['name']!r}: its text stops where page {d['source']['page']} stops. "
                              f"The next page begins: \"{more[:200]}\". If the description runs on there (sub-points, "
                              "outcomes, a last sentence), add those words to the design's `text`, letter for letter; "
                              "the `source` stays the page where it starts. If the next page starts something else, "
                              "waive this line"))
        designs = t.get("designs", [])
        if t["count"] is not None and designs and all(d.get("count") for d in designs):
            total = sum(d["count"] for d in designs) * factor(t)
            if total != t["count"]:
                flags.append((f"sum:{tid}", f"type {tid}: its designs add up to {sum(d['count'] for d in designs)}"
                              + (f" x {factor(t)} (multiply)" if factor(t) > 1 else "")
                              + f" = {total}, but its count is {t['count']} ({t.get('says', '')!r}). Find which the "
                              "documents say: a design missing from the list, a count per player or per colour, or a "
                              "printing note"))
    for n in inv.get("not_pieces", []):
        if n.get("says") and n.get("source"):
            why = find_quote(work, cfg, n["says"], n["source"], False)
            if why:
                flags.append((f"quote:not:{slug(n['name'])}", f"not_pieces {n['name']!r}: {why}"))
    return flags


def slug(s):
    return "_".join(tokens(s))[:40]


def summary(inv):
    lines = []
    for t in inv["types"]:
        where = ", ".join(f"{p['file']} p{p.get('page') or p.get('pages') or '?'} ({p['how']})" for p in t["printed"]) or "no file shows it"
        count = t["count"] if t["count"] is not None else f"? ({t.get('count_from', '')})"
        mult = "".join(f" x{m['factor']} ({m['says'][:40]!r})" for m in t.get("multiply", []))
        lines.append(f"  {t['id']}: {count}{mult} {t['name']!r}, {t['piece_because']}; {where}")
        if t.get("told_apart_by"):
            lines.append("      told apart by: " + "; ".join(f"{p['property']} ({p['sort']})" for p in t["told_apart_by"]))
        if t.get("names"):
            lines.append(f"      names: {t['names']}" + (f" ({t['naming']})" if t.get("naming") else ""))
        ds = t.get("designs", [])
        if ds:
            lines.append(f"      {len(ds)} designs: " + ", ".join(
                f"{d['name']}" + (f" x{d['count']}" if d.get("count") else "")
                + (" [rules" + (", with text" if d.get("text") else ", NO text") + "]" if d.get("printed") == "rules" else "")
                for d in ds[:40]) + (" ..." if len(ds) > 40 else ""))
        if t.get("carries"):
            lines.append("      carries: " + ", ".join(t["carries"]))
    for n in inv.get("not_pieces", []):
        lines.append(f"  not a piece: {n['name']} ({n['why'][:80]})")
    return "\n".join(lines)


def log_version(work, inv):
    """Keep every version of the inventory, so a later reader can see what changed after the reading."""
    work = Path(work)
    digest = hashlib.sha1(json.dumps(inv, sort_keys=True).encode()).hexdigest()[:12]
    log = work / "inventory.log"
    seen = log.read_text() if log.exists() else ""
    if digest in seen:
        return
    n = seen.count("\n") + 1
    (work / "inventory_versions").mkdir(exist_ok=True)
    (work / "inventory_versions" / f"v{n:02d}.json").write_text(json.dumps(inv, indent=1, ensure_ascii=False))
    stage = "after reading" if (work / "reads").exists() else "after layout" if (work / "items.json").exists() else "before layout"
    counts = ", ".join(f"{t['id']}={t['count']}" for t in inv["types"])
    with log.open("a") as f:
        f.write(f"v{n:02d} {digest} {time.strftime('%H:%M:%S')} {stage}: {len(inv['types'])} types ({counts})\n")


# ---------------------------------------------------------------- config and output

def type_kinds(cfg, inv):
    """{type id: [kind ids]} from each kind's `type`."""
    out = defaultdict(list)
    for k in cfg.get("kinds", []):
        if k.get("type"):
            out[k["type"]].append(k["id"])
    return out


def unshown(t):
    return not t["printed"]


def inject_kinds(cfg, inv):
    """A type no file shows needs no kind in the config: it gets one here (no fields, nothing to read)."""
    if not inv or "kinds" not in cfg:
        return
    known = {t["id"] for t in inv["types"]}
    for k in cfg["kinds"]:
        if "type" not in k and k["id"] in known:
            k["type"] = k["id"]  # a kind named as its type is that type
    have, ids = type_kinds(cfg, inv), {k["id"] for k in cfg["kinds"]}
    for t in inv["types"]:
        rules_only = unshown(t) or any(d.get("printed") == "rules" for d in t.get("designs", []))
        if not have.get(t["id"]) and rules_only and t["id"] not in ids:
            cfg["kinds"].append({"id": t["id"], "name": t["name"], "type": t["id"], "fields": [],
                                 "description": "", "unprinted": True,
                                 "notes": "No file shows these pieces; from the inventory of what the files name."})


def item_words(v):
    fields = " ".join(" ".join(map(str, x)) if isinstance(x, list) else str(x)
                      for x in (v.get("fields") or {}).values() if x is not None)
    return tokens(f"{v.get('title') or ''} \n {v.get('text') or ''} \n {v.get('back') or ''} \n {fields}")


def design_of(t, v):
    """The inventory design an item is: the longest design name its title holds; an item without a
    title is looked up by its text."""
    where = tokens(v.get("title") or "") or tokens(v.get("text") or "")
    best = None
    for d in t.get("designs", []):
        n = tokens(d["name"])
        if has_name(where, n) and (best is None or len(n) > len(tokens(best["name"]))):
            best = d
    return best


def fits(v, where):
    for f, want in (where or {}).items():
        got = v.get("title") if f == "title" else (v.get("fields") or {}).get(f)
        if not (got in want if isinstance(want, list) else got == want):
            return False
    return True


def apply_names(cfg, inv, items):
    """`names` entries put the name the files print for a design (in the rules, in a caption beside its
    picture) on the printed items it belongs to: `{"kind": k, "where": {field: value}, "design": name}`.
    An item that already has another title is left as it is and flagged."""
    flags = []
    kinds = {k["id"]: k for k in cfg.get("kinds", [])}
    types = {t["id"]: t for t in inv["types"]}
    for i, e in enumerate(cfg.get("names", [])):
        k = kinds.get(e.get("kind"))
        t = types.get((k or {}).get("type"))
        d = next((d for d in (t or {}).get("designs", []) if tokens(d["name"]) == tokens(e.get("design", ""))), None)
        if not k or not t or not d:
            flags.append((f"names:{i}", f"names entry {i} ({e.get('kind')}, {e.get('design')!r}): "
                          + ("no such kind" if not k else "the kind has no inventory `type`" if not t else
                             f"type {t['id']} has no design of that name (it has: {', '.join(x['name'] for x in t.get('designs', []))[:200]})")))
            continue
        hit = [v for v in items if v.get("kind") == e["kind"] and fits(v, e.get("where"))]
        if not hit:
            flags.append((f"names:{i}", f"names entry {i}: no printed item of kind {e['kind']} fits {e.get('where')}, "
                          f"so no item gets the name {d['name']!r}. Compare `where` with the values that were read"))
        for v in hit:
            if not (v.get("title") or "").strip():
                v["title"] = d["name"]
            elif not has_name(tokens(v["title"]) + tokens(v.get("text") or ""), d["name"]):
                flags.append((f"names:{i}:{slug(v['title'])}",
                              f"names entry {i} gives {e.get('where')} the name {d['name']!r}, but the item reads the "
                              f"title {v['title']!r}. Open its crop: if that title is print of another piece lying on it, "
                              "or a misreading, override `title`; if it is the piece's own printed name, correct the inventory"))
    # A type whose pieces all have the one name, which the pieces themselves don't print.
    of_type = type_kinds(cfg, inv)
    for t in inv["types"]:
        # Not where the pieces are told apart by a number or by their words: such pieces are known by
        # that value, and the type's name is the name of the group, not of each piece.
        by_value = any(p["sort"] in ("number", "text") for p in t.get("told_apart_by", []))
        if t.get("names") == "elsewhere" and not t.get("designs") and not by_value:
            for v in items:
                if v.get("kind") in of_type.get(t["id"], []) and not (v.get("title") or "").strip():
                    v["title"] = t["name"]
    return flags


def new_item(kind, src, n, title, text, fields, note, tag="inv"):
    stem = Path(src["file"]).stem
    return {"id": f"{stem}#p{src['page']}_{kind}_{tag}{n:02d}", "kind": kind, "source": {"file": src["file"], "page": src["page"]},
            "title": title, "fields": fields, "text": text, "from_rules": True, "confidence": "high", "notes": note}


def expand(cfg, inv, items):
    """The pieces the inventory describes beyond the files' items (dicts with kind, title, fields, text,
    back), given the items the files, `copies` and `rules_items` already give. Returns (items, flags).
    - A type no file shows, without designs: `count` pieces under the type's printed name.
    - A design printed only in the rules: its count (times the type's `multiply`), with its name and text.
    - A design the files show fewer times than its count, and a type with `multiply`: copies of the
      printed pieces, unless the config has its own `copies` for a kind of that type."""
    out, flags, seq = [], [], Counter()
    kinds = {k["id"]: k for k in cfg.get("kinds", [])}
    of_type = type_kinds(cfg, inv)
    own_copies = {e["kind"] for e in cfg.get("copies", [])}
    first_doc = {"file": inv["documents"][0]["file"], "page": 1}

    def add(kind, src, title, text, fields, note, tag="inv"):
        seq[(kind, tag)] += 1
        declared = [f["name"] for f in kinds[kind].get("fields", [])]
        out.append(new_item(kind, src, seq[(kind, tag)], title, text,
                            {f: (fields or {}).get(f) for f in declared}, note, tag))

    for t in inv["types"]:
        ks = of_type.get(t["id"], [])
        if not ks:
            continue
        f = factor(t)
        mine = [v for v in items if v.get("kind") in ks]
        designs = t.get("designs", [])
        by_design = defaultdict(list)
        for v in mine:
            d = design_of(t, v)
            by_design[d["name"] if d else None].append(v)
        if unshown(t) and not designs:
            # A contents list that names a piece without a number names one of it.
            for _ in range(max(0, (t["count"] or 1) - len(mine))):
                add(ks[0], t["source"], t["name"], None, None,
                    f"no file shows this piece; the files count it: {t.get('says', '')}")
            continue
        auto = not (own_copies & set(ks))
        for d in designs:
            have = by_design.get(d["name"], [])
            if d.get("printed") == "rules":
                kind = d.get("kind") or ks[0]
                if kind not in kinds:
                    flags.append((f"kind:{t['id']}:{slug(d['name'])}", f"type {t['id']}, design {d['name']!r}: kind {kind!r} is not in the config"))
                    continue
                bad = sorted(set(d.get("fields") or {}) - {x["name"] for x in kinds[kind].get("fields", [])})
                if bad:
                    flags.append((f"fields:{t['id']}:{slug(d['name'])}", f"type {t['id']}, design {d['name']!r}: fields {bad} are not declared for kind {kind}"))
                for _ in range(max(0, d["count"] * f - len(have))):
                    add(kind, d["source"], d["name"], d.get("text"), d.get("fields"),
                        f"printed only in the rules: {d.get('says') or d['name']}")
                continue
            if d.get("text"):
                # A printed design whose picture shows no more than its name (a small card on a photo):
                # the words the rules print for it are the record of what it says.
                known = tokens(d["name"]) + tokens(d["text"])
                for v in have:
                    own = tokens(v.get("text") or "")
                    if not contains(item_words(v), tokens(d["text"])) and all(w in known for w in own):
                        v["text"] = d["text"]
                        v["notes"] = ((v.get("notes") or "") + f" Text from the rules ({d['source']['file']} p{d['source']['page']}): "
                                      "the picture of the piece shows no more than its name.").strip()
            if d.get("count") and have and auto:
                want = d["count"] * f
                same = defaultdict(list)
                for v in have:
                    same[json.dumps([v.get("title"), v.get("fields"), v.get("text"), v.get("back")], sort_keys=True, ensure_ascii=False)].append(v)
                if len(have) < want and want % len(same) == 0 and all(len(vs) <= want // len(same) for vs in same.values()):
                    for vs in same.values():
                        for _ in range(want // len(same) - len(vs)):
                            add(vs[0]["kind"], d.get("source") or t.get("source") or first_doc, vs[0].get("title"),
                                vs[0].get("text"), vs[0].get("fields"),
                                f"another copy of a printed design, as the files count it: {d.get('says') or t.get('says', '')}", "copy")
                            out[-1]["back"] = vs[0].get("back")
        if not designs and auto and f == 1 and t["count"] and 0 < len(mine) < t["count"]:
            # One design that the files show fewer times than they count it (a photo of part of the set).
            v = mine[0]
            if all((x.get("title"), x.get("fields"), x.get("text"), x.get("back")) == (v.get("title"), v.get("fields"), v.get("text"), v.get("back"))
                   or x.get("from_rules") for x in mine) and not any(e.get("kind") in ks for e in cfg.get("rules_items", [])):
                for _ in range(t["count"] - len(mine)):
                    add(v["kind"], t.get("source") or first_doc, v.get("title"), v.get("text"), v.get("fields"),
                        f"another copy of a printed design, as the files count it: {t.get('says', '')}", "copy")
                    out[-1]["back"] = v.get("back")
        rest = by_design.get(None, [])
        if f > 1 and auto and rest and not any(d.get("count") for d in designs if d.get("printed") != "rules"):
            same = defaultdict(list)
            for v in rest:
                same[json.dumps([v.get("title"), v.get("fields"), v.get("text"), v.get("back")], sort_keys=True, ensure_ascii=False)].append(v)
            m = t["multiply"][0]
            for vs in same.values():
                for _ in range(len(vs) * (f - 1)):
                    add(vs[0]["kind"], m["source"], vs[0].get("title"), vs[0].get("text"), vs[0].get("fields"),
                        f"another copy of a printed design, as the files say: {m['says']}", "copy")
                    out[-1]["back"] = vs[0].get("back")
    return out, flags


def output_flags(cfg, inv, items, designs_read=None):
    """Flags from holding the config and all items (files, copies, rules_items, the inventory's own) to
    the inventory. `designs_read`: {kind: [values of each printed design]} for the property checks."""
    flags = []
    kinds = {k["id"]: k for k in cfg.get("kinds", [])}
    types = {t["id"]: t for t in inv["types"]}
    of_type = type_kinds(cfg, inv)
    for k in cfg.get("kinds", []):
        if not k.get("type"):
            flags.append((f"uncovered:{k['id']}", f"kind {k['id']} names no inventory `type`. Every kind is a type of piece "
                          "the inventory lists. If the documents name or show this piece, add its type to the inventory "
                          "with the page that shows it or the words that count it; if they only mention it in passing "
                          "(no count, no contents list, no instruction to take or place it, no file shows it), it is "
                          "not a piece: remove the kind and its rules_items, and list it under `not_pieces`"))
        elif k["type"] not in types:
            flags.append((f"uncovered:{k['id']}", f"kind {k['id']} names type {k['type']!r}, which the inventory doesn't have "
                          f"(it has: {', '.join(types)})"))
    for t in inv["types"]:
        tid, ks, f = t["id"], of_type.get(t["id"], []), factor(t)
        if not ks:
            flags.append((f"unmet:{tid}", f"type {tid} ({t['name']}, {t['count'] or 'counted on the sheet'}) has no kind: no item "
                          "of the output is one. Printed pieces need a layout and a kind with `\"type\": \"" + tid + "\"`; a "
                          "type no file shows gets its kind and items from the inventory when `printed` is []"))
            continue
        mine = [v for v in items if v.get("kind") in ks]
        if t["count"] is not None and len(mine) != t["count"]:
            shown = sum(1 for v in mine if not v.get("from_rules"))
            hint = ""
            if len(mine) < t["count"] and shown and t["count"] % shown == 0:
                hint = (f" The files show {shown}, {t['count'] // shown} times too few: if a file says to print or make "
                        "them more than once, or counts them per player or colour, put that sentence in the type's "
                        "`multiply`; if each design has its own count, give the designs their counts or use `copies`; "
                        "if the file shows only part of the set (a photo of the game laid out), add the pieces it "
                        "doesn't show as `rules_items` with their number.")
            elif len(mine) > t["count"]:
                hint = (" More than the files count: look for pieces cut twice (from a sheet and from a picture of it), "
                        "a split item, `rules_items` for pieces the inventory already makes, or a count the documents "
                        "state per player.")
            flags.append((f"count:{tid}", f"type {tid}: the files count {t['count']} ({t.get('says', '')!r}), the output has "
                          f"{len(mine)} ({shown} from the files).{hint}"))
        printed_n = sum(1 for v in mine if not v.get("from_rules"))
        if f > 1 and printed_n and len(mine) != printed_n * f and not any(
                d.get("printed") == "rules" or d.get("count") for d in t.get("designs", [])):
            m = t["multiply"][0]
            flags.append((f"multiply:{tid}", f"type {tid}: the files show {printed_n} and say {m['says']!r} (x{f}), which makes "
                          f"{printed_n * f}; the output has {len(mine)}. In `copies`, `each` is the total per design, not a "
                          "factor: a design printed twice on the sheet and printed twice over is 4. Remove the kind's "
                          "`copies` to let the inventory's `multiply` make the copies, or correct `each`"))
        by_design = defaultdict(list)
        for v in mine:
            d = design_of(t, v)
            by_design[d["name"] if d else None].append(v)
        nameless = [d["name"] for d in t.get("designs", []) if not by_design.get(d["name"])]
        if nameless:
            flags.append((f"name:{tid}", f"type {tid}: no item carries {'these names' if len(nameless) > 1 else 'this name'} "
                          f"in its title: {', '.join(nameless)}. Where the piece's own print lacks its name (it is "
                          "printed in the rules, or in a caption beside the picture), add a `names` entry that says "
                          "which printed design it is: "
                          f"{{\"kind\": \"{ks[0]}\", \"where\": {{\"<field>\": \"<value>\"}}, \"design\": \"{nameless[0]}\"}}; "
                          "where no file shows the piece, set the design's `printed` to \"rules\" with its count and text"))
        for d in t.get("designs", []):
            have = by_design.get(d["name"], [])
            fid = f"{tid}:{slug(d['name'])}"
            if not have:
                continue
            if d.get("count") and len(have) != d["count"] * f:
                flags.append((f"count:{fid}", f"type {tid}, design {d['name']!r}: the files count {d['count']}"
                              + (f" x {f}" if f > 1 else "") + f" ({d.get('says', '')!r}), the output has {len(have)}"))
            if d.get("text"):
                want = tokens(d["text"])
                short = [v for v in have if not contains(item_words(v), want)]
                if short:
                    flags.append((f"text:{fid}", f"type {tid}, design {d['name']!r}: {len(short)} of its {len(have)} items "
                                  f"lack the text the inventory gives it; the reading has {(short[0].get('text') or '')[:120]!r}. "
                                  "Open the crop. If the piece prints other words than the rules, the reading stands: waive "
                                  "this line with what the piece prints. If the reading is wrong, override `text` from the image"))
            elif d.get("printed") == "rules":
                flags.append((f"text:{fid}", f"type {tid}, design {d['name']!r} is printed only in the rules and has no "
                              "`text`: if the rules say what it is or does, copy those words into the design's `text` "
                              "(letter for letter, from work/doctext); if they only name it, waive this line"))
        if t.get("names") == "elsewhere" and t.get("designs") and by_design.get(None):
            flags.append((f"unnamed:{tid}", f"type {tid}: {len(by_design[None])} items carry none of the inventory's design "
                          f"names (titles: {', '.join(sorted({str(v.get('title')) for v in by_design[None]}))[:160]}). "
                          "Give each printed design its name with `names`"))
        if t.get("names") == "none":
            titled = sorted({v["title"] for v in mine if v.get("title") and not v.get("from_rules")})
            if titled:
                flags.append((f"titled:{tid}", f"type {tid} carries no name of its own, but items have titles: "
                              f"{', '.join(titled)[:200]}. A title here is usually print of another piece lying on it or "
                              "beside it: open the crop and set `title` to null by override where it isn't the piece's own print"))
        words = [w for v in mine for w in item_words(v)]
        for c in t.get("carries", []):
            if not contains(words, tokens(c)):
                flags.append((f"carries:{tid}:{slug(c)}", f"type {tid}: the inventory says {c!r} is printed on it, but no item "
                              "of this type has those words in its title, text or fields. Open the part that shows it: if a "
                              "reader took it for the title of another kind, set the part's text by override"))
        for p in t.get("told_apart_by", []):
            if p["sort"] == "text":
                continue
            fields = [(k, fd) for k in ks for fd in kinds[k].get("fields", []) if fd.get("property") == p["property"]]
            pid = f"{tid}:{slug(p['property'])}"
            if not fields:
                if all(kinds[k].get("unprinted") for k in ks):
                    continue
                flags.append((f"property:{pid}", f"type {tid} is told apart by {p['property']!r} ({p['sort']}), but no field of "
                              f"its kinds ({', '.join(ks)}) reads it. Give the kind a field for it with "
                              f"`\"property\": \"{p['property']}\"`"
                              + (", an `enum` of the names of the shapes or symbols (the files' own names where they print "
                                 "them), or a `list` of such names" if p["sort"] == "picture" else "")))
                continue
            for k, fd in fields:
                if p["sort"] == "picture" and fd["type"] not in ("enum", "list"):
                    flags.append((f"property:{pid}", f"field {fd['name']} of kind {k} reads the picture property "
                                  f"{p['property']!r} as free {fd['type']}: readers word a shape differently every time. "
                                  "Make it an `enum` of fixed names (or a `list` of them)"))
                vals = [json.dumps((v.get("fields") or {}).get(fd["name"]), sort_keys=True)
                        for v in (designs_read or {}).get(k, [])]
                if len(vals) >= 3 and len(set(vals)) == 1:
                    flags.append((f"property:{pid}", f"field {fd['name']} of kind {k} should tell its designs apart "
                                  f"({p['property']}), but reads {vals[0]} on all {len(vals)} designs: its description "
                                  "sends readers to the wrong place, or its values don't name what differs"))
    doubled = set()
    for e in cfg.get("rules_items", []):
        t = types.get(kinds.get(e.get("kind"), {}).get("type"))
        if t and e["kind"] not in doubled and (
                unshown(t) or any(tokens(d["name"]) == tokens(e.get("title") or "") for d in t.get("designs", []))):
            doubled.add(e["kind"])
            flags.append((f"double:{e['kind']}", f"rules_items for kind {e['kind']}: the inventory already makes the pieces of "
                          f"type {t['id']} that no file shows. Remove this entry"))
    return flags


UNWAIVABLE = ("quote:", "file:")


def open_flags(cfg, flags):
    """(open, waived) given the config's `inventory_waive`. A quote or file line stays open whatever
    the waiver says: the counts rest on the quotes, so they are corrected from the page instead."""
    waive = {w["flag"]: w.get("reason", "") for w in cfg.get("inventory_waive", []) if w.get("reason")}
    seen, opened, waived = set(), [], []
    for fid, msg in flags:
        if fid in seen:
            fid = f"{fid}#{sum(1 for s in seen if s.split('#')[0] == fid) + 1}"
        seen.add(fid)
        if fid in waive and not fid.startswith(UNWAIVABLE):
            waived.append((fid, msg, waive[fid]))
        elif fid in waive:
            opened.append((fid, f"{msg} (A quote or file line can't be waived: correct the inventory from the "
                                "page, or give the count as null with `count_from`.)"))
        else:
            opened.append((fid, msg))
    return opened, waived
