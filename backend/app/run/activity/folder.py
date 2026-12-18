"""The files of a run's extraction at one moment, and how the readers open them.

The folder is listed once. Readers look files up in that list, so a path in the response is always
a plain file inside the run folder that the files endpoint serves, also when the session wrote the
path itself.

Times: a file has the time it was last written. Most files are written once: every read and every
call has its own file. A few are written again as the session goes on; `LAYOUT` names those that
every read depends on, so they were there at the first read whatever their last change says.
"""

import json
import os
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path, PurePosixPath

from pydantic import BaseModel
from pydantic_core import from_json

from ...workspace import Workspace
from .clock import Clock
from .parts import MissingSourceError, Skipped

SKILL = f"{Workspace.SKILL}/"
WORK = f"{Workspace.SKILL_WORK}/"
"""What the script writes, in the run folder."""
EARLIER_SKILL = f"{Workspace.EARLIER}/{PurePosixPath(Workspace.SKILL).relative_to(Workspace.WORK)}/"
"""The skill folder of a first try the Supervisor retried, set aside."""
EARLIER_WORK = f"{EARLIER_SKILL}work/"
LAYOUT = (
    "items.json",
    "groups.json",
    "config.json",
    "items/",
    "contact/",
    "preview/",
    "rules/regions.json",
)
REGION_PICTURES = "rules/region_"
GROWING = (Workspace.SESSION_LOG,)
"""Files that grow line by line, each line with its own time: there from the start."""


@dataclass(frozen=True)
class FoundFile:
    path: str
    """Relative to the run folder."""
    size: int
    written: datetime
    at: datetime
    """When it was there for the first time, as far as the folder tells."""

    @property
    def name(self) -> str:
        return self.path.rpartition("/")[2]

    @property
    def stem(self) -> str:
        return PurePosixPath(self.path).stem

    @property
    def parent(self) -> str:
        """The name of its folder."""
        return PurePosixPath(self.path).parent.name


class RunFolder:
    def __init__(self, workspace: Workspace, clock: Clock) -> None:
        self.root = workspace.root
        self.clock = clock
        found = {file.path: file for file in _found(workspace, clock)}
        self.files = {path: file for path, file in found.items() if clock.shows(file.at)}
        self._folders: dict[str, list[FoundFile]] = defaultdict(list)
        for path in sorted(self.files):
            self._folders[path.rpartition("/")[0]].append(self.files[path])

    def work(self, path: str) -> FoundFile | None:
        """A file of the script, by its path in the script's `work/`."""
        return self.files.get(WORK + path)

    def served(self, path: str) -> str | None:
        """The path to serve a file of the script's `work/` under; None when it is not there."""
        file = self.work(path)
        return file.path if file else None

    def inside(self, folder: str, suffix: str = "") -> list[FoundFile]:
        """The files directly in a folder of the script's `work/`, by name."""
        files = self._folders.get(WORK + folder, [])
        return [file for file in files if file.name.endswith(suffix)]

    def below(self, folder: str, suffix: str = "") -> list[FoundFile]:
        """The files one folder deeper: `below("reads")` gives `reads/*/*`."""
        prefix = f"{WORK}{folder}/"
        found = []
        for path, files in self._folders.items():
            if path.startswith(prefix) and "/" not in path[len(prefix) :]:
                found += [file for file in files if file.name.endswith(suffix)]
        return found

    def bytes_of(self, file: FoundFile) -> bytes:
        return (self.root / file.path).read_bytes()

    def text_of(self, file: FoundFile) -> str:
        return self.bytes_of(file).decode("utf-8", "replace")

    def json_of(self, file: FoundFile) -> object:
        """The JSON in the file. Raises `ValueError` when it is half-written, or holds a number or
        text that JSON cannot send on (`NaN`, half a surrogate pair). Do not change what it
        returns: it is kept for the next call."""
        return _parsed(f"{self.root}/{file.path}", file.written, file.size)

    def required(self, path: str) -> FoundFile:
        """A file of the script's `work/`. Raises `MissingSourceError` when it is not there."""
        file = self.work(path)
        if file is None:
            raise MissingSourceError(f"no {path} (yet)")
        return file

    def load[M: BaseModel](self, path: str, model: type[M]) -> M:
        return model.model_validate(self.json_of(self.required(path)))

    def load_each[M: BaseModel](
        self, files: list[FoundFile], model: type[M], skipped: Skipped
    ) -> list[tuple[FoundFile, M]]:
        """Each file as `model`, without those that can't be read."""
        loaded = []
        for file in files:
            try:
                loaded.append((file, model.model_validate(self.json_of(file))))
            except (OSError, ValueError) as error:
                skipped.add(file.path.removeprefix(WORK), error)
        return loaded


@lru_cache(maxsize=8192)
def _parsed(path: str, written: datetime, size: int) -> object:
    """Kept for as long as the file has the same time and size: the client asks every few seconds,
    and most files of a run are written once. A file that cannot be read is not kept."""
    parsed: object = from_json(Path(path).read_bytes(), allow_inf_nan=False)
    return parsed


def _found(workspace: Workspace, clock: Clock) -> Iterator[FoundFile]:
    written = [
        (path, size, clock.within(at))
        for folder in (workspace.work, workspace.results)
        for path, size, at in _listed(folder, len(str(workspace.root)) + 1)
    ]
    reads = (f"{WORK}reads/", f"{WORK}rules/reads/")
    first_read = min((at for path, _, at in written if path.startswith(reads)), default=None)
    for path, size, at in written:
        seen = clock.started if path in GROWING else at
        if first_read is not None and _is_layout(path.removeprefix(WORK)):
            seen = min(at, first_read)
        yield FoundFile(path, size, at, seen)


def _is_layout(path: str) -> bool:
    return path.startswith(LAYOUT) or (path.startswith(REGION_PICTURES) and path.endswith(".png"))


def _listed(folder: Path, cut: int) -> Iterator[tuple[str, int, datetime]]:
    """Every plain file below `folder` with its size and time. No symlinks: one can point outside
    the run. No folder that starts with a dot: the copy of the skill is in `.claude/`. `cut` is
    the length of the run folder's path with its slash."""
    try:
        entries = list(os.scandir(folder))
    except OSError:
        return  # not there, or the script is making it again at this moment
    for entry in entries:
        if entry.is_dir(follow_symlinks=False):
            if not entry.name.startswith("."):
                yield from _listed(Path(entry.path), cut)
        elif entry.is_file(follow_symlinks=False) and _is_text(entry.name):
            try:
                stat = entry.stat(follow_symlinks=False)
            except OSError:
                continue  # gone since the folder was listed
            path = entry.path[cut:].replace(os.sep, "/")
            yield path, stat.st_size, datetime.fromtimestamp(stat.st_mtime, UTC)


def _is_text(name: str) -> bool:
    """Whether the name can be sent as text: a name on Linux can hold any bytes."""
    try:
        name.encode()
    except UnicodeEncodeError:
        return False
    return True


def compact(value: object) -> str:
    """A value of a file as one line of text."""
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
