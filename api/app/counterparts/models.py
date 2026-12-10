"""Counterparts: external organizations that meetings and documents concern (Table 4.23).

Shared by the Meeting and Documentation modules. Each one belongs to exactly one organization.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Counterpart(Base):
    __tablename__ = "counterparts"
    __table_args__ = (
        # One name per organization; the index it creates starts with org_id (rule 1).
        UniqueConstraint("org_id", "name", name="uq_counterparts_org_id_name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(200))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))  # empty: seed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
