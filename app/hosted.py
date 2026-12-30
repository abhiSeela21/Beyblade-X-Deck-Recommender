"""Hosted entry point with Firebase sign-in and private device sessions."""

import json
import os
import re
from contextlib import asynccontextmanager
from dataclasses import asdict, dataclass, field
from datetime import UTC
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import create_engine, event, select
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import PublishedRefresh
from app.domain.assemblies import ASSEMBLY_DRAFT_RULESET, ASSEMBLY_RULESET
from app.hosted_firebase import FIREBASE_PROJECT_ID, firebase_verifier
from app.hosted_guest import register_guest_routes
from app.hosted_http import HostedHTTP, response_headers
from app.hosted_inventory import register_inventory_routes
from app.hosted_sessions import register_session_routes
from app.hosted_traffic import trusted_proxies

ROOT = Path(__file__).resolve().parent
HOST_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
HOSTNAME = rf"(?:{HOST_LABEL}\.)+[a-z][a-z0-9-]{{0,62}}"
NEON_POOLER = rf"{HOST_LABEL}-pooler\.(?:{HOST_LABEL}\.)+neon\.tech"


def pooled_database_url(database_url):
    message = "DATABASE_URL requires the Neon pooler, runtime role, psycopg, and verified TLS."
    try:
        url = make_url(database_url)
    except (ArgumentError, ValueError):
        raise ValueError(message) from None
    if (
        url.drivername != "postgresql+psycopg"
        or not re.fullmatch(NEON_POOLER, url.host or "")
        or url.username != "deck_scout_runtime"
        or not all((url.password, url.database))
        or url.port not in (None, 5432)
        or url.query.get("sslmode") != "verify-full"
        or url.query.get("sslrootcert") != "system"
        or url.query.get("channel_binding", "require") != "require"
        or set(url.query) - {"sslmode", "sslrootcert", "channel_binding"}
    ):
        raise ValueError(message)
    return url


def create_hosted_engine(database_url):
    """Create a lazy, bounded pool for the hosted runtime login."""
    engine = create_engine(
        pooled_database_url(database_url),
        pool_size=2,
        max_overflow=0,
        pool_timeout=5,
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={
            "connect_timeout": 10,
            "channel_binding": "require",
            "prepare_threshold": None,
        },
    )

    @event.listens_for(engine, "begin")
    def bound_queries(connection):
        # Transaction pooling requires local settings on each transaction.
        connection.exec_driver_sql("SET LOCAL statement_timeout = '10s'")
        connection.exec_driver_sql("SET LOCAL lock_timeout = '3s'")

    return engine


def required(name):
    value = os.environ.get(name)
    if not value:
        raise ValueError(f"Set {name} for the hosted service.")
    return value


def public_origin():
    if os.getenv("RENDER") == "true":
        hostname = required("RENDER_EXTERNAL_HOSTNAME")
        origin = required("RENDER_EXTERNAL_URL")
        if (
            not re.fullmatch(rf"{HOST_LABEL}\.onrender\.com", hostname)
            or origin != f"https://{hostname}"
            or os.getenv("DECK_SCOUT_PUBLIC_ORIGIN", origin) != origin
        ):
            raise ValueError("Render requires one matching onrender.com HTTPS origin.")
        return origin
    origin = required("DECK_SCOUT_PUBLIC_ORIGIN")
    if not re.fullmatch(rf"https://{HOSTNAME}", origin):
        raise ValueError("DECK_SCOUT_PUBLIC_ORIGIN must be a lowercase HTTPS origin.")
    return origin


