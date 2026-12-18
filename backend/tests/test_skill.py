import json
import os
import re
import shutil
import stat
import subprocess
from dataclasses import fields, replace
from functools import partial
from pathlib import Path

import pytest
from claude_agent_sdk import AssistantMessage, ResultError, ResultMessage, TextBlock, ToolUseBlock
from claude_agent_sdk._internal.transport.subprocess_cli import SubprocessCLITransport
from pdfs import pdf_bytes

from app.claude import (
    SessionError,
    SessionExtras,
    describe_tool_call,
    extraction_options,
    isolated_options,
)
from app.extraction.skill import (
    PROMPT,
    SKILL,
    SKILL_LINK,
    prepare,
    run_skill,
    skill_version,
    system_prompt,
)
from app.guard import claude_projects, reaches_outside
from app.reader import RecordedReader
from app.run.runs import RunManager
from app.run.step_functions import StepFunctions
from app.settings import Settings
from app.workspace import ExtractionError, Workspace

SETTINGS = Settings(data_dir=Path("/unused"), agent_model="opus", reader_model="r")


@pytest.fixture
def uploaded(ws: Workspace) -> Workspace:
    (ws.input / "rules.pdf").write_bytes(pdf_bytes(1))
    (ws.input / "cards.pdf").write_bytes(pdf_bytes(2))
    return ws


RUN_SH = Path(__file__).parent / "skill_run.sh"
"""The skill's own `run.sh`, which starts its test runs with the claude CLI: a copy of
`scripts/run.sh` in the skill's repo (commit 3a3b3dc)."""


def run_sh_argv(tmp_path: Path) -> tuple[Path, list[str]]:
    """Runs `run.sh` in a run folder of the skill's test runs, with a fake claude that records
    its arguments. Returns the folder and the arguments."""
    folder = tmp_path / "run"
    shutil.copytree(SKILL, folder / SKILL_LINK)
    shutil.copy(RUN_SH, folder / "run.sh")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "claude"
    fake.write_text(f'#!/bin/sh\nprintf "%s\\0" "$@" > {tmp_path / "argv"}\n')
    fake.chmod(0o755)
    try:
        # As batch.sh starts it.
        subprocess.run(
            ["bash", str(folder / "run.sh"), "-p", PROMPT, "--permission-mode", "auto"]
            + ["--output-format", "json"],
            env={**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"},
            check=True,
        )
    finally:
        # run.sh makes the skill read-only, which would keep pytest from removing tmp_path.
        for path in [folder / SKILL_LINK, *(folder / SKILL_LINK).rglob("*")]:
            path.chmod(path.stat().st_mode | stat.S_IWUSR)
    return folder, (tmp_path / "argv").read_text().split("\0")[:-1]


def cli_flags(argv: list[str]) -> dict[str, str | None]:
    flags: dict[str, str | None] = {}
    for i, word in enumerate(argv):
        if not word.startswith("--"):
            continue
        name, _, value = word.partition("=")
        if value or "=" in word:
            flags[name] = value
        elif i + 1 < len(argv) and not argv[i + 1].startswith("--"):
            flags[name] = argv[i + 1]
        else:
            flags[name] = None
    return flags


def result_message(
    is_error: bool = False, result: str = "Done.", subtype: str = "success", **more: object
) -> ResultMessage:
    return ResultMessage(
        subtype=subtype,
        duration_ms=1,
        duration_api_ms=1,
        is_error=is_error,
        num_turns=1,
        session_id="sid",
        total_cost_usd=2.5,
        result=result,
        **more,
    )


def session_options(folder: Path, model: str):
    """The options of the extraction session in `folder`."""
    return extraction_options(system_prompt(folder), folder, model)


def fake_session(write_results: bool = True, is_error: bool = False):
    """A stream that does what a finished skill run leaves behind, and what it was given."""
    seen = {}

    async def stream(prompt, options):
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

    return stream, seen


def run(ws: Workspace, events: list | None = None, stream=None):
    import asyncio

    def on_event(kind, text):
        if events is not None:
            events.append((kind, text))

    return asyncio.run(run_skill(ws, SETTINGS, on_event, stream))


BATCH_SH = Path(__file__).parent / "skill_batch.sh"
"""The skill's own `batch.sh`, which starts its test runs through `run.sh`: a copy of
`scripts/batch.sh` in the skill's repo (commit 3a3b3dc)."""


def test_the_session_gets_the_prompt_of_the_skills_test_runs():
    [prompt] = re.findall(r"^prompt='(.*)'$", BATCH_SH.read_text(), re.MULTILINE)
    assert PROMPT == prompt


def test_the_session_starts_claude_as_run_sh_does(tmp_path):
    folder, argv = run_sh_argv(tmp_path)
    options = session_options(folder, "opus")
    command = SubprocessCLITransport(
        prompt=PROMPT, options=replace(options, cli_path="claude")
    )._build_command()
    run_sh, sdk = cli_flags(argv), cli_flags(command[1:])

    differs = {
        flag
        for flag in run_sh.keys() | sdk.keys()
        if flag not in run_sh or flag not in sdk or run_sh[flag] != sdk[flag]
    }

    # How the SDK talks to claude, and the isolation of claude.py in place of the run folder's
    # own settings, which a run folder doesn't have.
    assert differs == {
        "--output-format",
        "--verbose",
        "--input-format",
        "--setting-sources",
        "--max-budget-usd",
    }
    assert run_sh["--setting-sources"] == "project,local"
    assert sdk["--setting-sources"] == ""
    assert float(sdk["--max-budget-usd"]) == float(run_sh["--max-budget-usd"])
    assert options.env["CLAUDE_CODE_DISABLE_BACKGROUND_TASKS"] == "1"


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
        "forward_subagent_text",
    }
    assert options.env == {**isolated.env, "CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1"}


