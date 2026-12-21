"""Local account sessions and versioned private inventory."""

import hashlib
import re
import secrets
import time
from collections import Counter, deque
from datetime import timedelta
from threading import Lock

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.db import LocalAccount, LocalSession, PartRecord, utcnow
from app.domain.inventory import read_inventory
from app.repository import resolve_part

COOKIE = "__Host-deck-scout"
SESSION_AGE = timedelta(days=7)
WINDOW = 60
DUMMY_HASH = f"{'00' * 16}:{'00' * 64}"


def password_hash(password: str, salt: bytes | None = None) -> str:
    salt = secrets.token_bytes(16) if salt is None else salt
    value = hashlib.scrypt(password.encode(), salt=salt, n=2**17, r=8, p=1, maxmem=192 * 1024**2)
    return f"{salt.hex()}:{value.hex()}"


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class LoginLimiter:
    """Bounded, process-local login admission control for the local single-worker server."""

    def __init__(self):
        self.lock = Lock()
        self.attempts = deque()
        self.counts = Counter()
        self.in_progress = False

    def acquire(self, address: str, username: str):
        now = time.monotonic()
        keys = (("address", address), ("username", username))
        with self.lock:
            while self.attempts and self.attempts[0][0] <= now - WINDOW:
                _, expired = self.attempts.popleft()
                self.counts.subtract(expired)
                for key in expired:
                    if not self.counts[key]:
                        del self.counts[key]
            if (
                self.in_progress
                or len(self.attempts) >= 20
                or any(self.counts[key] >= 5 for key in keys)
            ):
                raise HTTPException(
                    429,
                    "Too many sign-in attempts. Try again in a minute.",
                    headers={"Retry-After": str(WINDOW)},
                )
            self.attempts.append((now, keys))
            self.counts.update(keys)
            self.in_progress = True

    def release(self):
        with self.lock:
            self.in_progress = False


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class InventoryRow(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    part_id: int | None = Field(default=None, gt=0, le=2**31 - 1)
    kind: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=250)
    quantity: int = Field(ge=0, le=99)


class InventoryUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: int = Field(ge=0, lt=2**31 - 1)
    rows: list[InventoryRow] = Field(max_length=10_000)


class QuantityUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    row_version: int = Field(ge=0, lt=2**31 - 1)
    quantity: int = Field(ge=0, le=99)


class InventoryCsv(BaseModel):
    model_config = ConfigDict(extra="forbid")
    csv_text: str = Field(max_length=100_000)


def local_transport(request: Request):
    loopback = {"127.0.0.1", "localhost", "::1"}
    if request.url.scheme != "https" and (
        request.url.hostname not in loopback
        or not request.client
        or request.client.host not in loopback
    ):
        raise HTTPException(403, "Accounts require HTTPS or a loopback address.")


def check_origin(request: Request):
    local_transport(request)
    expected = f"{request.url.scheme}://{request.url.netloc}"
    same_origin = request.headers.get("origin") == expected
    if not same_origin or request.headers.get("x-deck-scout") != "account":
        raise HTTPException(403, "Account request failed the origin check.")


def active_session(request: Request, session: Session):
    local_transport(request)
    token = request.cookies.get(COOKIE)
    if token:
        return session.scalar(
            select(LocalSession).where(
                LocalSession.token_hash == token_hash(token), LocalSession.expires_at > utcnow()
            )
        )
    return None


def require_session(request: Request, session: Session):
    login = active_session(request, session)
    if login is None:
        raise HTTPException(401, "Sign in to view your account inventory.")
    return login


def authorize_write(request: Request, session: Session):
    check_origin(request)
    login = require_session(request, session)
    supplied = request.headers.get("x-csrf-token", "").encode()
    if not secrets.compare_digest(supplied, login.csrf_token.encode()):
        raise HTTPException(403, "Account request failed the CSRF check.")
    return login


def version_rows(rows, previous, version):
    def identity(row):
        return (row["part_id"],) if row["part_id"] else (None, row["kind"], row["name"])

    previous_by_key = {}
    for row in previous:
        previous_by_key.setdefault(identity(row), deque()).append(row)
    for row in rows:
        old = previous_by_key.get(identity(row))
        prior = old.popleft() if old else None
        unchanged = prior and row["quantity"] == prior["quantity"]
        row["version"] = prior["version"] if unchanged else version
    return rows


def inventory_snapshot(account):
    return {
        "username": account.username,
        "version": account.inventory_version,
        "rows": account.inventory_rows,
    }


def store_inventory(session, account, rows, version):
    changed = session.execute(
        update(LocalAccount)
        .where(
            LocalAccount.id == account.id,
            LocalAccount.inventory_version == account.inventory_version,
        )
        .values(inventory_rows=rows, inventory_version=version)
        .execution_options(synchronize_session=False)
    )
    if changed.rowcount != 1:
        session.rollback()
        return False
    session.commit()
    return True


