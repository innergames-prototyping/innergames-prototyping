"""Repair rounds: a failed output check resumes the same analysis session with the FAIL items."""

import asyncio
import json
from pathlib import Path

import pytest
from claude_agent_sdk import ResultMessage
from fake_results import PROPOSAL, write_results

from app.analysis import session
from app.analysis.kit import AnalysisError
from app.analysis.repair import CheckItem, RoundFix, failed_check_items, fix_analysis, fix_prompt
from app.analysis.session import AnalysisResult, ResumedRound
from app.extraction.skill import SkillResult
from app.reader import RecordedReader
from app.run.run_models import AnalysisRequest
from app.run.runs import RunManager
from app.run.step_functions import StepFunctions
from app.settings import Settings

RECORDED_CHECK = Path(__file__).parent / "recorded" / "check_failed.json"
"""The validator's `check.json` of a real run: M7 and H7 FAIL, M8 WARN, 52 PASS."""


def write_check(folder: Path, failing: list[str]) -> None:
    """The recorded `check.json`, with only the ids in `failing` at FAIL."""
    check = json.loads(RECORDED_CHECK.read_text())
    for item in check["items"]:
        if item["id"] in failing:
            item["level"] = "FAIL"
        elif item["level"] == "FAIL":
            item["level"] = "PASS"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "check.json").write_text(json.dumps(check))


# ---------------------------------------------------------------- the repair message


def test_repair_prompt_lists_the_fail_items_and_no_pass_or_warn_items(tmp_path):
    (tmp_path / "check.json").write_text(RECORDED_CHECK.read_text())
    items = json.loads(RECORDED_CHECK.read_text())["items"]
    others = [item for item in items if item["level"] != "FAIL"]

    failed = failed_check_items(tmp_path)
    prompt = fix_prompt(RoundFix(failed=failed))

    assert [item.id for item in failed] == ["M7", "H7"]
    assert "- M7: 1 names are not lowercase snake_case: ['sources:6_sided_dice']" in prompt
    assert "- H7: 9 D8 problem(s)" in prompt
    assert all(f"- {item['id']}:" not in prompt for item in others)
    assert "declared in more than one category" not in prompt
    assert "RUNLOG" in prompt
    assert "Fix:" not in prompt


def test_repair_prompt_says_to_fix_the_code_and_run_again_never_to_edit_output():
    prompt = fix_prompt(RoundFix(failed=[CheckItem("M7", "not snake_case")]))

    assert (
        "Fix the engine, the runner or the code that writes the output, and run again what it "
        "produces. Change parameters if needed." in prompt
    )
    assert (
        "Never edit per-game records, zips, ledger batches or computed numbers directly." in prompt
    )
    assert "Regenerate the summary files and run_manifest.json from the re-run." in prompt
    assert "Leave all other output" not in prompt
    assert "bytes" not in prompt
    assert "sha256" not in prompt


def test_repair_prompt_gives_the_fix_when_the_item_has_one():
    item = CheckItem("M9", "manifest has no 'files' list", "Add the list.")
    prompt = fix_prompt(RoundFix(failed=[item]))

    assert "- M9: manifest has no 'files' list\n  Fix: Add the list." in prompt


def test_repair_prompt_gives_the_supervisors_note_after_the_items_when_there_is_one():
    failed = [CheckItem("M7", "not snake_case")]

    noted = fix_prompt(RoundFix("The runner writes the names.", failed))

    assert noted.index("- M7: not snake_case") < noted.index("The runner writes the names.")
    assert "Supervisor" not in fix_prompt(RoundFix(failed=failed))


def test_a_retry_prompt_asks_to_take_the_last_round_again_with_the_note():
    prompt = fix_prompt(RoundFix("D3 misses a phase"))

    assert "asks you to take it again" in prompt
    assert "D3 misses a phase" in prompt
    assert "The output check" not in prompt


@pytest.mark.parametrize("content", [None, "not json", '{"items": []}'])
def test_check_json_without_fail_items_is_an_error(tmp_path, content):
    if content is not None:
        (tmp_path / "check.json").write_text(content)

    with pytest.raises(AnalysisError, match="check.json"):
        failed_check_items(tmp_path)


