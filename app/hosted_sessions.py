"""Hosted session exchange and per-request authorization."""

import hashlib
import json
import secrets
from datetime import timedelta

from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import case, delete, func, or_, select, update
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.db import HostedOwner, HostedProject, HostedSession, HostedSignInApproval, utcnow
from app.hosted_firebase import verified_identity
from app.hosted_identity import resolve_hosted_owner
from app.hosted_traffic import admit

COOKIE = "__Host-deck-scout-hosted"
LOGIN_COOKIE = "__Host-deck-scout-login"
SESSION_AGE = timedelta(days=7)
COOKIE_OPTIONS = {"secure": True, "httponly": True, "samesite": "strict", "path": "/"}


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def check_origin(request, origin):
    if request.headers.getlist("origin") != [origin]:
        raise HTTPException(403, "Origin check failed.")


def check_csrf(request, expected):
    supplied = request.headers.getlist("x-csrf-token")
    if (
        not expected
        or len(supplied) != 1
        or not secrets.compare_digest(supplied[0].encode(), expected.encode())
    ):
        raise HTTPException(403, "CSRF check failed.")


def require_session(request, session, settings):
    """Authorize in the same transaction as the protected operation."""
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, "Sign in required.")
    login = session.scalar(
        select(HostedSession)
        .join(HostedOwner)
        .join(HostedProject)
        .where(
            HostedSession.token_hash == token_hash(token),
            HostedSession.expires_at > utcnow(),
            HostedOwner.project_id == settings.firebase_project,
            ~HostedOwner.suspended,
            or_(HostedOwner.accepted, HostedProject.registration_open),
        )
    )
    if login is None:
        raise HTTPException(401, "Sign in required.")
    if request.method not in ("GET", "HEAD"):
        check_origin(request, settings.origin)
        check_csrf(request, login.csrf_token)
    return login


class ApprovalCode(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")


def register_session_routes(app: FastAPI, settings):
    approval = HostedSignInApproval

    def active_approval():
        return (approval.project_id == settings.firebase_project, approval.expires_at > utcnow())

    def denied():
        return HTTPException(403, "Sign-in approval is invalid, expired or already used.")

    @app.post("/api/account/csrf")
    def pre_login(request: Request, response: Response, payload: ApprovalCode):
        check_origin(request, settings.origin)
        admit(request, "approval")
        nonce = secrets.token_urlsafe(32)
        with Session(request.app.state.database_engine) as session, session.begin():
            session.execute(delete(approval).where(approval.expires_at <= utcnow()))
            deadline = utcnow() + timedelta(minutes=5)
            claimed = session.execute(
                update(approval)
                .where(
                    *active_approval(),
                    approval.code_hash == token_hash(payload.code),
                    approval.challenge_hash.is_(None),
                )
                .values(
                    challenge_hash=token_hash(nonce),
                    expires_at=case(
                        (approval.expires_at < deadline, approval.expires_at), else_=deadline
                    ),
                )
            )
            if claimed.rowcount != 1:
                raise denied()
        response.set_cookie(LOGIN_COOKIE, nonce, max_age=300, **COOKIE_OPTIONS)
        return {"csrf_token": nonce}

    @app.post("/api/account/session")
    async def exchange(request: Request, response: Response):
        check_origin(request, settings.origin)
        check_csrf(request, request.cookies.get(LOGIN_COOKIE))
        if request.headers.get("content-type", "").split(";")[0] != "application/json":
            raise HTTPException(415, "Expected JSON.")
        try:
            body = bytearray()
            async for chunk in request.stream():
                if len(body) + len(chunk) > 16_384:
                    raise ValueError
                body.extend(chunk)
            data = json.loads(body)
            if not isinstance(data, dict) or data.keys() != {"id_token"}:
                raise ValueError
            token = data["id_token"]
            if not isinstance(token, str) or not token or not token.isascii():
                raise ValueError
        except (ValueError, RecursionError):
            raise HTTPException(422, "Invalid sign-in request.") from None
        return await run_in_threadpool(sign_in, request, response, token)

    def sign_in(request, response, token):
        admit(request, "exchange")
        # Claim once before contacting Firebase. Withdrawal can still cancel the claim.
        claim = token_hash(secrets.token_urlsafe(32))
        with Session(request.app.state.database_engine) as session, session.begin():
            expected = session.scalar(
                update(approval)
                .where(
                    *active_approval(),
                    approval.challenge_hash == token_hash(request.cookies[LOGIN_COOKIE]),
                )
                .values(challenge_hash=claim)
                .returning(approval.uid_hash)
            )
        if expected is None:
            raise denied()
        claims = request.app.state.verify_id_token(token)
        project, uid = verified_identity(claims, settings.firebase_project)
        if not secrets.compare_digest(expected, token_hash(uid)):
            raise denied()
        device_token = secrets.token_urlsafe(32)
        csrf = secrets.token_urlsafe(32)
        with Session(request.app.state.database_engine) as session, session.begin():
            consumed = session.execute(
                delete(approval).where(*active_approval(), approval.challenge_hash == claim)
            )
            if consumed.rowcount != 1:
                raise denied()
            owner = resolve_hosted_owner(
                session, configured_project=settings.firebase_project, project_id=project, uid=uid
            )
            now = utcnow()
            previous = request.cookies.get(COOKIE)
            session.execute(
                delete(HostedSession).where(
                    or_(
                        HostedSession.expires_at <= now,
                        HostedSession.token_hash == token_hash(previous or ""),
                    )
                )
            )
            session.add(
                HostedSession(
                    token_hash=token_hash(device_token),
                    owner_id=owner,
                    csrf_token=csrf,
                    expires_at=now + SESSION_AGE,
                )
            )
        response.delete_cookie(LOGIN_COOKIE, **COOKIE_OPTIONS)
        response.set_cookie(
            COOKIE, device_token, max_age=int(SESSION_AGE.total_seconds()), **COOKIE_OPTIONS
        )
        return {"csrf_token": csrf, "username": str(owner)}

    @app.get("/api/account/session")
    def current(request: Request):
        with Session(request.app.state.database_engine) as session:
            login = require_session(request, session, settings)
            return {"csrf_token": login.csrf_token, "username": str(login.owner_id)}

    @app.post("/api/account/logout", status_code=204)
    def logout(request: Request, response: Response):
        with Session(request.app.state.database_engine) as session, session.begin():
            session.delete(require_session(request, session, settings))
        response.delete_cookie(COOKIE, **COOKIE_OPTIONS)

    @app.delete("/api/account", status_code=204)
    def delete_account(request: Request, response: Response):
        with Session(request.app.state.database_engine) as session, session.begin():
            login = require_session(request, session, settings)
            if request.headers.getlist("x-account-id") != [str(login.owner_id)]:
                raise HTTPException(409, "The signed-in account changed. Reload before continuing.")
            removed = session.scalar(
                select(
                    func.delete_hosted_account(
                        login.owner_id, login.token_hash, settings.firebase_project
                    )
                )
            )
            if not removed:
                raise HTTPException(401, "Sign in required.")
        response.delete_cookie(COOKIE, **COOKIE_OPTIONS)
