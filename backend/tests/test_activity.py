"""`GET /api/v1/runs/{id}/activity` on invented run folders in the skill's layout."""

from pathlib import Path

import pytest
from activity_run import RUN_ID, WORK, at, finished_run
from fake_results import PROPOSAL
from fastapi.testclient import TestClient

from app.extraction.reader import RecordedReader
from app.extraction.runs import RunManager
from app.main import create_app
from app.settings import Settings

URL = f"/api/v1/runs/{RUN_ID}/activity"


@pytest.fixture
def data_dir(tmp_path):
    return tmp_path / "data"


@pytest.fixture
def client(data_dir):
    settings = Settings(data_dir, "a", "r")
    with TestClient(
        create_app(settings, RunManager(settings, RecordedReader(lambda *_: PROPOSAL)))
    ) as client:
        yield client


@pytest.fixture
def run(data_dir):
    run = finished_run(data_dir)
    run.status()
    return run


def activity(client, **query):
    response = client.get(URL, params=query)
    assert response.status_code == 200, response.text
    return response.json()


def by_id(entries, key="id"):
    return {entry[key]: entry for entry in entries}


def test_the_activity_names_its_version_and_the_skill_that_made_the_files(client, run):
    body = activity(client)

    assert body["schema_version"] == 1
    assert body["run_id"] == RUN_ID
    assert body["skill_version"] == "abc123def456"
    assert body["title"] == "Moon Garden"
    assert body["moment"]["ended"] is True
    assert body["time_left"] is None
    assert [part["state"] for part in body["parts"]] == ["ok"] * len(body["parts"])


def test_every_path_is_served_by_the_files_endpoint(client, run):
    body = activity(client)
    paths = [file["path"] for file in body["files"]]
    paths += [design["image"] for design in body["designs"]]
    paths += [page["outlines"] for document in body["documents"] for page in document["pages"]]
    paths += [region["image"] for region in body["regions"]]

    for path in paths:
        assert client.get(f"/api/v1/runs/{RUN_ID}/files/{path}").status_code == 200, path


def test_the_file_list_has_every_file_the_extraction_wrote_and_no_skill_or_upload(client, run):
    run.work("something_new/later.txt", "a file no reader knows", 20)

    paths = [file["path"] for file in activity(client)["files"]]

    assert f"{WORK}/something_new/later.txt" in paths
    assert "results/rules.md" in paths
    assert not [path for path in paths if ".claude" in path or path.endswith(".pdf")]


def test_each_design_has_its_reads_and_the_votes_where_they_differ(client, run):
    designs = by_id(activity(client)["designs"])

    lily, flower = designs["d001"], designs["d002"]
    assert lily["copies"] == 2
    assert [read["title"] for read in lily["reads"]] == ["Moon Lily", "Moon Lily"]
    assert "title" in lily["agreed"]
    [vote] = flower["votes"]
    assert vote["attribute"] == "title"
    assert [version["value"] for version in vote["versions"]] == [
        "Moonflower",
        "Moonflowr",
        "Moon flower",
    ]
    assert vote["has_majority"] is False
    assert flower["title"] == "Moonflower"


def test_a_design_the_check_left_open_disagrees_and_one_it_settled_agrees(client, run):
    designs = by_id(activity(client)["designs"])

    # The check after the last read lists a passage of d001 and no longer d002, whose title the
    # session set itself.
    assert designs["d001"]["state"] == "disagree"
    assert designs["d002"]["state"] == "agree"


def test_flags_say_how_they_were_resolved(client, run):
    flags = activity(client)["flags"]
    resolved = {(flag["target"], flag["resolved_by"]): flag for flag in flags}

    passage = next(flag for flag in flags if flag["type"] == "text_uncertain")
    assert passage["state"] == "open"
    assert passage["versions"] == ["Grow one.", "Grow once."]
    arbiter = resolved[("d001", "second_model")]
    assert (arbiter["attribute"], arbiter["resolution"]) == ("fields.moons", 2)
    assert arbiter["reason"] == "Two moons are printed."
    override = resolved[("d002", "ai")]
    assert override["resolution"] == "Moonflower"
    assert override["reason"] == "Printed so on the card."
    assert override["versions"] == ["Moonflower", "Moonflowr", "Moon flower"]
    assert resolved[("d001", "word_image")]["versions"] == ["Lilly", "Lily"]


