from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class RfpFile(Base):
    __tablename__ = "rfp_files"
    __table_args__ = (UniqueConstraint("org_id", "document_id", "sha256"),)
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    org_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    document_id: Mapped[UUID] = mapped_column(ForeignKey("documents.id"))
    sha256: Mapped[str] = mapped_column(String(64))
    stored_path: Mapped[str]
    size: Mapped[int]
    pages: Mapped[int | None]
    uploaded_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class RequirementSet(Base):
    __tablename__ = "requirement_sets"
    __table_args__ = (
        Index("ix_requirement_sets_org_document", "org_id", "document_id", "created_at"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    org_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    document_id: Mapped[UUID] = mapped_column(ForeignKey("documents.id"))
    rfp_file_id: Mapped[UUID] = mapped_column(ForeignKey("rfp_files.id"))
    job_id: Mapped[UUID] = mapped_column(ForeignKey("jobs.id"), unique=True)
    model: Mapped[str]
    prompt_version: Mapped[str]
    status: Mapped[str]
    notes: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RequirementRow(Base):
    __tablename__ = "requirements"
    __table_args__ = (Index("ix_requirements_org_set", "org_id", "set_id", "position"),)
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    org_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    set_id: Mapped[UUID] = mapped_column(ForeignKey("requirement_sets.id"))
    position: Mapped[int]
    status: Mapped[str]
    data: Mapped[dict] = mapped_column(JSONB)


class RequirementGroup(Base):
    __tablename__ = "requirement_groups"
    __table_args__ = (Index("ix_requirement_groups_org_set", "org_id", "set_id"),)
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    org_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    set_id: Mapped[UUID] = mapped_column(ForeignKey("requirement_sets.id"))
    name: Mapped[str]
    order: Mapped[int]


class RfpBlock(Base):
    """The coverage ledger: what happened to each block of the RFP (M6 plan D10). Ids and
    states only; the text stays in the stored file (rule 8)."""

    __tablename__ = "rfp_blocks"
    __table_args__ = (Index("ix_rfp_blocks_org_set", "org_id", "set_id", "section"),)
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    org_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    set_id: Mapped[UUID] = mapped_column(ForeignKey("requirement_sets.id"))
    section: Mapped[str] = mapped_column(String(20))  # "S3"
    block_index: Mapped[int]
    page: Mapped[int | None]
    clause: Mapped[str] = mapped_column(String(60))
    # processed, no_requirement, skipped_boilerplate, unreadable, failed
    disposition: Mapped[str] = mapped_column(String(30))


class StructureRevision(Base):
    __tablename__ = "response_structure_revisions"
    __table_args__ = (
        UniqueConstraint("org_id", "set_id", "revision", name="uq_structure_revision"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    org_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    set_id: Mapped[UUID] = mapped_column(ForeignKey("requirement_sets.id"))
    author_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    revision: Mapped[int]
    data: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
