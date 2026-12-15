"""A small made-up extraction for a fixture run: the files the skill writes in `work/skill/work/`
and the recording of its session, at the times of `timeline.EXTRACTION`.

The pieces, their pictures and the rules text are invented. They let the Logbook of the web UI
show pieces, reads and flags. `GET /api/v1/runs/{id}/activity` reads them.
"""

import hashlib
import json
import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from . import pictures

WORK = "work/skill/work"
SCRIPT = "python .claude/skills/extract-game-components/extract.py"
TILES, CARDS, RULEBOOK = "Tiles", "Cards", "Rulebook"
PDF = {name: f"Lethal Dungeon - {name}.pdf" for name in (TILES, CARDS, RULEBOOK)}

KINDS = [
    {"id": "map_tile", "name": "Map Tile", "description": "A square corridor tile."},
    {"id": "token", "name": "Token", "description": "A round token."},
    {"id": "marker", "name": "Marker", "description": "A small square marker."},
    {"id": "room_card", "name": "Room Card", "description": "A card drawn on entering a room."},
    {"id": "round_card", "name": "Round Card", "description": "A card drawn each round."},
    {"id": "die", "name": "Six-sided Die", "description": "A die.", "count_in_rules": 2},
    {"id": "coin", "name": "Coin", "description": "A coin.", "count_in_rules": 1},
]


@dataclass(frozen=True)
class Design:
    id: str
    kind: str
    title: str
    copies: int
    document: str
    page: int
    other_title: str | None = None
    """A second reader reads this title; None when both readers agree."""


DESIGNS = [
    Design("d001", "map_tile", "Cross", 4, TILES, 1),
    Design("d002", "map_tile", "Corner", 3, TILES, 1),
    Design("d003", "map_tile", "Straight", 2, TILES, 1),
    Design("d004", "token", "HP Token", 5, TILES, 1),
    Design("d005", "marker", "Exploration Marker", 4, TILES, 1),
    Design("d006", "room_card", "Spike Trap Card", 1, CARDS, 1, "Spike Trop Card"),
    Design("d007", "room_card", "Fire Exit Card", 1, CARDS, 1, "Firexit Card"),
    Design("d008", "room_card", "Monster Card", 3, CARDS, 1),
    Design("d009", "room_card", "Scrap Card", 4, CARDS, 1),
    Design("d010", "room_card", "Fog Card", 1, CARDS, 2),
    Design("d011", "round_card", "Monster Rush", 2, CARDS, 2),
    Design("d012", "round_card", "Turret", 1, CARDS, 2),
]
PAGES = {TILES: [18], CARDS: [9, 4], RULEBOOK: [0, 0]}
REGIONS = [
    (1, "Each player takes one turn. A turn has three phases: move, explore and act."),
    (1, "When you enter a room, draw a Room Card and do what it says."),
    (2, "The game ends when a player leaves through the exit, or when the Round Cards run out."),
]


class Extraction:
    """Writes the files of one run at their times. Nothing later than `until_s` is written."""

    def __init__(self, root: Path, started: datetime, until_s: float | None) -> None:
        self.root, self.started, self.until_s = root, started, until_s

    def is_shown(self, second: float) -> bool:
        return self.until_s is None or second <= self.until_s

    def write(self, path: str, content: object, second: float) -> None:
        """Writes JSON for a dict or list, else text or bytes, with the time `second`."""
        if not self.is_shown(second):
            return
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            file.write_bytes(content)
        else:
            file.write_text(content if isinstance(content, str) else json.dumps(content, indent=1))
        stamp = (self.started + timedelta(seconds=second)).timestamp()
        os.utime(file, (stamp, stamp))

    def work(self, path: str, content: object, second: float) -> None:
        self.write(f"{WORK}/{path}", content, second)

    def say(self, second: float, **line: object) -> None:
        """Adds a line to the recording of the session, `work/session.jsonl`."""
        if not self.is_shown(second):
            return
        path = self.root / "work" / "session.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        at = (self.started + timedelta(seconds=second)).isoformat()
        with path.open("a") as file:
            file.write(json.dumps({"at": at} | line) + "\n")

    def call(self, second: float, call_id: str, command: str, output: str) -> None:
        """A Bash call of the session and its output 10 seconds later."""
        self.say(second, type="tool_call", id=call_id, tool="Bash", input={"command": command})
        self.say(second + 10, type="tool_result", id=call_id, text=output)


