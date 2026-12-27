"""Versioned private inventory for hosted owners."""

from collections import Counter, defaultdict
from typing import Literal

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.accounts import InventoryUpdate, QuantityUpdate, version_rows
from app.db import Alias, HostedOwner, HostedSession, PartRecord, utcnow
from app.domain.models import normalize
from app.hosted_http import INVENTORY_LIMIT
from app.hosted_sessions import COOKIE, require_account_session
from app.hosted_traffic import admit


class BackupRow(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    kind: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=250)
    quantity: int = Field(ge=0, le=99)
    unresolved: bool = False


class AccountBackup(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    format: Literal["deck-scout-account-inventory"]
    version: int = Field(ge=1, le=1)
    rows: list[BackupRow] = Field(max_length=10_000)


def preview_rows(session, rows):
    """Resolve physical identities in bulk and quarantine every collision."""
    canonical = {}
    candidates = defaultdict(set)
    for part in session.scalars(select(PartRecord)):
        canonical[part.kind, part.name] = part.id
        candidates[part.kind, part.normalized_name].add(part.id)
    for kind, name, part_id in session.execute(
        select(Alias.kind, Alias.normalized_name, Alias.part_id)
    ):
        candidates[kind, name].add(part_id)
    matches = []
    for row in rows:
        if not row.kind.strip() or not row.name.strip() or "\x00" in row.kind + row.name:
            raise HTTPException(422, "Inventory rows need a valid kind and name.")
        match = None
        if not row.unresolved:
            match = canonical.get((row.kind, row.name))
            normal = normalize(row.name)
            options = candidates.get((row.kind, normal))
            if match is None and normal and options and len(options) == 1:
                match = next(iter(options))
        matches.append(match)
    counts = Counter(matches)
    return [
        {
            **row.model_dump(exclude={"unresolved"}),
            "part_id": match if counts[match] == 1 else None,
        }
        for row, match in zip(rows, matches, strict=True)
    ]


def inventory_backup(rows):
    return {
        "format": "deck-scout-account-inventory",
        "version": 1,
        "rows": [
            {
                "kind": row["kind"],
                "name": row["name"],
                "quantity": row["quantity"],
                "unresolved": row["part_id"] is None,
            }
            for row in rows
            if row["quantity"] or row["part_id"] is None
        ],
    }


def check_restore_size(rows):
    # Check the canonical rows after catalog expansion and PATCH. A request
    # that fits on its own can otherwise leave an inventory too large to restore.
    backup = inventory_backup(rows)
    if len(JSONResponse(backup).body) > INVENTORY_LIMIT:
        raise HTTPException(422, "Inventory backup would exceed the size limit.")
    # A large numeric part ID can take more space than the unresolved flag.
    # Reserve room for the longest supported inventory version on a later restore.
    replacement = {
        "version": 2**31 - 2,
        "rows": [
            {key: value for key, value in row.items() if key != "version"}
            for row in rows
            if row["quantity"] or row["part_id"] is None
        ],
    }
    if len(JSONResponse(replacement).body) > INVENTORY_LIMIT:
        raise HTTPException(422, "Inventory restore would exceed the size limit.")


def snapshot(owner):
    return {
        "username": str(owner.id),
        "version": owner.inventory_version,
        "rows": owner.inventory_rows,
    }


def register_inventory_routes(app, settings):
    def owner_for(request, session):
        login = require_account_session(request, session, settings)
        owner = session.get(HostedOwner, login.owner_id)
        if owner is None:
            raise HTTPException(401, "Sign in required.")
        return owner

    def limit_account_request(request, category):
        if not request.cookies.get(COOKIE):
            raise HTTPException(401, "Sign in required.")
        admit(request, category)

    def store(session, owner, rows, version):
        if len(rows) > 10_000:
            raise HTTPException(422, "Inventory exceeds the supported row limit.")
        check_restore_size(rows)
        result = session.execute(
            update(HostedOwner)
            .where(
                HostedOwner.id == owner.id, HostedOwner.inventory_version == owner.inventory_version
            )
            .values(inventory_rows=rows, inventory_version=version)
            .execution_options(synchronize_session=False)
        )
        if result.rowcount != 1:
            session.rollback()
            return False
        session.commit()
        return True

    @app.get("/api/account/inventory")
    def inventory(request: Request):
        with Session(request.app.state.database_engine) as session:
            return snapshot(owner_for(request, session))

    @app.get("/api/account/export")
    def export_account(request: Request):
        limit_account_request(request, "backup")
        with Session(request.app.state.database_engine) as session:
            owner = owner_for(request, session)
            expirations = session.scalars(
                select(HostedSession.expires_at)
                .where(HostedSession.owner_id == owner.id, HostedSession.expires_at > utcnow())
                .order_by(HostedSession.expires_at)
            ).all()
            return {
                "format": "deck-scout-account-data",
                "version": 1,
                "account_id": str(owner.id),
                "firebase_project": owner.project_id,
                "firebase_uid": owner.uid,
                "accepted": owner.accepted,
                "suspended": owner.suspended,
                "inventory": {"version": owner.inventory_version, "rows": owner.inventory_rows},
                "session_expirations": expirations,
            }

    @app.get("/api/account/inventory/export")
    def export(request: Request):
        limit_account_request(request, "backup")
        with Session(request.app.state.database_engine) as session:
            owner = owner_for(request, session)
            return inventory_backup(owner.inventory_rows)

    @app.post("/api/account/inventory/preview")
    def preview(payload: AccountBackup, request: Request):
        limit_account_request(request, "backup")
        with Session(request.app.state.database_engine) as session:
            owner = owner_for(request, session)
            return {
                "version": owner.inventory_version,
                "rows": preview_rows(session, payload.rows),
            }

    @app.put("/api/account/inventory")
    def replace(payload: InventoryUpdate, request: Request):
        limit_account_request(request, "edits")
        with Session(request.app.state.database_engine) as session:
            owner = owner_for(request, session)
            if payload.version != owner.inventory_version:
                raise HTTPException(409, "Account inventory changed. Reload it before saving.")
            ids = [row.part_id for row in payload.rows if row.part_id is not None]
            catalog = {
                p.id: p for p in session.scalars(select(PartRecord).where(PartRecord.id.in_(ids)))
            }
            if len(ids) != len(catalog):
                raise HTTPException(422, "Matched rows must reference distinct catalog parts.")
            rows = []
            for item in payload.rows:
                row = item.model_dump()
                if (
                    not item.kind.strip()
                    or not item.name.strip()
                    or "\x00" in item.kind + item.name
                ):
                    raise HTTPException(422, "Inventory rows need a valid kind and name.")
                if item.part_id is not None:
                    part = catalog[item.part_id]
                    row.update(kind=part.kind, name=part.name)
                rows.append(row)
            rows.extend(
                {**row, "quantity": 0}
                for row in owner.inventory_rows
                if row["part_id"] is not None and row["part_id"] not in catalog
            )
            version = payload.version + 1
            version_rows(rows, owner.inventory_rows, version)
            username = str(owner.id)
            if not store(session, owner, rows, version):
                raise HTTPException(409, "Account inventory changed. Reload it before saving.")
            return {"username": username, "version": version, "rows": rows}

    @app.patch("/api/account/inventory/{part_id}")
    def quantity(part_id: int, payload: QuantityUpdate, request: Request):
        limit_account_request(request, "edits")
        with Session(request.app.state.database_engine) as session:
            owner = owner_for(request, session)
            part = session.get(PartRecord, part_id) if 0 < part_id < 2**31 else None
            if part is None:
                raise HTTPException(404, "Part not found.")
            for _ in range(5):
                current = next((r for r in owner.inventory_rows if r["part_id"] == part_id), None)
                old_version = current["version"] if current else 0
                old_quantity = current["quantity"] if current else 0
                if old_version != payload.row_version:
                    return JSONResponse(
                        status_code=409,
                        content={
                            "detail": "This part changed on another device.",
                            "current_quantity": old_quantity,
                            "row_version": old_version,
                            "inventory": snapshot(owner),
                        },
                    )
                if old_quantity == payload.quantity:
                    return snapshot(owner)
                if owner.inventory_version >= 2**31 - 1:
                    raise HTTPException(409, "Inventory version limit reached.")
                version = owner.inventory_version + 1
                rows = [r for r in owner.inventory_rows if r["part_id"] != part_id]
                rows.append(
                    {
                        "part_id": part.id,
                        "kind": part.kind,
                        "name": part.name,
                        "quantity": payload.quantity,
                        "version": version,
                    }
                )
                username = str(owner.id)
                if store(session, owner, rows, version):
                    return {"username": username, "version": version, "rows": rows}
                owner = owner_for(request, session)
            raise HTTPException(409, "Inventory is busy. Reload it before trying again.")
