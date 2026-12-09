"""Command line to test the extraction without the server.

uv run python -m app.extraction run <files...> [--run-dir DIR]
uv run python -m app.extraction propose --run-dir DIR
"""

import argparse
import asyncio
import shutil
from datetime import UTC, datetime
from pathlib import Path

from ..claude import SessionError
from ..reader import ClaudeReader
from ..settings import Settings, load_settings
from .proposal import propose_model
from .skill import run_skill
from .workspace import ExtractionError, Workspace, refused_files


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        asyncio.run(args.handler(args, load_settings()))
    except (ExtractionError, SessionError) as error:
        raise SystemExit(f"error: {error}") from error


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.extraction", description=__doc__)
    commands = parser.add_subparsers(required=True)

    run = commands.add_parser("run", help="the whole flow: skill session, then propose_model")
    run.add_argument("files", nargs="+", type=Path)
    run.add_argument("--run-dir", type=Path, help="default: a new folder under the runs folder")
    run.set_defaults(handler=run_all)

    propose = commands.add_parser("propose", help="propose the game model from the results")
    propose.add_argument("--run-dir", type=Path, required=True)
    propose.set_defaults(handler=run_propose)
    return parser


def _workspace(run_dir: Path) -> Workspace:
    return Workspace(run_dir).create()


def _reader(settings: Settings, workspace: Workspace) -> ClaudeReader:
    return ClaudeReader(settings.reader_model, cwd=workspace.root)


async def run_all(args: argparse.Namespace, settings: Settings) -> None:
    if refused := refused_files([(file.name, file.read_bytes()) for file in args.files]):
        raise ExtractionError(f"Only PDF files (real PDFs) are accepted. Refused: {refused}")
    run_dir = args.run_dir or settings.runs_dir / f"{datetime.now(UTC):%Y%m%d-%H%M%S}"
    workspace = _workspace(run_dir)
    for file in args.files:
        shutil.copy(file, workspace.input / file.name)
    print(f"run folder: {workspace.root}")

    result = await run_skill(workspace, settings, _print_event)
    cost = "unknown" if result.cost_usd is None else f"${result.cost_usd:.4f}"
    print(f"\n{result.reply}\n\nsession cost: {cost}")
    if result.is_error:
        raise SystemExit("the skill session failed")
    await propose_and_print(workspace, _reader(settings, workspace))


def _print_event(kind: str, text: str) -> None:
    print(f"[{kind}] {text}", flush=True)


async def run_propose(args: argparse.Namespace, settings: Settings) -> None:
    workspace = _workspace(args.run_dir)
    await propose_and_print(workspace, _reader(settings, workspace))


async def propose_and_print(workspace: Workspace, reader: ClaudeReader) -> None:
    model = await propose_model(workspace, reader)
    path = workspace.rel(workspace.results / "game_model_v1.json")
    print(
        f"game model saved: {len(model.action_kinds)} action kinds, "
        f"{len(model.variables)} variables ({path})"
    )


if __name__ == "__main__":
    main()