def write_extraction(root: Path, started: datetime, until_s: float | None = None) -> None:
    """Writes the made-up extraction into the run folder `root`; with `until_s`, only what the
    skill had written that many seconds after `started`."""
    run = Extraction(root, started, until_s)
    (root / "work" / "session.jsonl").unlink(missing_ok=True)  # make.py can write a folder again
    keys = _write_pages_and_pieces(run)
    _write_reads(run, keys)
    _write_rules(run)
    _write_check(run, keys["d007"][0])
    _write_delivery(run, keys)
    _record_session(run)


def _write_pages_and_pieces(run: Extraction) -> dict[str, list[str]]:
    """The pages, survey sheets and cut-out pieces. Gives the keys of the pieces per design."""
    for document, pieces in PAGES.items():
        for page, count in enumerate(pieces, 1):
            run.work(f"pages/{document}_p{page}.png", pictures.page(count), 50 + page)
            run.work(f"preview/{document}_p{page}.png", pictures.page(count), 60)
            outlines = pictures.page(count, with_outlines=True)
            run.work(f"preview/items_{document}_p{page}.png", outlines, 330)
        run.work(f"survey/{document}_1.png", pictures.survey(len(pieces)), 60)
    keys: dict[str, list[str]] = {}
    places: dict[tuple[str, int], int] = {}
    items = []
    for design in DESIGNS:
        front = pictures.piece(design.kind, design.title)
        for _ in range(design.copies):
            spot = places.get((design.document, design.page), 0)
            places[(design.document, design.page)] = spot + 1
            row, column = spot // 3 + 1, spot % 3 + 1
            key = f"{design.document}_p{design.page}_r{row:02d}_c{column:02d}"
            keys.setdefault(design.id, []).append(key)
            file = PDF[design.document]
            items.append({"key": key, "file": file, "page": design.page, "row": row, "col": column})
            run.work(f"items/{key}/front.png", front, 310)
    run.work("items.json", items, 310)
    run.work("groups.json", {"designs": keys, "backs": {}}, 365)
    config = {"game": {"title": "Lethal Dungeon"}, "kinds": KINDS, "rules_regions": _regions()}
    run.work("config.json", config, 420)
    return keys


def _write_reads(run: Extraction, keys: dict[str, list[str]]) -> None:
    """Two reads per design, the second 25 seconds after the first; a third where they differ."""
    for index, design in enumerate(DESIGNS):
        first = 620 + index * 55
        key = keys[design.id][0]
        image = hashlib.sha1(pictures.piece(design.kind, design.title)).hexdigest()[:12]
        second_title = design.other_title or design.title
        for number, (title, at) in enumerate([(design.title, first), (second_title, first + 25)]):
            run.work(f"reads/{design.id}/{number:02d}.json", _read(design, key, image, title), at)
        if design.id == "d006":
            run.work(f"reads/{design.id}/02.json", _read(design, key, image, design.title), 1300)


def _read(design: Design, key: str, image: str, title: str) -> dict[str, object]:
    output = {
        "kind": design.kind,
        "title": title,
        "text": "",
        "fields": {},
        "mismatch": "",
        "misspelled": [],
        "observations": "",
        "text_direction": "upright",
        "unreadable": "",
    }
    read = {"item": key, "image": image, "kind_def": "k1", "model": "haiku", "output": output}
    return read | {"cost_usd": 0.004}


def _regions() -> list[dict[str, object]]:
    return [
        {"file": PDF[RULEBOOK], "page": page, "box": [0, index * 0.3, 1, index * 0.3 + 0.3]}
        for index, (page, _) in enumerate(REGIONS)
    ]


def _region_key(region: dict[str, object]) -> str:
    """The script's key of a rules region: its reads are named after it."""
    return hashlib.sha1(json.dumps(region, sort_keys=True).encode()).hexdigest()[:12]


