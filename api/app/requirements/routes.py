from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response, UploadFile

from app.auth.session import CurrentUser
from app.db import DbSession
from app.jobs.schemas import JobOut
from app.requirements import sections, service, structure_edits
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


@router.get("/{document_id}/rfp/pages/{page}", response_class=Response)
def rfp_page(
    document_id: UUID,
    page: int,
    user: CurrentUser,
    db: DbSession,
    box: Annotated[str | None, Query(pattern=r"^-?[\d.]+(,-?[\d.]+){3}$")] = None,
) -> Response:
    """The RFP page as a PNG; `box=x0,y0,x1,y1` (PDF points) draws the clause's box."""
    rect = tuple(float(value) for value in box.split(",")) if box else None
    png = service.page_image(db, user, document_id, page, rect)
    # Private: the page is organization data, so no shared caches.
    return Response(png, media_type="image/png", headers={"Cache-Control": "private, max-age=300"})


@router.get("/{document_id}/response-structure")
def response_structure(
    document_id: UUID,
    user: CurrentUser,
    db: DbSession,
    view: Literal["current", "original"] = "current",
) -> dict:
    service.get_document(db, user, document_id)
    item = service.latest_set(db, user, document_id)
    if item is None:
        raise HTTPException(404, "No extracted RFP")
    return service.stored_structure(db, user, item, original=view == "original")


@router.put("/{document_id}/response-structure")
def save_structure(
    document_id: UUID, change: structure_edits.Edit, user: CurrentUser, db: DbSession
):
    return structure_edits.save(db, user, document_id, change)
