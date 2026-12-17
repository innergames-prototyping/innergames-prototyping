"""Extraction runs: one run is one folder under `settings.runs_dir/<id>`.

    <run>/run.json       the `RunStatus`, saved on every change
    <run>/events.jsonl   one `RunEvent` per line, of a kind in `EventKind`
    <run>/input/ work/ results/ analysis/   see `workspace.py`

A run does the extraction flow: the skill session (`skill.py`), then `propose_model` when the
session made `results/components.json`. When asked, the analysis follows in `<run>/analysis/`, or
starts alone on a copy of an earlier run's results. A run with an analysis on PDFs that a source
run already extracted copies that extraction instead (`reuse.py`). A run can wait at checkpoint A
(after extraction) or B (before the simulation). A waiting run frees the slot and survives a
restart. One run at a time: the machine is busy with reader calls during a run.

This module starts, continues and cancels runs. The data of a run is in `run_models.py`, reading
and saving runs on disk in `run_store.py`, and the phases of a running run in `run_phases.py`.
"""

import asyncio
import json
import logging
import secrets
import shutil
from collections.abc import Iterator
from functools import partial
from pathlib import Path
from typing import TypedDict

from pydantic import TypeAdapter

from ..analysis.kit import UPSTREAM, AnalysisError, check_designer_numbers, kit_version
from ..analysis.session import Steering, check_steering
from ..extraction.skill import EventSink, skill_version
from ..json_types import JsonObject
from ..workspace import ExtractionError, Workspace, save_json
from .reuse import REUSED_FILES, extraction_key, find_source_run, run_key
from .run_models import (
    AnalysisRequest,
    Checkpoint,
    CheckpointASteering,
    RunBusyError,
    RunNotWaitingError,
    RunStatus,
)
from .run_phases import RunPhases
from .run_store import EventLog, now

log = logging.getLogger(__name__)


def _new_id() -> str:
    return f"{now():%Y%m%d-%H%M%S}-{secrets.token_hex(2)}"


class _RequestFile(TypedDict, total=False):
    """`<run>/analysis_request.json`: the designer numbers of a run that has an analysis."""

    timings: JsonObject | None
    focus: JsonObject | None


_REQUEST_FILE = TypeAdapter(_RequestFile)


def _load_request(workspace: Workspace) -> AnalysisRequest:
    """The designer numbers saved for a run's analysis; none when the file does not exist."""
    path = workspace.request_file
    request = _REQUEST_FILE.validate_python(json.loads(path.read_text())) if path.exists() else {}
    return AnalysisRequest(request.get("timings"), request.get("focus"))


def _replace_results(workspace: Workspace, steering: CheckpointASteering | None) -> bool:
    """Writes the files a person replaced at checkpoint A. True when there was one."""
    if steering is None or (steering.rules is None and steering.components is None):
        return False
    if steering.components is not None:
        try:
            if not isinstance(json.loads(steering.components), dict):
                raise ValueError
        except ValueError as error:
            raise AnalysisError("components.json must be a JSON object") from error
    if steering.rules is not None:
        try:
            if not steering.rules.decode().strip():
                raise ValueError
        except ValueError as error:
            raise AnalysisError("rules.md must be text and not empty") from error
        workspace.rules.write_bytes(steering.rules)
    if steering.components is not None:
        workspace.components.write_bytes(steering.components)
    return True


