"""rfp_blocks: the M6 coverage ledger (#36)

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-11 12:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: str | Sequence[str] | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "rfp_blocks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("set_id", sa.Uuid(), nullable=False),
        sa.Column("section", sa.String(length=20), nullable=False),
        sa.Column("block_index", sa.Integer(), nullable=False),
        sa.Column("page", sa.Integer(), nullable=True),
        sa.Column("clause", sa.String(length=60), nullable=False),
        sa.Column("disposition", sa.String(length=30), nullable=False),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"]),
        sa.ForeignKeyConstraint(["set_id"], ["requirement_sets.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_rfp_blocks_org_set", "rfp_blocks", ["org_id", "set_id", "section"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_rfp_blocks_org_set", table_name="rfp_blocks")
    op.drop_table("rfp_blocks")
