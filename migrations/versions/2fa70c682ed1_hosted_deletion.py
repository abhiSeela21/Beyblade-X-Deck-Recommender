"""Atomically remove a hosted owner and leave a minimal restore marker."""

import sqlalchemy as sa
from alembic import op

revision = "2fa70c682ed1"
down_revision = "53c763014eaa"
branch_labels = None
depends_on = None


def deletion_function(schema="public"):
    # The runtime cannot delete arbitrary accounts or edit restore markers.
    return f"""
        CREATE FUNCTION delete_hosted_account(target uuid, device text, project text)
        RETURNS boolean LANGUAGE sql SECURITY DEFINER
        SET search_path = pg_catalog, {schema}, pg_temp
        AS $$
            WITH removed AS (
                DELETE FROM hosted_owners AS owner
                USING hosted_sessions AS login
                WHERE owner.id = target AND owner.project_id = project
                  AND login.owner_id = owner.id AND login.token_hash = device
                  AND login.expires_at > clock_timestamp()
                RETURNING owner.id
            ), recorded AS (
                INSERT INTO hosted_deletions (owner_id)
                SELECT id FROM removed RETURNING owner_id
            )
            SELECT EXISTS (SELECT 1 FROM recorded)
        $$
    """


def upgrade():
    op.create_table(
        "hosted_deletions",
        sa.Column("owner_id", sa.Uuid(), primary_key=True),
        sa.Column(
            "deleted_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.execute(deletion_function())
    op.execute("REVOKE ALL ON FUNCTION delete_hosted_account(uuid, text, text) FROM PUBLIC")


def downgrade():
    op.execute("DROP FUNCTION delete_hosted_account(uuid, text, text)")
    op.drop_table("hosted_deletions")
