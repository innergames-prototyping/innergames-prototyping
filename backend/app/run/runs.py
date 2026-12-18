"""The Run module. One run is one folder under `settings.runs_dir/<id>` (see `workspace.py`), with
its `RunStatus` in `run.json` and its `RunEvent`s in `events.jsonl`.

`RunManager` starts, continues and cancels runs, holds the one-run slot, and is the only code that
assigns the state of a run. A run takes its Steps in the order of `RunSteps.walk`
(`run_steps.py`), can wait at checkpoint A (after extraction) or B (before the simulation), and
frees the slot while it waits. A run with an analysis on PDFs that a source run already extracted
copies that extraction (`reuse.py`). One run at a time: the machine is busy with reader calls.
"""

import asyncio
import logging
from collections.abc import Iterator
from pathlib import Path

from ..analysis.kit import UPSTREAM, AnalysisError, check_designer_numbers, kit_version
from ..analysis.repair import repair_analysis, retry_analysis
from ..analysis.session import Steering, analyse_results, check_steering, resume_analysis
from ..claude import SessionError
from ..events import EventKind
from ..extraction.proposal import propose_model
from ..extraction.skill import run_skill, skill_version
from ..reader import Reader
from ..settings import Settings
from ..workspace import ExtractionError, Workspace
from .cost import CostSum
from .reuse import REUSED_FILES, extraction_key, find_source_run, run_key
from .run_models import (
    AnalysisRequest,
    Checkpoint,
    CheckpointASteering,
    RunBusyError,
    RunEvent,
    RunNotWaitingError,
    RunStatus,
)
from .run_request import copy_results, load_request, new_workspace, replace_results, save_request
from .run_steps import RunSteps
from .run_store import EventLog, now, read_events, read_status, run_folder, run_ids
from .step_types import (
    ActiveRun,
    AnalysisFunction,
    Entry,
    ProposeFunction,
    RepairFunction,
    ResumeFunction,
    RetryRoundFunction,
    RunStopped,
    SkillFunction,
)
from .supervisor import SuperviseFunction, supervise

log = logging.getLogger(__name__)


