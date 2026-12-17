"""`GET /api/v1/runs/{id}/activity` on invented run folders in the skill's layout: what it gives."""

import pytest
from activity_run import RUN_ID, WORK, activity, at, by_id

pytest_plugins = ["activity_client"]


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


def test_the_file_list_leaves_out_the_pdf_made_of_an_uploaded_image(client, run):
    run.write("input/board.png", b"\x89PNG board", 0)
    run.write("work/skill/board.png.pdf", b"%PDF-board", 0)
    run.status(files=["moon.pdf", "board.png"])

    paths = [file["path"] for file in activity(client)["files"]]

    assert "work/skill/board.png.pdf" not in paths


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
