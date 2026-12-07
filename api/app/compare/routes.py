"""Compare route: what changed between two versions of a document."""

import uuid

from fastapi import APIRouter

from app.auth.session import CurrentUser
from app.compare import service
from app.compare.schemas import CompareOut
from app.config import ReposDir
from app.db import DbSession

router = APIRouter(tags=["compare"])


@router.get("/versions/{before_id}/compare/{after_id}", response_model=CompareOut)
def compare_versions(
    before_id: uuid.UUID,
    after_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    repos_dir: ReposDir,
) -> CompareOut:
    """Sections added, removed, moved, renamed and edited from `before_id` to `after_id`."""
    return service.compare_versions(db, repos_dir, user, before_id, after_id)
