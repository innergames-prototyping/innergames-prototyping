"""How long the extraction still takes, from how long its rounds took in earlier runs.

Minutes per round, from the finished runs of the extraction skill's repo (19 to 23 Nov, 17
games): (20th percentile, median, 80th percentile) of 31 runs for the first two rounds; for reading
and for what comes after it, a least-squares fit on the size of the game over 36 runs, with the
10th and 90th percentile of the real time as a share of the fit: the error grows with the game.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from .models import TimeLeft

SURVEY = (1.5, 2.3, 3.8)
LAYOUT = (1.3, 2.5, 3.6)
READ_UNKNOWN = (0.2, 2.6, 5.6)
READ_FIT = (1.76, 0.041, -0.015)
"""Minutes from `read` to its output: 1.76 + 0.041 per design - 0.015 per rules region."""
READ_SPREAD = (0.61, 1.79)
AFTER_UNKNOWN = (0.7, 3.2, 5.9)
AFTER_FIT = (0.73, 0.030, 0.084)
"""Minutes from the output of `read` to the end: checking, reading again and delivering."""
AFTER_SPREAD = (0.2, 1.87)
DELIVER_SHARE = 0.2
"""The part of the time after reading that delivering takes; checking takes the rest."""
EARLIER_RUNS = 31
PACE_FROM = 0.15
"""The share of the reads done from which the reading pace says more than the earlier runs."""

Range = tuple[float, float, float]


@dataclass(frozen=True)
class Progress:
    """How far the extraction is at the moment shown."""

    round: int
    """1 to 5."""
    in_round_min: float
    designs: int
    regions: int
    reads_done: int
    """Reads that count: at most two per design, one per region."""
    reading_min: float | None
    """Minutes since the first read."""


def time_left(progress: Progress, shown: datetime) -> TimeLeft:
    """The minutes left as a range, and where that range comes from."""
    plan = _plan(progress)
    current, later = plan[progress.round - 1], plan[progress.round :]
    low = sum(low for low, _, _ in later) + max(0.0, current[0] - progress.in_round_min)
    high = sum(high for _, _, high in later) + max(0.5, current[2] - progress.in_round_min)
    basis = (
        f"How long this round took in {EARLIER_RUNS} earlier runs. "
        "Games with more pieces take longer."
    )
    is_over = progress.in_round_min > current[2]
    paced = _paced(progress, later)
    if paced is not None:
        (low, high), basis, is_over = paced, _pace_basis(progress), False
    elif is_over:
        basis = (
            "This round takes longer than in earlier runs: the AI is doing part of its work again."
        )
    return TimeLeft(
        low_min=round(low, 1),
        high_min=round(high, 1),
        ready_from=shown + timedelta(minutes=low),
        ready_to=shown + timedelta(minutes=high),
        basis=basis,
        is_over=is_over,
    )


def _plan(progress: Progress) -> list[Range]:
    is_sized = progress.designs > 0 or progress.round >= 3
    read = _fit(READ_FIT, READ_SPREAD, progress) if is_sized else READ_UNKNOWN
    after = _fit(AFTER_FIT, AFTER_SPREAD, progress) if is_sized else AFTER_UNKNOWN
    check = (
        after[0] * (1 - DELIVER_SHARE),
        after[1] * (1 - DELIVER_SHARE),
        after[2] * (1 - DELIVER_SHARE),
    )
    deliver = (after[0] * DELIVER_SHARE, after[1] * DELIVER_SHARE, after[2] * DELIVER_SHARE)
    return [SURVEY, LAYOUT, read, check, deliver]


def _fit(fit: Range, spread: tuple[float, float], progress: Progress) -> Range:
    middle = max(0.5, fit[0] + fit[1] * progress.designs + fit[2] * progress.regions)
    return (middle * spread[0], middle, middle * spread[1])


def needed_reads(progress: Progress) -> int:
    return 2 * progress.designs + progress.regions


def _paced(progress: Progress, later: list[Range]) -> tuple[float, float] | None:
    """While the readers read: the time left from their pace so far, then the later rounds."""
    needed = needed_reads(progress)
    reading = progress.reading_min
    if progress.round != 3 or not needed or reading is None or reading <= 0.5:
        return None
    share = progress.reads_done / needed
    if share < PACE_FROM or share >= 1:
        return None
    left = reading / share * (1 - share)
    return (
        left * 0.8 + sum(low for low, _, _ in later),
        left * 1.3 + sum(high for _, _, high in later),
    )


def _pace_basis(progress: Progress) -> str:
    return (
        f"The readers' pace so far ({progress.reads_done} of {needed_reads(progress)} reads in "
        f"{progress.reading_min or 0:.0f} min), then how long checking and delivering took in "
        f"{EARLIER_RUNS} earlier runs."
    )