class RunManager:
    """Starts, continues and cancels runs, one at a time, and reads the runs on disk."""

    def __init__(
        self,
        settings: Settings,
        reader: Reader,
        skill: SkillFunction = run_skill,
        propose: ProposeFunction = propose_model,
        analyse: AnalysisFunction = analyse_results,
        resume: ResumeFunction = resume_analysis,
        repair: RepairFunction = repair_analysis,
        retry_round: RetryRoundFunction = retry_analysis,
        supervise: SuperviseFunction = supervise,
    ) -> None:
        self.settings = settings
        self.reader = reader
        self._steps = RunSteps(
            settings, reader, skill, propose, analyse, resume, repair, retry_round, supervise
        )
        self._active_id: str | None = None
        self._task: asyncio.Task[None] | None = None
        self._costs = CostSum()

    # ------------------------------------------------------------ reading runs

    def get(self, run_id: str) -> RunStatus:
        workspace = run_folder(self.settings.runs_dir, run_id)
        status = read_status(workspace, run_id)
        if status.state == "running" and run_id != self._active_id:
            # The backend stopped during this run. Nothing runs it now.
            status.state = "interrupted"
            status.finished = status.finished or now()
            try:
                workspace.status_file.write_text(status.model_dump_json(indent=1))
            except OSError as error:
                log.warning("cannot mark run %s as interrupted: %s", run_id, error)
        return status

    def list_runs(self) -> list[RunStatus]:
        """All runs, newest first."""
        return [self.get(run_id) for run_id in run_ids(self.settings.runs_dir)]

    def events(self, run_id: str, after: int = 0) -> list[RunEvent]:
        return read_events(self.workspace(run_id), after)

    def workspace(self, run_id: str) -> Workspace:
        self.get(run_id)
        return run_folder(self.settings.runs_dir, run_id)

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
        self._launch(workspace, status, Entry(analysis=analysis))
        return status

    def _find_source(self, key: str) -> RunStatus | None:
        """The source run for `key`, also among the runs saved before keys were recorded."""
        return find_source_run(
            self._readable_runs(),
            key,
            lambda run: run_key(run, run_folder(self.settings.runs_dir, run.id)),
        )

    def _readable_runs(self) -> Iterator[RunStatus]:
        """The runs whose `run.json` reads. A backend killed mid-write leaves a cut-off file: that
        run is no source run, and it must not stop new runs from starting."""
        for run_id in run_ids(self.settings.runs_dir):
            try:
                yield self.get(run_id)
            except ValueError as error:
                log.warning(
                    "run %s is no source run: its run.json does not read: %s", run_id, error
                )

    def _new_workspace(self, files: dict[str, bytes], source: RunStatus | None) -> Workspace:
        """A run folder with the uploaded files, or with the extraction results of `source`."""
        workspace = new_workspace(self.settings.runs_dir)
        if source is None:
            for name, data in files.items():
                (workspace.input / Path(name).name).write_bytes(data)
        else:
            copy_results(self.workspace(source.id), workspace, REUSED_FILES)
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
        workspace = new_workspace(self.settings.runs_dir)
        copy_results(source, workspace, UPSTREAM)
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
        self._launch(workspace, status, Entry(analysis=analysis))
        return status

    def continue_run(
        self, run_id: str, steering: CheckpointASteering | Steering | None = None
    ) -> RunStatus:
        """Continues a waiting run. No steering approves; steering must fit the checkpoint."""
        status = self.get(run_id)
        if status.state != "waiting":
            raise RunNotWaitingError(f"run {run_id} is {status.state}")
        self._check_free()
        workspace = run_folder(self.settings.runs_dir, run_id)
        if status.checkpoint == "A":
            if isinstance(steering, Steering):
                raise AnalysisError("checkpoint A takes a replaced rules.md or components.json")
            if replaced := replace_results(workspace, steering):
                status.corrected_at_a = now()
            status.kit_version = kit_version()
            entry = Entry(continued_at="A", analysis=load_request(workspace), replaced=replaced)
        else:
            if isinstance(steering, CheckpointASteering):
                raise AnalysisError("checkpoint B takes numbers, answers or a note, not files")
            steering = steering or Steering()
            check_steering(workspace.analysis, steering)
            entry = Entry(continued_at="B", steering=steering)
        # After a restart the settings can differ from those the run started with.
        status.analysis_model = self.settings.analysis_model
        status.state, status.checkpoint, status.checkpoint_files = "running", None, []
        status.finished = None
        self._launch(workspace, status, entry)
        return status

    def _launch(self, workspace: Workspace, status: RunStatus, entry: Entry) -> None:
        if entry.continued_at is None and entry.analysis:
            save_request(workspace, entry.analysis)
        self._save(workspace, status)
        self._active_id = status.id
        self._task = asyncio.create_task(self._run(workspace, status, entry))

    def _check_free(self) -> None:
        if self._active_id is not None:
            raise RunBusyError(f"run {self._active_id} is still running")

    def cancel(self, run_id: str) -> RunStatus:
        """Stops a running run. Does nothing for a run that has ended."""
        status = self.get(run_id)
        if status.state == "waiting":
            status.state, status.checkpoint, status.checkpoint_files = "cancelled", None, []
            status.finished = now()
            workspace = run_folder(self.settings.runs_dir, run_id)
            self._save(workspace, status)
            EventLog(workspace.events_file).add("run_cancelled", "cancelled")
        elif self._active_id == run_id and self._task is not None:
            self._task.cancel()
        return status

    async def wait(self) -> None:
        """Waits until the current run has ended (for tests and the CLI)."""
        if self._task is not None:
            await asyncio.gather(self._task, return_exceptions=True)

    # ------------------------------------------------------------ the running run

    async def _run(self, workspace: Workspace, status: RunStatus, entry: Entry) -> None:
        """Takes the Steps of the run and records how it ends, also when a Step fails."""
        try:
            counter = EventLog(workspace.events_file)
        except (OSError, UnicodeDecodeError) as error:
            log.exception("run %s cannot read its event log", status.id)
            status.state = "failed"
            status.error = f"the event log cannot be read: {type(error).__name__}: {error}"
            self._end(workspace, status)
            return

        def on_event(kind: EventKind, text: str) -> RunEvent:
            event = counter.add(kind, text)
            status.activity = f"{kind}: {text}"[:200]
            self._save(workspace, status)
            return event

        try:
            waiting = await self._steps.walk(ActiveRun(workspace, status, on_event), entry)
            if waiting is None:
                status.state = "done"
                counter.add("run_finished", "done")
            else:
                status.state = "waiting"
                status.checkpoint, status.checkpoint_files = waiting.checkpoint, waiting.files
                self._save(workspace, status)
                on_event("checkpoint_reached", waiting.checkpoint)
        except asyncio.CancelledError:
            status.state = "cancelled"
            counter.add("run_cancelled", "cancelled")
        except (ExtractionError, SessionError, AnalysisError, RunStopped) as error:
            status.state, status.error = "failed", str(error)
            counter.add("run_failed", str(error))
        except Exception as error:
            # Boundary: a run is a background task, so a bug must end as a failed run with its
            # error in `run.json` and the events, not as an exception nobody sees.
            log.exception("run %s failed", status.id)
            status.state, status.error = "failed", f"{type(error).__name__}: {error}"
            counter.add("run_failed", status.error)
        finally:
            self._end(workspace, status)

    def _end(self, workspace: Workspace, status: RunStatus) -> None:
        """Saves the run as its task ends, and frees the slot also when the save fails."""
        if status.state != "waiting":
            status.finished = now()
        try:
            self._save(workspace, status)
        finally:
            self._active_id = None

    def _save(self, workspace: Workspace, status: RunStatus) -> None:
        status.results = sorted(
            workspace.rel(path) for path in workspace.results.iterdir() if path.is_file()
        )
        status.reads_cost_usd = self._costs.total(workspace)
        workspace.status_file.write_text(status.model_dump_json(indent=1))
