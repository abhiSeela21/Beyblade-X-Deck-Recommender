import asyncio
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.hosted import create_hosted_app
from app.hosted_http import HostedHTTP

ORIGIN = "https://deck-scout.example"
DATABASE = (
    "postgresql+psycopg://deck_scout_runtime:fixture@ep-fixture-pooler.region.aws.neon.tech/scout"
    "?sslmode=verify-full&sslrootcert=system"
)


def test_render_uses_assigned_hostname(hosted_environment, monkeypatch):
    host = "deck-scout-abc1.onrender.com"
    origin = f"https://{host}"
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.setenv("RENDER_EXTERNAL_HOSTNAME", host)
    monkeypatch.setenv("RENDER_EXTERNAL_URL", origin)
    monkeypatch.delenv("DECK_SCOUT_PUBLIC_ORIGIN")
    with TestClient(create_hosted_app(), base_url=origin) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/health", headers={"host": "deck-scout.onrender.com"}).status_code == 400
        assert client.post("/api/account/csrf", headers={"origin": origin}).status_code == 200
        assert client.post("/api/account/csrf", headers={"origin": ORIGIN}).status_code == 403


@pytest.mark.parametrize(
    ("hostname", "url", "explicit"),
    [
        ("app.onrender.com", "https://other.onrender.com", None),
        ("app.onrender.com", "http://app.onrender.com", None),
        ("app.onrender.com", "https://app.onrender.com/", None),
        ("app.onrender.com", "https://app.onrender.com", ORIGIN),
        ("app.example", "https://app.example", None),
        ("app.onrender.com", "", None),
    ],
)
def test_render_rejects_invalid_origin(hosted_environment, monkeypatch, hostname, url, explicit):
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.setenv("RENDER_EXTERNAL_HOSTNAME", hostname)
    monkeypatch.setenv("RENDER_EXTERNAL_URL", url)
    monkeypatch.delenv("DECK_SCOUT_PUBLIC_ORIGIN")
    if explicit:
        monkeypatch.setenv("DECK_SCOUT_PUBLIC_ORIGIN", explicit)
    with pytest.raises(ValueError, match="RENDER_EXTERNAL_URL|onrender.com"):
        create_hosted_app()


def test_hosted_boundary(hosted_environment):
    app = create_hosted_app()

    @app.get("/failure")
    def failure():
        raise RuntimeError("private diagnostic")

    with TestClient(app, base_url=ORIGIN, raise_server_exceptions=False) as client:
        failed = client.get("/failure")
        assert failed.status_code == 500
        assert "private diagnostic" not in failed.text
        spoofed = {
            "forwarded": "host=deck-scout.example;proto=https",
            "x-forwarded-host": "deck-scout.example",
            "x-forwarded-proto": "https",
        }
        rejected = client.get("/health", headers={**spoofed, "host": "foreign.example"})
        assert rejected.status_code == 400
        assert (
            client.get(
                "/health", headers={**spoofed, "x-forwarded-host": "foreign.example"}
            ).status_code
            == 200
        )
        for response in (
            failed,
            rejected,
            client.get("/"),
            client.get("/static/app.js"),
            client.get("/api/account/inventory/export"),
            client.post("/api/account/inventory/preview", json={}),
        ):
            headers = response.headers
            assert headers["cache-control"] == "no-store"
            assert "frame-ancestors 'none'" in headers["content-security-policy"]
            directives = headers["content-security-policy"].split("; ")
            assert "font-src 'self'" in directives
            assert "style-src 'self'" in directives
            assert "img-src 'self'" in directives
            assert "script-src 'self' https://www.gstatic.com https://apis.google.com" in directives
            assert (
                "https://apis.google.com"
                in headers["content-security-policy"]
                .split("script-src ", 1)[1]
                .split(";", 1)[0]
                .split()
            )
            assert "unsafe-inline" not in headers["content-security-policy"]
            assert headers["x-frame-options"] == "DENY"
            assert headers["x-content-type-options"] == "nosniff"
            assert headers["referrer-policy"] == "no-referrer"
        for path in (
            "/api/guest/csv-preview",
            "/api/guest/recommendations",
            "/api/account/inventory/preview",
        ):
            assert client.post(path, json={}).status_code == 403
            assert (
                client.post(path, headers={"origin": "https://other.example"}, json={}).status_code
                == 403
            )
            assert client.post(path, headers=[("origin", ORIGIN)] * 2, json={}).status_code == 403
            assert client.post(path, headers={"origin": ORIGIN}, content="{}").status_code == 415
        for path, size in (
            ("/api/account/inventory/preview", 4 * 1024**2 + 192 * 1024),
            ("/api/account/inventory", 4 * 1024**2 + 192 * 1024),
            ("/api/guest/csv-preview", 640 * 1024),
        ):
            response = client.post(
                path, headers={"origin": ORIGIN, "content-length": str(size + 1)}
            )
            assert response.status_code == 413
            assert response.headers["cache-control"] == "no-store"