class RunManager(RunPhases):
    """Starts, continues and cancels runs, one at a time."""

    # ------------------------------------------------------------ starting and stopping

    def start(
        self,
        files: dict[str, bytes],
        analysis: AnalysisRequest | None = None,
        verify: list[Checkpoint] | None = None,
        should_extract_again: bool = False,
    ) -> RunStatus:
        """Saves the files in a new run folder and starts the run. Call it inside the event loop.

        With `analysis`, the analysis phase follows the extraction. Such a run reuses the
        extraction of a source run on the same PDFs, unless `should_extract_again` is set."""
        self._check_free()
        if not files:
            raise ExtractionError("no files to extract")
        if analysis:
            check_designer_numbers(analysis.timings, analysis.focus)
        version = skill_version()
        key = extraction_key(files.values(), version, self.settings.agent_model)
        source = self._find_source(key) if analysis and not should_extract_again else None
        workspace = self._new_workspace(files, source)
        status = RunStatus(
            id=workspace.root.name,
            state="running",
            files=sorted({Path(name).name for name in files}),
            started=now(),
            activity="start",
            verify=verify or [],
            source_run=source.id if source else None,
            extraction_key=key,
            skill_version=version,
            agent_model=self.settings.agent_model,
            # A run that reuses has no game model proposal.
            reader_model=None if source else self.settings.reader_model,
            kit_version=kit_version() if analysis else None,
            analysis_model=self.settings.analysis_model if analysis else None,
        )
        self._launch(workspace, status, analysis)
        return status

    def _find_source(self, key: str) -> RunStatus | None:
        """The source run for `key`, also among the runs saved before keys were recorded."""
        return find_source_run(
            self._readable_runs(), key, lambda run: run_key(run, self._folder(run.id))
        )

    def _readable_runs(self) -> Iterator[RunStatus]:
        """The runs whose `run.json` reads. A backend killed mid-write leaves a cut-off file: that
        run is no source run, and it must not stop new runs from starting."""
        for run_id in self._run_ids():
            try:
                yield self.get(run_id)
            except ValueError as error:
                log.warning(
                    "run %s is no source run: its run.json does not read: %s", run_id, error
                )

    def _new_workspace(self, files: dict[str, bytes], source: RunStatus | None) -> Workspace:
        """A run folder with the uploaded files, or with the extraction results of `source`."""
        workspace = Workspace(self.settings.runs_dir / _new_id()).create()
        if source is None:
            for name, data in files.items():
                (workspace.input / Path(name).name).write_bytes(data)
            return workspace
        source_results = self.workspace(source.id).results
        for name in REUSED_FILES:
            shutil.copy(source_results / name, workspace.results / name)
        return workspace

    def start_analysis(
        self,
        source_run: str,
        analysis: AnalysisRequest,
        verify: list[Checkpoint] | None = None,
    ) -> RunStatus:
        """Starts a new run that does only the analysis, on an earlier run's extraction results."""
        self._check_free()
        if verify and "A" in verify:
            raise AnalysisError("a run that does only the analysis has no checkpoint A")
        check_designer_numbers(analysis.timings, analysis.focus)
        source = self.workspace(source_run)
        source_status = self.get(source_run)
        missing = [name for name in UPSTREAM if not (source.results / name).is_file()]
        if missing:
            raise AnalysisError(f"run {source_run} has no {', '.join(missing)}")
        workspace = Workspace(self.settings.runs_dir / _new_id()).create()
        for name in UPSTREAM:
            shutil.copy(source.results / name, workspace.results / name)
        status = RunStatus(
            id=workspace.root.name,
            state="running",
            files=[],
            started=now(),
            activity="start",
            phase="analysis",
            source_run=source_run,
            verify=verify or [],
            # The extraction results come from the source run, so its versions describe them.
            skill_version=source_status.skill_version,
            agent_model=source_status.agent_model,
            reader_model=source_status.reader_model,
            kit_version=kit_version(),
            analysis_model=self.settings.analysis_model,
        )
        self._launch(workspace, status, analysis)
        return status

    def continue_run(
        self, run_id: str, steering: CheckpointASteering | Steering | None = None
    ) -> RunStatus:
        """Continues a waiting run. No steering approves; steering must fit the checkpoint."""
        status = self.get(run_id)
        if status.state != "waiting":
            raise RunNotWaitingError(f"run {run_id} is {status.state}")
        self._check_free()
        workspace = self._folder(run_id)
        checkpoint: Checkpoint = "A" if status.checkpoint == "A" else "B"
        if checkpoint == "A":
            if isinstance(steering, Steering):
                raise AnalysisError("checkpoint A takes a replaced rules.md or components.json")
            if _replace_results(workspace, steering):
                status.corrected_at_a = now()
            analysis = _load_request(workspace)
            status.kit_version = kit_version()
            resume = partial(self._run_analysis, workspace, status, analysis)
        else:
            if isinstance(steering, CheckpointASteering):
                raise AnalysisError("checkpoint B takes numbers, answers or a note, not files")
            steering = steering or Steering()
            check_steering(workspace.analysis, steering)
            resume = partial(self._resume_analysis, workspace, status, steering)
        # After a restart the settings can differ from those the run started with.
        status.analysis_model = self.settings.analysis_model
        status.state, status.checkpoint, status.checkpoint_files = "running", None, []
        status.finished = None
        self._save(workspace, status)

        async def flow(on_event: EventSink) -> None:
            on_event("checkpoint_continued", checkpoint)
            await resume(on_event)

        self._active_id = run_id
        self._task = asyncio.create_task(self._run(workspace, status, flow))
        return status

    def _launch(
        self, workspace: Workspace, status: RunStatus, analysis: AnalysisRequest | None
    ) -> None:
        if analysis:
            save_json(
                workspace.request_file,
                {"timings": analysis.timings, "focus": analysis.focus},
            )
        self._save(workspace, status)
        self._active_id = status.id

        async def flow(on_event: EventSink) -> None:
            if status.phase == "extraction":
                if status.source_run is None:
                    await self._run_extraction(workspace, status, on_event)
                else:
                    on_event("extraction_reused", status.source_run)
                if status.state != "running" or not analysis:
                    return
                if "A" in status.verify:
                    self._wait(workspace, status, "A", [Workspace.RULES, Workspace.COMPONENTS])
                    on_event("checkpoint_reached", "A")
                    return
            if analysis:
                await self._run_analysis(workspace, status, analysis, on_event)

        self._task = asyncio.create_task(self._run(workspace, status, flow))

    def _check_free(self) -> None:
        if self._active_id is not None:
            raise RunBusyError(f"run {self._active_id} is still running")

    def cancel(self, run_id: str) -> RunStatus:
        """Stops a running run. Does nothing for a run that has ended."""
        status = self.get(run_id)
        if status.state == "waiting":
            status.state, status.checkpoint, status.checkpoint_files = "cancelled", None, []
            status.finished = now()
            workspace = self._folder(run_id)
            self._save(workspace, status)
            EventLog(workspace.events_file).add("run_cancelled", "cancelled")
        elif self._active_id == run_id and self._task is not None:
            self._task.cancel()
        return status

    async def wait(self) -> None:
        """Waits until the current run has ended (for tests and the CLI)."""
        if self._task is not None:
            await asyncio.gather(self._task, return_exceptions=True)