def test_repair_resumes_the_same_session_and_checks_the_output_again(tmp_path, monkeypatch):
    (tmp_path / "out").mkdir()
    calls = []

    async def fake_query(prompt, options):
        calls.append((prompt, options.resume))
        yield ResultMessage(
            subtype="success",
            duration_ms=1,
            duration_api_ms=1,
            is_error=False,
            num_turns=1,
            session_id="sid",
            total_cost_usd=0.4,
            result="Fixed M7.\nRUNLOG: phases=9",
        )

    async def fake_validate(folder, runlog):
        return 0

    monkeypatch.setattr(session, "validate", fake_validate)
    failed = [CheckItem("M7", "not snake_case", None)]

    result = asyncio.run(
        fix_analysis(
            ResumedRound(tmp_path, "m", "sid", lambda *_: None),
            RoundFix(failed=failed),
            stream=fake_query,
        )
    )

    assert calls == [(fix_prompt(RoundFix(failed=failed)), "sid")]
    assert (result.validator_exit, result.cost_usd, result.runlog) == (0, 0.4, "RUNLOG: phases=9")


def test_repair_reply_without_runlog_checks_with_the_earlier_runlog(tmp_path, monkeypatch):
    (tmp_path / "out").mkdir()
    checked = []

    async def fake_query(prompt, options):
        yield ResultMessage(
            subtype="success",
            duration_ms=1,
            duration_api_ms=1,
            is_error=False,
            num_turns=1,
            session_id="sid",
            total_cost_usd=0.4,
            result="Fixed L1.",
        )

    async def fake_validate(folder, runlog):
        checked.append(runlog)
        return 0

    monkeypatch.setattr(session, "validate", fake_validate)
    failed = [CheckItem("L1", "games_simulated differs", None)]

    result = asyncio.run(
        fix_analysis(
            ResumedRound(tmp_path, "m", "sid", lambda *_: None, "RUNLOG: first"),
            RoundFix(failed=failed),
            stream=fake_query,
        )
    )

    assert checked == ["RUNLOG: first"]
    assert result.runlog == "RUNLOG: first"


def test_repair_reply_with_a_runlog_uses_its_own(tmp_path, monkeypatch):
    (tmp_path / "out").mkdir()
    checked = []

    async def fake_query(prompt, options):
        yield ResultMessage(
            subtype="success",
            duration_ms=1,
            duration_api_ms=1,
            is_error=False,
            num_turns=1,
            session_id="sid",
            total_cost_usd=0.4,
            result="Fixed.\nRUNLOG: second",
        )

    async def fake_validate(folder, runlog):
        checked.append(runlog)
        return 0

    monkeypatch.setattr(session, "validate", fake_validate)

    asyncio.run(
        fix_analysis(
            ResumedRound(tmp_path, "m", "sid", print, "RUNLOG: first"),
            RoundFix(failed=[CheckItem("L1", "x")]),
            stream=fake_query,
        )
    )

    assert checked == ["RUNLOG: second"]


# ---------------------------------------------------------------- the run


async def skill(ws, settings, on_event):
    write_results(ws)
    return SkillResult("Extracted.", 0.5, is_error=False)


class FakeAnalysis:
    """A session whose output check gives `exits[0]`, then `exits[1]`, ... per repair round.

    Each exit 1 writes a `check.json` with the ids in `failing` of that round at FAIL. Each round
    writes `check_log`, when given, to `check.log`."""

    def __init__(
        self, exits, failing=None, is_error=False, repair_runlog="RUNLOG: x", check_log=None
    ):
        self.exits = list(exits)
        self.failing = list(failing or [["M7", "H7"]] * len(self.exits))
        self.is_error = is_error
        self.repair_runlog = repair_runlog
        self.check_log = check_log
        self.repaired = []
        self.repair_runlogs = []
        self.total = 0.0

    def _result(self, folder, session_id, reply, cost, runlog="RUNLOG: x"):
        exit_code, failing = self.exits.pop(0), self.failing.pop(0)
        if exit_code == 1:
            write_check(folder, failing)
        if self.check_log is not None:
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "check.log").write_text(self.check_log)
        self.total += cost
        return AnalysisResult(session_id, reply, self.total, self.is_error, runlog, exit_code)

    async def analyse(self, results, folder, model, timings, focus, on_event, stop_at_b=False):
        if stop_at_b:
            self.total = 1.0
            return AnalysisResult("sid", "CHECKPOINT B", self.total, False, None, None, True)
        return self._result(folder, "sid", "Done", 3.0)

    async def resume(self, resumed, steering):
        return self._result(resumed.folder, resumed.session_id, "Done", 2.0)

    async def fix(self, resumed, fix):
        self.repaired.append((resumed.session_id, [item.id for item in fix.failed]))
        self.repair_runlogs.append(resumed.runlog)
        runlog = resumed.runlog or self.repair_runlog
        return self._result(resumed.folder, resumed.session_id, "Repaired", 0.5, runlog)


