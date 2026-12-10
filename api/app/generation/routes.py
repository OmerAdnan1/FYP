"""Generate a first draft (a Job), and read how it covers the RFP."""

import uuid

from fastapi import APIRouter, status

from app.auth.session import CurrentUser
from app.config import ReposDir
from app.db import DbSession
from app.generation import service
from app.generation.schemas import CoverageOut
from app.jobs.schemas import JobOut

router = APIRouter(prefix="/documents", tags=["generation"])


@router.post("/{document_id}/generate", response_model=JobOut, status_code=status.HTTP_202_ACCEPTED)
def generate(
    document_id: uuid.UUID, user: CurrentUser, db: DbSession, repos_dir: ReposDir
) -> JobOut:
    """Fill the document's empty draft. Poll GET /jobs/{id}; 409 if the draft has content."""
    return service.request_generate(db, repos_dir, user, document_id)


@router.get("/{document_id}/coverage", response_model=CoverageOut)
def coverage(document_id: uuid.UUID, user: CurrentUser, db: DbSession) -> CoverageOut:
    return service.get_coverage(db, user, document_id)
