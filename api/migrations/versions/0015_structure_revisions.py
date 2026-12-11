"""Append-only response structure edits following the requirement corrections migration."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "response_structure_revisions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("org_id", sa.Uuid(), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("set_id", sa.Uuid(), sa.ForeignKey("requirement_sets.id"), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("author_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("data", JSONB(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("org_id", "set_id", "revision", name="uq_structure_revision"),
    )
    op.execute("ALTER TABLE response_structure_revisions ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON response_structure_revisions FROM PUBLIC")
    for role in ("anon", "authenticated"):
        op.execute(f"""DO $$ BEGIN IF EXISTS (SELECT FROM pg_roles WHERE rolname='{role}') THEN
            REVOKE ALL ON response_structure_revisions FROM {role}; END IF; END $$""")


def downgrade():
    op.drop_table("response_structure_revisions")
