import asyncio
from pathlib import Path

import pytest
from pdfs import pdf_bytes

from app.extraction.__main__ import build_parser, run_all
from app.extraction.workspace import ExtractionError
from app.settings import Settings


def test_the_cli_refuses_files_it_cannot_read(tmp_path: Path):
    rules = tmp_path / "rules.pdf"
    rules.write_bytes(pdf_bytes())
    board = tmp_path / "board.bin"
    board.write_bytes(b"\x00\x01 board")
    args = build_parser().parse_args(
        ["run", str(rules), str(board), "--run-dir", str(tmp_path / "r")]
    )
    settings = Settings(data_dir=tmp_path, agent_model="opus", reader_model="haiku")

    with pytest.raises(ExtractionError, match=r"Refused: board.bin: not a PDF") as error:
        asyncio.run(run_all(args, settings))
    assert "rules.pdf" not in str(error.value)
    assert not (tmp_path / "r").exists()
