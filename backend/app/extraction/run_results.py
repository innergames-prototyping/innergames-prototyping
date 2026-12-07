"""The results of a run as typed JSON, for the result endpoints of the run API.

Each response model has a `schema_version`. Raise it when a response changes in a way a client
must adapt to. The headline follows the kit's `00e_template_headline.json` (`headline_v2`); a
null in the template is `None` here.
"""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .components_file import ComponentsFile

ANALYSIS_OUT = "analysis/out"
HEADLINE_FILE = f"{ANALYSIS_OUT}/headline.json"
DURATION_TABLE_FILE = f"{ANALYSIS_OUT}/D03_duration_table.json"
COMPONENTS_FILE = "results/components.json"


class ResultNotReadyError(Exception):
    """The run has not written the file yet."""


class ResultInvalidError(Exception):
    """The file exists but does not match its model."""


type Ci95 = list[float | None] | None
"""A 95% interval `[low, high]`; null where the statistic has none."""


class RunResult(BaseModel):
    """What every result response starts with."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    schema_version: Literal[1] = 1
    run_id: str


class Interval(BaseModel):
    mean: float | None
    ci95: Ci95


class Share(BaseModel):
    share: float | None
    ci95: Ci95


class Targets(BaseModel):
    basis: str
    """`play` or `session`."""
    tolerance_pct: float | None
    min_by_player_count: dict[str, float]


class HeadlineDurationRow(BaseModel):
    event_type: str
    category: str
    low_s: float | None
    typical_s: float | None
    high_s: float | None
    value_source: str
    """`provided`, `inferred` or `assumed`."""
    tag: str
    """`C` verified, `L` inference, `G` guess."""


class ScaleFactors(BaseModel):
    low: float
    typical: float
    high: float


class ObservedSession(BaseModel):
    player_count: int | None
    observed_play_min: float | None
    simulated_median_play_min: float | None
    ratio: float | None


class HeadlineTimings(BaseModel):
    timings_file: str | None
    categories_provided: list[str]
    categories_inferred: list[str]
    categories_assumed: list[str]
    scale_factors: ScaleFactors
    assumed_share_of_play_time: float | None
    sessions: list[ObservedSession]


class Percentiles(BaseModel):
    p10: float | None
    median: float | None
    p90: float | None


class PlayMinutes(Percentiles):
    mean: float | None


class PlayMinutesByClock(BaseModel):
    typical: PlayMinutes
    sampled: PlayMinutes
    low_median: float | None
    high_median: float | None


class ClockShares(BaseModel):
    typical: float | None
    sampled: float | None


class Playtime(BaseModel):
    player_count: int | None
    engine_version: str
    n_games: int | None
    play_min: PlayMinutesByClock
    session_min_typical_median: float | None
    round_min_typical_mean: float | None
    turn_min_typical_mean: float | None
    rounds_played_median: float | None
    turns_played_median: float | None
    p_play_exceeds_target: ClockShares
    p_play_within_tolerance: ClockShares
    p_play_below_tolerance: ClockShares
    verdict: str
    """`short`, `on_target` or `long`."""


class SeatWinShare(BaseModel):
    seat: int
    share: float | None
    ci95: Ci95
    fair: float | None


class RoleWinShare(BaseModel):
    role: str
    share: float | None
    ci95: Ci95
    fair: float | None


class Outcome(BaseModel):
    player_count: int | None
    engine_version: str
    n_games: int | None
    mode: str
    """`competitive`, `cooperative` or `no_winner`."""
    team_success_share: Share
    score_per_player_mean: float | None
    winning_score_median: float | None
    tie_share: float | None
    players_with_zero_score_per_game_mean: float | None
    players_reaching_zero_lives_per_game_mean: float | None
    win_share_by_seat: list[SeatWinShare]
    win_share_by_role: list[RoleWinShare]


class FocusOption(BaseModel):
    option: str
    outcome: float | None
    ci95: Ci95
    use_per_player_turn: float | None
    idle_share: float | None


class FocusByPlayerCount(BaseModel):
    player_count: int | None
    options: list[FocusOption]
    spread: float | None


class FocusItem(BaseModel):
    name: str
    category: str
    chosen_by: str
    """`input` (from `01_focus.json`) or `run`."""
    reason: str
    outcome_metric: str
    by_player_count: list[FocusByPlayerCount]


class SingleGame(BaseModel):
    seed: int | None
    play_min_typical: float | None
    batch_play_min_typical: Percentiles
    representative: bool | None
    reason: str


class BeforeAfter(BaseModel):
    before: float | None
    after: float | None


class SelfAudit(BaseModel):
    engine_before: str
    engine_after: str
    gaps_found: int | None
    gaps_fixed: int | None
    gaps_unfixed: int | None
    rerun_play_min_typical_median: BeforeAfter


class Interpretation(BaseModel):
    id: str
    topic: str
    reading: str
    tag: str
    tested_arm_ids: list[str]


class Arm(BaseModel):
    arm_id: str
    arm_kind: str
    """`strategy` or `reading`."""
    description: str
    reading_id: str | None
    focal: str
    n_pairs: int | None
    engine_version: str
    score_diff: Interval
    win_diff_pp: Interval | None
    opponent_score_diff: Interval
    playtime_diff_min: Interval
    significant: bool | None


class DesignerQuestion(BaseModel):
    rank: int
    question: str
    measured_difference: str
    source_arm_ids: list[str]


class Untested(BaseModel):
    item: str
    reason: str


class Headline(BaseModel):
    """`analysis/out/headline.json`, the key aggregates of the analysis."""

    schema_: Literal["headline_v2"] = Field(alias="schema")
    game: str
    rulebook_file: str
    player_counts: list[int]
    targets: Targets
    headline_clock: str
    engine_version_final: str
    games_executed: int | None
    duration_table: list[HeadlineDurationRow]
    timings: HeadlineTimings
    playtime: list[Playtime]
    outcome: list[Outcome]
    focus_items: list[FocusItem]
    d4_single_game: SingleGame
    d7_audit: SelfAudit
    interpretations: list[Interpretation]
    d8_arms: list[Arm]
    designer_questions: list[DesignerQuestion]
    untested: list[Untested]


class HeadlineResult(RunResult):
    headline: Headline


class ComponentsResult(RunResult):
    components: ComponentsFile
    """`results/components.json`, after checkpoint A with the person's replacement."""


