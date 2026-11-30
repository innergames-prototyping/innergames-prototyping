"""Runs many independent reads at once until every target is settled.

A target is one thing to read: a design, a rules region. It decides itself how many more reads
it needs from the reads it has. When a read finishes, its target is asked again right away, and
its follow-up reads go to the front of the queue. So a design is done as soon as its own reads
agree, instead of waiting for the slowest read of a round.
"""

import asyncio
import logging
from abc import ABC, abstractmethod
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

log = logging.getLogger(__name__)

Read = Callable[[], Awaitable[None]]
"""One read. It stores its own result on its target."""

MAX_FAILURES = 2


@dataclass(frozen=True)
class ReadLimits:
    min_reads: int = 2
    max_reads: int = 5
    parallel: int = 12


class ReadTarget(ABC):
    """Something that is read until its reads agree."""

    def __init__(self) -> None:
        self.busy = 0
        self.failures = 0

    @abstractmethod
    def next_reads(self) -> list[Read]:
        """The reads still needed now; [] when the target is settled."""


def _next_reads(target: ReadTarget) -> list[tuple[ReadTarget, Read]]:
    """The reads a target needs now, marked as busy on it. None while it is busy or gave up."""
    if target.busy or target.failures >= MAX_FAILURES:
        return []
    reads = target.next_reads()
    target.busy += len(reads)
    return [(target, read) for read in reads]


def _record_result(task: asyncio.Task[None], target: ReadTarget) -> None:
    """Marks a finished read as no longer busy, and counts it on its target when it failed."""
    target.busy -= 1
    try:
        task.result()
    except Exception:
        # Boundary: one failed read must not stop a run of hundreds. The error goes to the log,
        # the target counts it and gives up after MAX_FAILURES, and the others go on.
        log.exception("read failed")
        target.failures += 1


async def run_reads(targets: list[ReadTarget], parallel: int) -> None:
    """Runs the reads of every target, `parallel` at a time, until no target needs more."""
    pending: deque[tuple[ReadTarget, Read]] = deque()
    for target in targets:
        pending.extend(_next_reads(target))

    running: dict[asyncio.Task[None], ReadTarget] = {}
    try:
        while pending or running:
            while pending and len(running) < parallel:
                target, read = pending.popleft()
                running[asyncio.ensure_future(read())] = target
            done, _ = await asyncio.wait(running, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                target = running.pop(task)
                _record_result(task, target)
                pending.extendleft(reversed(_next_reads(target)))
    finally:
        for task in running:
            task.cancel()
