"""Public metadata table for manually published evidence refreshes."""

import sqlalchemy as sa
from alembic import op

revision = "c8d4e9a1f2b3"
down_revision = "2fa70c682ed1"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "published_refreshes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source", sa.String(40), nullable=False),
        sa.Column("manifest_sha256", sa.String(64), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("eligible_events", sa.Integer(), nullable=False),
        sa.Column("eligible_observations", sa.Integer(), nullable=False),
        sa.Column("broader_events", sa.Integer(), nullable=False),
        sa.Column("broader_observations", sa.Integer(), nullable=False),
        sa.Column("first_event_date", sa.String(10), nullable=True),
        sa.Column("last_event_date", sa.String(10), nullable=True),
        sa.Column("coverage_note", sa.String(500), nullable=True),
        sa.UniqueConstraint("manifest_sha256"),
    )


def downgrade():
    op.drop_table("published_refreshes")
