"""The Supervisor's budget of $2 per run (spec #245): the run never asks it for more than is left.
A turn that does not say what it cost counts as having spent all it was given, and an answer
whose cost goes over the budget is a failure: the run follows its fixed rule."""

import pytest
from claude_agent_sdk import ClaudeSDKError
from supervisor_fakes import failed_events, full_run, manager
from test_supervisor_session import ask, result_message, stream_of

from app.claude import RunningCost, SupervisorError, supervisor_session

BUDGET_USED = "the Supervisor used up its budget of $2 for the run"


def test_an_answer_that_goes_over_the_budget_is_an_error(tmp_path):
    stop = {"decision": "stop", "reason": "The components do not fit the rules."}
    over = result_message(total_cost_usd=2.15, structured_output=stop)

    with pytest.raises(SupervisorError, match="went over its budget of \\$2") as error:
        ask(tmp_path, stream_of(over))

    assert error.value.has_hit_budget
    assert error.value.cost == RunningCost(2.15, 2.15)


def real_session(stream):
    """The Supervisor as `supervise` runs it, on `stream` instead of a model."""

    async def supervise(turn, settings):
        return await supervisor_session(
            turn.summary.prompt(),
            system_prompt="brief",
            folder=turn.folder,
            model="s",
            resume=turn.session_id,
            cost=turn.cost,
            stream=stream,
        )

    return supervise


def test_a_turn_with_an_unknown_cost_ends_the_supervisor_for_the_run(tmp_path):
    budgets = []

    async def crashes(prompt, options):
        budgets.append(options.max_budget_usd)
        raise ClaudeSDKError("the CLI went away")
        yield

    runs = manager(tmp_path, real_session(crashes))
    status = full_run(runs)

    assert status.state == "done"
    assert budgets == [2.0]
    assert failed_events(runs, status.id) == [
        "the session failed: the CLI went away",
        *[BUDGET_USED] * 3,
    ]
    assert status.supervisor_cost_usd is None


def test_an_answer_with_an_unknown_cost_is_the_last_the_run_asks_for(tmp_path):
    async def answers(prompt, options):
        yield result_message(total_cost_usd=None)

    runs = manager(tmp_path, real_session(answers))
    status = full_run(runs)

    assert status.state == "done"
    assert [record.step for record in status.supervisor_decisions] == ["extraction_session"]
    assert failed_events(runs, status.id) == [BUDGET_USED] * 3
    assert status.supervisor_cost_usd is None


def test_an_answer_that_goes_over_the_budget_is_not_followed(tmp_path):
    stop = {"decision": "stop", "reason": "The components do not fit the rules."}

    async def answers(prompt, options):
        yield result_message(total_cost_usd=2.15, structured_output=stop)

    runs = manager(tmp_path, real_session(answers))
    status = full_run(runs)

    assert status.state == "done"
    assert status.supervisor_decisions == []
    assert failed_events(runs, status.id) == [
        "the Supervisor went over its budget of $2 for the run: the session cost $2.15",
        *[BUDGET_USED] * 3,
    ]
    assert status.supervisor_cost_usd == 2.15
