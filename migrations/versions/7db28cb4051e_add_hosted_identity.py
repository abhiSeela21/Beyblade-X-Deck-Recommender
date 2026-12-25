"""Add hosted project admission and Firebase owner mappings."""

import sqlalchemy as sa
from alembic import op

revision = "7db28cb4051e"
down_revision = "24c815818fe2"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "hosted_projects",
        sa.Column("project_id", sa.String(30), primary_key=True),
        sa.Column("registration_open", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_table(
        "hosted_owners",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "project_id", sa.String(30), sa.ForeignKey("hosted_projects.project_id"), nullable=False
        ),
        sa.Column("uid", sa.String(128), nullable=False),
        sa.Column("accepted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("suspended", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.UniqueConstraint("project_id", "uid"),
        sa.CheckConstraint("length(uid) > 0", name="hosted_uid_nonempty"),
    )


def downgrade():
    op.drop_table("hosted_owners")
    op.drop_table("hosted_projects")
