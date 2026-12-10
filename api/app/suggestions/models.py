"""One row per proposed change (M10 plan, Data). The text columns hold document text in
the database, which is allowed; it never goes into logs (rule 8). Rows stay after a
decision as a record of what the author accepted or rejected (rule 9).
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

# pending → ready | failed | stale (the Job); ready → accepted | rejected | stale (the author)
STATES = ("pending", "ready", "failed", "stale", "accepted", "rejected")


class Suggestion(Base):
    __tablename__ = "suggestions"
    __table_args__ = (
        Index("ix_suggestions_org_id_version_id", "org_id", "version_id"),
        Index("ix_suggestions_request_id", "request_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("document_versions.id", ondelete="CASCADE")
    )
    request_id: Mapped[uuid.UUID]  # the proposals made by one prompt
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    section_key: Mapped[str] = mapped_column(String(10))
    scope: Mapped[str] = mapped_column(String(10))  # passage or section
    instruction: Mapped[str] = mapped_column(Text)
    original: Mapped[str] = mapped_column(Text)
    proposed: Mapped[str | None] = mapped_column(Text)
    claims: Mapped[list | None] = mapped_column(JSONB)  # contract §4.5 claim objects
    state: Mapped[str] = mapped_column(String(10))
    failure_code: Mapped[str | None] = mapped_column(String(40))
    commit_sha: Mapped[str | None] = mapped_column(String(40))  # the suggestion commit
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