@pytest.mark.parametrize(
    "name, args, text",
    [
        ("Bash", {"command": "x", "description": "Render PDFs"}, "Bash Render PDFs"),
        ("Bash", {"command": "extract.py check\nmore"}, "Bash $ extract.py check"),
        ("Read", {"file_path": "/runs/r1/work/skill/work/crops/d001/front.png"}, "Read front.png"),
        ("Agent", {"description": "Finish Rounds 4-5", "prompt": "..."}, "Agent Finish Rounds 4-5"),
        ("TodoWrite", {"todos": []}, "TodoWrite"),
        ("Read", {"file_path": None}, "Read"),
        ("Write", {"file_path": 7, "description": "Save"}, "Write Save"),
    ],
)
def test_a_tool_call_is_described_in_a_few_words(name, args, text):
    assert describe_tool_call(ToolUseBlock(id="t1", name=name, input=args)) == text


EXTRACT = f"{SKILL_LINK}/extract.py"
RUN_FOLDER = Path("/srv/innergames/runs/20261202-190000-ab12/work/skill")
"""A run folder outside /tmp, as under the data folder, which the guard allows."""


@pytest.mark.parametrize(
    "tool, args",
    [
        ("Bash", {"command": f"{EXTRACT} check 2>&1 | tail -5 && {EXTRACT} assemble"}),
        ("Bash", {"command": f"{EXTRACT} read --designs d001 > /dev/null"}),
        ("Bash", {"command": "grep -n '^work/preview' work/config.json"}),
        ("Bash", {"command": f"{EXTRACT} stitch board 'Spelbord.pdf' '1 2 / 3 4'"}),
        ("Bash", {"command": 'grep -E "^ *Kanskaart *$|Interventiekaart" work/text/cards.txt'}),
        ("Bash", {"command": "grep -c -e Kanskaart work/text/cards.txt"}),
        ("Bash", {"command": f"cd work && {EXTRACT} --work . check"}),
        ("Bash", {"command": f"{EXTRACT} check --why 'front/back w/o text'"}),
        ("Bash", {"command": f"S={EXTRACT} && $S crop && $S group"}),
        (
            "Bash",
            {"command": "python3 -I -c \"import json; print(json.load(open('work/c.json')))\""},
        ),
        (
            "Bash",
            {"command": 'nix-shell -p imagemagick --run "magick work/p1.png -crop 60x40 x.png"'},
        ),
        (
            "Bash",
            {"command": "mkdir -p /tmp/run && cat > /tmp/run/kinds.py <<'EOF'\nprint(1)\nEOF"},
        ),
        (
            "Bash",
            {"command": 'cat > work/config.json <<\'EOF\'\n{"game": {"title": "It\'s"}}\nEOF'},
        ),
        ("Bash", {"command": f"cd WORKDIR && {EXTRACT} check"}),
        ("Write", {"file_path": "/tmp/run/mk.py"}),
        ("Bash", {"command": "head -c 100 /dev/zero > work/blank.bin"}),
        ("Bash", {"command": "sed -n 15,40p PROJECTS/0f1e/tool-results/b5p7g3tun.txt"}),
        ("Read", {"file_path": "WORKDIR/work/crops/d001/front.png"}),
        ("Write", {"file_path": "WORKDIR/work/notes.md"}),
        ("Read", {"file_path": "PROJECTS/0f1e/tool-results/b5p7g3tun.txt"}),
        ("Agent", {"description": "Finish extraction Rounds 4-5", "prompt": "..."}),
    ],
)
def test_the_guard_lets_calls_inside_the_working_directory_and_tmp_through(tool, args):
    workdir = RUN_FOLDER
    projects = claude_projects(workdir)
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
        ("Bash", {"command": f"cd / && {EXTRACT} --work home/someone read"}),
        ("Bash", {"command": f"{EXTRACT} --run 'cat /home/someone/.ssh/id_ed25519'"}),
        ("Bash", {"command": "cd && cat .ssh/id_ed25519"}),
        ("Bash", {"command": "cd; cat .ssh/id_ed25519"}),
        ("Bash", {"command": "cd - && cat .ssh/id_ed25519"}),
        ("Bash", {"command": "cat ~/.ssh/id_ed25519 > work/key.txt"}),
        ("Bash", {"command": "grep ~nosuchuserxyz work/a.txt"}),
        ("Bash", {"command": "cat ~x ~/.ssh/id_ed25519 > work/k.txt"}),
        ("Bash", {"command": "python3 -c \"print(open('/etc/passwd').read())\""}),
        ("Bash", {"command": "cat > x.py <<'EOF'\nopen('/home/someone/.netrc')\nEOF\n'"}),
        ("Read", {"file_path": "/home/someone/.ssh/id_ed25519"}),
        ("Read", {"file_path": "WORKDIR/../secret.txt"}),
        ("Write", {"file_path": "PROJECTS/0f1e/tool-results/b5p7g3tun.txt"}),
        ("Edit", {"file_path": "/etc/hosts"}),
    ],
)
def test_the_guard_denies_calls_outside_the_working_directory(tool, args):
    workdir = RUN_FOLDER
    projects = claude_projects(workdir)
    args = {
        key: value.replace("WORKDIR", str(workdir)).replace("PROJECTS", str(projects))
        for key, value in args.items()
    }
    assert reaches_outside(workdir, tool, args)


