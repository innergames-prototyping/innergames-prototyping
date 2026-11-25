import os

from app.claude import isolated_options


def test_sessions_use_the_claude_on_the_path(tmp_path, monkeypatch):
    claude = tmp_path / "claude"
    claude.write_text("#!/bin/sh\n")
    claude.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")

    options = isolated_options(system_prompt="", model="haiku", cwd=tmp_path)

    assert str(options.cli_path) == str(claude)
