"""Ask for a change to a draft, see the proposals, and accept or reject each one (M10)."""

import uuid

from fastapi import APIRouter, status

from app.auth.session import CurrentUser
from app.config import ReposDir
from app.db import DbSession
from app.suggestions import service
from app.suggestions.schemas import AcceptOut, SuggestIn, SuggestionOut, SuggestOut

router = APIRouter(tags=["suggestions"])


@router.post(
    "/versions/{version_id}/suggestions",
    response_model=SuggestOut,
    status_code=status.HTTP_202_ACCEPTED,
)
def ask(
    version_id: uuid.UUID, body: SuggestIn, user: CurrentUser, db: DbSession, repos_dir: ReposDir
) -> SuggestOut:
    """Queue a `suggest` Job; poll GET /jobs/{id}, then list the proposals. Changes nothing
    in the document."""
    return service.request_suggestions(db, repos_dir, user, version_id, body)


@router.get("/versions/{version_id}/suggestions", response_model=list[SuggestionOut])
def list_suggestions(
    version_id: uuid.UUID, user: CurrentUser, db: DbSession, request_id: uuid.UUID | None = None
) -> list[SuggestionOut]:
    return service.list_suggestions(db, user, version_id, request_id)


@router.post("/suggestions/{suggestion_id}/accept", response_model=AcceptOut)
def accept(
    suggestion_id: uuid.UUID, user: CurrentUser, db: DbSession, repos_dir: ReposDir
) -> AcceptOut:
    """One `suggestion` commit; 409 `suggestion_stale` if the text has changed since."""
    return service.accept(db, repos_dir, user, suggestion_id)


@router.post("/suggestions/{suggestion_id}/reject", response_model=SuggestionOut)
def reject(suggestion_id: uuid.UUID, user: CurrentUser, db: DbSession) -> SuggestionOut:
    return service.reject(db, user, suggestion_id)
