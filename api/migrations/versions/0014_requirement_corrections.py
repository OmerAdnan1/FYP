"""requirement corrections: who made each row, and a revision per set (#41)

Rows are append-only: a correction adds rows (created_by = the author) and marks the old
ones superseded. Rows from the extraction have no created_by, which is how "Show
original" finds them. `revision` goes up with every correction, so a write that names an
older revision gets a 409.

It also turns on row-level security (no policies) for every M6 table, which 0012 and 0013
missed: Supabase serves the public schema over its REST API, and RLS closes that door
(docs/contract.md). The API connects as the table owner and is not affected.

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-11 13:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | Sequence[str] | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

M6_TABLES = ("rfp_files", "requirement_sets", "requirements", "requirement_groups", "rfp_blocks")


def upgrade() -> None:
    op.add_column("requirements", sa.Column("created_by", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_requirements_created_by", "requirements", "users", ["created_by"], ["id"]
    )
    op.add_column(
        "requirements",
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.add_column(
        "requirement_sets",
        sa.Column("revision", sa.Integer(), server_default="0", nullable=False),
    )
    for table in M6_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    for table in M6_TABLES:
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
    op.drop_column("requirement_sets", "revision")
    op.drop_column("requirements", "created_at")
    op.drop_constraint("fk_requirements_created_by", "requirements", type_="foreignkey")
    op.drop_column("requirements", "created_by")
