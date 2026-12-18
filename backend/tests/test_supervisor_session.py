"""The supervisor kind of `claude.py` through the module's seam, with hand-built message streams."""

import asyncio

import pytest
from claude_agent_sdk import AssistantMessage, ClaudeSDKError, ResultMessage, ToolUseBlock

from app.claude import (
    RunningCost,
    SessionError,
    SupervisorError,
    supervisor_options,
    supervisor_session,
)
from app.guard import claude_projects
from app.settings import load_settings


def result_message(**more: object) -> ResultMessage:
    fields: dict[str, object] = {
        "subtype": "success",
        "duration_ms": 1,
        "duration_api_ms": 1,
        "is_error": False,
        "num_turns": 2,
        "session_id": "supervisor-sid",
        "total_cost_usd": 0.25,
        "structured_output": {"decision": "continue", "reason": "The components fit the rules."},
    } | more
    return ResultMessage(**fields)


READ_RULES = AssistantMessage(
    content=[ToolUseBlock(id="t1", name="Read", input={"file_path": "results/rules.md"})],
    model="sonnet",
)


def stream_of(*messages: object):
    async def stream(prompt, options):
        for message in messages:
            yield message

    return stream


def ask(tmp_path, stream, **more):
    return asyncio.run(
        supervisor_session(
            "step: extraction session",
            system_prompt="brief",
            folder=tmp_path,
            model="sonnet",
            stream=stream,
            **more,
        )
    )


def test_a_valid_answer_gives_the_decision_reason_note_session_and_cost(tmp_path):
    answer = ask(
        tmp_path,
        stream_of(
            result_message(
                structured_output={
                    "decision": "retry",
                    "reason": "Two cards are missing.",
                    "note": "Read page 3 again.",
                }
            )
        ),
    )

    assert answer.decision == "retry"
    assert answer.reason == "Two cards are missing."
    assert answer.note == "Read page 3 again."
    assert answer.session_id == "supervisor-sid"
    assert answer.cost.total_usd == 0.25


@pytest.mark.parametrize(
    "output",
    [
        None,
        "continue",
        {"decision": "wait", "reason": "x"},
        {"decision": "continue"},
        {"decision": "continue", "reason": ""},
        {"decision": "stop", "reason": " \n\t"},
        {"decision": "continue", "reason": 7},
        {"decision": "retry", "reason": "x", "note": ["a"]},
        {"decision": "stop", "reason": "x", "verdict": "bad"},
    ],
)
def test_an_answer_outside_the_schema_is_an_error_that_keeps_the_cost(tmp_path, output):
    with pytest.raises(SessionError, match="the Supervisor answered outside its schema") as error:
        ask(tmp_path, stream_of(result_message(structured_output=output)))

    assert isinstance(error.value, SupervisorError)
    assert error.value.session_id == "supervisor-sid"
    assert error.value.cost.total_usd == 0.25


def test_a_used_up_budget_is_an_error_that_keeps_the_cost(tmp_path):
    used_up = result_message(
        is_error=True,
        subtype="error_max_budget_usd",
        total_cost_usd=2.03,
        structured_output=None,
        errors=["Reached maximum budget ($2)"],
    )

    with pytest.raises(SupervisorError) as error:
        ask(tmp_path, stream_of(used_up))

    assert str(error.value) == (
        "the session failed (error_max_budget_usd): Reached maximum budget ($2)"
    )
    assert error.value.cost.total_usd == 2.03


def test_a_used_up_budget_is_marked_on_the_error(tmp_path):
    used_up = result_message(
        is_error=True,
        subtype="error_max_budget_usd",
        total_cost_usd=None,
        structured_output=None,
    )

    with pytest.raises(SupervisorError) as error:
        ask(tmp_path, stream_of(used_up), resume="supervisor-sid", cost=RunningCost(0.5, 0.5))

    assert error.value.has_hit_budget
    assert error.value.cost == RunningCost(None, 0.5)


def test_a_resumed_turn_gets_the_budget_the_run_has_left(tmp_path):
    seen = []

    async def stream(prompt, options):
        seen.append(options)
        yield result_message(total_cost_usd=0.75)

    ask(tmp_path, stream, resume="supervisor-sid", cost=RunningCost(None, 0.5))

    assert seen[0].max_budget_usd == 1.5


def test_a_turn_with_no_budget_left_starts_no_session(tmp_path):
    started = []

    async def stream(prompt, options):
        started.append(options)
        yield result_message()

    with pytest.raises(SupervisorError, match="used up its budget of \\$2 for the run") as error:
        ask(tmp_path, stream, resume="supervisor-sid", cost=RunningCost(2.0, 2.0))

    assert started == []
    assert error.value.has_hit_budget


def test_a_crash_is_an_error_with_an_unknown_cost(tmp_path):
    async def crashed(prompt, options):
        yield READ_RULES
        raise ClaudeSDKError("the CLI went away")

    with pytest.raises(SupervisorError, match="the session failed: the CLI went away") as error:
        ask(tmp_path, crashed, resume="supervisor-sid", cost=RunningCost(0.5, 0.5))

    assert error.value.session_id == "supervisor-sid"
    assert error.value.cost == RunningCost(None, 0.5)


