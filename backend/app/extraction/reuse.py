"""Reuse of an earlier extraction (ADR 0014): a run on PDFs that an earlier run already extracted
copies that run's `rules.md` and `components.json` instead of extracting them again.

The key of an extraction is the hash of the PDF contents, the skill version and the orchestrator
model. The run folders are the only store: the lookup reads every `run.json`.
"""

import hashlib
from collections.abc import Iterable

from .run_models import RunStatus

REUSED_FILES = ("rules.md", "components.json")
"""What a run copies from its source run. Not `game_model_v1.json`."""


def extraction_key(pdfs: Iterable[bytes], skill_version: str, agent_model: str) -> str:
    """The same for the same PDF contents, in any order and under any name."""
    digests = sorted(hashlib.sha256(pdf).hexdigest() for pdf in pdfs)
    key = hashlib.sha256()
    for part in (*digests, f"skill {skill_version}", f"model {agent_model}"):
        key.update(f"{part}\n".encode())
    return key.hexdigest()


def _has_finished_extraction(run: RunStatus) -> bool:
    """The extraction ended with its results and the run went past checkpoint A, if it had one.
    How the analysis ended does not matter."""
    if not {f"results/{name}" for name in REUSED_FILES} <= set(run.results):
        return False
    if run.source_run is not None:
        # A run that reused is only a source run for the files a person corrected at A.
        return run.corrected_at_a is not None
    # The phase becomes `analysis` only after the extraction and checkpoint A.
    return run.phase == "analysis" or run.state == "done"


def _is_source_run(run: RunStatus, key: str) -> bool:
    return (
        run.extraction_key == key
        and run.skill_version is not None
        and run.agent_model is not None
        and _has_finished_extraction(run)
    )


def find_source_run(runs: Iterable[RunStatus], key: str) -> RunStatus | None:
    """The run to reuse for `key`: a run corrected at checkpoint A first, then the newest."""
    matches = [run for run in runs if _is_source_run(run, key)]
    if not matches:
        return None
    return max(matches, key=lambda run: (run.corrected_at_a is not None, run.started))
