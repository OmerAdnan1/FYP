"""One row per Generate run: what made the draft and how well it covers the RFP (plan D12,
D13). Ids, names, numbers and states only, never document text, prompts or output (rule 8).
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class GenerationRun(Base):
    __tablename__ = "generation_runs"
    __table_args__ = (
        Index("ix_generation_runs_org_id_document_id", "org_id", "document_id"),
        # One run per Job: a retried Job finds its own run instead of drafting twice.
        UniqueConstraint("job_id", name="uq_generation_runs_job_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("document_versions.id", ondelete="CASCADE")
    )
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    head_sha: Mapped[str | None] = mapped_column(String(40))  # the ai commit
    model: Mapped[str] = mapped_column(String(100))  # "fake" under USE_FAKES
    prompt_version: Mapped[str] = mapped_column(String(20))  # hash of the prompt files
    outline_ref: Mapped[str] = mapped_column(String(60))  # e.g. "alpha-tender@v1"
    sections: Mapped[int]
    stubbed_sections: Mapped[int]  # sections that failed validation twice
    regenerations: Mapped[int]  # claim rewrites across all sections
    model_calls: Mapped[int]
    prompt_tokens: Mapped[int]
    completion_tokens: Mapped[int]
    duration_ms: Mapped[int]
    evidence_ids: Mapped[list] = mapped_column(JSONB)  # every passage given to a writer
    # [{requirement_id, state, section_key}] in RFP order, and the counts per state.
    coverage: Mapped[list] = mapped_column(JSONB)
    coverage_counts: Mapped[dict] = mapped_column(JSONB)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
