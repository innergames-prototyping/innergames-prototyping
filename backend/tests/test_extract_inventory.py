"""The inventory checks of the extraction skill (inventory.py) and the steps of extract.py that hold
the output to it, on hand-made document text, inventories and configs."""

import importlib.util
import json
import sys
from argparse import Namespace
from pathlib import Path

import pytest

from app.extraction.skill import SKILL

spec = importlib.util.spec_from_file_location("extract", SKILL / "extract.py")
extract = importlib.util.module_from_spec(spec)
# Keeps __pycache__ out of the skill folder.
sys.dont_write_bytecode, write_bytecode = True, sys.dont_write_bytecode
spec.loader.exec_module(extract)
sys.dont_write_bytecode = write_bytecode
inventory = extract.inventory

RULES = [
    "Contents: 6 element cards, 2 pawns and 2 dice. Each player takes one pawn.",
    "There are 3 Fire cards and 3 Water cards. The Wind card lets you move",
    "two spaces in any direction. Setup: shuffle the deck.",
]


def write_doctext(work, file, pages):
    (work / "doctext").mkdir(parents=True, exist_ok=True)
    doc = {
        "file": file,
        "pages": [
            {"page": n, "layer": text, "layout": text, "ocr": None}
            for n, text in enumerate(pages, 1)
        ],
    }
    (work / "doctext" / f"{Path(file).stem}.json").write_text(json.dumps(doc))


@pytest.fixture
def work(tmp_path):
    write_doctext(tmp_path, "rules.pdf", RULES)
    return tmp_path


def src(page, file="rules.pdf"):
    return {"file": file, "page": page}


def elements(count=6, **more):
    return {
        "id": "elements",
        "name": "Element cards",
        "piece_because": "shown",
        "count": count,
        "says": "6 element cards",
        "source": src(1),
        "printed": [{"file": "rules.pdf", "page": 2, "how": "sheet"}],
        "designs": [
            {"name": "Fire", "count": 3, "says": "There are 3 Fire cards", "source": src(2)},
            {"name": "Water", "count": 3, "says": "3 Water cards", "source": src(2)},
        ],
    } | more


def inv_of(*types):
    return {"documents": [{"file": "rules.pdf", "what": "rules"}], "types": list(types)}


def card(title, kind="element", **more):
    return {"kind": kind, "title": title, "fields": {}, "text": None, "from_rules": False} | more


CFG = {"kinds": [{"id": "element", "type": "elements", "fields": []}]}


def ids(flags):
    return [fid for fid, _ in flags]


def test_a_quote_on_its_page_passes(work):
    quote = "6 element cards, 2 pawns and 2 dice"
    assert inventory.find_quote(work, {}, quote, src(1), False) is None


def test_a_quote_the_page_does_not_have_is_flagged(work):
    why = inventory.find_quote(work, {}, "There are 999 cards", src(1), False)
    assert "not on page 1 of rules.pdf" in why


def test_a_quote_on_another_page_names_that_page(work):
    why = inventory.find_quote(work, {}, "There are 3 Fire cards", src(1), False)
    assert "but on page 2" in why


def test_a_text_that_runs_over_a_page_break_is_on_its_page(work):
    text = "The Wind card lets you move two spaces in any direction."
    assert inventory.find_quote(work, {}, text, src(2), True) is None


def test_a_text_that_stops_where_its_page_stops_is_flagged_short(work):
    wind = {"name": "Wind", "text": "The Wind card lets you move", "source": src(2)}
    inv = inv_of(elements(count=None, count_from="counted", designs=[wind]))
    (msg,) = [m for fid, m in inventory.document_flags(work, inv) if fid == "short:elements:wind"]
    assert "two spaces in any direction" in msg


def test_a_quote_from_a_file_that_was_not_rendered_is_flagged(work):
    why = inventory.find_quote(work, {}, "There are 999 cards", src(3, "nope.pdf"), False)
    assert "'nope.pdf' was not rendered" in why
    assert "rules.pdf" in why


def test_a_document_that_was_not_rendered_is_flagged(work):
    inv = inv_of(elements())
    inv["documents"].append({"file": "rulez.pdf", "what": "rules, misspelled"})
    assert ids(inventory.document_flags(work, inv)) == ["file:rulez_pdf"]


def test_a_replay_without_the_documents_text_skips_the_quote_check(tmp_path):
    assert inventory.find_quote(tmp_path, {}, "There are 999 cards", src(3), False) is None
    assert ids(inventory.document_flags(tmp_path, inv_of(elements(count=7)))) == ["sum:elements"]


def test_designs_that_add_up_to_the_count_raise_no_flag(work):
    assert inventory.document_flags(work, inv_of(elements())) == []


