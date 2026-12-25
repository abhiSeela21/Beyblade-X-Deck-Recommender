"""Hosted quotas shared by workers through short PostgreSQL transactions."""

from hashlib import sha256
from ipaddress import ip_address, ip_network

from fastapi import HTTPException, Request
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db import HostedTraffic

# Provisional per-minute ceilings (visitor, service). Tune after the load rehearsal.
LIMITS = {
    "exchange": (20, 100),
    "csv": (10, 60),
    "recommendations": (6, 30),
    "backup": (20, 100),
    "edits": (60, 300),
}
LOCK_NAMESPACE = 0x44534354


def trusted_proxies(value):
    if not value:
        return ()
    try:
        networks = tuple(ip_network(item.strip()) for item in value.split(","))
        if any(network.prefixlen == 0 for network in networks):
            raise ValueError
        return networks
    except ValueError:
        raise ValueError("DECK_SCOUT_TRUSTED_PROXIES requires specific proxy CIDRs.") from None


def visitor_address(request: Request):
    peer = request.client.host if request.client else ""
    try:
        address = ip_address(peer)
    except ValueError:
        return "unknown"
    if any(address in network for network in request.app.state.trusted_proxies):
        # Only enable for an ingress that replaces the first hop with the actual client.
        forwarded = request.headers.getlist("x-forwarded-for")
        if len(forwarded) != 1 or request.headers.getlist("x-forwarded-proto") != ["https"]:
            raise HTTPException(400, "Invalid proxy headers.")
        try:
            address = ip_address(forwarded[0].split(",")[0].strip())
        except ValueError:
            raise HTTPException(400, "Invalid proxy headers.") from None
    if address.version == 6:
        if address.ipv4_mapped:
            return str(address.ipv4_mapped)
        return str(ip_network(f"{address}/64", strict=False))
    return str(address)


def retry_after(seconds):
    return HTTPException(
        429,
        f"Too many requests. Try again in {seconds} seconds.",
        headers={"Retry-After": str(seconds)},
    )


def database_seconds(session: Session):
    return int(session.scalar(select(func.extract("epoch", func.clock_timestamp()))))


def charge(session: Session, category: str, address: str):
    """Serialize just the counters. No lock survives the quota transaction."""
    per_visitor, total = LIMITS[category]
    session.execute(select(func.pg_advisory_xact_lock(LOCK_NAMESPACE, func.hashtext(category))))
    minute, elapsed = divmod(database_seconds(session), 60)
    visitor = sha256(f"{minute}:{address}".encode()).hexdigest()
    counters = dict(
        session.execute(
            select(HostedTraffic.visitor, HostedTraffic.requests).where(
                HostedTraffic.category == category, HostedTraffic.minute == minute
            )
        ).all()
    )
    if counters.get(visitor, 0) >= per_visitor or sum(counters.values()) >= total:
        raise retry_after(60 - elapsed)
    if not counters:
        session.execute(delete(HostedTraffic).where(HostedTraffic.category == category))
    statement = insert(HostedTraffic).values(
        category=category, visitor=visitor, minute=minute, requests=1
    )
    session.execute(
        statement.on_conflict_do_update(
            index_elements=["category", "visitor"], set_={"requests": HostedTraffic.requests + 1}
        )
    )


def admit(request: Request, category: str):
    with Session(request.app.state.database_engine) as session, session.begin():
        charge(session, category, visitor_address(request))


def reserve_optimizer(session: Session):
    # Keep this transaction open until the synchronous search finishes or raises.
    if not session.scalar(select(func.pg_try_advisory_xact_lock(LOCK_NAMESPACE, 0))):
        raise retry_after(3)
