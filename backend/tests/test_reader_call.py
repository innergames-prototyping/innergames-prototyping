"""The reader-call kind of `claude.py`: its retry and rate-limit rules, with hand-built streams."""

import asyncio
from dataclasses import replace
from pathlib import Path

import pytest
from claude_agent_sdk import ClaudeSDKError, ResultError, ResultMessage
from fake_results import write_results

from app.claude import (
    READER_RETRY,
    RecordingError,
    RetryRules,
    SessionError,
    reader_call,
    recording_stream,
)
from app.extraction.proposal import propose_model
from app.extraction.skill import SkillResult
from app.reader import SYSTEM_PROMPT, ClaudeReader, RecordedReader
from app.run.runs import RunManager
from app.run.step_functions import StepFunctions
from app.settings import Settings


def result(
    structured_output: object = None,
    text: str | None = None,
    is_error: bool = False,
    status: int | None = None,
    cost: float | None = 0.01,
) -> ResultMessage:
    return ResultMessage(
        subtype="success",
        duration_ms=1,
        duration_api_ms=1,
        is_error=is_error,
        num_turns=1,
        session_id="sid",
        total_cost_usd=cost,
        result=text,
        structured_output=structured_output,
        api_error_status=status,
    )


RATE_LIMITED = result(text="Rate limited", is_error=True, status=429)
FAILED = result(text="Overloaded", is_error=True, status=529)
ANSWERED = result(structured_output={"x": 1})


class HandBuiltStream:
    """One planned ending per try: a result message, or an exception the stream raises. An error
    result ends the way the SDK ends it: the result message, then a `ResultError`."""

    def __init__(self, *endings: ResultMessage | Exception) -> None:
        self.endings = list(endings)
        self.options = []

    async def __call__(self, prompt, options):
        self.options.append(options)
        ending = self.endings.pop(0)
        if isinstance(ending, Exception):
            raise ending
        yield ending
        if ending.is_error:
            raise ResultError(
                f"Claude Code returned an error result: {ending.result}",
                data={
                    "subtype": ending.subtype,
                    "is_error": True,
                    "result": ending.result,
                    "api_error_status": ending.api_error_status,
                },
                exit_code=1,
            )


class Waits:
    """Records the rate-limit waits instead of waiting."""

    def __init__(self) -> None:
        self.seconds: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.seconds.append(seconds)


SCHEMA = {"type": "object"}


def ask(stream, waits=None, retry=READER_RETRY, schema=SCHEMA):
    return asyncio.run(
        reader_call(
            "read it",
            system_prompt="sys",
            folder=Path("."),
            model="haiku",
            schema=schema,
            stream=stream,
            retry=retry,
            sleep=waits or Waits(),
        )
    )


def test_the_rules_are_the_ones_of_adr_0015():
    assert READER_RETRY == RetryRules(
        tries=3,
        timeout_seconds=600,
        first_rate_limit_wait_seconds=30,
        last_rate_limit_wait_seconds=480,
    )


def test_a_call_is_tried_three_times():
    stream = HandBuiltStream(ClaudeSDKError("crash"), FAILED, FAILED)

    with pytest.raises(SessionError, match="reader call failed: Overloaded"):
        ask(stream)

    assert stream.endings == []


def test_a_call_that_used_up_its_tries_names_the_errors_of_the_last_result():
    denied = replace(
        result(is_error=True), subtype="error_during_execution", errors=["model access denied"]
    )

    with pytest.raises(SessionError, match="reader call failed: model access denied"):
        ask(HandBuiltStream(denied, denied, denied))


def test_a_call_that_fails_twice_answers_on_the_third_try_with_the_cost_of_every_result():
    answer = ask(HandBuiltStream(ClaudeSDKError("crash"), FAILED, ANSWERED))

    assert answer.output == {"x": 1}
    assert answer.cost_usd == pytest.approx(0.02)


def test_a_crash_from_outside_the_sdk_uses_up_a_try():
    stream = HandBuiltStream(OSError(28, "No space left on device"), ValueError("bad"), ANSWERED)

    answer = ask(stream)

    assert answer.output == {"x": 1}


