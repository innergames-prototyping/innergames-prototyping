import asyncio
from pathlib import Path

import pytest

from app.extraction.__main__ import build_parser, run_all
from app.extraction.workspace import ExtractionError
from app.settings import Settings


def test_the_cli_refuses_files_that_are_not_pdfs(tmp_path: Path):
    rules = tmp_path / "rules.pdf"
    rules.write_bytes(b"%PDF-1.7 rules")
    board = tmp_path / "board.png"
    board.write_bytes(b"\x89PNG board")
    args = build_parser().parse_args(
        ["run", str(rules), str(board), "--run-dir", str(tmp_path / "r")]
    )
    settings = Settings(data_dir=tmp_path, agent_model="opus", reader_model="haiku")

    with pytest.raises(ExtractionError, match=r"Refused: \['board.png'\]"):
        asyncio.run(run_all(args, settings))
    assert not (tmp_path / "r").exists()
