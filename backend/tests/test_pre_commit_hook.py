import os
import shutil
import subprocess
from pathlib import Path

import pytest

HOOK = Path(__file__).parents[2] / ".githooks" / "pre-commit"


def run_hook(repo, name, path=None):
    """Stage the file `name` in a new repository at `repo` and run the hook there."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}

    def run(*command):
        return subprocess.run(command, cwd=repo, env=env, capture_output=True, text=True)

    (repo / name).parent.mkdir(exist_ok=True)
    (repo / name).write_text("x")
    run("git", "init", "-q").check_returncode()
    run("git", "add", "-f", name).check_returncode()
    if path:
        env["PATH"] = str(path)
    return run(shutil.which("sh"), str(HOOK))


@pytest.fixture
def without_uv(tmp_path_factory):
    """A `PATH` folder with the tools of the file guard, and no `uv`."""
    folder = tmp_path_factory.mktemp("bin")
    for tool in ("git", "grep", "sed"):
        (folder / tool).symlink_to(shutil.which(tool))
    return folder


@pytest.mark.parametrize("name", ["café.pdf", "café/.env"])
def test_the_hook_blocks_a_forbidden_file_with_a_non_ascii_path(tmp_path, name):
    result = run_hook(tmp_path, name)

    assert result.returncode == 1
    assert name in result.stderr


def test_the_hook_blocks_a_forbidden_file_without_uv(tmp_path, without_uv):
    result = run_hook(tmp_path, "rules.pdf", without_uv)

    assert result.returncode == 1
    assert "rules.pdf" in result.stderr


def test_the_hook_skips_the_checks_it_cannot_run(tmp_path, without_uv):
    result = run_hook(tmp_path, "backend/notes.md", without_uv)

    assert result.returncode == 0
    assert "skipped" in result.stderr


def test_the_hook_skips_the_checks_when_ruff_cannot_start(tmp_path, without_uv):
    """On NixOS `uv` starts, but the Ruff binary it downloads does not."""
    (without_uv / "uv").write_text("#!/bin/sh\nexit 1\n")
    (without_uv / "uv").chmod(0o755)

    result = run_hook(tmp_path, "backend/notes.md", without_uv)

    assert result.returncode == 0
    assert "skipped" in result.stderr


def test_the_hook_blocks_when_the_checks_run_and_fail(tmp_path, without_uv):
    """When `uv` and Ruff can start, a failing check script stops the commit."""
    (without_uv / "uv").write_text("#!/bin/sh\nexit 0\n")
    (without_uv / "uv").chmod(0o755)
    check_script = tmp_path / "scripts" / "check.sh"
    check_script.parent.mkdir()
    check_script.write_text("#!/bin/sh\necho 'check failed' >&2\nexit 3\n")
    check_script.chmod(0o755)

    result = run_hook(tmp_path, "backend/notes.md", without_uv)

    assert result.returncode == 3
    assert "check failed" in result.stderr
    assert "skipped" not in result.stderr


def fake_check_script(repo, without_uv):
    """`uv` that starts, and a check script that prints its arguments."""
    (without_uv / "uv").write_text("#!/bin/sh\nexit 0\n")
    (without_uv / "uv").chmod(0o755)
    check_script = repo / "scripts" / "check.sh"
    check_script.parent.mkdir()
    check_script.write_text('#!/bin/sh\necho "checks: $*" >&2\n')
    check_script.chmod(0o755)


def test_the_hook_runs_the_backend_checks_without_the_frontend_tools(tmp_path, without_uv):
    fake_check_script(tmp_path, without_uv)

    result = run_hook(tmp_path, "backend/notes.md", without_uv)

    assert result.returncode == 0
    assert "checks: backend" in result.stderr
    assert "npm ci" in result.stderr


def test_the_hook_runs_every_check_with_the_frontend_tools(tmp_path, without_uv):
    fake_check_script(tmp_path, without_uv)
    (without_uv / "npm").write_text("#!/bin/sh\nexit 0\n")
    (without_uv / "npm").chmod(0o755)
    (tmp_path / "frontend" / "node_modules").mkdir(parents=True)

    result = run_hook(tmp_path, "backend/notes.md", without_uv)

    assert result.returncode == 0
    assert "checks: \n" in result.stderr
