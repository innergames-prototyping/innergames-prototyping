import asyncio
import json
import os
import threading
from dataclasses import fields
from pathlib import Path

import pytest
from claude_agent_sdk import ResultMessage

from app.analysis import session
from app.analysis.kit import verify_kit
from app.analysis.session import AnalysisError, find_runlog, prepare, session_options
from app.claude import SessionExtras, isolated_options


@pytest.fixture
def extraction(tmp_path: Path) -> tuple[Path, Path]:
    rules, components = tmp_path / "rules.md", tmp_path / "components.json"
    rules.write_text("# Rules")
    components.write_text("{}")
    return rules, components


def test_prepare_copies_the_kit_and_renames_the_extraction_results(tmp_path, extraction):
    folder = tmp_path / "analysis"
    prepare(folder, *extraction, timings={"schema": "timings_v1"}, focus={"schema": "focus_v1"})
    names = {p.name for p in folder.iterdir()}
    assert {f.name for f in verify_kit()} <= names
    assert {"01_rules.txt", "01_components.json", "01_timings.json", "01_focus.json"} <= names
    assert (folder / "01_rules.txt").read_text() == "# Rules"
    assert json.loads((folder / "01_focus.json").read_text())["schema"] == "focus_v1"


def test_prepare_leaves_out_designer_numbers_that_were_not_given(tmp_path, extraction):
    folder = tmp_path / "analysis"
    prepare(folder, *extraction)
    assert not (folder / "01_timings.json").exists()
    assert not (folder / "01_focus.json").exists()


def test_prepare_refuses_the_wrong_schema(tmp_path, extraction):
    with pytest.raises(AnalysisError, match="timings_v1"):
        prepare(tmp_path / "analysis", *extraction, timings={"schema": "other"})
    assert not (tmp_path / "analysis").exists()


def test_session_loads_nothing_from_the_user_setup(tmp_path):
    options = session_options(tmp_path, "claude-opus-5-5")
    assert options.setting_sources == []
    assert options.strict_mcp_config is True
    assert options.tools == ["Bash", "Read", "Write", "Edit"]
    assert options.system_prompt["preset"] == "claude_code"


def test_the_session_starts_from_the_isolated_options(tmp_path, monkeypatch):
    claude = tmp_path / "claude"
    claude.write_text("#!/bin/sh\n")
    claude.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    options = session_options(tmp_path, "claude-opus-5-5")
    isolated = isolated_options(
        system_prompt=options.system_prompt,
        model="claude-opus-5-5",
        cwd=tmp_path,
        extras=SessionExtras(allowed_tools=options.allowed_tools),
    )

    differs = {
        f.name for f in fields(options) if getattr(options, f.name) != getattr(isolated, f.name)
    }

    assert differs == {"effort", "tools", "permission_mode", "hooks", "env", "extra_args"}
    assert options.env == {**isolated.env, "PYTHONDONTWRITEBYTECODE": "1"}


def test_the_session_runs_every_tool_call_past_the_guard(tmp_path):
    [matcher] = session_options(tmp_path, "claude-opus-5-5").hooks["PreToolUse"]
    assert matcher.matcher is None
    assert matcher.on_failure == "block"

    def decide(command):
        hook_input = {"tool_name": "Bash", "tool_input": {"command": command}}
        return asyncio.run(matcher.hooks[0](hook_input, "t1", {"signal": None}))

    assert decide("python3 -I -B out/D02_run.py --games 1000 > out/log.txt") == {}
    denied = decide("cp out/D02_engine_v1.py /home/someone/")["hookSpecificOutput"]
    assert denied["permissionDecision"] == "deny"
    assert denied["permissionDecisionReason"] == (
        "/home/someone/ is outside the working directory and /tmp"
    )


def test_find_runlog_takes_the_last_line():
    assert find_runlog("RUNLOG: old\ntext\nRUNLOG: phases=9") == "RUNLOG: phases=9"
    assert find_runlog("no log") is None


def test_validator_does_not_block_the_event_loop(tmp_path, monkeypatch):
    (tmp_path / "out").mkdir()
    finished = threading.Event()

    async def fake_query(prompt, options):
        yield ResultMessage(
            subtype="success",
            duration_ms=1,
            duration_api_ms=1,
            is_error=False,
            num_turns=1,
            session_id="sid",
            result="RUNLOG: phases=1",
        )

    async def slow_validate(folder, runlog):
        await asyncio.to_thread(finished.wait, 2)
        return 0

    monkeypatch.setattr(session, "query", fake_query)
    monkeypatch.setattr(session, "validate", slow_validate)

    async def scenario():
        task = asyncio.create_task(session.run_session(tmp_path, "m"))
        await asyncio.sleep(0.05)
        assert not task.done()
        finished.set()
        return await task

    assert asyncio.run(scenario()).validator_exit == 0


def test_cancelling_the_validator_stops_it_before_it_writes(tmp_path, monkeypatch):
    kit = tmp_path / "kit"
    (kit / "tools").mkdir(parents=True)
    (kit / "tools" / "check_outputs.py").write_text(
        "import sys, time\n"
        "time.sleep(1)\n"
        "open(sys.argv[sys.argv.index('--json') + 1], 'w').write('{}')\n"
    )
    folder = tmp_path / "analysis"
    (folder / "out").mkdir(parents=True)
    monkeypatch.setattr(session, "KIT", kit)

    async def scenario():
        task = asyncio.create_task(session.validate(folder, None))
        await asyncio.sleep(0.2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        await asyncio.sleep(1.5)

    asyncio.run(scenario())
    assert not (folder / "check.json").exists()
