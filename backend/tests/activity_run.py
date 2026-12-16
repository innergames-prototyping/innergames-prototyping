"""An invented run folder in the layout of the extraction skill, for the activity tests.

Every file gets the time it would have in a real run: `minute` minutes after the start.
"""

import hashlib
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.extraction.run_models import RunEvent, RunStatus

RUN_ID = "20261201-090000-a1a1"
STARTED = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
FRONT = b"\x89PNG front of a moon card"
WORK = "work/skill/work"


def at(minute: float) -> datetime:
    return STARTED + timedelta(minutes=minute)


class RunFolder:
    def __init__(self, data_dir: Path) -> None:
        self.root = data_dir / "runs" / RUN_ID
        self.events: list[RunEvent] = []

    def write(self, path: str, content: object, minute: float) -> Path:
        """Writes a file of the run at its time: JSON for a dict or list, else text or bytes."""
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            file.write_bytes(content)
        elif isinstance(content, str):
            file.write_text(content)
        else:
            file.write_text(json.dumps(content))
        stamp = at(minute).timestamp()
        os.utime(file, (stamp, stamp))
        return file

    def work(self, path: str, content: object, minute: float) -> Path:
        return self.write(f"{WORK}/{path}", content, minute)

    def status(self, **fields: object) -> None:
        values: dict[str, object] = {
            "id": RUN_ID,
            "state": "done",
            "files": ["moon.pdf"],
            "started": STARTED,
            "finished": at(30),
            "skill_version": "abc123def456",
            "agent_model": "opus",
            "agent_cost_usd": 2.5,
        }
        status = RunStatus.model_validate(values | fields)
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "run.json").write_text(status.model_dump_json())
        lines = [event.model_dump_json() for event in self.events]
        (self.root / "events.jsonl").write_text("".join(line + "\n" for line in lines))

    def event(self, minute: float, kind: str, text: str) -> None:
        index = len(self.events) + 1
        self.events.append(
            RunEvent.model_validate({"index": index, "at": at(minute), "kind": kind, "text": text})
        )

    def said(self, minute: float, **line: object) -> None:
        """Adds a line to the recording of the session."""
        path = self.root / "work" / "session.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        entry = {"at": at(minute).isoformat()} | line
        with path.open("a") as file:
            file.write(json.dumps(entry) + "\n")


def image_id(front: bytes) -> str:
    """The script's hash of a piece with only a front."""
    return hashlib.sha1(front).hexdigest()[:12]


def region_key(region: dict[str, object]) -> str:
    return hashlib.sha1(json.dumps(region, sort_keys=True).encode()).hexdigest()[:12]


REGION = {"file": "moon.pdf", "page": 1, "box": [0, 0, 1, 0.5]}
CONFIG = {
    "game": {"title": "Moon Garden"},
    "kinds": [
        {"id": "plant", "name": "Plant card", "description": "A plant.", "fields": []},
        {"id": "die", "name": "Die", "description": "A die.", "count_in_rules": 2},
    ],
    "rules_regions": [REGION],
    "overrides": {"d002": {"set": {"title": "Moonflower"}, "reason": "Printed so on the card."}},
}


def read(item: str, title: str, text: str = "Grow one.", kind: str = "plant") -> dict[str, object]:
    return {
        "item": item,
        "image": image_id(FRONT),
        "kind_def": "k1",
        "model": "haiku",
        "output": {
            "kind": kind,
            "title": title,
            "text": text,
            "fields": {kind: {"moons": 2}},
            "mismatch": "",
            "misspelled": [],
            "observations": "",
            "text_direction": "upright",
            "unreadable": "",
        },
        "cost_usd": 0.01,
        "usage": {"input_tokens": 10},
    }


def finished_run(data_dir: Path) -> RunFolder:
    """A run whose extraction went through all five rounds: two designs of a plant card, one
    rules region, a flag the check left open and two that were settled."""
    run = RunFolder(data_dir)
    run.event(0, "phase_started", "extraction")
    keys = _cut_items(run)
    _read_designs(run, keys)
    _read_rules(run)
    _check(run, keys)
    _settle(run)
    _deliver(run, keys)
    record_session(run)
    run.event(29, "step_started", "propose_model")
    run.event(30, "run_finished", "done")
    return run


def _cut_items(run: RunFolder) -> list[str]:
    """Rounds 1 and 2: the pages, and the three items cut from them in two designs."""
    run.write("input/moon.pdf", b"%PDF-moon", 0)
    run.write("work/skill/moon.pdf", b"%PDF-moon", 0)
    run.write("work/skill/.claude/skills/extract-game-components/SKILL.md", "skill", 0)
    run.work("pages/moon_p1.png", b"page", 1)
    run.work("preview/moon_p1.png", b"preview", 1)
    run.work("preview/items_moon_p1.png", b"outlines", 6)
    run.work("survey/moon_1.png", b"survey", 1)
    keys = ["moon_p1_r01_c01", "moon_p1_r01_c02", "moon_p1_r02_c01"]
    items = [
        {"key": key, "file": "moon.pdf", "page": 1, "row": int(key[-6:-4]), "col": int(key[-2:])}
        for key in keys
    ]
    run.work("items.json", items, 25)
    for key in keys:
        run.work(f"items/{key}/front.png", FRONT, 25)
    run.work("groups.json", {"designs": {"d001": keys[:2], "d002": keys[2:]}, "backs": {}}, 25)
    run.work("config.json", CONFIG, 26)
    return keys


