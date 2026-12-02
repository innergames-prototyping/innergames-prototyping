"""Types of the files in a run folder that the backend writes and reads again."""

from typing import TypedDict

from ..json_types import JsonObject


class CostRecord(TypedDict, total=False):
    """The part of a reader call file or `work/proposal.json` that the cost reads."""

    cost_usd: float


class AnalysisRequestFile(TypedDict, total=False):
    """`<run>/analysis_request.json`: the designer numbers of a run that has an analysis."""

    timings: JsonObject | None
    focus: JsonObject | None
