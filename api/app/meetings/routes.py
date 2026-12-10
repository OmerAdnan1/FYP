"""Meeting routes. The organization always comes from the session (AGENTS.md rule 1)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.auth.session import CurrentUser
from app.db import DbSession
from app.meetings import service
from app.meetings.fireflies import FakeFirefliesClient, FirefliesClient, get_fireflies_client
from quorum_contracts.meetings import FirefliesMeeting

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