def test_a_call_that_crashed_outside_the_sdk_on_every_try_raises_a_session_error():
    stream = HandBuiltStream(*[ValueError("bad recording")] * 3)

    with pytest.raises(SessionError, match="reader call failed: ValueError: bad recording"):
        ask(stream)


def test_an_error_of_the_recording_comes_up_after_one_call(tmp_path):
    calls = []

    async def answers_a_set(prompt, options):
        calls.append(prompt)
        yield result(structured_output={"x": {1, 2}})

    with pytest.raises(RecordingError, match="not JSON serializable"):
        ask(recording_stream(tmp_path, "reader", answers_a_set))

    assert len(calls) == 1


def test_a_try_without_an_answer_in_time_uses_up_a_try():
    async def silent(prompt, options):
        await asyncio.sleep(10)
        yield ANSWERED

    with pytest.raises(SessionError, match="no answer after 0.01 s"):
        ask(silent, retry=replace(READER_RETRY, timeout_seconds=0.01))


def test_a_stream_without_a_result_uses_up_a_try():
    async def empty(prompt, options):
        return
        yield

    with pytest.raises(SessionError, match="no result message"):
        ask(empty)


def test_a_rate_limit_waits_30_s_doubling_to_480_s_without_using_up_a_try():
    waits = Waits()
    stream = HandBuiltStream(*[RATE_LIMITED] * 5, FAILED, FAILED, ANSWERED)

    answer = ask(stream, waits)

    assert waits.seconds == [30, 60, 120, 240, 480]
    assert answer.output == {"x": 1}


def test_the_cost_of_every_error_result_is_counted():
    answer = ask(HandBuiltStream(RATE_LIMITED, FAILED, ANSWERED))

    assert answer.output == {"x": 1}
    assert answer.cost_usd == pytest.approx(0.03)


def test_a_rate_limit_after_the_longest_wait_uses_up_a_try():
    waits = Waits()
    stream = HandBuiltStream(*[RATE_LIMITED] * 6, FAILED, FAILED)

    with pytest.raises(SessionError, match="reader call failed: Overloaded"):
        ask(stream, waits)

    assert waits.seconds == [30, 60, 120, 240, 480]
    assert stream.endings == []


def test_a_call_without_a_schema_answers_with_the_text():
    answer = ask(HandBuiltStream(result(text="Ace of spades")), schema=None)

    assert answer.output == "Ace of spades"


def test_claude_reader_starts_a_reader_call_with_its_system_prompt(tmp_path):
    stream = HandBuiltStream(ANSWERED)
    reader = ClaudeReader("haiku", cwd=tmp_path, stream=stream)

    answer = asyncio.run(reader.ask("read it", {"type": "object"}))

    [options] = stream.options
    assert answer.output == {"x": 1}
    assert (options.system_prompt, options.model, options.cwd) == (SYSTEM_PROMPT, "haiku", tmp_path)
    assert options.tools == []
    assert options.max_turns == 3
    assert options.output_format == {"type": "json_schema", "schema": {"type": "object"}}


def test_a_proposal_answer_that_is_not_a_json_object_fails_at_once(ws):
    write_results(ws)
    reader = RecordedReader(lambda prompt, schema: ["not", "an", "object"])

    with pytest.raises(SessionError, match="the reader answered list, not a JSON object"):
        asyncio.run(propose_model(ws, reader))

    assert len(reader.calls) == 1


def test_a_reader_call_that_failed_fails_the_run_with_its_message(tmp_path):
    settings = Settings(data_dir=tmp_path / "data", agent_model="a", reader_model="r")

    def fail(prompt, schema):
        raise SessionError("reader call failed: Overloaded")

    async def skill(ws, settings, on_event):
        write_results(ws)
        return SkillResult("Done.", 0.25, is_error=False)

    async def scenario():
        manager = RunManager(settings, RecordedReader(fail), StepFunctions(skill=skill))
        run_id = manager.start({"rules.pdf": b"%PDF-1.4"}).id
        await manager.wait()
        return manager.get(run_id)

    status = asyncio.run(scenario())

    assert status.state == "failed"
    assert status.error == "reader call failed: Overloaded"
