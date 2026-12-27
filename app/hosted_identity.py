"""Resolve verified Firebase identities inside the caller's database transaction."""

from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import literal, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db import HostedOwner, HostedProject


def resolve_hosted_owner(
    session: Session, *, configured_project: str, project_id: str, uid: str
) -> UUID:
    """Use server configuration and verified claims only. Never accept a client owner ID."""
    denied = HTTPException(403, "Account access denied.")
    if (
        not project_id
        or project_id != configured_project
        or not isinstance(uid, str)
        or not 1 <= len(uid) <= 128
        or "\x00" in uid
    ):
        raise denied

    identity = (HostedOwner.project_id == project_id, HostedOwner.uid == uid)
    access = (
        select(
            HostedOwner.id,
            HostedOwner.accepted,
            HostedOwner.suspended,
            HostedProject.registration_open,
        )
        .join(HostedProject)
        .where(*identity)
    )
    owner = session.execute(access).one_or_none()
    if owner is None:
        # A competing insert may win. Read its status in a fresh statement at READ COMMITTED.
        eligible = select(literal(uuid4()), HostedProject.project_id, literal(uid)).where(
            HostedProject.project_id == project_id,
            HostedProject.registration_open,
            ~HostedProject.registration_paused,
        )
        session.execute(
            insert(HostedOwner)
            .from_select(["id", "project_id", "uid"], eligible)
            .on_conflict_do_nothing(index_elements=["project_id", "uid"])
        )
        owner = session.execute(access).one_or_none()

    if owner is None or owner.suspended or not (owner.accepted or owner.registration_open):
        raise denied
    return owner.id
