"""Versioned private inventory for hosted owners."""

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.accounts import InventoryUpdate, QuantityUpdate, version_rows
from app.db import HostedOwner, PartRecord
from app.hosted_sessions import require_session


def snapshot(owner):
    return {
        "username": str(owner.id),
        "version": owner.inventory_version,
        "rows": owner.inventory_rows,
    }


def register_inventory_routes(app, settings):
    def owner_for(request, session):
        login = require_session(request, session, settings)
        owner = session.get(HostedOwner, login.owner_id)
        if request.headers.get("x-account-id") != str(owner.id):
            raise HTTPException(409, "The signed-in account changed. Reload before continuing.")
        return owner

    def store(session, owner, rows, version):
        if len(rows) > 10_000:
            raise HTTPException(422, "Inventory exceeds the supported row limit.")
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

    @app.put("/api/account/inventory")
    def replace(payload: InventoryUpdate, request: Request):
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
