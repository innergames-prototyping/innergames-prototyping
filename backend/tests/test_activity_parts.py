"""`GET /api/v1/runs/{id}/activity`: parts that are missing or changed, and the replay."""

from pathlib import Path

import pytest
from activity_run import RUN_ID, URL, WORK, activity, at, by_id, finished_run, parts_of

pytest_plugins = ["activity_client"]


def test_a_half_written_read_leaves_out_that_read_and_says_so(client, run):
    path = run.work("reads/d002/03.json", '{"item": "moon_p1_r02_c01", "outp', 12.5)

    body = activity(client)

    assert parts_of(body)["reads"]["state"] == "partial"
    assert "reads/d002/03.json" in parts_of(body)["reads"]["reason"]
    assert len(by_id(body["designs"])["d002"]["reads"]) == 3
    assert path.name in [file["path"].rpartition("/")[2] for file in body["files"]]


def test_a_file_that_goes_away_while_it_is_read_costs_only_its_part(client, run, monkeypatch):
    read_bytes = Path.read_bytes

    def gone(path: Path) -> bytes:
        if path.name == "groups.json":
            raise FileNotFoundError(path)
        return read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", gone)
    body = activity(client)

    assert parts_of(body)["groups"]["state"] == "unreadable"
    assert parts_of(body)["reads"]["state"] == "ok"
    assert set(by_id(body["designs"])) == {"d001", "d002"}


def test_a_config_in_a_new_shape_costs_only_the_parts_it_fills(client, run):
    run.work("config.json", {"game": "Moon Garden", "kinds": {"plant": {}}}, 26)

    body = activity(client)
    parts = parts_of(body)

    assert parts["kinds"]["state"] == "unreadable"
    assert parts["title"]["state"] == "unreadable"
    assert body["kinds"] == [] and body["title"] is None
    assert parts["reads"]["state"] == "ok"
    assert len(body["designs"]) == 2
    assert body["regions"][0]["text"] == "Plant a card."


def test_files_that_are_missing_leave_their_parts_empty(client, data_dir):
    run = finished_run(data_dir)
    run.status()
    for name in ("groups.json", "items.json", "check.json"):
        (run.root / WORK / name).unlink()

    body = activity(client)
    parts = parts_of(body)

    assert parts["groups"]["state"] == "missing"
    assert parts["groups"]["reason"] == "no groups.json (yet)"
    # The reads still name the designs, and the pictures the pieces.
    assert sorted(by_id(body["designs"])) == ["d001", "d002"]
    assert by_id(body["designs"])["d001"]["copies"] is None
    assert len(body["items"]) == 3
    assert body["counts"]["designs"] is None


def test_a_file_that_is_not_json_or_not_text_does_not_fail_the_response(client, run):
    run.work("check.json", b"\xff\xfe not json", 14)
    run.work("reads/d001/02.json", '{"item": "x", "output": {"kind": NaN}}', 12)
    run.work("calls/arbiter/d002.json", '{"disputes": [{"attr": "title"}], "output": []}', 13)

    body = activity(client)
    parts = parts_of(body)

    assert parts["open_flags"]["state"] == "partial"
    assert parts["decided_flags"]["state"] == "partial"
    assert parts["reads"]["state"] == "partial"


