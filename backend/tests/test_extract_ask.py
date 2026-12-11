"""`ask` in extract.py, against a fake `claude` that plays out a planned sequence of calls."""

import importlib.util
import json
import os
import sys
import time
from dataclasses import fields
from pathlib import Path

import pytest

from app.claude import SessionExtras, isolated_options
from app.extraction.skill import SKILL

spec = importlib.util.spec_from_file_location("extract", SKILL / "extract.py")
extract = importlib.util.module_from_spec(spec)
# Keeps __pycache__ out of the skill folder.
sys.dont_write_bytecode, write_bytecode = True, sys.dont_write_bytecode
spec.loader.exec_module(extract)
sys.dont_write_bytecode = write_bytecode

FAKE_CLAUDE = """\
import json, os, sys, time
if sys.argv[1:] == ["-v"]:
    print("2.1.332 (Claude Code)")
    sys.exit(0)
calls = os.environ["FAKE_CALLS"]
n = len(os.listdir(calls))
plan = json.load(open(os.environ["FAKE_PLAN"]))
step = plan[min(n, len(plan) - 1)]
for line in sys.stdin:
    message = json.loads(line)
    if message["type"] == "control_request":
        response = {"subtype": "success", "request_id": message["request_id"], "response": {}}
        print(json.dumps({"type": "control_response", "response": response}), flush=True)
        continue
    record = {"argv": sys.argv[1:], "env": dict(os.environ), "message": message, "pid": os.getpid()}
    json.dump(record, open(os.path.join(calls, f"{n:03d}.json"), "w"))
    if "stderr" in step:
        print(step["stderr"], file=sys.stderr, flush=True)
    if step.get("hang"):
        time.sleep(600)
    if "result" in step:
        result = {"type": "result", "subtype": "success", "is_error": False, "duration_ms": 1,
                  "duration_api_ms": 1, "num_turns": 1, "session_id": "s",
                  "usage": {"input_tokens": 7}}
        print(json.dumps(result | step["result"]), flush=True)
    sys.exit(step.get("exit", 0))
"""


def answer(cost, **result):
    return {
        "result": {"total_cost_usd": cost, "result": "text", "structured_output": {"x": 1}} | result
    }


def failure(cost, text="Overloaded", **result):
    return {
        "result": {"total_cost_usd": cost, "is_error": True, "result": text} | result,
        "exit": 1,
    }


class FakeClaude:
    def __init__(self, folder: Path):
        self.folder = folder
        self.calls_dir = folder / "calls"
        self.calls_dir.mkdir()

    def plan(self, *steps):
        (self.folder / "plan.json").write_text(json.dumps(steps))

    @property
    def calls(self):
        return [json.loads(p.read_text()) for p in sorted(self.calls_dir.iterdir())]


