import asyncio
import json
import os
import signal
import sys
import time
from pathlib import Path

import pytest
from fake_results import COMPONENTS, PROPOSAL

from app.extraction import skill
from app.extraction.reader import RecordedReader
from app.extraction.runs import RunManager
from app.settings import Settings

FAKE_CLAUDE = f"""#!{sys.executable}
import json, os, pathlib, subprocess, sys, time

def say(event):
    print(json.dumps(event), flush=True)

pathlib.Path("call.json").write_text(json.dumps({{"argv": sys.argv[1:], "cwd": os.getcwd()}}))
mode = os.environ["FAKE_CLAUDE"]
bash = {{"name": "Bash", "input": {{"command": "extract.py render", "description": "Render"}}}}
say({{"type": "assistant", "message": {{"content": [
    {{"type": "tool_use", **bash}}, {{"type": "text", "text": "Rendered."}}]}}}})
if mode == "hang":
    child = subprocess.Popen(["sleep", "60"])
    pathlib.Path("child.pid").write_text(str(child.pid))
    time.sleep(60)
if mode in ("ok", "patch"):
    pathlib.Path("results").mkdir()
    pathlib.Path("results/rules.txt").write_text("On your turn, play one card.\\n")
    pathlib.Path("results/components.json").write_text({json.dumps(json.dumps(COMPONENTS))})
    pathlib.Path("work/reads/d001").mkdir(parents=True)
    pathlib.Path("work/reads/d001/00.json").write_text('{{"cost_usd": 0.25}}')
if mode == "patch":
    script = pathlib.Path(".claude/skills/extract-game-components/extract.py")
    script.chmod(0o644)
    script.write_text("patched")
say({{"type": "result", "result": "Done.", "total_cost_usd": 0.5}})
sys.exit(3 if mode == "fail" else 0)
"""


@pytest.fixture
def fake_claude(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "claude").write_text(FAKE_CLAUDE)
    (bin_dir / "claude").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")

    def use(mode: str) -> None:
        monkeypatch.setenv("FAKE_CLAUDE", mode)

    return use


@pytest.fixture(autouse=True)
def writable_skill_copies(tmp_path):
    """The run makes its skill copy read-only, so pytest couldn't remove it."""
    yield
    for path in tmp_path.rglob("*"):
        if not path.is_symlink():
            path.chmod(path.stat().st_mode | 0o200)


@pytest.fixture
def manager(tmp_path):
    settings = Settings(tmp_path / "data", "a", "r", 2)
    return RunManager(settings, RecordedReader(lambda *_: PROPOSAL))


def run(manager: RunManager, files: dict[str, bytes]) -> str:
    async def scenario():
        run_id = manager.start(files).id
        await manager.wait()
        return run_id

    return asyncio.run(scenario())


def test_session_is_started_as_run_sh_starts_it():
    workdir = Path("/runs/x/work/skill")
    body = (skill.SKILL / "SKILL.md").read_text().split("---\n", 2)[2].rstrip("\n")
    prompt = (
        "You extract a tabletop game's rules and components from the PDF files in the working "
        f"directory ({workdir}), following the instructions below. Run the script as "
        ".claude/skills/extract-game-components/extract.py <command> from the working directory; "
        "components.schema.json is in .claude/skills/extract-game-components. The machine is "
        'NixOS: run other tools through nix-shell -p <package> --run "<command>". Don\'t delete '
        "files. Don't change the files in .claude/skills/extract-game-components: if the script "
        "fails, say where in your final reply instead of patching it. The instructions below are "
        "all of SKILL.md, so don't read that file.\n\n" + body
    )

    assert skill.command(workdir) == [
        "claude",
        "-p",
        "Extract the PDFs in this folder.",
        "--safe-mode",
        "--setting-sources",
        "project,local",
        "--strict-mcp-config",
        "--no-chrome",
        "--model",
        "haiku",
        "--tools",
        "Bash,Read,Write,Edit",
        "--permission-mode",
        "acceptEdits",
        "--allowedTools",
        "Bash(.claude/skills/extract-game-components/extract.py *)",
        "Bash(nix-shell -p *)",
        "--disallowedTools",
        "Edit(.claude/**)",
        "--system-prompt",
        prompt,
        "--output-format",
        "stream-json",
        "--verbose",
    ]


