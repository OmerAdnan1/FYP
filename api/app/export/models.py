"""Finished exports. One row per rendered file; the file itself lives on disk."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class RenderOutput(Base):
    __tablename__ = "render_outputs"
    __table_args__ = (
        # The cache key: the same commit, template, format, state and renderer is never
        # rendered twice.
        UniqueConstraint(
            "org_id",
            "commit_sha",
            "template_ref",
            "format",
            "state",
            "renderer_version",
            name="uq_render_outputs_key",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("document_versions.id", ondelete="CASCADE")
    )
    commit_sha: Mapped[str] = mapped_column(String(40))
    template_ref: Mapped[str] = mapped_column(String(100))
    format: Mapped[str] = mapped_column(String(10))  # docx, pdf
    state: Mapped[str] = mapped_column(String(20))  # the version's state, which sets the stamp
    size_bytes: Mapped[int]
    # What rendered it, like "q1.11.9-x3fa21c0d-r1" (quarto.renderer_version). Rows from
    # before migration 0006 say "legacy", so they are never a cache hit again.
    renderer_version: Mapped[str] = mapped_column(String(64))
    duration_ms: Mapped[int]  # how long the render that stored it took
    last_served_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # downloads
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
