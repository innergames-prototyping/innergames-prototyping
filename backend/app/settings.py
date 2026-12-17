"""Backend settings, read from environment variables.

| Variable                     | Default         | What it sets                                  |
| ---------------------------- | --------------- | --------------------------------------------- |
| `INNERGAMES_DATA_DIR`        | `~/.innergames` | Folder with one subfolder per extraction run  |
| `INNERGAMES_AGENT_MODEL`     | `opus`          | Model of the extraction skill's orchestrator  |
| `INNERGAMES_READER_MODEL`    | `haiku`         | Model of the game model proposal              |
| `INNERGAMES_ANALYSIS_MODEL`  | `claude-opus-5-5` | Model of the analysis session |
| `INNERGAMES_SUPERVISOR_MODEL` | `sonnet`       | Model of the Supervisor session (effort medium) |
| `INNERGAMES_RECORD_SESSIONS_DIR` | not set (off) | Folder for recorded message streams |

How the app reaches Claude: with `ANTHROPIC_API_KEY` set, Claude Code uses that key.
Without it, Claude Code uses the login of the local Claude Code installation.
"""

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    agent_model: str
    reader_model: str
    analysis_model: str = "claude-opus-5-5"
    supervisor_model: str = "sonnet"
    record_sessions_dir: Path | None = None
    """Where every session and reader call records its message stream; None records nothing.
    `claude.py` reads it from the environment at the start of each session, so a `Settings` given
    to the app does not change it."""

    @property
    def runs_dir(self) -> Path:
        return self.data_dir / "runs"


def load_settings() -> Settings:
    return Settings(
        data_dir=Path(os.environ.get("INNERGAMES_DATA_DIR", "~/.innergames")).expanduser(),
        agent_model=os.environ.get("INNERGAMES_AGENT_MODEL", "opus"),
        reader_model=os.environ.get("INNERGAMES_READER_MODEL", "haiku"),
        analysis_model=os.environ.get("INNERGAMES_ANALYSIS_MODEL", "claude-opus-5-5"),
        supervisor_model=os.environ.get("INNERGAMES_SUPERVISOR_MODEL", "sonnet"),
        record_sessions_dir=_optional_dir(os.environ.get("INNERGAMES_RECORD_SESSIONS_DIR", "")),
    )


def _optional_dir(value: str) -> Path | None:
    return Path(value).expanduser() if value else None
