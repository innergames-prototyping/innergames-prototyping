import json
import stat
import subprocess
from dataclasses import fields
from pathlib import Path

import pytest
from claude_agent_sdk import AssistantMessage, ResultError, ResultMessage, TextBlock, ToolUseBlock

from app.claude import SessionExtras, isolated_options
from app.extraction import skill
from app.extraction.skill import (
    SKILL,
    SKILL_LINK,
    describe,
    prepare,
    reaches_outside,
    run_skill,
    session_options,
)
from app.extraction.workspace import ExtractionError, Workspace
from app.settings import Settings

SETTINGS = Settings(data_dir=Path("/unused"), agent_model="opus", reader_model="r")


@pytest.fixture
def uploaded(ws: Workspace) -> Workspace:
    (ws.input / "rules.pdf").write_bytes(b"%PDF-rules")
    (ws.input / "cards.pdf").write_bytes(b"%PDF-cards")
    return ws


def run_sh_prompt(workdir: Path) -> str:
    """The system prompt as the skill's run.sh builds it."""
    script = (
        'skill=.claude/skills/extract-game-components; cd "$1"; '
        "printf %s \"You extract a tabletop game's rules and components from the PDF files in the "
        "working directory ($PWD), following the instructions below. Run the script as "
        "$skill/extract.py <command> from the working directory; components.schema.json is in "
        "$skill. The machine is NixOS: run other tools through nix-shell -p <package> --run "
        "\\\"<command>\\\". Don't delete files. Don't change the files in $skill: if the script "
        "fails, say where in your final reply instead of patching it. The instructions below are "
        "all of SKILL.md, so don't read that file yourself (the subagent of the handover does).\n\n"
        '$(awk \'f >= 2 {print} /^---$/ {f++}\' "$skill/SKILL.md")"'
    )
    return subprocess.run(
        ["bash", "-c", script, "bash", str(workdir)], capture_output=True, text=True, check=True
    ).stdout


def result_message(is_error: bool = False, result: str = "Done.") -> ResultMessage:
    return ResultMessage(
        subtype="success",
        duration_ms=1,
        duration_api_ms=1,
        is_error=is_error,
        num_turns=1,
        session_id="sid",
        total_cost_usd=2.5,
        result=result,
    )


def fake_session(monkeypatch, write_results: bool = True, is_error: bool = False):
    """Replaces the SDK session with one that does what a finished skill run leaves behind."""
    seen = {}

    async def fake_query(prompt, options):
        seen["prompt"], seen["options"] = prompt, options
        yield AssistantMessage(
            content=[
                ToolUseBlock(
                    id="t1",
                    name="Bash",
                    input={"command": f"{SKILL_LINK}/extract.py render *.pdf", "description": "x"},
                ),
                TextBlock(text="Round 1 done."),
            ],
            model="opus",
        )
        if write_results:
            results = Path(options.cwd) / "results"
            results.mkdir()
            (results / "rules.txt").write_text("On your turn, play one card.\n")
            (results / "components.json").write_text(json.dumps({"components": []}))
        yield result_message(is_error=is_error)

    monkeypatch.setattr(skill, "query", fake_query)
    return seen


def run(ws: Workspace, events: list | None = None):
    import asyncio

    def on_event(kind, text):
        if events is not None:
            events.append((kind, text))

    return asyncio.run(run_skill(ws, SETTINGS, on_event))


def test_the_system_prompt_is_the_one_run_sh_gives(tmp_path):
    workdir = tmp_path / "skill"
    (workdir / ".claude" / "skills").mkdir(parents=True)
    (workdir / SKILL_LINK).symlink_to(SKILL)
    assert session_options(workdir, "opus").system_prompt == run_sh_prompt(workdir)


def test_the_session_has_the_options_of_run_sh(tmp_path):
    options = session_options(tmp_path, "opus")
    assert options.model == "opus"
    assert options.effort == "medium"
    assert options.tools == ["Bash", "Read", "Write", "Edit", "Agent"]
    assert options.allowed_tools == [f"Bash({SKILL_LINK}/extract.py *)"]
    assert options.disallowed_tools == ["Edit(.claude/**)"]
    assert options.permission_mode == "acceptEdits"
    assert options.max_budget_usd == 12
    assert options.env["CLAUDE_CODE_DISABLE_BACKGROUND_TASKS"] == "1"
    assert options.setting_sources == []
    assert options.strict_mcp_config is True


