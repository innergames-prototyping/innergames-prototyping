import os
import subprocess
from pathlib import Path

import pytest

HOOK = Path(__file__).parents[2] / ".githooks" / "pre-commit"


@pytest.mark.parametrize("name", ["café.pdf", "café/.env"])
def test_the_hook_blocks_a_forbidden_file_with_a_non_ascii_path(tmp_path, name):
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}

    def run(*command):
        return subprocess.run(command, cwd=tmp_path, env=env, capture_output=True, text=True)

    (tmp_path / name).parent.mkdir(exist_ok=True)
    (tmp_path / name).write_text("x")
    run("git", "init", "-q").check_returncode()
    run("git", "add", "-f", name).check_returncode()

    result = run("sh", str(HOOK))

    assert result.returncode == 1
    assert name in result.stderr
