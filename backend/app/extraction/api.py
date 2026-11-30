"""HTTP API of the extraction: start a run with uploaded files, follow it, fetch its files.

The `RunManager` lives in `request.app.state.runs` (set in `app/main.py`).
"""

import json
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.datastructures import UploadFile as FormFile

from ..analysis.kit import AnalysisError
from ..analysis.session import Steering
from ..json_types import JsonObject
from .replay import ReplayFrame, frame
from .run_models import (
    AnalysisRequest,
    Checkpoint,
    CheckpointASteering,
    RunBusyError,
    RunEvent,
    RunNotFoundError,
    RunNotWaitingError,
    RunStatus,
)
from .runs import RunManager
from .workspace import ExtractionError

router = APIRouter(prefix="/api/extractions", tags=["extractions"])
runs_router = APIRouter(prefix="/api/runs", tags=["runs"])

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg"}


def _runs(request: Request) -> RunManager:
    return request.app.state.runs


def _not_found(run_id: str) -> HTTPException:
    return HTTPException(404, f"no extraction {run_id!r}")


def refused_files(uploads: list[tuple[str, bytes]]) -> list[str]:
    """The names of the uploads that are not a PDF (starting with `%PDF-`), png or jpg."""
    refused = []
    for name, data in uploads:
        suffix = Path(name).suffix.lower()
        is_pdf = suffix == ".pdf" and data.startswith(b"%PDF-")
        if not is_pdf and suffix not in IMAGE_SUFFIXES:
            refused.append(name)
    return refused


@router.post("", status_code=201)
async def start_extraction(request: Request, files: list[UploadFile]) -> RunStatus:
    uploads = [(Path(upload.filename or "").name, await upload.read()) for upload in files]
    if refused := refused_files(uploads):
        raise HTTPException(
            400, f"Only PDF (a real PDF), PNG and JPG files are accepted. Refused: {refused}"
        )
    try:
        return _runs(request).start(dict(uploads))
    except RunBusyError as error:
        raise HTTPException(409, str(error)) from error
    except ExtractionError as error:
        raise HTTPException(400, str(error)) from error


@router.get("")
async def list_extractions(request: Request) -> list[RunStatus]:
    return _runs(request).list_runs()


@router.get("/{run_id}")
async def get_extraction(request: Request, run_id: str) -> RunStatus:
    try:
        return _runs(request).get(run_id)
    except RunNotFoundError as error:
        raise _not_found(run_id) from error


@router.get("/{run_id}/events")
async def get_events(
    request: Request, run_id: str, after: Annotated[int, Query(ge=0)] = 0
) -> list[RunEvent]:
    try:
        return _runs(request).events(run_id, after)
    except RunNotFoundError as error:
        raise _not_found(run_id) from error


@router.get("/{run_id}/files/{path:path}")
async def get_file(request: Request, run_id: str, path: str) -> FileResponse:
    try:
        file = _runs(request).workspace(run_id).resolve(path)
    except RunNotFoundError as error:
        raise _not_found(run_id) from error
    except ExtractionError as error:
        raise HTTPException(404, f"no file {path!r}") from error
    if not file.is_file():
        raise HTTPException(404, f"no file {path!r}")
    return FileResponse(file)


@router.post("/{run_id}/cancel")
async def cancel_extraction(request: Request, run_id: str) -> RunStatus:
    try:
        return _runs(request).cancel(run_id)
    except RunNotFoundError as error:
        raise _not_found(run_id) from error


class AnalysisStart(BaseModel):
    source_run: str
    timings: JsonObject | None = None
    focus: JsonObject | None = None
    verify: list[Checkpoint] = []


class CheckpointBBody(BaseModel):
    timings: JsonObject | None = None
    focus: JsonObject | None = None
    answers: list[str] = []
    note: str = ""


def _designer_json(name: str, text: str | None) -> JsonObject | None:
    if text is None:
        return None
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise HTTPException(422, f"{name} is not valid JSON") from error
    if not isinstance(data, dict):
        raise HTTPException(422, f"{name} must be a JSON object")
    return data