def test_designs_that_do_not_add_up_to_the_count_are_flagged(work):
    assert ids(inventory.document_flags(work, inv_of(elements(count=7)))) == ["sum:elements"]


def test_an_output_with_fewer_pieces_than_the_count_is_flagged():
    items = [card("Fire")] * 3 + [card("Water")] * 2
    flags = inventory.output_flags(CFG, inv_of(elements()), items)
    assert "count:elements" in ids(flags)
    assert "count:elements:water" in ids(flags)
    assert "count:elements:fire" not in ids(flags)


def test_an_output_that_meets_the_count_raises_no_flag():
    items = [card("Fire")] * 3 + [card("Water")] * 3
    assert inventory.output_flags(CFG, inv_of(elements()), items) == []


def test_expand_copies_designs_the_files_show_fewer_times_than_they_count():
    items = [card("Fire"), card("Water")]
    more, flags = inventory.expand(CFG, inv_of(elements()), items)
    assert flags == []
    assert sorted(v["title"] for v in more) == ["Fire", "Fire", "Water", "Water"]
    assert all(v["from_rules"] and "_copy" in v["id"] for v in more)


def test_expand_leaves_the_copies_to_the_config_when_it_has_its_own():
    cfg = CFG | {"copies": [{"kind": "element", "each": 3, "source": src(2)}]}
    assert inventory.expand(cfg, inv_of(elements()), [card("Fire"), card("Water")]) == ([], [])


def test_expand_multiplies_the_printed_pieces():
    pawns = {
        "id": "pawns",
        "name": "Pawns",
        "piece_because": "shown",
        "count": 4,
        "says": "2 pawns",
        "source": src(1),
        "printed": [{"file": "rules.pdf", "page": 3, "how": "sheet"}],
        "multiply": [{"factor": 2, "says": "Print this page twice", "source": src(3)}],
    }
    cfg = {"kinds": [{"id": "pawn", "type": "pawns", "fields": []}]}
    items = [card("Red", "pawn"), card("Blue", "pawn")]
    more, _ = inventory.expand(cfg, inv_of(pawns), items)
    assert sorted(v["title"] for v in more) == ["Blue", "Red"]
    assert all("Print this page twice" in v["notes"] for v in more)


def test_expand_makes_the_pieces_no_file_shows():
    dice = {
        "id": "dice",
        "name": "Die",
        "piece_because": "contents",
        "count": 2,
        "says": "2 dice",
        "source": src(1),
        "printed": [],
    }
    cfg = {"kinds": [{"id": "dice", "type": "dice", "fields": []}]}
    more, _ = inventory.expand(cfg, inv_of(dice), [])
    assert [(v["kind"], v["title"]) for v in more] == [("dice", "Die"), ("dice", "Die")]


def test_a_waived_line_with_a_reason_is_closed():
    flags = [("count:elements", "too few"), ("name:pawns", "no name")]
    cfg = {"inventory_waive": [{"flag": "name:pawns", "reason": "the files name no pawn"}]}
    opened, waived = inventory.open_flags(cfg, flags)
    assert opened == [("count:elements", "too few")]
    assert waived == [("name:pawns", "no name", "the files name no pawn")]


def test_a_waiver_without_a_reason_leaves_the_line_open():
    flags = [("name:pawns", "no name")]
    cfg = {"inventory_waive": [{"flag": "name:pawns", "reason": ""}]}
    opened, waived = inventory.open_flags(cfg, flags)
    assert (opened, waived) == (flags, [])


def test_a_repeated_line_gets_its_own_id_to_waive():
    flags = [("names:0", "first"), ("names:0", "second")]
    cfg = {"inventory_waive": [{"flag": "names:0#2", "reason": "covered on the photo"}]}
    opened, waived = inventory.open_flags(cfg, flags)
    assert opened == [("names:0", "first")]
    assert waived == [("names:0#2", "second", "covered on the photo")]


def test_a_quote_or_file_line_cannot_be_waived():
    flags = [("quote:elements", "not on page 1"), ("file:rulez_pdf", "was not rendered")]
    cfg = {"inventory_waive": [{"flag": fid, "reason": "close enough"} for fid, _ in flags]}
    opened, waived = inventory.open_flags(cfg, flags)
    assert waived == []
    assert ids(opened) == ["quote:elements", "file:rulez_pdf"]
    assert all("can't be waived" in msg for _, msg in opened)