def test_a_list_the_check_did_not_have_before_still_gives_flags(client, run):
    flags = activity(client)["flags"]

    [sideways] = [flag for flag in flags if flag["type"] == "sideways"]
    assert sideways["target"] == "d002"
    assert "turn 90" in sideways["text"]
    [layer] = [flag for flag in flags if flag["type"] == "layer_common"]
    assert (layer["target"], layer["text"].rpartition(" ")[2]) == ("die", "pips")


def test_the_rules_text_is_next_to_its_picture(client, run):
    [region] = activity(client)["regions"]

    assert region["image"] == f"{WORK}/rules/region_00.png"
    assert region["text"] == "Plant a card."
    assert region["is_final"] is True
    assert region["state"] == "agree"
    assert [read["id"] for read in region["reads"]] == ["read0", "read1"]


def test_the_cost_is_given_per_step_and_unknown_stays_unknown(client, run):
    cost = activity(client)["cost"]
    steps = by_id(cost["steps"])

    assert steps["reads"]["calls"] == 5
    assert steps["reads"]["cost_usd"] == pytest.approx(0.05)
    assert steps["rules"]["cost_usd"] == pytest.approx(0.04)
    assert steps["arbiter"]["cost_usd"] == pytest.approx(0.05)
    assert steps["sketch"]["cost_usd"] is None
    assert cost["readers_usd"] is None
    assert cost["readers_known_usd"] == pytest.approx(0.14)
    assert cost["session_usd"] == 2.5


def test_kinds_count_the_pieces_found_and_what_the_rules_say(client, run):
    kinds = by_id(activity(client)["kinds"])

    assert (kinds["plant"]["designs"], kinds["plant"]["copies"]) == (2, 3)
    assert kinds["die"]["copies"] == 0
    assert kinds["die"]["in_rules"] == 2


def test_the_results_say_how_much_they_hold(client, run):
    results = by_id(activity(client)["results"], "path")

    assert results["results/components.json"]["entries"] == 3
    assert results["results/rules.md"]["entries"] == len("Plant a card.\n")


def test_the_log_says_in_plain_words_what_the_session_ran_and_what_came_out(client, run):
    log = [entry for entry in activity(client)["log"] if entry["kind"] != "read"]

    said, render, crop, look, reading, handover, helper, check, assemble = log
    assert (said["actor"], said["text"]) == ("ai", "One rulebook with the cards on its last page.")
    assert render["result"] == "1 pages are images now"
    assert render["images"] == [f"{WORK}/survey/moon_1.png"]
    assert crop["commands"] == ["crop", "group"]
    assert crop["actor"] == "tool"
    assert crop["result"] == "3 pieces cut out; 3 pieces are 2 different designs"
    assert crop["input"].startswith("E=")
    assert crop["until"] is not None
    assert look["images"] == [f"{WORK}/items/moon_p1_r01_c01/front.png"]
    assert reading["round"] == 3
    assert handover["text"] == "Hands the rest to a helper: Finish Rounds 4-5"
    assert helper["is_subagent"] and check["is_subagent"]
    assert check["round"] == 4
    assert assemble["round"] == 5
    assert [entry["at"] for entry in log] == sorted(entry["at"] for entry in log)


def test_the_readers_have_a_line_per_design_and_rules_block(client, run):
    reads = [entry for entry in activity(client)["log"] if entry["kind"] == "read"]

    assert {entry["target"]: entry["text"] for entry in reads} == {
        "d001": "Moon Lily: readers disagree",
        "d002": "Moonflower: readers agree",
        "region 0": "Rules block 0: readers agree",
    }


def test_the_rounds_follow_the_commands(client, run):
    rounds = activity(client)["rounds"]

    assert [round["state"] for round in rounds] == ["done"] * 5
    starts = [round["started"] for round in rounds]
    assert starts == sorted(starts)
    assert rounds[1]["started"] == at(5).isoformat().replace("+00:00", "Z")


def parts_of(body):
    return {part["name"]: part for part in body["parts"]}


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


def test_the_replay_shows_the_lines_of_the_recording_up_to_the_moment(client, run):
    log = activity(client, elapsed_s=5.5 * 60)["log"]

    assert [entry["text"] for entry in log if entry["kind"] != "files"][:3] == [
        "One rulebook with the cards on its last page.",
        "Turns every page into an image",
        "Cuts out every piece, then puts identical pieces together",
    ]
