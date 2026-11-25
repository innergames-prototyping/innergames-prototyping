import os
from datetime import UTC, datetime, timedelta

from test_progress import assistant, bash, read, session

from app.extraction.activity import activity
from app.extraction.workspace import Workspace, save_json

SCRIPT = ".claude/skills/extract-game-components/extract.py"
T0 = datetime(2026, 11, 25, 10, 0, tzinfo=UTC)


def at(minutes: float) -> str:
    return (T0 + timedelta(minutes=minutes)).isoformat()


def text(t):
    return {"type": "text", "text": t}


def test_session_in_plain_words(ws: Workspace):
    sheet = ws.skill / "work" / "survey" / "cards_1.png"
    sheet.parent.mkdir(parents=True)
    sheet.write_bytes(b"png")
    session(
        ws,
        assistant(bash(f"{SCRIPT} render cards.pdf", "Render"), at=at(0)),
        assistant(read(str(sheet)), read(str(sheet)), id="m2", at=at(1)),
        assistant(text("Survey done. **Two** kinds."), id="m3", at=at(2)),
        assistant(bash(f"{SCRIPT} crop && {SCRIPT} group"), id="m4", at=at(3)),
    )

    a = activity(ws, now=T0 + timedelta(minutes=4))

    assert [(e.kind, e.text) for e in a.events] == [
        ("runs", "Turning every PDF page into an image"),
        ("looks", "Looks at 2 survey sheets"),
        ("says", "Survey done. **Two** kinds."),
        (
            "runs",
            "Cutting the cards, tiles and boards out of the pages, "
            "then putting identical cards together",
        ),
    ]
    assert a.events[1].images == ["work/skill/work/survey/cards_1.png"] * 2
    assert [e.stage for e in a.events] == [0, 0, 0, 1]


def test_reads_are_events_with_their_card(ws: Workspace):
    work = ws.skill / "work"
    save_json(work / "groups.json", {"designs": {"d001": ["cards_p1_r00_c00"]}})
    save_json(
        work / "reads" / "d001" / "00.json", {"output": {"kind": "kanskaart", "title": "Ga terug"}}
    )
    session(ws, assistant(bash(f"{SCRIPT} read"), at=at(0)))

    reads = [e for e in activity(ws).events if e.kind == "reads"]

    assert [(e.target, e.text, e.images) for e in reads] == [
        ("d001", "kanskaart · Ga terug", ["work/skill/work/items/cards_p1_r00_c00/front.png"])
    ]


def test_estimate_before_the_designs_are_known_uses_earlier_runs(ws: Workspace):
    session(ws, assistant(bash(f"{SCRIPT} render a.pdf"), at=at(0)))

    e = activity(ws, now=T0 + timedelta(minutes=1)).estimate

    assert e.elapsed == 1
    assert 2 < e.low < e.high < 20
    assert "earlier runs" in e.basis


def test_estimate_while_reading_follows_the_pace(ws: Workspace):
    work = ws.skill / "work"
    designs = {f"d{i:03d}": [f"item{i}"] for i in range(10)}
    save_json(work / "groups.json", {"designs": designs})
    first_read = (T0 + timedelta(minutes=5)).timestamp()
    for i in range(5):
        for r in range(2):
            path = work / "reads" / f"d{i:03d}" / f"0{r}.json"
            save_json(path, {"output": {}})
            os.utime(path, (first_read, first_read))
    session(
        ws,
        assistant(bash(f"{SCRIPT} render a.pdf"), at=at(0)),
        assistant(bash(f"{SCRIPT} read"), id="m2", at=at(3)),
    )

    e = activity(ws, now=T0 + timedelta(minutes=9)).estimate

    # The readers started at 5, two minutes after the command: half the reads in 4 minutes is
    # about 4 minutes of reading left, then checking and delivering.
    assert e.basis.startswith("The reading pace so far (10 of 20 reads in 4 min), then")
    assert not e.over
    assert 3.2 < e.low < 4 + 1 < e.high < 12
    assert [s.took for s in e.stages[:2]] == [3, 0]


def test_a_stage_reached_on_disk_starts_when_its_file_appears(ws: Workspace):
    check = ws.skill / "work" / "check.json"
    save_json(check, {"conflicts": []})
    t = (T0 + timedelta(minutes=10)).timestamp()
    os.utime(check, (t, t))
    session(ws, assistant(bash(f"{SCRIPT} read"), at=at(0)))

    e = activity(ws, now=T0 + timedelta(minutes=11)).estimate

    assert e.stages[2].took == 10
    assert not e.over


def test_a_round_that_overruns_says_so(ws: Workspace):
    save_json(ws.skill / "work" / "check.json", {"conflicts": []})
    session(ws, assistant(bash(f"{SCRIPT} check"), at=at(0)))

    e = activity(ws, now=T0 + timedelta(minutes=30)).estimate

    assert e.over and "longer than usual" in e.basis