@dataclass(frozen=True)
class HostedSettings:
    origin: str
    database_url: str = field(repr=False)
    firebase_project: str
    firebase_credentials: Path = field(repr=False)
    support_email: str

    @classmethod
    def from_environment(cls):
        origin = public_origin()

        database_url = required("DATABASE_URL")
        pooled_database_url(database_url)

        project = required("FIREBASE_PROJECT_ID")
        if not FIREBASE_PROJECT_ID.fullmatch(project):
            raise ValueError("FIREBASE_PROJECT_ID must be a Firebase project ID.")
        credentials = Path(required("FIREBASE_ADMIN_CREDENTIALS_FILE"))
        try:
            account = json.loads(credentials.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise ValueError("FIREBASE_ADMIN_CREDENTIALS_FILE must be readable JSON.") from None
        if (
            not isinstance(account, dict)
            or account.get("type") != "service_account"
            or account.get("project_id") != project
            or not all(
                isinstance(account.get(key), str) and account[key]
                for key in ("client_email", "private_key")
            )
        ):
            raise ValueError("Firebase service account credentials must match FIREBASE_PROJECT_ID.")
        email = required("DECK_SCOUT_SUPPORT_EMAIL")
        if len(email) > 254 or not re.fullmatch(
            rf"[a-zA-Z0-9_+-]+(?:\.[a-zA-Z0-9_+-]+)*@{HOSTNAME}", email
        ):
            raise ValueError("DECK_SCOUT_SUPPORT_EMAIL must be a public email address.")
        return cls(origin, database_url, project, credentials, email)


def load_sources_status(engine) -> dict:
    """Read public metadata for the last successful manually published refresh."""
    try:
        with Session(engine) as session:
            latest = session.scalar(
                select(PublishedRefresh)
                .order_by(PublishedRefresh.published_at.desc(), PublishedRefresh.id.desc())
                .limit(1)
            )
    except SQLAlchemyError:
        return {"status": "unavailable"}
    if latest is None:
        return {"status": "pending"}
    return {
        "status": "published",
        "source": latest.source,
        "published_at": latest.published_at.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "eligible_events": latest.eligible_events,
        "eligible_observations": latest.eligible_observations,
        "broader_events": latest.broader_events,
        "broader_observations": latest.broader_observations,
        "first_event_date": latest.first_event_date,
        "last_event_date": latest.last_event_date,
        "coverage_note": latest.coverage_note,
    }


def create_hosted_app(*, preview=False) -> FastAPI:
    settings = HostedSettings.from_environment()

    @asynccontextmanager
    async def lifespan(app):
        engine = create_hosted_engine(settings.database_url)
        app.state.database_engine = engine
        try:
            with firebase_verifier(settings) as verify:
                app.state.verify_id_token = verify
                yield
        finally:
            engine.dispose()

    app = FastAPI(
        title="Beyblade X Deck Scout",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        redirect_slashes=False,
        lifespan=lifespan,
    )
    templates = Jinja2Templates(directory=ROOT / "templates")

    app.state.trusted_proxies = trusted_proxies(os.getenv("DECK_SCOUT_TRUSTED_PROXIES"))
    app.add_middleware(HostedHTTP, origin=settings.origin, project=settings.firebase_project)

    # FastAPI's outer error middleware sends unhandled 500s outside HostedHTTP.
    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        return JSONResponse(
            {"detail": "Unexpected server error. Try again."},
            status_code=500,
            headers=response_headers(settings.firebase_project),
        )

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        return JSONResponse(
            {"detail": "Check the submitted fields and try again."}, status_code=422
        )

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, exc: SQLAlchemyError):
        return JSONResponse({"detail": "Database unavailable. Try again."}, status_code=503)

    @app.api_route("/health", methods=["GET", "HEAD"], include_in_schema=False)
    def health():
        return {"status": "ok"}

    def shell_context():
        api_key = os.getenv("FIREBASE_WEB_API_KEY")
        app_id = os.getenv("FIREBASE_WEB_APP_ID")
        firebase = None
        if api_key and app_id:
            firebase = {
                "projectId": settings.firebase_project,
                "authDomain": f"{settings.firebase_project}.firebaseapp.com",
                "apiKey": api_key,
                "appId": app_id,
            }
        return {
            "hosted": True,
            "firebase": firebase,
            "rules": asdict(ASSEMBLY_RULESET),
            "draft_rules": asdict(ASSEMBLY_DRAFT_RULESET),
        }

    if preview:
        from app.frontend import register_preview

        register_preview(app, templates, shell_context)

    @app.get("/")
    def home(request: Request):
        return templates.TemplateResponse(
            request=request, name="index.html", context=shell_context()
        )

    @app.get("/privacy")
    @app.get("/support")
    @app.get("/sources")
    def information(request: Request):
        context = {"page": request.url.path, "support_email": settings.support_email}
        if request.url.path == "/sources":
            context["refresh"] = load_sources_status(request.app.state.database_engine)
        return templates.TemplateResponse(
            request=request,
            name="information.html",
            context=context,
        )

    @app.api_route("/static/app.js", methods=["GET", "HEAD"], include_in_schema=False)
    def javascript():
        return FileResponse(ROOT / "static/app.js", media_type="text/javascript")

    @app.api_route("/static/theme.js", methods=["GET", "HEAD"], include_in_schema=False)
    def theme():
        return FileResponse(ROOT / "static/theme.js", media_type="text/javascript")

    @app.api_route("/static/style.css", methods=["GET", "HEAD"], include_in_schema=False)
    def stylesheet():
        return FileResponse(ROOT / "static/style.css", media_type="text/css")

    @app.api_route("/static/mark.svg", methods=["GET", "HEAD"], include_in_schema=False)
    def mark():
        return FileResponse(ROOT / "static/mark.svg", media_type="image/svg+xml")

    register_guest_routes(app)
    register_session_routes(app, settings)
    register_inventory_routes(app, settings)
    return app