def _write_rules(run: Extraction) -> None:
    keys = {}
    for number, (region, (_, text)) in enumerate(zip(_regions(), REGIONS, strict=True)):
        key = keys[str(number)] = _region_key(region)
        run.work(f"rules/region_{number:02d}.png", pictures.rules_block(6 + number * 2), 590)
        for read in range(2):
            at = 650 + number * 140 + read * 30
            run.work(f"rules/reads/{key}.read{read}.json", {"text": text, "cost_usd": 0.01}, at)
        run.work(f"rules/region_{number:02d}.txt", text + "\n", 1990)
    run.work("rules/regions.json", keys, 1150)


def _write_check(run: Extraction, fire_exit: str) -> None:
    """The check still has the title of the Fire Exit Card open; the second model settles it."""
    image = f"work/items/{fire_exit}/front.png"
    conflict = {
        "design": "d007",
        "image": image,
        "unsettled": ["title"],
        "votes": {"title": ["Fire Exit Card", "Firexit Card"]},
    }
    check = {"conflicts": [conflict], "text_uncertain": [], "spelling": [], "checks": []}
    run.work("check.json", check, 1505)
    arbiter = {
        "sig": "s",
        "model": "sonnet",
        "disputes": [{"attr": "title", "versions": ["Fire Exit Card", "Firexit Card"]}],
        "output": {"d1": {"value": "Fire Exit Card", "sure": True, "why": "The card prints it."}},
        "cost_usd": 0.03,
    }
    run.work("calls/arbiter/d007.json", arbiter, 1580)
    run.work("check.json", check | {"conflicts": []}, 1600)
    run.work("spell/d009.json", {"sig": "s", "title": [{"was": "Scarp", "now": "Scrap"}]}, 1590)


def _write_delivery(run: Extraction, keys: dict[str, list[str]]) -> None:
    items = [
        {"id": key.replace("_p", "#p", 1), "kind": design.kind, "title": design.title}
        for design in DESIGNS
        for key in keys[design.id]
    ]
    run.work("components.json", {"items": items}, 2000)


def _record_session(run: Extraction) -> None:
    say = run.say
    say(20, type="text", text="Three PDFs. I turn every page into an image first.")
    renders = "\n".join(
        f"{PDF[name]} page {page}: 1240x1754 px at 150 dpi -> {name}_p{page}.png"
        for name, pieces in PAGES.items()
        for page in range(1, len(pieces) + 1)
    )
    run.call(45, "c1", f'{SCRIPT} render "{PDF[TILES]}" "{PDF[CARDS]}" "{PDF[RULEBOOK]}"', renders)
    look = {"file_path": f"{WORK}/survey/{CARDS}_1.png"}
    say(120, type="tool_call", id="c2", tool="Read", input=look)
    say(122, type="tool_result", id="c2", text="")
    said = "A rulebook, two pages of cards and a sheet of tiles and tokens. The rules list 7 kinds."
    say(200, type="text", text=said)
    run.call(300, "c3", f"{SCRIPT} crop", "31 items, 0 with text")
    run.call(360, "c4", f"{SCRIPT} group", "31 items -> 12 designs, 0 back groups")
    say(420, type="tool_call", id="c5", tool="Write", input={"file_path": f"{WORK}/config.json"})
    say(540, type="text", text="31 pieces are 12 different designs, in 7 kinds.")
    run.call(600, "c6", f"{SCRIPT} read", "reading with 4 parallel readers\n12 designs, 3 regions")
    say(1450, type="text", text="Every design is read. One card title is in doubt.")
    run.call(1500, "c7", f"{SCRIPT} check", "CONFLICT d007 title: Fire Exit Card / Firexit Card")
    say(1560, type="text", text="The second model settles the title: Fire Exit Card.")
    run.call(1595, "c8", f"{SCRIPT} check", "designs: 12, settled: 12")
    run.call(1980, "c9", f"{SCRIPT} assemble", "wrote work/components.json\nwrote results/rules.md")
    say(2100, type="text", text="The rules text and the component file are ready.")
