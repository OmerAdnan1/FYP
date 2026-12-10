"""meetings content hash

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-10 18:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0011"
down_revision: str | Sequence[str] | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # Not null with no default: no meetings exist outside development databases yet.
    op.add_column("meetings", sa.Column("content_hash", sa.String(length=64), nullable=False))
    op.create_index(
        "ix_meetings_org_id_content_hash", "meetings", ["org_id", "content_hash"], unique=False
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_meetings_org_id_content_hash", table_name="meetings")
    op.drop_column("meetings", "content_hash")
