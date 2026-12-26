"""Shared minute counters for hosted traffic."""

import sqlalchemy as sa
from alembic import op

revision = "53c763014eaa"
down_revision = "2c80114fd6a2"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "hosted_traffic",
        sa.Column("category", sa.String(24), primary_key=True),
        sa.Column("visitor", sa.String(64), primary_key=True),
        sa.Column("minute", sa.Integer(), nullable=False),
        sa.Column("requests", sa.Integer(), nullable=False),
    )


def downgrade():
    op.drop_table("hosted_traffic")
