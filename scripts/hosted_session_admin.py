"""Direct operator action for an existing hosted owner."""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db import HostedOwner, HostedSession


def revoke_all(session: Session, *, project_id: str, uid: str) -> int:
    """Delete all devices for one exact identity in the operator's transaction."""
    owner = session.scalar(
        select(HostedOwner.id).where(HostedOwner.project_id == project_id, HostedOwner.uid == uid)
    )
    if owner is None:
        raise ValueError("Hosted owner not found.")
    return session.execute(delete(HostedSession).where(HostedSession.owner_id == owner)).rowcount
