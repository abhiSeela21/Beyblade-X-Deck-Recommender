"""Direct operator actions for hosted registration and device sessions."""

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db import HostedOwner, HostedProject, HostedSession
from app.hosted_firebase import FIREBASE_PROJECT_ID


def open_registration(session: Session, *, project_id: str) -> None:
    """Initialize public registration for one project without overriding a pause."""
    if not FIREBASE_PROJECT_ID.fullmatch(project_id):
        raise ValueError("Invalid Firebase project ID.")
    statement = (
        insert(HostedProject)
        .values(project_id=project_id, registration_open=True)
        .on_conflict_do_update(
            index_elements=[HostedProject.project_id],
            set_={"registration_open": True},
            where=~HostedProject.registration_paused,
        )
        .returning(HostedProject.project_id)
    )
    if session.scalar(statement) is None:
        raise ValueError("Registration is paused. Resume it before opening registration.")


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