def manager(tmp_path, fake):
    settings = Settings(tmp_path / "data", "a", "r")
    return RunManager(
        settings,
        RecordedReader(lambda *_: PROPOSAL),
        StepFunctions(skill=skill, analyse=fake.analyse, resume=fake.resume, fix=fake.fix),
    )


def run_to_end(runs, verify=None):
    """Starts a run with analysis, continues it at each checkpoint, returns status and events."""

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest(), verify).id
        await runs.wait()
        while runs.get(run_id).state == "waiting":
            runs.continue_run(run_id)
            await runs.wait()
        return runs.get(run_id), runs.events(run_id)

    return asyncio.run(scenario())


def repair_events(events):
    return [event.text for event in events if event.kind == "repair_started"]


def test_failed_output_is_repaired_and_the_run_ends_done(tmp_path):
    fake = FakeAnalysis([1, 0])

    status, events = run_to_end(manager(tmp_path, fake))

    assert (status.state, status.analysis_repair_rounds) == ("done", 1)
    assert status.analysis_validator == 0
    assert status.analysis_cost_usd == 3.5
    assert fake.repaired == [("sid", ["M7", "H7"])]
    assert repair_events(events) == ["repair 1/2: M7, H7"]
    assert events[-1].kind == "run_finished"


def test_run_passes_the_earlier_runlog_to_the_repair_and_keeps_it_in_the_status(tmp_path):
    fake = FakeAnalysis([1, 0], repair_runlog=None)

    status, _ = run_to_end(manager(tmp_path, fake))

    assert fake.repair_runlogs == ["RUNLOG: x"]
    assert (status.state, status.analysis_runlog) == ("done", "RUNLOG: x")


def test_output_that_still_fails_after_two_rounds_fails_the_run_with_the_ids(tmp_path):
    fake = FakeAnalysis([1, 1, 1], [["M7", "H7"], ["H7"], ["M7"]])

    status, events = run_to_end(manager(tmp_path, fake))

    assert (status.state, status.analysis_repair_rounds) == ("failed", 2)
    assert status.error == "the output check still fails after 2 repair rounds: M7"
    assert status.analysis_cost_usd == 4.0
    assert repair_events(events) == ["repair 1/2: M7, H7", "repair 2/2: H7"]
    assert (events[-1].kind, events[-1].text) == ("run_failed", status.error)


@pytest.mark.parametrize(
    "exit_code,is_error,error",
    [
        (2, False, "the kit's validator gave exit 2"),
        (None, False, "the kit's validator gave exit None"),
        (1, True, "Done"),
    ],
)
def test_exit_2_or_a_session_error_fails_the_run_without_repair(
    tmp_path, exit_code, is_error, error
):
    fake = FakeAnalysis([exit_code], is_error=is_error)

    status, events = run_to_end(manager(tmp_path, fake))

    assert (status.state, status.analysis_repair_rounds, status.error) == ("failed", 0, error)
    assert fake.repaired == []
    assert repair_events(events) == []


def test_a_crashed_validator_puts_the_last_line_of_its_stderr_in_the_run_error(tmp_path):
    crash = (
        "ERROR: the checker itself crashed (AttributeError: 'list' object has no attribute 'get')"
    )
    fake = FakeAnalysis(
        [2], check_log=f"Checking: out\nTraceback (most recent call last):\n\n{crash}\n\n"
    )

    status, _ = run_to_end(manager(tmp_path, fake))

    assert (status.state, status.error) == ("failed", f"the kit's validator gave exit 2: {crash}")