def test_the_session_starts_from_the_isolated_options(tmp_path):
    options = session_options(tmp_path, "opus")
    isolated = isolated_options(
        system_prompt=options.system_prompt,
        model="opus",
        cwd=tmp_path,
        extras=SessionExtras(allowed_tools=options.allowed_tools),
    )

    differs = {
        f.name for f in fields(options) if getattr(options, f.name) != getattr(isolated, f.name)
    }

    assert differs == {
        "effort",
        "tools",
        "disallowed_tools",
        "permission_mode",
        "hooks",
        "max_budget_usd",
        "env",
        "extra_args",
    }
    assert options.env == {**isolated.env, "CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1"}


@pytest.mark.parametrize(
    "name, args, text",
    [
        ("Bash", {"command": "x", "description": "Render PDFs"}, "Bash Render PDFs"),
        ("Bash", {"command": "extract.py check"}, "Bash extract.py check"),
        ("Read", {"file_path": "/runs/r1/work/skill/work/crops/d001/front.png"}, "Read front.png"),
        ("Agent", {"description": "Finish Rounds 4-5", "prompt": "..."}, "Agent Finish Rounds 4-5"),
        ("TodoWrite", {"todos": []}, "TodoWrite"),
    ],
)
def test_a_tool_call_is_described_in_a_few_words(name, args, text):
    assert describe(ToolUseBlock(id="t1", name=name, input=args)) == text


EXTRACT = f"{SKILL_LINK}/extract.py"


@pytest.mark.parametrize(
    "tool, args",
    [
        ("Bash", {"command": f"{EXTRACT} check 2>&1 | tail -5 && {EXTRACT} assemble"}),
        ("Bash", {"command": f"{EXTRACT} read --designs d001 > /dev/null"}),
        ("Bash", {"command": "grep -n '^work/preview' work/config.json"}),
        ("Bash", {"command": f"{EXTRACT} stitch board 'Spelbord.pdf' '1 2 / 3 4'"}),
        ("Bash", {"command": 'grep -E "^ *Kanskaart *$|Interventiekaart" work/text/cards.txt'}),
        ("Read", {"file_path": "WORKDIR/work/crops/d001/front.png"}),
        ("Write", {"file_path": "WORKDIR/work/notes.md"}),
        ("Read", {"file_path": "PROJECTS/0f1e/tool-results/b5p7g3tun.txt"}),
        ("Agent", {"description": "Finish extraction Rounds 4-5", "prompt": "..."}),
    ],
)
def test_the_guard_lets_calls_inside_the_working_directory_through(tmp_path, tool, args):
    workdir = (tmp_path / "skill").resolve()
    projects = skill._claude_projects(workdir)
    args = {
        key: value.replace("WORKDIR", str(workdir)).replace("PROJECTS", str(projects))
        for key, value in args.items()
    }
    assert reaches_outside(workdir, tool, args) is None


@pytest.mark.parametrize(
    "tool, args",
    [
        ("Bash", {"command": f"{EXTRACT} --work /home/someone/work read"}),
        ("Bash", {"command": f"{EXTRACT} --work=../../other read"}),
        ("Bash", {"command": f"{EXTRACT} export results/components.json ~/.bashrc"}),
        ("Bash", {"command": f"{EXTRACT} check > /etc/motd"}),
        ("Bash", {"command": f"cd .. && {EXTRACT} check"}),
        ("Bash", {"command": f"{EXTRACT} export x $HOME/out.json"}),
        ("Bash", {"command": f"{EXTRACT} export x ${{HOME}}/out.json"}),
        ("Bash", {"command": f"{EXTRACT} export x $(echo ~)/out.json"}),
        ("Bash", {"command": f"cd / && {EXTRACT} --work home/someone read"}),
        ("Bash", {"command": f"{EXTRACT} --run 'cat /home/someone/.ssh/id_ed25519'"}),
        ("Bash", {"command": f"{EXTRACT} check 'unclosed"}),
        ("Read", {"file_path": "/home/someone/.ssh/id_ed25519"}),
        ("Read", {"file_path": "WORKDIR/../secret.txt"}),
        ("Write", {"file_path": "PROJECTS/0f1e/tool-results/b5p7g3tun.txt"}),
        ("Edit", {"file_path": "/etc/hosts"}),
    ],
)
def test_the_guard_denies_calls_outside_the_working_directory(tmp_path, tool, args):
    workdir = (tmp_path / "skill").resolve()
    projects = skill._claude_projects(workdir)
    args = {
        key: value.replace("WORKDIR", str(workdir)).replace("PROJECTS", str(projects))
        for key, value in args.items()
    }
    assert reaches_outside(workdir, tool, args)


def test_the_guard_finds_the_session_files_where_claude_code_keeps_them(monkeypatch):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", "/srv/claude")
    assert skill._claude_projects(Path("/srv/runs/20261201-083000_a.b/work/skill")) == Path(
        "/srv/claude/projects/-srv-runs-20261201-083000-a-b-work-skill"
    )


