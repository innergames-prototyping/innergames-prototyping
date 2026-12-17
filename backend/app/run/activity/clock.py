"""The moment the activity shows, and the times the run itself gives."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from ..replay import ENDED
from ..run_models import RunEvent, RunStatus
from ..run_store import now
from .models import Moment


@dataclass(frozen=True)
class Clock:
    started: datetime
    ended: datetime | None
    """When the run ended; None while it works or waits."""
    extracted: datetime | None
    """When the extraction ended: the analysis or the game model proposal began, or the run ended
    before that."""
    shown: datetime
    """The moment to show."""
    is_complete: bool
    """Nothing is left out: the moment is now, or the end of the run."""

    def shows(self, at: datetime) -> bool:
        return self.is_complete or at <= self.shown

    def within(self, at: datetime) -> datetime:
        """`at`, kept inside the extraction. A run folder that was copied has the times of the
        copy, which can be long after the run."""
        last = self.extracted or self.ended or max(self.shown, at)
        return max(self.started, min(at, last))

    @property
    def is_extracting(self) -> bool:
        """The extraction was still at work at the moment shown."""
        return self.extracted is None or not (self.is_complete or self.extracted <= self.shown)

    def moment(self) -> Moment:
        duration = (self.ended - self.started).total_seconds() if self.ended else None
        return Moment(
            started=self.started,
            shown=self.shown,
            elapsed_s=(self.shown - self.started).total_seconds(),
            duration_s=duration,
            ended=self.ended is not None and self.is_complete,
        )


def read_clock(status: RunStatus, events: list[RunEvent], elapsed_s: float | None) -> Clock:
    """The run now, or with `elapsed_s` the ended run that many seconds after its start, on the
    same clock as `replay.py`. Raises `ValueError` for `elapsed_s` on a run that has not ended."""
    ended = status.finished if status.state in ENDED else None
    if elapsed_s is not None and ended is None:
        raise ValueError(f"run {status.id} is {status.state}")
    shown, is_complete = ended or now(), True
    if elapsed_s is not None and ended is not None:
        # Compared in seconds: a replay of "everything" can ask for more than a timedelta holds.
        is_complete = elapsed_s >= (ended - status.started).total_seconds()
        shown = ended if is_complete else status.started + timedelta(seconds=elapsed_s)
    return Clock(status.started, ended, _extracted(status, events, ended), shown, is_complete)


def _extracted(
    status: RunStatus, events: list[RunEvent], ended: datetime | None
) -> datetime | None:
    if status.source_run is not None:
        return status.started
    after = (event.at for event in events if _follows_extraction(event))
    return next(after, ended)


def _follows_extraction(event: RunEvent) -> bool:
    return event.phase == "analysis" or event.kind in ("step_started", "checkpoint_reached")