class DesignerQuestionsResult(RunResult):
    questions: list[DesignerQuestion]
    """At most five, in rank order: the D10 questions as `headline.json` holds them."""


class AssumedDurations(BaseModel):
    low_s: float
    typical_s: float
    high_s: float


class DurationTableRow(BaseModel):
    id: str
    category: str
    per: str
    in_play: bool
    low_s: float
    typical_s: float
    high_s: float
    value_source: Literal["provided", "inferred", "assumed"]
    assumed: AssumedDurations
    """The run's own estimate, also when a provided value replaced it."""
    note: str | None


class DurationTable(BaseModel):
    """`analysis/out/D03_duration_table.json`, written before checkpoint B."""

    schema_: Literal["duration_table_v1"] = Field(alias="schema")
    timings_file: str | None
    rows: list[DurationTableRow]
    scale_factors: ScaleFactors


class MissingNumbersResult(RunResult):
    """The durations no designer number gave: what `01_timings.json` can still supply (D11)."""

    rows: list[DurationTableRow]
    """The rows of the duration table that are `assumed` or `inferred`."""
    scale_factors: ScaleFactors
    timings_file: str | None


def _read[M: BaseModel](path: Path, model: type[M]) -> M:
    if not path.is_file():
        raise ResultNotReadyError(path.name)
    try:
        return model.model_validate_json(path.read_bytes())
    except ValidationError as error:
        raise ResultInvalidError(f"{path.name} does not match {model.__name__}: {error}") from error


def headline(run_id: str, run_folder: Path) -> HeadlineResult:
    return HeadlineResult(run_id=run_id, headline=_read(run_folder / HEADLINE_FILE, Headline))


def components(run_id: str, run_folder: Path) -> ComponentsResult:
    return ComponentsResult(
        run_id=run_id, components=_read(run_folder / COMPONENTS_FILE, ComponentsFile)
    )


def designer_questions(run_id: str, run_folder: Path) -> DesignerQuestionsResult:
    questions = _read(run_folder / HEADLINE_FILE, Headline).designer_questions
    return DesignerQuestionsResult(run_id=run_id, questions=questions)


def missing_numbers(run_id: str, run_folder: Path) -> MissingNumbersResult:
    table = _read(run_folder / DURATION_TABLE_FILE, DurationTable)
    return MissingNumbersResult(
        run_id=run_id,
        rows=[row for row in table.rows if row.value_source != "provided"],
        scale_factors=table.scale_factors,
        timings_file=table.timings_file,
    )