def _read_designs(run: RunFolder, keys: list[str]) -> None:
    run.work("reads/d001/00.json", read(keys[0], "Moon Lily"), 10)
    run.work("reads/d001/01.json", read(keys[1], "Moon Lily"), 11)
    run.work("reads/d002/00.json", read(keys[2], "Moonflower"), 10)
    run.work("reads/d002/01.json", read(keys[2], "Moonflowr"), 11)
    run.work("reads/d002/02.json", read(keys[2], "Moon flower"), 12)


def _read_rules(run: RunFolder) -> None:
    key = region_key(REGION)
    run.work(f"rules/reads/{key}.read0.json", {"text": "Plant a card.", "cost_usd": 0.02}, 11)
    run.work(f"rules/reads/{key}.read1.json", {"text": "Plant a card.", "cost_usd": 0.02}, 12)
    run.work("rules/region_00.png", b"region", 9)
    run.work("rules/region_00.txt", "Plant a card.\n", 27)
    run.work("rules/regions.json", {"0": key}, 13)


def _check(run: RunFolder, keys: list[str]) -> None:
    check = {
        "conflicts": [],
        "text_uncertain": [
            {
                "design": "d001",
                "image": f"work/items/{keys[0]}/front.png",
                "spans": [{"kept": "Grow one.", "alternatives": ["Grow once."]}],
            }
        ],
        "spelling": [],
        "checks": ["Die: the rules count 2 and no file shows one"],
        "sideways": [{"design": "d002", "turn": 90}],
        "layer_common": {"plant": [], "die": ["pips"]},
    }
    run.work("check.json", check, 14)


def _settle(run: RunFolder) -> None:
    """The arbiter, a sketch call without a cost, and a spelling fix."""
    arbiter = {
        "sig": "s",
        "model": "sonnet",
        "disputes": [{"attr": "fields.moons", "versions": [2, 3]}],
        "output": {"d1": {"value": 2, "sure": True, "why": "Two moons are printed."}},
        "cost_usd": 0.05,
    }
    run.work("calls/arbiter/d001.json", arbiter, 13)
    run.work("calls/sketch/one.json", {"cost_usd": None}, 13)
    run.work("spell/d001.json", {"sig": "s", "title": [{"was": "Lilly", "now": "Lily"}]}, 13)


def _deliver(run: RunFolder, keys: list[str]) -> None:
    components = {
        "items": [
            {"id": f"moon#p1_r{key[-6:-4]}_c{key[-2:]}", "kind": "plant", "title": title}
            for key, title in zip(keys, ["Moon Lily", "Moon Lily", "Moonflower"], strict=True)
        ]
    }
    run.work("components.json", components, 28)
    run.work("notes.md", "Round 4: check the moons.", 20)
    run.write("results/components.json", {"components": [{"count": 2}, {"count": 1}]}, 29)
    run.write("results/rules.md", "Plant a card.\n", 29)


SCRIPT = ".claude/skills/extract-game-components/extract.py"


def call(
    run: RunFolder, minute: float, call_id: str, tool: str, args: dict, **more: object
) -> None:
    """A tool call of the session and, when `output` is given, its result a little later."""
    parent = more.get("parent")
    run.said(minute, type="tool_call", id=call_id, tool=tool, input=args, parent=parent)
    if "output" in more:
        run.said(minute + 0.2, type="tool_result", id=call_id, text=more["output"], parent=parent)


def record_session(run: RunFolder) -> None:
    run.said(0.5, type="text", text="One rulebook with the cards on its last page.")
    render = {"command": f"{SCRIPT} render moon.pdf", "description": "Render the PDF"}
    call(run, 1, "t1", "Bash", render, output="moon.pdf page 1: 900x900 px at 150 dpi -> p1.png")
    crop = {"command": f"E={SCRIPT}; $E crop 2>&1 | tail -3 && $E group"}
    call(
        run,
        5,
        "t2",
        "Bash",
        crop,
        output="3 items, 0 with text\n3 items -> 2 designs, 0 back groups",
    )
    look = {"file_path": "work/items/moon_p1_r01_c01/front.png"}
    call(run, 6, "t3", "Read", look, output="")
    call(
        run,
        9.5,
        "t4",
        "Bash",
        {"command": f"{SCRIPT} read"},
        output="reading with 4 parallel readers",
    )
    call(run, 15, "t5", "Agent", {"description": "Finish Rounds 4-5", "prompt": "..."})
    run.said(15.5, type="text", text="Round 4: one passage is open.", parent="t5")
    check = {"command": f"cd work/.. && {SCRIPT} check"}
    call(run, 16, "t6", "Bash", check, output="TEXT UNCERTAIN d001 image=x", parent="t5")
    call(
        run,
        27,
        "t7",
        "Bash",
        {"command": f"{SCRIPT} assemble"},
        output="wrote work/components.json",
    )


URL = f"/api/v1/runs/{RUN_ID}/activity"


def activity(client, **query):
    response = client.get(URL, params=query)
    assert response.status_code == 200, response.text
    return response.json()


def by_id(entries, key="id"):
    return {entry[key]: entry for entry in entries}


def parts_of(body):
    return {part["name"]: part for part in body["parts"]}
