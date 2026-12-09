"""Review routes: anchored comments and "changes since you last reviewed"."""

import uuid

from fastapi import APIRouter, status

from app.auth.session import CurrentUser
from app.config import ReposDir
from app.db import DbSession
from app.review import service
from app.review.schemas import CommentIn, CommentOut, LastReviewedOut

router = APIRouter(tags=["review"])


@router.post(
    "/versions/{version_id}/comments",
    response_model=CommentOut,
    status_code=status.HTTP_201_CREATED,
)
def add_comment(
    version_id: uuid.UUID, body: CommentIn, user: CurrentUser, db: DbSession, repos_dir: ReposDir
) -> CommentOut:
    """Comment on exact words of a submitted (not draft) version."""
    return service.add_comment(db, repos_dir, user, version_id, body)


@router.get("/versions/{version_id}/comments", response_model=list[CommentOut])
def list_comments(
    version_id: uuid.UUID, user: CurrentUser, db: DbSession, repos_dir: ReposDir
) -> list[CommentOut]:
    return service.list_comments(db, repos_dir, user, version_id)


@router.post("/comments/{comment_id}/resolve", response_model=CommentOut)
def resolve_comment(
    comment_id: uuid.UUID, user: CurrentUser, db: DbSession, repos_dir: ReposDir
) -> CommentOut:
    return service.resolve_comment(db, repos_dir, user, comment_id)


@router.get("/versions/{version_id}/last-reviewed", response_model=LastReviewedOut)
def last_reviewed(version_id: uuid.UUID, user: CurrentUser, db: DbSession) -> LastReviewedOut:
    """The version this user last approved or returned, to compare against by default."""
    return service.last_reviewed(db, user, version_id)
