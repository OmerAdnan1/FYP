"""render outputs: renderer version, render time and last download

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-09

The renderer version joins the cache key (ADR-0009), so a change to Quorum's render code,
its Quarto extension or Quarto itself renders again instead of serving the old look.
Existing rows get "legacy" (never a cache hit again: they re-render once) and a render
time of 0 (unknown).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0006"
down_revision: str | Sequence[str] | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_KEY = ["org_id", "commit_sha", "template_ref", "format", "state"]


def upgrade() -> None:
    """Upgrade schema."""
    # The server defaults fill existing rows, then go: new rows always set both values.
    op.add_column(
        "render_outputs",
        sa.Column(
            "renderer_version", sa.String(length=64), nullable=False, server_default="legacy"
        ),
    )
    op.add_column(
        "render_outputs",
        sa.Column("duration_ms", sa.Integer(), nullable=False, server_default="0"),
    )
    op.alter_column("render_outputs", "renderer_version", server_default=None)
    op.alter_column("render_outputs", "duration_ms", server_default=None)
    op.add_column(
        "render_outputs", sa.Column("last_served_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.drop_constraint("uq_render_outputs_key", "render_outputs", type_="unique")
    op.create_unique_constraint(
        "uq_render_outputs_key", "render_outputs", [*OLD_KEY, "renderer_version"]
    )


def downgrade() -> None:
    """Downgrade schema."""
    # Without the renderer version, rows of the same file from different renderers would
    # clash with the old key: keep one (the newest) of each.
    op.execute(
        """
        DELETE FROM render_outputs AS older
        USING render_outputs AS newer
        WHERE older.org_id = newer.org_id
          AND older.commit_sha = newer.commit_sha
          AND older.template_ref = newer.template_ref
          AND older.format = newer.format
          AND older.state = newer.state
          AND (older.created_at, older.id) < (newer.created_at, newer.id)
        """
    )
    op.drop_constraint("uq_render_outputs_key", "render_outputs", type_="unique")
    op.create_unique_constraint("uq_render_outputs_key", "render_outputs", OLD_KEY)
    op.drop_column("render_outputs", "last_served_at")
    op.drop_column("render_outputs", "duration_ms")
    op.drop_column("render_outputs", "renderer_version")
