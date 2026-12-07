"""Export routes: ask for a Word or PDF file (a Job), then download it."""

import uuid
from typing import Literal

from fastapi import APIRouter, status
from fastapi.responses import FileResponse

from app.auth.session import CurrentUser
from app.config import ReposDir
from app.db import DbSession
from app.export import service
from app.jobs.schemas import JobOut

router = APIRouter(tags=["export"])


@router.post(
    "/versions/{version_id}/render",
    response_model=JobOut,
    status_code=status.HTTP_202_ACCEPTED,
)
def request_render(
    version_id: uuid.UUID,
    format: Literal["docx", "pdf"],
    user: CurrentUser,
    db: DbSession,
    repos_dir: ReposDir,
) -> JobOut:
    """Queue an export. Poll GET /jobs/{id}; when it succeeds, its result names the file."""
    return service.request_render(db, repos_dir, user, version_id, to=format)


@router.get("/render-outputs/{output_id}/file", response_class=FileResponse)
def download(output_id: uuid.UUID, user: CurrentUser, db: DbSession) -> FileResponse:
    path, name, media_type = service.get_output_file(db, user, output_id)
    return FileResponse(path, media_type=media_type, filename=name)
