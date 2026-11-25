"""Scaffolding for the progress views: replays a recorded skill folder into a run, at its pace.

With INNERGAMES_REPLAY set to a finished skill folder (a run's `work/skill/`, or a job folder of
the old backend), every upload replays that folder instead of starting Claude: its files appear in
the order of their mtimes and its `claude.jsonl` lines in the order of their timestamps (each
stamped with the time it is replayed),
INNERGAMES_REPLAY_SPEED times as fast (default 20). The run, its events and its progress are then
as the API gives them for a real run, without paying for one. The game model proposal is skipped.

Remove this file and its two lines in `app/main.py` when the views are settled.
"""

import asyncio
import json
import os
import shutil
from datetime import UTC, datetime
from pathlib import Path

from . import skill
from .runs import AgentFunction

MAX_PAUSE_SECONDS = 2.0
NOT_REPLAYED = {".claude", "claude.jsonl", "claude.err", "simulation"}


def options() -> dict:
    """`RunManager` arguments: none without INNERGAMES_REPLAY."""
    source = os.environ.get("INNERGAMES_REPLAY")
    if not source:
        return {}
    speed = float(os.environ.get("INNERGAMES_REPLAY_SPEED", "20"))
    return {"agent": agent(Path(source), speed), "propose": _no_proposal}


async def _no_proposal(ws, reader) -> None:
    return None


def agent(source: Path, speed: float) -> AgentFunction:
    async def replay(ws, settings, reader, limits, on_event):
        workdir = skill.prepare(ws)
        result, last = None, None
        with (workdir / "claude.jsonl").open("ab") as log:
            for at, path, line in _timeline(source):
                if last is not None:
                    await asyncio.sleep(min((at - last) / speed, MAX_PAUSE_SECONDS))
                last = at
                if path:
                    target = workdir / path.relative_to(source)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(path, target)
                else:
                    event = json.loads(line)
                    if "timestamp" in event:
                        event["timestamp"] = datetime.now(UTC).isoformat()
                    log.write(json.dumps(event, separators=(",", ":")).encode() + b"\n")
                    log.flush()
                    result = skill.report(event, on_event) or result
        return skill.deliver(ws, 0, result, on_event)

    return replay


def _timeline(source: Path) -> list[tuple[float, Path | None, bytes]]:
    steps: list[tuple[float, int, Path | None, bytes]] = []
    for path in source.rglob("*"):
        rel = path.relative_to(source)
        top_level_pdf = len(rel.parts) == 1 and path.suffix.lower() == ".pdf"
        if path.is_file() and rel.parts[0] not in NOT_REPLAYED and not top_level_pdf:
            steps.append((path.stat().st_mtime, len(steps), path, b""))
    start = min((s[0] for s in steps), default=0.0)
    at = start
    for line in (source / "claude.jsonl").open("rb"):
        stamp = json.loads(line).get("timestamp")
        if stamp:
            at = datetime.fromisoformat(stamp).timestamp()
        steps.append((at, len(steps), None, line))
    return [(at, path, line) for at, _, path, line in sorted(steps, key=lambda s: (s[0], s[1]))]
