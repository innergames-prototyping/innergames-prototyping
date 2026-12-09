import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_commits.py"


def _clean_git_env() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def run_check(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=cwd,
        env=_clean_git_env(),
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(
    "message",
    [
        "feat: add check script",
        "fix(backend): resolve strict mypy errors",
        "docs(docs-site): update build instructions",
        "ci: run checks on pull requests",
        "chore(context): add spec for #112",
        "refactor(analysis-pipeline)!: change kit contract\n\nBREAKING CHANGE: contract v5.3",
        "feat!: drop v1\n\nBREAKING-CHANGE: dropped v1",
        "test: cover 100% of commit rules",
        "build: pin lockfile",
        "perf: cache mypy results",
        "style: format files",
        "feat: " + "a" * 65,
    ],
)
def test_accepts_valid_conventional_commits(message: str) -> None:
    result = run_check("--message", message)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("update stuff", "format"),
        ("wip: broken type", "format"),
        ("feat: Add uppercase description", "format"),
        ("feat: ends with a period.", "trailing period"),
        ("feat: " + "a" * 66, "72"),
        ("  feat: " + "a" * 65, "format"),
        ("\nfeat: blank first line", "empty"),
        ("feat:\tadd tab", "format"),
        ("feat!: missing breaking change footer", "BREAKING CHANGE"),
        (
            "feat: add feature\n\nCo-Authored-By: Claude <noreply@anthropic.com>",
            "attribution",
        ),
        (
            "fix: repair bug\n\nClaude-Session: 1234",
            "attribution",
        ),
    ],
)
def test_rejects_invalid_commit_messages(message: str, expected: str) -> None:
    result = run_check("--message", message)
    assert result.returncode != 0
    assert expected.lower() in (result.stdout + result.stderr).lower()


def test_checks_git_range_and_skips_merge_commits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "nonexistent-parent-git-dir"))

    def git(*args: str) -> str:
        proc = subprocess.run(
            ["git", *args],
            cwd=tmp_path,
            env=_clean_git_env(),
            capture_output=True,
            text=True,
            check=True,
        )
        return proc.stdout.strip()

    git("init", "-b", "staging")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.com")

    (tmp_path / "a.txt").write_text("one\n")
    git("add", "a.txt")
    git("commit", "-m", "chore: initial commit")
    base = git("rev-parse", "HEAD")

    (tmp_path / "b.txt").write_text("two\n")
    git("add", "b.txt")
    git("commit", "-m", "feat: valid feature commit")

    git("checkout", "-b", "side", base)
    (tmp_path / "side.txt").write_text("side\n")
    git("add", "side.txt")
    git("commit", "-m", "chore: side branch commit")

    git("checkout", "staging")
    git("merge", "--no-ff", "side", "-m", "Merge branch 'side' into staging")
    good_head = git("rev-parse", "HEAD")

    ok = run_check(base, good_head, cwd=tmp_path)
    assert ok.returncode == 0, ok.stderr

    (tmp_path / "c.txt").write_text("three\n")
    git("add", "c.txt")
    git("commit", "-m", "Bad commit message.")
    bad_head = git("rev-parse", "HEAD")

    bad = run_check(base, bad_head, cwd=tmp_path)
    assert bad.returncode != 0
    assert "Bad commit message." in (bad.stdout + bad.stderr)