def test_the_session_runs_every_tool_call_past_the_guard(tmp_path):
    import asyncio

    [matcher] = session_options(tmp_path, "opus").hooks["PreToolUse"]
    assert matcher.matcher is None

    def decide(path):
        hook_input = {"tool_name": "Read", "tool_input": {"file_path": path}}
        return asyncio.run(matcher.hooks[0](hook_input, "t1", {"signal": None}))

    assert decide(str(tmp_path / "work" / "config.json")) == {}
    denied = decide("/home/someone/.ssh/id_ed25519")["hookSpecificOutput"]
    assert denied["permissionDecision"] == "deny"
    assert denied["permissionDecisionReason"] == (
        "/home/someone/.ssh/id_ed25519 is outside the working directory"
    )


def test_prepare_copies_the_pdfs_and_a_read_only_skill(uploaded: Workspace):
    workdir = prepare(uploaded)
    assert workdir == uploaded.work / "skill"
    assert sorted(p.name for p in workdir.glob("*.pdf")) == ["cards.pdf", "rules.pdf"]
    copy = workdir / SKILL_LINK
    assert (copy / "extract.py").read_bytes() == (SKILL / "extract.py").read_bytes()
    assert not list(copy.rglob("__pycache__"))
    files = [p for p in copy.rglob("*") if p.is_file()]
    assert files and all(not p.stat().st_mode & stat.S_IWUSR for p in files)


def test_prepare_refuses_a_run_folder_that_already_has_a_session(uploaded: Workspace):
    prepare(uploaded)
    with pytest.raises(ExtractionError, match="work/skill already exists"):
        prepare(uploaded)


def test_a_finished_session_puts_its_results_in_the_run(uploaded: Workspace, monkeypatch):
    seen = fake_session(monkeypatch)
    events = []
    result = run(uploaded, events)
    assert not result.is_error
    assert result.reply == "Done."
    assert result.cost_usd == 2.5
    assert seen["prompt"] == "Extract the PDFs in this folder."
    assert Path(seen["options"].cwd) == uploaded.skill
    assert (uploaded.results / "rules.md").read_text() == "On your turn, play one card.\n"
    assert json.loads((uploaded.results / "components.json").read_text()) == {"components": []}
    assert events == [("tool", "Bash x"), ("text", "Round 1 done.")]


def test_a_session_without_results_fails(uploaded: Workspace, monkeypatch):
    fake_session(monkeypatch, write_results=False)
    result = run(uploaded)
    assert result.is_error
    assert result.reply.startswith("no results/rules.txt, results/components.json")
    assert not (uploaded.results / "rules.md").exists()


def test_a_failed_session_fails_even_with_results(uploaded: Workspace, monkeypatch):
    fake_session(monkeypatch, is_error=True)
    result = run(uploaded)
    assert result.is_error
    assert not (uploaded.results / "components.json").exists()


def test_a_session_stopped_by_the_usage_limit_keeps_its_cost(uploaded: Workspace, monkeypatch):
    limit = "You've hit your monthly spend limit"

    async def stopped_query(prompt, options):
        yield result_message(is_error=True, result=limit)
        raise ResultError(f"Claude Code returned an error result: {limit}", exit_code=1)

    monkeypatch.setattr(skill, "query", stopped_query)
    result = run(uploaded)
    assert result.is_error
    assert result.cost_usd == 2.5
    assert result.reply == f"the session failed\n\n{limit}"


def test_a_session_that_ends_without_a_result_fails(uploaded: Workspace, monkeypatch):
    async def cut_off_query(prompt, options):
        yield AssistantMessage(content=[TextBlock(text="Round 1 done.")], model="opus")

    monkeypatch.setattr(skill, "query", cut_off_query)
    result = run(uploaded)
    assert result.is_error
    assert result.cost_usd == 0
    assert result.reply == "Round 1 done."


def test_a_session_that_patched_its_copy_of_the_skill_fails(uploaded: Workspace, monkeypatch):
    fake_session(monkeypatch)
    original = skill.query

    async def patching_query(prompt, options):
        script = Path(options.cwd) / SKILL_LINK / "extract.py"
        script.chmod(0o644)
        script.write_text("patched")
        async for message in original(prompt, options):
            yield message

    monkeypatch.setattr(skill, "query", patching_query)
    result = run(uploaded)
    assert result.is_error
    assert result.reply.startswith("the session changed its copy of the skill: extract.py")
    assert not (uploaded.results / "components.json").exists()
