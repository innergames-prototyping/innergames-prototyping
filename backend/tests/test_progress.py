import json
from datetime import UTC, datetime

from app.extraction.progress import progress
from app.extraction.workspace import Workspace, save_json


def assistant(*blocks, id="m1", at="2026-11-25T10:00:00Z"):
    return {"type": "assistant", "timestamp": at, "message": {"id": id, "content": list(blocks)}}


def bash(command, description=""):
    return {
        "type": "tool_use",
        "name": "Bash",
        "input": {"command": command, "description": description},
    }


def read(path):
    return {"type": "tool_use", "name": "Read", "input": {"file_path": path}}


def session(ws: Workspace, *events) -> None:
    ws.skill.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(e, separators=(",", ":")) for e in events]  # as Claude Code writes them
    (ws.skill / "claude.jsonl").write_text("\n".join(lines) + "\n")


def test_nothing_yet(ws: Workspace):
    p = progress(ws)

    assert [s.state for s in p.stages] == ["active", "waiting", "waiting", "waiting", "waiting"]
    assert p.looking_at == [] and p.designs == [] and not p.finished


def test_stage_is_the_last_extract_command(ws: Workspace):
    script = ".claude/skills/extract-game-components/extract.py"
    session(
        ws,
        assistant(bash(f"{script} render a.pdf"), at="2026-11-25T10:00:00Z"),
        assistant(bash(f"{script} crop && {script} group", "Cut items"), at="2026-11-25T10:05:00Z"),
    )

    p = progress(ws)

    assert [(s.id, s.state) for s in p.stages][:3] == [
        ("survey", "done"),
        ("layout", "active"),
        ("read", "waiting"),
    ]
    assert p.stages[1].since == datetime(2026, 11, 25, 10, 5, tzinfo=UTC)
    assert p.activity == "Cut items"


def test_stage_follows_what_is_on_disk(ws: Workspace):
    session(ws, assistant(bash("python3 $S render a.pdf")))
    save_json(ws.skill / "work" / "check.json", {"conflicts": []})

    assert [s.state for s in progress(ws).stages][3] == "active"


def test_a_result_ends_every_stage(ws: Workspace):
    session(ws, assistant(bash("x")), {"subtype": "success", "type": "result", "result": "Done."})

    p = progress(ws)

    assert p.finished
    assert {s.state for s in p.stages} == {"done"}


def test_looking_at_is_the_last_message_that_opened_images(ws: Workspace):
    work = ws.skill / "work"
    session(
        ws,
        assistant(read(str(work / "preview" / "a.png")), id="m1"),
        assistant(read(str(work / "contact" / "b.png")), id="m2"),
        assistant(read("work/contact/c.png"), id="m2"),
        assistant(read(str(work / "config.json")), id="m3"),
    )

    assert [look.path for look in progress(ws).looking_at] == [
        "work/skill/work/contact/b.png",
        "work/skill/work/contact/c.png",
    ]


def test_designs_regions_and_counts(ws: Workspace):
    work = ws.skill / "work"
    save_json(work / "groups.json", {"designs": {"d001": ["k1", "k2"], "d002": ["k3"]}})
    for key in ("k1", "k2", "k3"):
        (work / "items" / key).mkdir(parents=True)
    card = {"kind": "card", "title": "Ace"}
    save_json(work / "reads" / "d001" / "00.json", {"output": card, "cost_usd": 0.1})
    save_json(work / "reads" / "d001" / "01.json", {"output": card, "cost_usd": 0.1})
    save_json(work / "reads" / "d002" / "00.json", {"output": {"kind": "tile"}, "cost_usd": 0.1})
    save_json(work / "config.json", {"rules_regions": [{}, {}]})
    save_json(work / "rules" / "regions.json", {"0": "aaa"})
    save_json(work / "rules" / "reads" / "aaa.read0.json", {"text": "On your turn\nplay"})
    (work / "rules" / "region_00.png").write_bytes(b"png")
    save_json(work / "check.json", {"conflicts": [{"design": "d002"}], "spelling": []})

    p = progress(ws)

    assert [(d.id, d.copies, d.reads, d.kind, d.title, d.flagged) for d in p.designs] == [
        ("d001", 2, 2, "card", "Ace", False),
        ("d002", 1, 1, "tile", None, True),
    ]
    assert p.designs[0].image == "work/skill/work/items/k1/front.png"
    assert [(r.index, r.image, r.reads) for r in p.regions] == [
        (0, "work/skill/work/rules/region_00.png", 1),
        (1, None, 0),
    ]
    assert {c.id: (c.done, c.total) for c in p.counts} == {
        "pages": (0, None),
        "items": (3, None),
        "designs": (1, 2),
        "regions": (1, 2),
        "flags": (1, None),
    }
    assert {r.target for r in p.recent_reads} == {"d001", "d002", "region 0"}
    assert next(r for r in p.recent_reads if r.target == "region 0").summary == "On your turn"