def test_output_that_passes_first_gets_no_repair_round(tmp_path):
    fake = FakeAnalysis([0])

    status, events = run_to_end(manager(tmp_path, fake))

    assert (status.state, status.analysis_repair_rounds) == ("done", 0)
    assert status.analysis_cost_usd == 3.0
    assert fake.repaired == []
    assert [event.kind for event in events] == [
        "phase_started",
        "supervisor_failed",
        "step_started",
        "supervisor_failed",
        "phase_started",
        "supervisor_failed",
        "supervisor_failed",
        "run_finished",
    ]


def test_session_resumed_from_checkpoint_b_is_repaired_without_a_person(tmp_path):
    fake = FakeAnalysis([1, 0])
    runs = manager(tmp_path, fake)

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest(), ["B"]).id
        await runs.wait()
        assert runs.get(run_id).checkpoint == "B"
        runs.continue_run(run_id)
        await runs.wait()
        return runs.get(run_id), runs.events(run_id)

    status, events = asyncio.run(scenario())

    assert (status.state, status.analysis_repair_rounds) == ("done", 1)
    assert status.analysis_cost_usd == 3.5
    assert fake.repaired == [("sid", ["M7", "H7"])]
    assert repair_events(events) == ["repair 1/2: M7, H7"]


def test_cancelling_during_a_repair_round_cancels_the_run(tmp_path):
    fake = FakeAnalysis([1])
    repairing = asyncio.Event()

    async def endless_repair(resumed, fix):
        repairing.set()
        await asyncio.Event().wait()

    fake.fix = endless_repair
    runs = manager(tmp_path, fake)

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest()).id
        await repairing.wait()
        runs.cancel(run_id)
        await runs.wait()
        return runs.get(run_id), runs.events(run_id)

    status, events = asyncio.run(scenario())

    assert (status.state, status.analysis_repair_rounds) == ("cancelled", 1)
    assert events[-1].kind == "run_cancelled"


class RunningTotalAnalysis:
    """Reports cost_usd as the session's running total, as the SDK does on resume."""

    def __init__(self, exits, analyse_cost, resume_cost, repair_cost=0.0):
        self.exits = list(exits)
        self.analyse_cost = analyse_cost
        self.resume_cost = resume_cost
        self.repair_cost = repair_cost

    async def analyse(self, results, folder, model, timings, focus, on_event, stop_at_b=False):
        if stop_at_b:
            return AnalysisResult("sid", "CHECKPOINT B", self.analyse_cost, False, None, None, True)
        return self._finish(folder, "sid", self.analyse_cost)

    async def resume(self, resumed, steering):
        return self._finish(resumed.folder, resumed.session_id, self.resume_cost)

    async def fix(self, resumed, fix):
        runlog = resumed.runlog or "RUNLOG: x"
        return self._finish(resumed.folder, resumed.session_id, self.repair_cost, runlog)

    def _finish(self, folder, session_id, cost, runlog="RUNLOG: x"):
        exit_code = self.exits.pop(0)
        if exit_code == 1:
            write_check(folder, ["M7"])
        return AnalysisResult(session_id, "Done", cost, False, runlog, exit_code)


def test_resumed_session_from_checkpoint_b_counts_its_running_total_once(tmp_path):
    fake = RunningTotalAnalysis([0], analyse_cost=7.4799, resume_cost=13.9793)
    runs = manager(tmp_path, fake)

    async def scenario():
        run_id = runs.start({"a.png": b"x"}, AnalysisRequest(), ["B"]).id
        await runs.wait()
        runs.continue_run(run_id)
        await runs.wait()
        return runs.get(run_id)

    status = asyncio.run(scenario())

    assert status.state == "done"
    assert status.analysis_cost_usd == 13.9793


def test_a_repair_round_reporting_zero_keeps_the_running_total(tmp_path):
    fake = RunningTotalAnalysis([1, 0], analyse_cost=13.9793, resume_cost=0.0, repair_cost=0.0)

    status, _ = run_to_end(manager(tmp_path, fake))

    assert (status.state, status.analysis_repair_rounds) == ("done", 1)
    assert status.analysis_cost_usd == 13.9793
