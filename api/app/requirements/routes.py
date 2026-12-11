from uuid import UUID

from fastapi import APIRouter, HTTPException, UploadFile

from app.auth.session import CurrentUser
from app.db import DbSession
from app.jobs.schemas import JobOut
from app.requirements import sections, service
from quorum_engine.requirements.document import MAX_BYTES

router = APIRouter(prefix="/documents", tags=["requirements"])


@router.post("/{document_id}/rfp", status_code=202, response_model=JobOut)
def upload(document_id: UUID, file: UploadFile, user: CurrentUser, db: DbSession):
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "rfp_too_large")
    return service.upload(db, user, document_id, data)


@router.get("/{document_id}/requirements")
def requirements(document_id: UUID, user: CurrentUser, db: DbSession) -> dict:
    return service.get_requirements(db, user, document_id)


@router.post(
    "/{document_id}/rfp/sections/{section_id}/include", status_code=202, response_model=JobOut
)
def include_section(document_id: UUID, section_id: str, user: CurrentUser, db: DbSession) -> JobOut:
    """Extract a section triage skipped. 409 if it was not skipped. Poll GET /jobs/{id}."""
    return sections.request_include(db, user, document_id, section_id)
