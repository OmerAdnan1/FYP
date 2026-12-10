"""Versions of a document and what happened to them. Git holds the content; these rows
hold the workflow and point at Git by SHA and tag."""

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class DocumentVersion(Base):
    __tablename__ = "document_versions"
    __table_args__ = (
        UniqueConstraint("document_id", "number", name="uq_document_versions_number"),
        Index("ix_document_versions_org_id_document_id", "org_id", "document_id"),
        # At most one draft and one approved version per document.
        Index(
            "uq_document_versions_one_draft",
            "document_id",
            unique=True,
            postgresql_where=text("state = 'draft'"),
        ),
        Index(
            "uq_document_versions_one_approved",
            "document_id",
            unique=True,
            postgresql_where=text("state = 'approved'"),
        ),
        CheckConstraint(
            "state in ('draft', 'submitted', 'approved', 'returned', 'superseded')",
            name="document_versions_state_valid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    number: Mapped[int]
    state: Mapped[str] = mapped_column(String(20))
    head_sha: Mapped[str | None] = mapped_column(String(40))  # draft only: last known head
    commit_sha: Mapped[str | None] = mapped_column(String(40))  # set on submit, never changed
    tag: Mapped[str | None] = mapped_column(String(20))  # "v1", set on submit
    based_on_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("document_versions.id"))
    author_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class VersionEvent(Base):
    """One row per workflow move: created, submitted, approved, returned, superseded."""

    __tablename__ = "version_events"
    __table_args__ = (Index("ix_version_events_org_id_version_id", "org_id", "version_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("document_versions.id", ondelete="CASCADE")
    )
    event: Mapped[str] = mapped_column(String(30))
    from_state: Mapped[str | None] = mapped_column(String(20))
    to_state: Mapped[str] = mapped_column(String(20))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class EditEvent(Base):
    """One row per commit on a draft, so edits can be listed without opening Git."""

    __tablename__ = "edit_events"
    __table_args__ = (Index("ix_edit_events_org_id_version_id", "org_id", "version_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("document_versions.id", ondelete="CASCADE")
    )
    commit_sha: Mapped[str] = mapped_column(String(40))
    # create, edit, order, asset, input, ai, suggestion
    kind: Mapped[str] = mapped_column(String(20))
    section_key: Mapped[str | None] = mapped_column(String(20))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
