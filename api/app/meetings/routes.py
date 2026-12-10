"""Meeting routes. The organization always comes from the session (AGENTS.md rule 1)."""

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from pydantic import AwareDatetime

from app.auth.session import CurrentUser
from app.db import DbSession
from app.jobs.schemas import JobOut
from app.meetings import jobs as meeting_jobs
from app.meetings import service, upload
from app.meetings.fireflies import FakeFirefliesClient, FirefliesClient, get_fireflies_client
from quorum_contracts.meetings import (
    FirefliesMeeting,
    MeetingDetail,
    MeetingImported,
    MeetingImportRequest,
    MeetingSummary,
)

router = APIRouter(prefix="/meetings", tags=["meetings"])


def fireflies_client() -> FirefliesClient | FakeFirefliesClient:
    """The Fireflies client for this request: the fake one when USE_FAKES=true."""
    return get_fireflies_client()


FirefliesSource = Annotated[FirefliesClient | FakeFirefliesClient, Depends(fireflies_client)]


@router.get("/fireflies", response_model=list[FirefliesMeeting])
def list_fireflies_meetings(
    user: CurrentUser, db: DbSession, client: FirefliesSource
) -> list[FirefliesMeeting]:
    """The "Sync now" list: finished Fireflies meetings this org hasn't imported yet."""
    return service.list_new_fireflies_meetings(db, user, client)


@router.post("/import", response_model=JobOut, status_code=status.HTTP_202_ACCEPTED)
def import_fireflies_meeting(
    body: MeetingImportRequest, user: CurrentUser, db: DbSession
) -> JobOut:
    """Import one Fireflies meeting with its counterpart. Poll GET /jobs/{id} for the meeting."""
    return meeting_jobs.request_import(db, user, body)


@router.post("/upload", response_model=MeetingImported, status_code=status.HTTP_201_CREATED)
def upload_meeting(
    file: Annotated[UploadFile, File()],
    counterpart_id: Annotated[uuid.UUID, Form()],
    user: CurrentUser,
    db: DbSession,
    response: Response,
    held_at: Annotated[AwareDatetime | None, Form()] = None,
) -> MeetingImported:
    """Upload a .vtt or .srt transcript with its counterpart. 200 when this file was already
    uploaded; 422 with a `code` when the file can't be used. `held_at` defaults to now."""
    # Read one byte past the limit, so an oversized file is refused without reading it all.
    data = file.file.read(upload.MAX_UPLOAD_BYTES + 1)
    result = upload.upload_transcript(
        db,
        user,
        counterpart_id=counterpart_id,
        filename=file.filename,
        data=data,
        held_at=held_at or datetime.now(UTC),
    )
    if result.already_imported:
        response.status_code = status.HTTP_200_OK
    return MeetingImported(meeting_id=result.meeting_id, already_imported=result.already_imported)


@router.get("", response_model=list[MeetingSummary])
def list_meetings(user: CurrentUser, db: DbSession) -> list[MeetingSummary]:
    """This organization's meetings, the most recently held first."""
    return service.list_meetings(db, user)


@router.get("/{meeting_id}", response_model=MeetingDetail)
def get_meeting(meeting_id: uuid.UUID, user: CurrentUser, db: DbSession) -> MeetingDetail:
    """One meeting with its current transcript. 404 for another organization's meeting."""
    return service.get_meeting(db, user, meeting_id)