def test_run_delivers_the_skill_results_unchanged(fake_claude, manager):
    fake_claude("ok")

    run_id = run(manager, {"rules.pdf": b"%PDF-1.4 rules", "cards.pdf": b"%PDF-1.4 cards"})

    status = manager.get(run_id)
    ws = manager.workspace(run_id)
    workdir = ws.work / "skill"
    call = json.loads((workdir / "call.json").read_text())
    assert status.state == "done", status.error
    assert call == {"argv": skill.command(workdir)[1:], "cwd": str(workdir)}
    assert (workdir / "rules.pdf").read_bytes() == b"%PDF-1.4 rules"
    assert (workdir / "cards.pdf").read_bytes() == b"%PDF-1.4 cards"
    assert skill.skill_changes(workdir) == []
    assert not os.access(workdir / skill.SKILL_LINK / "extract.py", os.W_OK)
    for name in skill.RESULT_FILES:
        assert (ws.results / name).read_bytes() == (workdir / "results" / name).read_bytes()
    assert "results/game_model_v1.json" in status.results
    assert status.reply == "Done."
    assert status.agent_cost_usd == 0.5
    assert abs(status.reads_cost_usd - 0.251) < 1e-9
    events = [(e.kind, e.text) for e in manager.events(run_id)]
    assert events[:2] == [("tool", "Render"), ("text", "Rendered.")]
    assert (workdir / "claude.jsonl").read_text().count("\n") == 2


@pytest.mark.parametrize(
    ("mode", "error"), [("fail", "claude exited with code 3"), ("empty", "no rules.txt")]
)
def test_failed_session_delivers_nothing(fake_claude, manager, mode, error):
    fake_claude(mode)

    status = manager.get(run(manager, {"rules.pdf": b"%PDF-1.4"}))

    assert status.state == "failed"
    assert status.error.startswith(error)
    assert status.results == []


def test_patched_skill_copy_is_reported(fake_claude, manager):
    fake_claude("patch")

    run_id = run(manager, {"rules.pdf": b"%PDF-1.4"})

    warnings = [e.text for e in manager.events(run_id) if e.kind == "warning"]
    assert warnings == ["the extraction changed its copy of the skill: extract.py"]


def test_log_has_each_line_while_the_session_runs(fake_claude, manager):
    fake_claude("hang")

    async def scenario():
        run_id = manager.start({"rules.pdf": b"%PDF-1.4"}).id
        workdir = manager.workspace(run_id).work / "skill"
        while not (workdir / "child.pid").exists():
            await asyncio.sleep(0.05)
        lines = (workdir / "claude.jsonl").read_text().splitlines()
        manager.cancel(run_id)
        await manager.wait()
        return lines

    lines = asyncio.run(scenario())

    assert [json.loads(line)["type"] for line in lines] == ["assistant"]


def test_cancel_stops_the_session_and_what_it_started(fake_claude, manager):
    fake_claude("hang")

    async def scenario():
        run_id = manager.start({"rules.pdf": b"%PDF-1.4"}).id
        pid_file = manager.workspace(run_id).work / "skill" / "child.pid"
        while not pid_file.exists():
            await asyncio.sleep(0.05)
        manager.cancel(run_id)
        await manager.wait()
        return run_id, int(pid_file.read_text())

    run_id, child = asyncio.run(scenario())

    assert manager.get(run_id).state == "cancelled"
    for _ in range(50):
        try:
            os.kill(child, 0)
        except ProcessLookupError:
            break
        time.sleep(0.05)
    else:
        os.kill(child, signal.SIGKILL)
        raise AssertionError("the session's child process still runs")