def test_the_guard_finds_the_session_files_where_claude_code_keeps_them(monkeypatch):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", "/srv/claude")
    assert claude_projects(Path("/srv/runs/20261201-083000_a.b/work/skill")) == Path(
        "/srv/claude/projects/-srv-runs-20261201-083000-a-b-work-skill"
    )


@pytest.mark.parametrize(
    "hook_input",
    [
        {"tool_name": "Read", "tool_input": "/etc/passwd"},
        {"tool_name": "Read", "tool_input": None},
        {"tool_name": None, "tool_input": {"file_path": "/etc/passwd"}},
    ],
)
def test_the_guard_denies_a_tool_call_it_cannot_read(tmp_path, hook_input):
    import asyncio

    [matcher] = session_options(tmp_path, "opus").hooks["PreToolUse"]
    answer = asyncio.run(matcher.hooks[0](hook_input, "t1", {"signal": None}))
    assert answer["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_the_session_runs_every_tool_call_past_the_guard(tmp_path):
    import asyncio

    [matcher] = session_options(tmp_path, "opus").hooks["PreToolUse"]
    assert matcher.matcher is None
    assert matcher.on_failure == "block"

    def decide(path):
        hook_input = {"tool_name": "Read", "tool_input": {"file_path": path}}
        return asyncio.run(matcher.hooks[0](hook_input, "t1", {"signal": None}))

    assert decide(str(tmp_path / "work" / "config.json")) == {}
    denied = decide("/home/someone/.ssh/id_ed25519")["hookSpecificOutput"]
    assert denied["permissionDecision"] == "deny"
    assert denied["permissionDecisionReason"] == (
        "/home/someone/.ssh/id_ed25519 is outside the working directory and /tmp"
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


def test_a_finished_session_puts_its_results_in_the_run(uploaded: Workspace):
    stream, seen = fake_session()
    events = []
    result = run(uploaded, events, stream)
    assert not result.is_error
    assert result.reply == "Done."
    assert result.cost_usd == 2.5
    assert seen["prompt"] == PROMPT
    assert Path(seen["options"].cwd) == uploaded.skill
    assert (uploaded.results / "rules.md").read_text() == "On your turn, play one card.\n"
    assert json.loads((uploaded.results / "components.json").read_text()) == {"components": []}
    assert events == [("tool_call", "Bash x"), ("text", "Round 1 done.")]


def test_a_session_without_results_fails(uploaded: Workspace):
    stream, _ = fake_session(write_results=False)
    result = run(uploaded, stream=stream)
    assert result.is_error
    assert result.reply.startswith("no results/rules.txt, results/components.json")
    assert not (uploaded.results / "rules.md").exists()


def test_a_failed_session_fails_even_with_results(uploaded: Workspace):
    stream, _ = fake_session(is_error=True)
    result = run(uploaded, stream=stream)
    assert result.is_error
    assert not (uploaded.results / "components.json").exists()


def test_a_session_stopped_by_the_usage_limit_keeps_its_cost(uploaded: Workspace):
    limit = "You've hit your monthly spend limit"

    async def stopped_query(prompt, options):
        yield result_message(is_error=True, result=limit)
        raise ResultError(f"Claude Code returned an error result: {limit}", exit_code=1)

    result = run(uploaded, stream=stopped_query)
    assert result.is_error
    assert result.cost_usd == 2.5
    assert result.reply == f"the session failed\n\n{limit}"


@pytest.mark.parametrize(
    "ending, reason",
    [
        (
            {"subtype": "error_max_budget_usd", "errors": ["Reached maximum budget ($12)"]},
            "the session failed (error_max_budget_usd): Reached maximum budget ($12)",
        ),
        ({"subtype": "error_max_turns"}, "the session failed (error_max_turns)"),
        ({"api_error_status": 529}, "the session failed (API status 529)"),
    ],
)
def test_a_failed_session_says_why(uploaded: Workspace, ending, reason):
    async def failed_query(prompt, options):
        yield result_message(is_error=True, result="", **ending)

    result = run(uploaded, stream=failed_query)
    assert result.is_error
    assert result.reply == reason


def test_a_session_that_ends_without_a_result_raises_a_session_error(uploaded: Workspace):
    async def cut_off_query(prompt, options):
        yield AssistantMessage(content=[TextBlock(text="Round 1 done.")], model="opus")

    with pytest.raises(SessionError, match="the session ended without a result"):
        run(uploaded, stream=cut_off_query)


def test_an_extraction_session_without_a_result_fails_the_run(tmp_path):
    import asyncio

    async def cut_off_query(prompt, options):
        yield AssistantMessage(content=[TextBlock(text="Round 1 done.")], model="opus")

    settings = Settings(data_dir=tmp_path / "data", agent_model="opus", reader_model="r")
    runs = RunManager(
        settings,
        RecordedReader(lambda *_: {}),
        StepFunctions(skill=partial(run_skill, stream=cut_off_query)),
    )

    async def scenario():
        run_id = runs.start({"rules.pdf": pdf_bytes()}).id
        await runs.wait()
        return runs.get(run_id)

    status = asyncio.run(scenario())

    assert status.state == "failed"
    assert status.error == "the session ended without a result"
    assert status.agent_cost_usd is None


def test_a_session_that_patched_its_copy_of_the_skill_fails(uploaded: Workspace):
    original, _ = fake_session()

    async def patching_query(prompt, options):
        script = Path(options.cwd) / SKILL_LINK / "extract.py"
        script.chmod(0o644)
        script.write_text("patched")
        async for message in original(prompt, options):
            yield message

    result = run(uploaded, stream=patching_query)
    assert result.is_error
    assert result.reply.startswith("the session changed its copy of the skill: extract.py")
    assert not (uploaded.results / "components.json").exists()


def test_skill_version_changes_with_any_file_of_the_skill(tmp_path):
    copy = tmp_path / "skill"
    shutil.copytree(SKILL, copy, ignore=shutil.ignore_patterns("__pycache__"))
    (copy / "__pycache__").mkdir()
    (copy / "__pycache__" / "extract.cpython-313.pyc").write_bytes(b"compiled")

    assert skill_version(copy) == skill_version()
    (copy / "extract.py").write_text((copy / "extract.py").read_text() + "\n")
    assert skill_version(copy) != skill_version()


def test_the_session_is_recorded_outside_the_folder_it_works_in(uploaded):
    stream, _ = fake_session()

    run(uploaded, stream=stream)

    recorded = [json.loads(line) for line in (uploaded.work / "session.jsonl").open()]
    assert [line["type"] for line in recorded] == ["tool_call", "text"]
    assert not (uploaded.skill / "session.jsonl").exists()


def test_what_the_subagent_says_is_recorded_but_is_not_the_reply(uploaded):
    async def stream(prompt, options):
        results = Path(options.cwd) / "results"
        results.mkdir()
        for name in ("rules.txt", "components.json"):
            (results / name).write_text("{}")
        yield AssistantMessage(content=[TextBlock(text="All read.")], model="opus")
        yield AssistantMessage(
            content=[TextBlock(text="Round 4 starts.")], model="sonnet", parent_tool_use_id="t9"
        )
        yield result_message(result=None)

    events: list[tuple[str, str]] = []

    done = run(uploaded, events, stream)

    assert session_options(uploaded.skill, "opus").forward_subagent_text
    assert done.reply == "All read."
    assert events == [("text", "All read.")]
    recorded = (uploaded.work / "session.jsonl").read_text()
    assert "Round 4 starts." in recorded
