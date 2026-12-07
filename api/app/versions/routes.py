"""Version routes: read, save a section, order sections, upload a picture, submit, decide,
new draft."""

import uuid
from typing import Annotated

from fastapi import APIRouter, File, Form, Path, Response, UploadFile, status

from app.auth.session import CurrentUser
from app.config import ReposDir
from app.db import DbSession
from app.documents.images import MAX_BYTES
from app.documents.layout import INPUT_KEY_PATTERN
from app.versions import service
from app.versions.schemas import (
    AssetOut,
    CommitOut,
    DecisionIn,
    InputIn,
    OrderIn,
    SaveSectionIn,
    Sha,
    SubmitIn,
    VersionOut,
)

router = APIRouter(prefix="/versions", tags=["versions"])


@router.get("/{version_id}", response_model=VersionOut)
def get_version(
    version_id: uuid.UUID, user: CurrentUser, db: DbSession, repos_dir: ReposDir
) -> VersionOut:
    return service.get_version(db, repos_dir, user, version_id)


@router.get("/{version_id}/history", response_model=list[CommitOut])
def history(
    version_id: uuid.UUID, user: CurrentUser, db: DbSession, repos_dir: ReposDir
) -> list[CommitOut]:
    return service.history(db, repos_dir, user, version_id)


@router.put("/{version_id}/sections/{key}", response_model=VersionOut)
def save_section(
    version_id: uuid.UUID,
    key: str,
    body: SaveSectionIn,
    user: CurrentUser,
    db: DbSession,
    repos_dir: ReposDir,
) -> VersionOut:
    return service.save_section(
        db,
        repos_dir,
        user,
        version_id,
        key=key,
        content=body.content,
        expected_head=body.expected_head,
    )


@router.put("/{version_id}/inputs/{key}", response_model=VersionOut)
def set_input(
    version_id: uuid.UUID,
    key: Annotated[str, Path(pattern=INPUT_KEY_PATTERN)],
    body: InputIn,
    user: CurrentUser,
    db: DbSession,
    repos_dir: ReposDir,
) -> VersionOut:
    """A person supplies the current value of a price, date or quantity (rule 4)."""
    return service.set_input(db, repos_dir, user, version_id, key=key, body=body)


@router.put("/{version_id}/order", response_model=VersionOut)
def set_order(
    version_id: uuid.UUID, body: OrderIn, user: CurrentUser, db: DbSession, repos_dir: ReposDir
) -> VersionOut:
    return service.set_order(
        db, repos_dir, user, version_id, items=body.sections, expected_head=body.expected_head
    )


@router.post("/{version_id}/assets", response_model=AssetOut, status_code=status.HTTP_201_CREATED)
def upload_asset(
    version_id: uuid.UUID,
    file: Annotated[UploadFile, File()],
    expected_head: Annotated[Sha, Form()],
    user: CurrentUser,
    db: DbSession,
    repos_dir: ReposDir,
) -> AssetOut:
    # Read one byte past the limit, so an oversized file is refused without reading it all.
    data = file.file.read(MAX_BYTES + 1)
    return service.upload_asset(
        db, repos_dir, user, version_id, data=data, expected_head=expected_head
    )


@router.get("/{version_id}/assets/{name}", response_class=Response)
def read_asset(
    version_id: uuid.UUID, name: str, user: CurrentUser, db: DbSession, repos_dir: ReposDir
) -> Response:
    data, media_type = service.read_asset(db, repos_dir, user, version_id, name)
    # The name is a hash of the content, so the bytes never change. "private": the browser
    # may keep it, shared caches may not (it needs a login).
    return Response(
        data,
        media_type=media_type,
        headers={
            "Cache-Control": "private, max-age=31536000, immutable",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/{version_id}/submit", response_model=VersionOut)
def submit(
    version_id: uuid.UUID, body: SubmitIn, user: CurrentUser, db: DbSession, repos_dir: ReposDir
) -> VersionOut:
    return service.submit(db, repos_dir, user, version_id, expected_head=body.expected_head)


@router.post("/{version_id}/decision", response_model=VersionOut)
def decide(
    version_id: uuid.UUID, body: DecisionIn, user: CurrentUser, db: DbSession, repos_dir: ReposDir
) -> VersionOut:
    return service.decide(db, repos_dir, user, version_id, decision=body.decision)


@router.post(
    "/{version_id}/new-draft", response_model=VersionOut, status_code=status.HTTP_201_CREATED
)
def new_draft(
    version_id: uuid.UUID, user: CurrentUser, db: DbSession, repos_dir: ReposDir
) -> VersionOut:
    return service.new_draft(db, repos_dir, user, version_id)
