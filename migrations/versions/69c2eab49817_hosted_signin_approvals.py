"""One-use approvals for hosted sign-in."""

import sqlalchemy as sa
from alembic import op

revision = "69c2eab49817"
down_revision = "2fa70c682ed1"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "hosted_signin_approvals",
        sa.Column("code_hash", sa.String(64), primary_key=True),
        sa.Column(
            "project_id", sa.String(30), sa.ForeignKey("hosted_projects.project_id"), nullable=False
        ),
        sa.Column("uid_hash", sa.String(64), nullable=False),
        sa.Column("challenge_hash", sa.String(64), unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_hosted_signin_approvals_expires_at", "hosted_signin_approvals", ["expires_at"]
    )


def downgrade():
    op.drop_table("hosted_signin_approvals")