def test_a_symlink_is_not_listed_or_served(client, run, tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("not for the client")
    (run.root / WORK / "pages" / "moon_p2.png").symlink_to(secret)
    (run.root / WORK / "linked").symlink_to(tmp_path, target_is_directory=True)

    body = activity(client)

    assert len(body["documents"][0]["pages"]) == 1
    assert not [
        file for file in body["files"] if "moon_p2" in file["path"] or "linked" in file["path"]
    ]


def test_a_run_that_reused_an_extraction_points_to_its_source_run(client, data_dir):
    run = finished_run(data_dir)
    run.status(source_run="20261130-080000-b2b2")
    run.events.clear()
    for path in sorted((run.root / "work").rglob("*"), reverse=True):
        path.unlink() if path.is_file() or path.is_symlink() else path.rmdir()

    body = activity(client)

    assert body["source_run"] == "20261130-080000-b2b2"
    assert parts_of(body)["extraction"]["state"] == "missing"
    assert body["designs"] == [] and body["log"] == []
    assert [result["path"] for result in body["results"]] == [
        "results/components.json",
        "results/rules.md",
    ]


def test_an_unknown_run_is_404(client, run):
    assert client.get("/api/v1/runs/20261201-090000-ffff/activity").status_code == 404


def test_a_moment_in_the_replay_shows_only_what_was_there_then(client, run):
    body = activity(client, elapsed_s=10.5 * 60)

    designs = by_id(body["designs"])
    assert body["moment"]["ended"] is False
    assert body["moment"]["elapsed_s"] == 630
    assert [read["id"] for read in designs["d001"]["reads"]] == ["00"]
    assert designs["d001"]["state"] == "again"
    # The pieces were cut before the first read, though their files were written again later.
    assert len(body["items"]) == 3
    assert body["flags"] == []
    assert body["results"] == []
    assert [entry["at"] <= "2026-12-01T09:10:30Z" for entry in body["log"]] == [True] * len(
        body["log"]
    )
    assert [round["state"] for round in body["rounds"]] == ["done", "done", "active"] + [
        "waiting"
    ] * 2
    assert body["time_left"] is not None
    assert body["cost"]["session_usd"] is None
    assert body["cost"]["readers_known_usd"] == pytest.approx(0.02)


def test_a_moment_after_the_end_shows_everything(client, run):
    assert activity(client, elapsed_s=10**9) == activity(client)


def test_a_running_run_has_no_replay_and_a_time_left(client, data_dir):
    run = finished_run(data_dir)
    run.events = run.events[:1]
    run.status(state="running", finished=None, agent_cost_usd=None)
    # A run is only running while the backend runs it; otherwise reading it marks it interrupted.
    client.app.state.runs._active_id = RUN_ID

    assert client.get(URL, params={"elapsed_s": 60}).status_code == 409
    body = activity(client)
    assert body["moment"]["ended"] is False
    assert body["moment"]["duration_s"] is None
    assert body["time_left"]["low_min"] <= body["time_left"]["high_min"]
    assert body["time_left"]["basis"]
    assert body["cost"]["session_usd"] is None


def test_a_run_without_a_recording_takes_its_log_from_the_events(client, data_dir):
    run = finished_run(data_dir)
    (run.root / "work" / "session.jsonl").unlink()
    run.events.insert(
        1,
        run.events[0].model_copy(update={"kind": "tool_call", "text": "Bash Cut out", "at": at(5)}),
    )
    run.status()

    body = activity(client)
    log = [entry for entry in body["log"] if entry["kind"] != "read"]

    assert parts_of(body)["log"]["state"] == "missing"
    assert [(entry["kind"], entry["text"]) for entry in log] == [
        ("files", "1 pages are images now"),
        ("tool_call", "Cut out"),
        ("files", "3 pieces are 2 different designs"),
    ]


def test_a_recording_that_stopped_makes_the_log_partial_from_then_on(client, run):
    run.write("work/session.failed", "the disk is full\n", 12)

    assert parts_of(activity(client))["log"]["state"] == "partial"
    assert "the disk is full" in parts_of(activity(client))["log"]["reason"]
    assert parts_of(activity(client, elapsed_s=10 * 60))["log"]["state"] == "ok"


def test_the_replay_shows_the_lines_of_the_recording_up_to_the_moment(client, run):
    log = activity(client, elapsed_s=5.5 * 60)["log"]

    assert [entry["text"] for entry in log if entry["kind"] != "files"][:3] == [
        "One rulebook with the cards on its last page.",
        "Turns every page into an image",
        "Cuts out every piece, then puts identical pieces together",
    ]
