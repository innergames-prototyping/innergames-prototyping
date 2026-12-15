"""The folder of one extraction run.

<run>/input/      the uploaded PDFs
<run>/work/       what the run makes: the skill session's folder `skill/`, its recording
                  session.jsonl, proposal.json
<run>/results/    rules.md, components.json, game_model_v1.json
"""

import json
from pathlib import Path


class ExtractionError(Exception):
    """The extraction cannot start or go on."""


def load_json(path: Path, default: object = None) -> object:
    """The JSON in `path`, or `default` when the file does not exist."""
    return json.loads(path.read_text()) if path.exists() else default


def save_json(path: Path, data: object) -> None:
    """Writes `data` as JSON, indented by one space, and makes the folder when needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False))


def refused_files(uploads: list[tuple[str, bytes]]) -> list[str]:
    """The names of the uploads that are not a PDF (starting with `%PDF-`): the skill reads PDFs."""
    return [
        name
        for name, data in uploads
        if Path(name).suffix.lower() != ".pdf" or not data.startswith(b"%PDF-")
    ]


class Workspace:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.input = self.root / "input"
        self.work = self.root / "work"
        self.results = self.root / "results"

    def create(self) -> "Workspace":
        for folder in (self.input, self.work, self.results):
            folder.mkdir(parents=True, exist_ok=True)
        return self

    @property
    def skill(self) -> Path:
        """The folder of the skill session (`skill.py`)."""
        return self.work / "skill"

    @property
    def session_log(self) -> Path:
        """The recording of the skill session (`session_log.py`), outside its own folder."""
        return self.work / "session.jsonl"

    def uploaded_files(self) -> list[str]:
        return sorted(path.name for path in self.input.iterdir() if path.is_file())

    def pdfs(self) -> list[Path]:
        return sorted(path for path in self.input.iterdir() if path.suffix.lower() == ".pdf")

    def rel(self, path: Path) -> str:
        """A path relative to the run folder."""
        return str(path.resolve().relative_to(self.root))

    def resolve(self, relative: str) -> Path:
        """A path relative to the run folder, refused when it points outside it."""
        path = (self.root / relative).resolve()
        if not path.is_relative_to(self.root):
            raise ExtractionError(f"{relative!r} is outside the run folder")
        return path
