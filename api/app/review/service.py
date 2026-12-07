"""Review: comments anchored to exact words, and the version a reviewer last decided on."""

import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.models import User
from app.auth.session import SessionUser
from app.documents import git_store, layout
from app.errors import Conflict, InvalidInput, NotFound
from app.review.models import ReviewComment
from app.review.schemas import CommentIn, CommentOut, LastReviewedOut
from app.versions import service as versions
from app.versions.models import DocumentVersion, VersionEvent
from app.versions.workflow import VersionState

DECISION_EVENTS = ("approve", "return_for_changes")


def add_comment(
    db: Session, repos_dir: Path, user: SessionUser, version_id: uuid.UUID, body: CommentIn
) -> CommentOut:
    content = versions.content_of(db, repos_dir, user, version_id)  # 404 for other orgs
    if content.version.state == VersionState.DRAFT:
        raise Conflict("Comments go on a submitted version. Submit the draft first.")
    source = _section_text(content, body.section_key)
    if source is None:
        raise NotFound("Section not found.")
    quote = _quote(source, body.start, body.end)
    if quote is None:
        raise InvalidInput("The comment must point at words inside the section.")

    comment = ReviewComment(
        org_id=user.org_id,
        version_id=content.version.id,
        section_key=body.section_key,
        start=body.start,
        end=body.end,
        text=body.text,
        author_id=user.id,
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return _to_out(comment, quote, _name(db, user.id))


def list_comments(
    db: Session, repos_dir: Path, user: SessionUser, version_id: uuid.UUID
) -> list[CommentOut]:
    content = versions.content_of(db, repos_dir, user, version_id)
    comments = db.scalars(
        select(ReviewComment)
        .where(ReviewComment.org_id == user.org_id, ReviewComment.version_id == version_id)
        .order_by(ReviewComment.created_at, ReviewComment.id)
    ).all()
    files = git_store.read_files(content.path, content.sha) if comments else {}
    names = _names(db, user.org_id, {comment.author_id for comment in comments})
    result = []
    for comment in comments:
        source = files.get(layout.section_path(comment.section_key), b"").decode()
        quote = _quote(source, comment.start, comment.end) or ""
        result.append(_to_out(comment, quote, names.get(comment.author_id, "")))
    return result


def resolve_comment(
    db: Session, repos_dir: Path, user: SessionUser, comment_id: uuid.UUID
) -> CommentOut:
    comment = db.scalar(
        select(ReviewComment).where(
            ReviewComment.id == comment_id, ReviewComment.org_id == user.org_id
        )
    )
    if comment is None:
        raise NotFound("Comment not found.")
    if comment.resolved_at is None:
        comment.resolved_by = user.id
        comment.resolved_at = datetime.now(UTC)
        db.commit()
    content = versions.content_of(db, repos_dir, user, comment.version_id)
    source = _section_text(content, comment.section_key) or ""
    quote = _quote(source, comment.start, comment.end) or ""
    return _to_out(comment, quote, _name(db, comment.author_id))


def last_reviewed(db: Session, user: SessionUser, version_id: uuid.UUID) -> LastReviewedOut:
    """The other version of this document that this user most recently approved or returned."""
    version = db.scalar(
        select(DocumentVersion).where(
            DocumentVersion.id == version_id, DocumentVersion.org_id == user.org_id
        )
    )
    if version is None:
        raise NotFound("Version not found.")
    reviewed = db.scalar(
        select(DocumentVersion)
        .join(VersionEvent, VersionEvent.version_id == DocumentVersion.id)
        .where(
            DocumentVersion.org_id == user.org_id,
            VersionEvent.org_id == user.org_id,
            DocumentVersion.document_id == version.document_id,
            DocumentVersion.id != version.id,
            VersionEvent.user_id == user.id,
            VersionEvent.event.in_(DECISION_EVENTS),
        )
        .order_by(VersionEvent.created_at.desc())
        .limit(1)
    )
    if reviewed is None:
        return LastReviewedOut(version_id=None, number=None)
    return LastReviewedOut(version_id=reviewed.id, number=reviewed.number)


def _section_text(content: versions.Content, key: str) -> str | None:
    data = git_store.read_files(content.path, content.sha).get(layout.section_path(key))
    return None if data is None else data.decode()


def _quote(source: str, start: int, end: int) -> str | None:
    """The words between two positions counted in UTF-16 code units, as the browser counts.
    None if the positions are outside the text or split a character."""
    units = source.encode("utf-16-le")
    if not 0 <= start < end <= len(units) // 2:
        return None
    try:
        return units[start * 2 : end * 2].decode("utf-16-le")
    except UnicodeDecodeError:
        return None


def _name(db: Session, user_id: uuid.UUID) -> str:
    return db.scalar(select(User.name).where(User.id == user_id)) or ""


def _names(db: Session, org_id: uuid.UUID, user_ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
    if not user_ids:
        return {}
    rows = db.execute(
        select(User.id, User.name).where(User.org_id == org_id, User.id.in_(user_ids))
    )
    return {row.id: row.name for row in rows}


def _to_out(comment: ReviewComment, quote: str, author_name: str) -> CommentOut:
    return CommentOut(
        id=comment.id,
        version_id=comment.version_id,
        section_key=comment.section_key,
        start=comment.start,
        end=comment.end,
        quote=quote,
        text=comment.text,
        author_id=comment.author_id,
        author_name=author_name,
        created_at=comment.created_at,
        resolved=comment.resolved_at is not None,
    )
