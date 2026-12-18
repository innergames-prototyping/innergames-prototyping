"""Reuse of an earlier extraction (ADR 0014): a run on files that an earlier run already extracted
copies that run's `rules.md` and `components.json` instead of extracting them again.

The key of an extraction is the hash of the upload contents, the skill version and the orchestrator
model. The run folders are the only store: the lookup reads every `run.json`. A run saved before
keys were recorded gets its key from the uploads in its `input/`.
"""

import hashlib
import logging
from collections.abc import Callable, Iterable, Iterator

from ..workspace import Workspace
from .run_models import RunStatus

log = logging.getLogger(__name__)

REUSED_FILES = ("rules.md", "components.json")
"""What a run copies from its source run. Not `game_model_v1.json`."""


def extraction_key(pdfs: Iterable[bytes], skill_version: str, agent_model: str) -> str:
    """The same for the same upload contents, in any order and under any name."""
    digests = sorted(hashlib.sha256(pdf).hexdigest() for pdf in pdfs)
    key = hashlib.sha256()
    for part in (*digests, f"skill {skill_version}", f"model {agent_model}"):
        key.update(f"{part}\n".encode())
    return key.hexdigest()


def run_key(run: RunStatus, workspace: Workspace) -> str | None:
    """The key in `run.json`. For a run with versions but no stored key, the key of its uploads."""
    if run.extraction_key is not None or run.skill_version is None or run.agent_model is None:
        return run.extraction_key
    if not workspace.input.is_dir() or not (uploads := workspace.uploads()):
        return None
    try:
        contents = [upload.read_bytes() for upload in uploads]
    except OSError:
        # An upload that does not read gives no key, so the run is no source run.
        return None
    return extraction_key(contents, run.skill_version, run.agent_model)


def _has_finished_extraction(run: RunStatus) -> bool:
    """The extraction ended with its results and the run went past checkpoint A, if it had one.
    How the analysis ended does not matter."""
    if not {f"{Workspace.RESULTS}/{name}" for name in REUSED_FILES} <= set(run.results):
        return False
    if run.source_run is not None:
        # A run that reused is only a source run for the files a person corrected at A.
        return run.corrected_at_a is not None
    # The phase becomes `analysis` only after the extraction and checkpoint A.
    return run.phase == "analysis" or run.state == "done"


def _is_source_run(run: RunStatus, key: str, key_of: Callable[[RunStatus], str | None]) -> bool:
    return (
        run.skill_version is not None
        and run.agent_model is not None
        and _has_finished_extraction(run)
        # Last: for a run without a stored key, `key_of` reads its PDFs.
        and key_of(run) == key
    )


def find_source_run(
    runs: Iterable[RunStatus],
    key: str,
    key_of: Callable[[RunStatus], str | None] = lambda run: run.extraction_key,
) -> RunStatus | None:
    """The run to reuse for `key`: a run corrected at checkpoint A first, then the newest.

    `key_of` gives the key of a run; by default the one in its `run.json`."""
    matches = [run for run in runs if _is_source_run(run, key, key_of)]
    if not matches:
        return None
    return max(matches, key=lambda run: (run.corrected_at_a is not None, run.started))


def readable_runs(run_ids: Iterable[str], get: Callable[[str], RunStatus]) -> Iterator[RunStatus]:
    """The runs of `run_ids` whose `run.json` reads. A backend killed mid-write leaves a cut-off
    file: that run is no source run, and it must not stop new runs from starting."""
    for run_id in run_ids:
        try:
            yield get(run_id)
        except ValueError as error:
            log.warning("run %s is no source run: its run.json does not read: %s", run_id, error)
