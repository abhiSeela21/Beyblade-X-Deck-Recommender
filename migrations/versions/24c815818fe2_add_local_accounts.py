"""Add local accounts and private inventory."""

import sqlalchemy as sa
from alembic import op

revision = "24c815818fe2"
down_revision = "d2e9e4522dce"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "local_accounts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(64), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(200), nullable=False),
        sa.Column("inventory_version", sa.Integer(), nullable=False),
        sa.Column("inventory_rows", sa.JSON(), nullable=False),
    )
    op.create_table(
        "local_sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column(
            "account_id",
            sa.Integer(),
            sa.ForeignKey("local_accounts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("csrf_token", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_local_sessions_expires_at", "local_sessions", ["expires_at"])


def downgrade():
    op.drop_table("local_sessions")
    op.drop_table("local_accounts")