def test_assemble_notes_the_inventory_lines_it_leaves_open(work):
    (work / "rules").mkdir()
    (work / "rules" / "regions.json").write_text("{}")
    (work / "groups.json").write_text(json.dumps({"designs": {}}))
    (work / "items.json").write_text("[]")
    (work / "inventory.json").write_text(json.dumps(inv_of(elements())))
    cfg = {
        "game": {"title": "Elements"},
        "output": str(work / "results"),
        "sources": [{"file": "rules.pdf", "content": "rules"}],
        "kinds": [{"id": "element", "name": "Element card", "type": "elements", "fields": []}],
        "inventory_waive": [{"flag": "name:elements", "reason": "the sheet is cut off"}],
    }
    (work / "config.json").write_text(json.dumps(cfg))

    with pytest.raises(SystemExit, match="NOT FINISHED"):
        extract.cmd_assemble(Namespace(work=str(work), force=False, jobs=1))

    notes = json.loads((work / "components.json").read_text())["extraction_notes"]
    assert [n.split(":")[0] for n in notes if n.startswith("Inventory line")] == [
        "Inventory line left open by decision (name",
        "Inventory line unresolved (count",
    ]


def test_a_sure_whole_page_value_replaces_the_readers_value():
    vals = {"kind": "tile", "fields": {"path": "bend"}}
    extract.apply_page_read(vals, ["t1"], {"t1": ("tile", {"path": "straight"}, [])})
    assert vals["fields"] == {"path": "straight"}
    assert vals["page_read"] == {"path": {"readers": "bend", "page": "straight", "unsure": False}}


def test_an_unsure_whole_page_value_leaves_the_readers_value():
    vals = {"kind": "tile", "fields": {"path": "bend"}}
    extract.apply_page_read(vals, ["t1"], {"t1": ("tile", {"path": "straight"}, ["path"])})
    assert vals["fields"] == {"path": "bend"}
    assert vals["page_read"] == {"path": {"readers": "bend", "page": "straight", "unsure": True}}


def test_an_unsure_whole_page_value_fills_a_field_the_readers_left_empty():
    vals = {"kind": "tile", "fields": {"path": None}}
    extract.apply_page_read(vals, ["t1"], {"t1": ("tile", {"path": "straight"}, ["path"])})
    assert vals["fields"] == {"path": "straight"}


@pytest.fixture
def page_read(tmp_path, monkeypatch):
    """Runs one whole-page read of three tiles, with the model's answer given as its pieces."""
    its = [{"key": f"k{n}", "box": [0, 0, 9, 9], "file": "sheet.pdf", "page": 1} for n in (1, 2, 3)]
    kind = {"id": "tile", "name": "Tile"}
    fields = [{"name": "path", "type": "enum", "enum_values": ["bend", "straight"]}]
    job = (tmp_path / "calls" / "pageread" / "tile_sheet_p1.json", kind, fields, its)
    monkeypatch.setattr(extract, "build_resolved", lambda work, cfg: (None, {}))
    monkeypatch.setattr(extract, "page_read_jobs", lambda work, cfg, designs: [job])
    monkeypatch.setattr(extract, "page_read_images", lambda work, its: ([], 1))

    def run(pieces):
        monkeypatch.setattr(extract, "ask", lambda *a, **k: ({"pieces": pieces}, 0.1, {}))
        extract.page_reads(None, tmp_path, {})

    return run


def test_a_whole_page_read_that_numbers_each_piece_once_raises_no_warning(page_read, capsys):
    page_read([{"n": n, "path": "bend"} for n in (1, 2, 3)])
    assert "WARNING" not in capsys.readouterr().out


def test_a_whole_page_read_that_misnumbers_the_pieces_is_warned_about(page_read, capsys):
    page_read([{"n": n, "path": "bend"} for n in (1, 1, 4)])
    (warning,) = [line for line in capsys.readouterr().out.splitlines() if "WARNING" in line]
    assert "missing 2, 3" in warning
    assert "more than once 1" in warning
    assert "not a piece 4" in warning


def test_join_parts_merges_the_parts_into_the_first():
    left = {"title": "Board", "text": "Start", "fields": {"spaces": [1, 2], "colour": None}}
    right = {"title": "Market", "text": "Buy here", "fields": {"spaces": [3], "colour": "red"}}
    whole = extract.join_parts([left, right], "Board")
    assert whole is left
    assert whole["title"] == "Board"
    # The board's own name is the title; the market's name box is print on its part.
    assert whole["text"] == "Start / Market / Buy here"
    assert whole["fields"] == {"spaces": [1, 2, 3], "colour": "red"}


def test_join_parts_keeps_a_part_title_out_of_the_text_when_the_text_has_it():
    left = {"title": "Board", "text": None, "fields": {}}
    right = {"title": "Market", "text": "Market: buy here", "fields": {}}
    assert extract.join_parts([left, right], "Board")["text"] == "Market: buy here"
