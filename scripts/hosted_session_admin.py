"""Direct operator action for an existing hosted owner."""

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.db import HostedOwner, HostedProject, HostedSession


def set_registration_paused(session: Session, *, project_id: str, paused: bool) -> None:
    """Pause new mappings only. The operator owns the transaction."""
    result = session.execute(
        update(HostedProject)
        .where(HostedProject.project_id == project_id)
        .values(registration_paused=paused)
    )
    if result.rowcount != 1:
        raise ValueError("Hosted project not found.")


def revoke_all(session: Session, *, project_id: str, uid: str) -> int:
    """Delete all devices for one exact identity in the operator's transaction."""
    owner = session.scalar(
        select(HostedOwner.id).where(HostedOwner.project_id == project_id, HostedOwner.uid == uid)
    )
    if owner is None:
        raise ValueError("Hosted owner not found.")
    return session.execute(delete(HostedSession).where(HostedSession.owner_id == owner)).rowcount
