"""Allow operators to pause new hosted registrations independently of admission."""

import sqlalchemy as sa
from alembic import op

revision = "2c80114fd6a2"
down_revision = "b728a70c1d2e"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "hosted_projects",
        sa.Column("registration_paused", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade():
    op.drop_column("hosted_projects", "registration_paused")