def account_router(session_dependency):
    router = APIRouter(prefix="/api/account", include_in_schema=False)
    limiter = LoginLimiter()
    db = Depends(session_dependency)

    @router.get("/session")
    def current(request: Request, session: Session = db):
        login = active_session(request, session)
        if login is None:
            return {"username": None}
        account = session.get(LocalAccount, login.account_id)
        return {"username": account.username, "csrf_token": login.csrf_token}

    @router.post("/login")
    async def read_credentials(request: Request):
        check_origin(request)
        try:
            body = bytearray()
            async for chunk in request.stream():
                if len(body) + len(chunk) > 4096:
                    raise ValueError
                body.extend(chunk)
            credentials = Credentials.model_validate_json(body)
        except ValueError as exc:
            raise HTTPException(422, "Enter a valid username and password.") from exc
        return await run_in_threadpool(sign_in, request, credentials)

    def sign_in(request, credentials):
        username = credentials.username.lower()
        limiter.acquire(request.client.host if request.client else "", username)
        try:
            with request.app.state.factory.begin() as session:
                account = session.scalar(
                    select(LocalAccount).where(LocalAccount.username == username).with_for_update()
                )
                stored = account.password_hash if account else DUMMY_HASH
                salt = bytes.fromhex(stored.split(":")[0])
                valid = secrets.compare_digest(password_hash(credentials.password, salt), stored)
                if not valid or account is None:
                    raise HTTPException(401, "Invalid username or password.")
                previous = active_session(request, session)
                if previous:
                    session.delete(previous)
                session.execute(delete(LocalSession).where(LocalSession.expires_at <= utcnow()))
                token = secrets.token_urlsafe(32)
                csrf = secrets.token_urlsafe(32)
                session.add(
                    LocalSession(
                        token_hash=token_hash(token),
                        account_id=account.id,
                        csrf_token=csrf,
                        expires_at=utcnow() + SESSION_AGE,
                    )
                )
            response = JSONResponse({"username": username, "csrf_token": csrf})
            response.set_cookie(
                COOKIE,
                token,
                max_age=int(SESSION_AGE.total_seconds()),
                httponly=True,
                secure=True,
                samesite="strict",
                path="/",
            )
            return response
        finally:
            limiter.release()

    @router.post("/logout", status_code=204)
    def logout(request: Request, response: Response, session: Session = db):
        session.delete(authorize_write(request, session))
        session.commit()
        response.delete_cookie(COOKIE, httponly=True, secure=True, samesite="strict", path="/")

    @router.get("/inventory")
    def inventory(request: Request, session: Session = db):
        account = session.get(LocalAccount, require_session(request, session).account_id)
        return inventory_snapshot(account)

    @router.post("/inventory/csv-preview")
    def preview_csv(payload: InventoryCsv, request: Request, session: Session = db):
        authorize_write(request, session)
        try:
            items = read_inventory(payload.csv_text)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        matches = []
        for item in items:
            try:
                part = resolve_part(session, item.kind, item.name)
            except ValueError:
                part = None
            matches.append(part.id if part is not None else None)
        counts = Counter(matches)
        return {
            "rows": [
                {
                    "part_id": match if counts[match] == 1 else None,
                    "kind": item.kind,
                    "name": item.name,
                    "quantity": item.quantity,
                }
                for item, match in zip(items, matches, strict=True)
            ]
        }

    @router.put("/inventory")
    def save_inventory(payload: InventoryUpdate, request: Request, session: Session = db):
        account = session.get(LocalAccount, authorize_write(request, session).account_id)
        if account.inventory_version != payload.version:
            raise HTTPException(409, "Account inventory changed. Reload it before saving.")
        ids = [row.part_id for row in payload.rows if row.part_id is not None]
        catalog = {
            part.id: part
            for part in session.scalars(select(PartRecord).where(PartRecord.id.in_(ids)))
        }
        if len(ids) != len(catalog):
            raise HTTPException(422, "Matched rows must reference distinct catalog parts.")
        rows = []
        for item in payload.rows:
            row = item.model_dump()
            if item.part_id is not None:
                part = catalog[item.part_id]
                row.update(kind=part.kind, name=part.name)
            rows.append(row)
        # Keep matched removals as zero-quantity rows so a pre-removal edit
        # cannot treat a previously seen part as a new row.
        rows.extend(
            {**row, "quantity": 0}
            for row in account.inventory_rows
            if row["part_id"] is not None and row["part_id"] not in catalog
        )
        version = payload.version + 1
        version_rows(rows, account.inventory_rows, version)
        if not store_inventory(session, account, rows, version):
            raise HTTPException(409, "Account inventory changed. Reload it before saving.")
        return {"version": version, "rows": rows}

    @router.patch("/inventory/{part_id}")
    def set_quantity(
        part_id: int, payload: QuantityUpdate, request: Request, session: Session = db
    ):
        account_id = authorize_write(request, session).account_id
        if not 0 < part_id < 2**31:
            raise HTTPException(404, "Part not found.")
        part = session.get(PartRecord, part_id)
        if part is None:
            raise HTTPException(404, "Part not found.")
        for _ in range(5):
            account = session.get(LocalAccount, account_id)
            current = next(
                (row for row in account.inventory_rows if row["part_id"] == part_id), None
            )
            current_version = current["version"] if current else 0
            current_quantity = current["quantity"] if current else 0
            if current_version != payload.row_version:
                return JSONResponse(
                    status_code=409,
                    content={
                        "detail": "This part changed on another device.",
                        "current_quantity": current_quantity,
                        "row_version": current_version,
                        "inventory": inventory_snapshot(account),
                    },
                )
            if current_quantity == payload.quantity:
                return inventory_snapshot(account)
            version = account.inventory_version + 1
            updated = {
                "part_id": part.id,
                "kind": part.kind,
                "name": part.name,
                "quantity": payload.quantity,
                "version": version,
            }
            rows = [row for row in account.inventory_rows if row["part_id"] != part_id]
            rows.append(updated)
            if store_inventory(session, account, rows, version):
                return {"username": account.username, "version": version, "rows": rows}
        raise HTTPException(409, "Inventory is busy. Reload it before trying again.")

    return router


def valid_username(username):
    return re.fullmatch(r"[a-z0-9][a-z0-9_.-]{0,63}", username)
