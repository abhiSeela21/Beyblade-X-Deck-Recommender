"""Direct operator action for an existing hosted owner."""

from datetime import timedelta
from secrets import token_urlsafe

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.db import HostedOwner, HostedProject, HostedSession, HostedSignInApproval, utcnow
from app.hosted_sessions import token_hash


def issue_sign_in_approval(session: Session, *, project_id: str, uid: str) -> str:
    """Issue only after an operator verifies eligibility for this identity."""
    if not uid or len(uid) > 128 or "\x00" in uid:
        raise ValueError("Invalid Firebase UID.")
    if session.get(HostedProject, project_id) is None:
        raise ValueError("Hosted project not found.")
    code = token_urlsafe(32)
    session.add(
        HostedSignInApproval(
            code_hash=token_hash(code),
            project_id=project_id,
            uid_hash=token_hash(uid),
            expires_at=utcnow() + timedelta(minutes=15),
        )
    )
    return code


def withdraw_sign_in_approval(session: Session, *, project_id: str, uid: str) -> None:
    """Cancel pending sign-ins and suspend existing access in one transaction."""
    session.execute(
        delete(HostedSignInApproval).where(
            HostedSignInApproval.project_id == project_id,
            HostedSignInApproval.uid_hash == token_hash(uid),
        )
    )
    owner = session.scalar(
        update(HostedOwner)
        .where(HostedOwner.project_id == project_id, HostedOwner.uid == uid)
        .values(suspended=True)
        .returning(HostedOwner.id)
    )
    if owner is not None:
        session.execute(delete(HostedSession).where(HostedSession.owner_id == owner))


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
