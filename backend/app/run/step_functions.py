"""The functions behind the Steps of a run, in one value: `RunManager` and `RunSteps` take it, and
tests replace a function with a fake."""

from dataclasses import dataclass

from ..analysis.repair import fix_analysis
from ..analysis.session import analyse_results, resume_analysis
from ..extraction.proposal import propose_model
from ..extraction.skill import run_skill
from .step_types import (
    AnalysisFunction,
    FixFunction,
    ProposeFunction,
    ResumeFunction,
    SkillFunction,
)
from .supervisor import SuperviseFunction, supervise


@dataclass(frozen=True)
class StepFunctions:
    """The functions behind the Steps of a run and the Supervisor at the step boundary."""

    skill: SkillFunction = run_skill
    propose: ProposeFunction = propose_model
    analyse: AnalysisFunction = analyse_results
    """The first analysis round."""
    resume: ResumeFunction = resume_analysis
    """The analysis round after checkpoint B."""
    fix: FixFunction = fix_analysis
    """A repair round, and the retry of an analysis round."""
    supervise: SuperviseFunction = supervise


STEP_FUNCTIONS = StepFunctions()
"""The real functions."""