@pytest.fixture
def claude(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    script = bin_dir / "claude"
    script.write_text(f"#!{sys.executable}\n{FAKE_CLAUDE}")
    script.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("FAKE_CALLS", str(tmp_path / "calls"))
    monkeypatch.setenv("FAKE_PLAN", str(tmp_path / "plan.json"))
    return FakeClaude(tmp_path)


@pytest.fixture
def sleeps(monkeypatch):
    waited = []
    monkeypatch.setattr(extract.time, "sleep", waited.append)
    return waited


def test_a_call_starts_claude_as_claude_p_did(claude):
    claude.plan(answer(0.01))
    assert extract.ask([], "read it", {"type": "object"}) == ({"x": 1}, 0.01, {"input_tokens": 7})
    (call,) = claude.calls
    argv = call["argv"]
    for flag in ("--safe-mode", "--strict-mcp-config", "--no-session-persistence", "--verbose"):
        assert flag in argv
    for flag, value in (
        ("--model", "haiku"),
        ("--tools", ""),
        ("--system-prompt", extract.SYSTEM),
        ("--json-schema", '{"type": "object"}'),
        ("--input-format", "stream-json"),
        ("--output-format", "stream-json"),
    ):
        assert argv[argv.index(flag) + 1] == value
    assert "--setting-sources=" in argv
    assert call["message"] == {
        "type": "user",
        "message": {"role": "user", "content": [{"type": "text", "text": "read it"}]},
    }
    assert "DISABLE_PROMPT_CACHING" not in call["env"]


def test_reader_calls_have_the_options_of_isolated_sessions():
    schema = {"type": "object"}
    reader = extract.reader_options(schema, "haiku", cache=True)
    isolated = isolated_options(
        system_prompt=extract.SYSTEM,
        model="haiku",
        cwd=Path.cwd(),
        extras=SessionExtras(output_schema=schema),
    )

    differs = {
        f.name for f in fields(reader) if getattr(reader, f.name) != getattr(isolated, f.name)
    }

    # A reader call runs in the folder extract.py runs in, with claude -p's isolation flags and the
    # effort of the tested calls on top.
    assert differs == {"cwd", "extra_args", "effort"}


def test_a_call_runs_at_the_effort_it_asks_for(claude):
    claude.plan(answer(0.01), answer(0.01))
    extract.ask([], "read it")
    extract.ask([], "read it", model="opus", effort="max")
    efforts = [call["argv"][call["argv"].index("--effort") + 1] for call in claude.calls]
    # High unless asked otherwise, as the tested claude -p calls got it from the user settings.
    assert efforts == ["high", "max"]


def test_a_call_without_a_schema_returns_text(claude):
    claude.plan(answer(0.01))
    assert extract.ask([], "read it", model="sonnet")[0] == "text"
    argv = claude.calls[0]["argv"]
    assert "--json-schema" not in argv
    assert argv[argv.index("--model") + 1] == "sonnet"


def test_a_call_without_cache_turns_prompt_caching_off(claude):
    claude.plan(answer(0.01))
    extract.ask([], "read it", cache=False)
    assert claude.calls[0]["env"]["DISABLE_PROMPT_CACHING"] == "1"


def test_a_failed_try_counts_its_cost(claude, sleeps):
    claude.plan(failure(0.02), answer(0.01))
    out, cost, _ = extract.ask([], "read it", {"type": "object"})
    assert out == {"x": 1}
    assert cost == pytest.approx(0.03)
    assert len(claude.calls) == 2
    assert sleeps == []


def test_an_answer_that_misses_the_schema_is_tried_again(claude):
    claude.plan(answer(0.02, structured_output=None), answer(0.01))
    assert extract.ask([], "read it", {"type": "object"})[1] == pytest.approx(0.03)


def test_three_failed_tries_give_up_with_the_last_reason(claude, sleeps):
    claude.plan(
        failure(0.01, "first"), failure(0.01, "second"), failure(0.01, "third"), answer(0.01)
    )
    with pytest.raises(RuntimeError, match="third"):
        extract.ask([], "read it")
    assert len(claude.calls) == 3


def test_a_rate_limit_waits_without_using_a_try(claude, sleeps):
    limited = failure(0.0, "Rate limited", api_error_status=429)
    claude.plan(limited, limited, limited, failure(0.01), answer(0.01))
    assert extract.ask([], "read it")[1] == pytest.approx(0.02)
    assert sleeps == [30, 60, 120]
    assert len(claude.calls) == 5


def test_a_rate_limit_that_lasts_uses_up_the_tries(claude, sleeps):
    claude.plan(failure(0.0, "Rate limited", api_error_status=429))
    with pytest.raises(RuntimeError, match="Rate limited"):
        extract.ask([], "read it")
    assert sleeps == [30, 60, 120, 240, 480]
    assert len(claude.calls) == 5 + 3


def test_a_crash_without_a_result_reports_its_stderr(claude):
    claude.plan({"stderr": "the CLI broke", "exit": 2})
    with pytest.raises(RuntimeError, match="the CLI broke"):
        extract.ask([], "read it")
    assert len(claude.calls) == 3


def test_a_call_that_hangs_is_stopped_and_tried_again(claude, monkeypatch):
    monkeypatch.setattr(extract, "CALL_TIMEOUT", 2)
    claude.plan({"hang": True}, answer(0.01))
    assert extract.ask([], "read it")[1] == 0.01
    hung = claude.calls[0]["pid"]
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        try:
            os.kill(hung, 0)
        except ProcessLookupError:
            break
        time.sleep(0.1)
    else:
        pytest.fail("the hung claude is still running")
