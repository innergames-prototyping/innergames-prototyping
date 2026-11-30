"""What every read target needs: the run's workspace and config, the reader and the limits."""

from dataclasses import dataclass

from .models import ExtractionConfig
from .queue import ReadLimits
from .reader import Reader
from .workspace import Workspace


@dataclass(frozen=True)
class ReadSetup:
    """The run a read target reads for, and how it reads."""

    workspace: Workspace
    config: ExtractionConfig
    reader: Reader
    limits: ReadLimits