def test_streamed_upload_limit_and_deadline(monkeypatch):
    async def check(slow):
        async def receive():
            if slow:
                await asyncio.sleep(1)
            return {"type": "http.request", "body": b"x" * 9000, "more_body": True}

        messages = []

        async def send(message):
            messages.append(message)

        scope = {
            "type": "http",
            "method": "POST",
            "path": "/api/account/session",
            "headers": [(b"host", b"deck-scout.example"), (b"origin", ORIGIN.encode())],
        }
        await HostedHTTP(None, ORIGIN, "fixture")(scope, receive, send)
        return messages[0]["status"]

    monkeypatch.setattr("app.hosted_http.BODY_TIMEOUT", 0.01)
    with ThreadPoolExecutor(max_workers=1) as pool:
        assert pool.submit(asyncio.run, check(False)).result() == 413
        assert pool.submit(asyncio.run, check(True)).result() == 408


def test_hosted_pool_is_lazy_bounded_and_disposed(hosted_environment, monkeypatch):
    def unexpected_connection(*args, **kwargs):
        pytest.fail("Hosted startup and health must not open a database connection")

    monkeypatch.setattr("psycopg.connect", unexpected_connection)
    app = create_hosted_app()
    with TestClient(app, base_url=ORIGIN) as client:
        engine = app.state.database_engine
        pool = engine.pool
        assert pool.size() == 2
        assert pool.timeout() == 5
        assert pool.checkedout() == 0
        assert client.get("/health").status_code == 200
    assert engine.pool is not pool


def test_only_approved_routes_are_registered(hosted_environment, monkeypatch):
    app = create_hosted_app()
    routes = {}
    for route in app.routes:
        routes.setdefault(route.path, set()).update(route.methods)
    assert routes == {
        "/": {"GET"},
        "/privacy": {"GET"},
        "/sources": {"GET"},
        "/support": {"GET"},
        "/health": {"GET", "HEAD"},
        "/static/style.css": {"GET", "HEAD"},
        "/static/mark.svg": {"GET", "HEAD"},
        "/static/app.js": {"GET", "HEAD"},
        "/static/theme.js": {"GET", "HEAD"},
        "/api/meta/blades": {"GET"},
        "/api/meta/blades/{part_id}": {"GET"},
        "/api/meta/combos": {"GET"},
        "/api/meta/parts": {"GET"},
        "/api/guest/parts": {"GET"},
        "/api/guest/evidence": {"GET"},
        "/api/guest/csv-preview": {"POST"},
        "/api/guest/validate": {"POST"},
        "/api/guest/recommendations": {"POST"},
        "/api/guest/recommendations/explain": {"POST"},
        "/api/account/csrf": {"POST"},
        "/api/account/session": {"GET", "POST"},
        "/api/account/logout": {"POST"},
        "/api/account": {"DELETE"},
        "/api/account/export": {"GET"},
        "/api/account/inventory": {"GET", "PUT"},
        "/api/account/inventory/export": {"GET"},
        "/api/account/inventory/preview": {"POST"},
        "/api/account/inventory/{part_id}": {"PATCH"},
    }
    with TestClient(app, base_url=ORIGIN.replace("https", "http")) as client:
        assert client.get("/health").json() == {"status": "ok"}
        home = client.get("/")
        assert home.status_code == 200
        assert "Build from" in home.text
        assert "fixture" not in home.text
        for page in ("privacy", "support", "sources"):
            assert f'href="/{page}"' in home.text
            result = client.get(f"/{page}")
            assert result.status_code == 200
            assert result.headers["cache-control"] == "no-store"
            assert f"<h1>{page.title()}</h1>" in result.text
            assert "fixture@example.test" not in result.text
        assert 'href="mailto:support@example.test"' in client.get("/support").text
        monkeypatch.setenv("FIREBASE_WEB_API_KEY", "public-web-key")
        monkeypatch.setenv("FIREBASE_WEB_APP_ID", "public-web-app")
        configured = client.get("/").text
        assert "public-web-key" in configured
        assert "public-web-app" in configured
        assert "fixture@example.test" not in configured
        assert "dummy credentials" not in configured
        assert client.get("/static/style.css").status_code == 200
        assert client.get("/static/theme.js").headers["content-type"].startswith("text/javascript")
        assert client.head("/static/mark.svg").status_code == 200
        assert client.post("/health").status_code == 405
        assert client.get("/health/").status_code == 404
        for path in (
            "/docs",
            "/redoc",
            "/openapi.json",
            "/parts",
            "/events",
            "/tournaments",
            "/evidence",
            "/inventory/sample",
            "/tournaments/1",
            "/recommendations/1",
            "/static/other.js",
        ):
            assert client.get(path).status_code == 404, path
        for path in (
            "/api/account/login",
            "/api/account/register",
            "/api/account/suspend",
            "/inventory/import",
            "/recommendations",
            "/recommendations/explain",
            "/validate",
            "/api/account/recommendations",
        ):
            assert client.post(path, headers={"origin": ORIGIN}).status_code == 404, path
        assert client.get("/api/account/inventory").status_code == 401
        assert (
            client.post(
                "/api/account/inventory/csv-preview", headers={"origin": ORIGIN}
            ).status_code
            == 405
        )
        assert client.get("/api/account/session").status_code == 401
        assert client.post("/api/account/session").status_code == 403
        assert client.post("/api/account/logout", headers={"origin": ORIGIN}).status_code == 401
        assert client.get("/health", headers={"Host": "example.invalid"}).status_code == 400
        assert (
            client.get(
                "/health",
                headers=[
                    ("Host", "deck-scout.example"),
                    ("Host", "example.invalid"),
                ],
            ).status_code
            == 400
        )


