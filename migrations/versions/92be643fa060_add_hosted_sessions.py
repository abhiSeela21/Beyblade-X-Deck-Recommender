"""Add revocable hosted device sessions."""

import sqlalchemy as sa
from alembic import op

revision = "92be643fa060"
down_revision = "7db28cb4051e"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "hosted_sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column(
            "owner_id",
            sa.Uuid(),
            sa.ForeignKey("hosted_owners.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("csrf_token", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_hosted_sessions_owner_id", "hosted_sessions", ["owner_id"])
    op.create_index("ix_hosted_sessions_expires_at", "hosted_sessions", ["expires_at"])


def downgrade():
    op.drop_table("hosted_sessions")
