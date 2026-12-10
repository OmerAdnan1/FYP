"""Meeting routes. The organization always comes from the session (AGENTS.md rule 1)."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.auth.session import CurrentUser
from app.db import DbSession
from app.jobs.schemas import JobOut
from app.meetings import jobs as meeting_jobs
from app.meetings import service
from app.meetings.fireflies import FakeFirefliesClient, FirefliesClient, get_fireflies_client
from quorum_contracts.meetings import FirefliesMeeting, MeetingImportRequest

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
