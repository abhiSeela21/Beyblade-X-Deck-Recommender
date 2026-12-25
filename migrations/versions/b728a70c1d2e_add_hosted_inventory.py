"""Add private inventory to hosted owners."""

import sqlalchemy as sa
from alembic import op

revision = "b728a70c1d2e"
down_revision = "92be643fa060"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "hosted_owners",
        sa.Column("inventory_version", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "hosted_owners", sa.Column("inventory_rows", sa.JSON(), nullable=False, server_default="[]")
    )


def downgrade():
    op.drop_column("hosted_owners", "inventory_rows")
    op.drop_column("hosted_owners", "inventory_version")
