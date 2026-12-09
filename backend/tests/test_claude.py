import asyncio
import os

from claude_agent_sdk._internal.transport import subprocess_cli
from claude_agent_sdk._internal.transport.subprocess_cli import SubprocessCLITransport

from app.analysis.session import system_prompt as analysis_system_prompt
from app.claude import analysis_options, extraction_options, isolated_options
from app.extraction.skill import system_prompt as skill_system_prompt


def test_sessions_use_the_claude_on_the_path(tmp_path, monkeypatch):
    claude = tmp_path / "claude"
    claude.write_text("#!/bin/sh\n")
    claude.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")

    options = isolated_options(system_prompt="", model="haiku", cwd=tmp_path)

    assert str(options.cli_path) == str(claude)


BUILTIN_AGENTS = "CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS"


def test_every_session_keeps_the_builtin_agents(tmp_path):
    reader = isolated_options(system_prompt="", model="haiku", cwd=tmp_path)
    skill = extraction_options(skill_system_prompt(tmp_path), tmp_path, "opus")
    analysis = analysis_options(analysis_system_prompt(), tmp_path, "opus")

    assert reader.env[BUILTIN_AGENTS] == "0"
    assert skill.env[BUILTIN_AGENTS] == "0"
    assert analysis.env[BUILTIN_AGENTS] == "0"


def test_the_skill_session_still_disables_background_tasks(tmp_path):
    options = extraction_options(skill_system_prompt(tmp_path), tmp_path, "opus")

    assert options.env["CLAUDE_CODE_DISABLE_BACKGROUND_TASKS"] == "1"


class FakeProcess:
    stdout = None
    stderr = None
    stdin = None


def test_an_inherited_disable_flag_does_not_reach_the_started_session(tmp_path, monkeypatch):
    monkeypatch.setenv(BUILTIN_AGENTS, "1")
    monkeypatch.setenv("CLAUDE_AGENT_SDK_SKIP_VERSION_CHECK", "1")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "inherited-key")
    started = {}

    async def fake_open_process(cmd, **kwargs):
        started.update(kwargs["env"])
        return FakeProcess()

    monkeypatch.setattr(subprocess_cli.anyio, "open_process", fake_open_process)
    options = isolated_options(system_prompt="", model="haiku", cwd=tmp_path)
    transport = SubprocessCLITransport(prompt="", options=options)

    asyncio.run(transport.connect())

    assert started[BUILTIN_AGENTS] == "0"
    assert started["ANTHROPIC_API_KEY"] == "inherited-key"