def test_a_session_that_does_not_answer_in_time_is_an_error(tmp_path):
    async def hangs(prompt, options):
        yield READ_RULES
        await asyncio.sleep(60)

    with pytest.raises(SupervisorError, match="no answer after 0.05 s") as error:
        ask(tmp_path, hangs, timeout_seconds=0.05)

    assert error.value.cost.total_usd is None


def test_a_resumed_session_reports_the_running_total_of_the_whole_session(tmp_path):
    resumed = []

    async def answered(prompt, options):
        resumed.append(options.resume)
        yield result_message(total_cost_usd=0.75)

    answer = ask(tmp_path, answered, resume="supervisor-sid", cost=RunningCost(0.25, 0.25))

    assert resumed == ["supervisor-sid"]
    assert answer.cost == RunningCost(0.75, 0.75)


@pytest.mark.parametrize(
    "before, reported, after",
    [
        (RunningCost(None, 0.5), 0.75, RunningCost(0.75, 0.75)),
        (RunningCost(None, 0.5), 0.25, RunningCost(0.5, 0.5)),
        (RunningCost(0.5, 0.5), None, RunningCost(None, 0.5)),
    ],
)
def test_a_resumed_session_keeps_the_largest_total_and_is_unknown_without_a_cost(
    tmp_path, before, reported, after
):
    stream = stream_of(result_message(total_cost_usd=reported))

    answer = ask(tmp_path, stream, resume="supervisor-sid", cost=before)

    assert answer.cost == after


def test_the_supervisor_reads_the_run_folder_and_nothing_else(tmp_path):
    options = supervisor_options("brief", tmp_path, "sonnet", resume="supervisor-sid")

    assert options.tools == ["Read", "Grep", "Glob"]
    assert options.allowed_tools == ["Read", "Grep", "Glob"]
    assert options.cwd == tmp_path
    assert (options.model, options.effort) == ("sonnet", "medium")
    assert options.max_budget_usd == 2.0
    assert options.resume == "supervisor-sid"
    assert options.output_format is not None
    assert options.output_format["schema"]["required"] == ["decision", "reason"]
    assert options.output_format["schema"]["properties"]["reason"]["pattern"] == "\\S"


def guard_decision(folder, tool, args):
    [matcher] = supervisor_options("brief", folder, "sonnet").hooks["PreToolUse"]
    hook_input = {"tool_name": tool, "tool_input": args}
    answer = asyncio.run(matcher.hooks[0](hook_input, "t1", {"signal": None}))
    return answer.get("hookSpecificOutput", {}).get("permissionDecision", "allow")


@pytest.mark.parametrize(
    "tool, args",
    [
        ("Read", {"file_path": "RUN/results/components.json"}),
        ("Read", {"file_path": "results/rules.md"}),
        ("Grep", {"pattern": "Kanskaart", "path": "RUN/results"}),
        ("Grep", {"pattern": "Kanskaart", "glob": "*.md"}),
        ("Glob", {"pattern": "**/*.json"}),
        ("Glob", {"pattern": "analysis/out/*.md", "path": "RUN"}),
    ],
)
def test_the_guard_lets_reads_in_the_run_folder_through(tmp_path, tool, args):
    run = tmp_path / "run"
    run.mkdir()
    args = {key: value.replace("RUN", str(run)) for key, value in args.items()}

    assert guard_decision(run, tool, args) == "allow"


@pytest.mark.parametrize(
    "tool, args",
    [
        ("Read", {"file_path": "/home/someone/.ssh/id_ed25519"}),
        ("Read", {"file_path": "../other-run/run.json"}),
        ("Read", {"file_path": "/tmp/scratch.py"}),
        ("Grep", {"pattern": "password", "path": "/etc"}),
        ("Grep", {"pattern": "x", "path": ".."}),
        ("Glob", {"pattern": "/home/someone/**"}),
        ("Glob", {"pattern": "../**/run.json"}),
        ("Glob", {"pattern": "*/../../**/run.json"}),
        ("Glob", {"pattern": "*.json", "path": "/home/someone"}),
        ("Glob", {"pattern": "{..,x}/*"}),
        ("Glob", {"pattern": "*/{a,..}/../**/run.json"}),
        ("Glob", {"pattern": "{/etc,/var}/*"}),
        ("Glob", {"pattern": "{~/.ssh,x}/*"}),
        ("Glob", {"pattern": "RUN/results/*", "path": "/etc"}),
        ("Read", {"file_path": "PROJECTS/0f1e/tool-results/b5p7g3tun.txt"}),
    ],
)
def test_the_guard_denies_reads_outside_the_run_folder(tmp_path, tool, args):
    run = tmp_path / "run"
    run.mkdir()
    projects = str(claude_projects(run.resolve()))
    args = {
        key: value.replace("PROJECTS", projects).replace("RUN", str(run.resolve()))
        for key, value in args.items()
    }

    assert guard_decision(run, tool, args) == "deny"


def test_the_supervisor_model_is_a_setting_with_sonnet_as_default(monkeypatch):
    monkeypatch.delenv("INNERGAMES_SUPERVISOR_MODEL", raising=False)
    assert load_settings().supervisor_model == "sonnet"

    monkeypatch.setenv("INNERGAMES_SUPERVISOR_MODEL", "claude-opus-5-5")
    assert load_settings().supervisor_model == "claude-opus-5-5"