@pytest.mark.parametrize(
    ("name", "value", "message"),
    [
        ("DECK_SCOUT_PUBLIC_ORIGIN", None, "DECK_SCOUT_PUBLIC_ORIGIN"),
        ("DECK_SCOUT_SUPPORT_EMAIL", None, "DECK_SCOUT_SUPPORT_EMAIL"),
        ("DECK_SCOUT_SUPPORT_EMAIL", "user@example.test?cc=bad", "DECK_SCOUT_SUPPORT_EMAIL"),
        ("DECK_SCOUT_PUBLIC_ORIGIN", "http://deck-scout.example", "DECK_SCOUT_PUBLIC_ORIGIN"),
        ("DECK_SCOUT_PUBLIC_ORIGIN", ORIGIN + "/x", "DECK_SCOUT_PUBLIC_ORIGIN"),
        ("DECK_SCOUT_TRUSTED_PROXIES", "0.0.0.0/0", "DECK_SCOUT_TRUSTED_PROXIES"),
        ("DECK_SCOUT_TRUSTED_PROXIES", "*", "DECK_SCOUT_TRUSTED_PROXIES"),
        ("DATABASE_URL", None, "DATABASE_URL"),
        ("DATABASE_URL", "postgresql+psycopg://test:fixture@localhost/test", "DATABASE_URL"),
        ("DATABASE_URL", DATABASE.replace("-pooler", ""), "DATABASE_URL"),
        (
            "DATABASE_URL",
            DATABASE.replace("deck_scout_runtime", "deck_scout_owner"),
            "DATABASE_URL",
        ),
        ("DATABASE_URL", DATABASE + "&channel_binding=disable", "DATABASE_URL"),
        ("DATABASE_URL", DATABASE.replace("verify-full", "require"), "DATABASE_URL"),
        ("DATABASE_URL", DATABASE + "&host=localhost", "DATABASE_URL"),
        ("FIREBASE_PROJECT_ID", "other-project", "must match FIREBASE_PROJECT_ID"),
        ("FIREBASE_ADMIN_CREDENTIALS_FILE", None, "FIREBASE_ADMIN_CREDENTIALS_FILE"),
        ("FIREBASE_ADMIN_CREDENTIALS_FILE", "/missing/scout.json", "must be readable JSON"),
    ],
)
def test_hosted_configuration_fails_closed(hosted_environment, monkeypatch, name, value, message):
    if value is None:
        monkeypatch.delenv(name)
    else:
        monkeypatch.setenv(name, value)
    with pytest.raises(ValueError, match=message) as error:
        create_hosted_app()
    assert "fixture" not in str(error.value)
