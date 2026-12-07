"""Background work: one row per Job (render, generate, …). The worker runs them."""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

MAX_ATTEMPTS = 3  # report rule 7


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        Index("ix_jobs_org_id_id", "org_id", "id"),
        # The worker's query: queued jobs that are due, oldest first.
        Index("ix_jobs_queued", "run_after", postgresql_where=text("state = 'queued'")),
        CheckConstraint(
            "state in ('queued', 'running', 'succeeded', 'failed')", name="jobs_state_valid"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(40))  # render, generate, …
    payload: Mapped[dict] = mapped_column(JSONB)  # ids and options only, never text
    state: Mapped[str] = mapped_column(String(20), server_default="queued")
    attempts: Mapped[int] = mapped_column(server_default="0")
    error_code: Mapped[str | None] = mapped_column(String(60))  # short code, never text
    result: Mapped[dict | None] = mapped_column(JSONB)  # ids only
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    run_after: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