@runs_router.post("", status_code=201)
async def start_run(
    request: Request,
    files: list[UploadFile],
    timings: Annotated[str | None, Form()] = None,
    focus: Annotated[str | None, Form()] = None,
    verify: Annotated[list[Checkpoint] | None, Form()] = None,
) -> RunStatus:
    """Starts one run: extraction, then analysis."""
    analysis = AnalysisRequest(_designer_json("timings", timings), _designer_json("focus", focus))
    uploads = [(Path(upload.filename or "").name, await upload.read()) for upload in files]
    if refused := refused_files(uploads):
        raise HTTPException(
            400, f"Only PDF (a real PDF), PNG and JPG files are accepted. Refused: {refused}"
        )
    try:
        return _runs(request).start(dict(uploads), analysis, verify)
    except RunBusyError as error:
        raise HTTPException(409, str(error)) from error
    except AnalysisError as error:
        raise HTTPException(422, str(error)) from error
    except ExtractionError as error:
        raise HTTPException(400, str(error)) from error


@runs_router.post("/analysis", status_code=201)
async def start_analysis(request: Request, body: AnalysisStart) -> RunStatus:
    """Starts a run that does only the analysis, on an earlier run's extraction results."""
    try:
        return _runs(request).start_analysis(
            body.source_run, AnalysisRequest(body.timings, body.focus), body.verify
        )
    except RunNotFoundError as error:
        raise _not_found(body.source_run) from error
    except RunBusyError as error:
        raise HTTPException(409, str(error)) from error
    except AnalysisError as error:
        raise HTTPException(422, str(error)) from error


async def _steering(request: Request) -> CheckpointASteering | Steering | None:
    """Empty body: approve. Multipart: replaced files (A). JSON: numbers, answers, note (B)."""
    content_type = request.headers.get("content-type", "")
    if content_type.startswith("multipart/form-data"):
        form = await request.form()
        rules, components = form.get("rules"), form.get("components")
        if not isinstance(rules, FormFile) and not isinstance(components, FormFile):
            raise HTTPException(422, "send a rules or components file")
        return CheckpointASteering(
            await rules.read() if isinstance(rules, FormFile) else None,
            await components.read() if isinstance(components, FormFile) else None,
        )
    raw = await request.body()
    if not raw.strip():
        return None
    try:
        body = CheckpointBBody.model_validate_json(raw)
    except ValueError as error:
        raise HTTPException(422, "the body does not match the checkpoint B format") from error
    return Steering(body.timings, body.focus, tuple(body.answers), body.note)


@runs_router.post("/{run_id}/continue")
async def continue_run(request: Request, run_id: str) -> RunStatus:
    """Empty body approves the checkpoint; a body steers the run."""
    steering = await _steering(request)
    try:
        return _runs(request).continue_run(run_id, steering)
    except RunNotFoundError as error:
        raise _not_found(run_id) from error
    except (RunBusyError, RunNotWaitingError) as error:
        raise HTTPException(409, str(error)) from error
    except AnalysisError as error:
        raise HTTPException(422, str(error)) from error


@runs_router.get("/{run_id}/replay")
async def replay_run(
    request: Request, run_id: str, elapsed_s: Annotated[float, Query(ge=0)] = 0
) -> ReplayFrame:
    """The finished run as it was `elapsed_s` seconds after its start."""
    runs = _runs(request)
    try:
        return frame(runs.get(run_id), runs.events(run_id), elapsed_s)
    except RunNotFoundError as error:
        raise _not_found(run_id) from error
    except ValueError as error:
        raise HTTPException(409, str(error)) from error


runs_router.add_api_route("", list_extractions, methods=["GET"])
runs_router.add_api_route("/{run_id}", get_extraction, methods=["GET"])
runs_router.add_api_route("/{run_id}/events", get_events, methods=["GET"])
runs_router.add_api_route("/{run_id}/files/{path:path}", get_file, methods=["GET"])
runs_router.add_api_route("/{run_id}/cancel", cancel_extraction, methods=["POST"])
